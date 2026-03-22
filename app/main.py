import asyncio
import logging
from datetime import datetime
from typing import List, Optional

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query

from .schemas import (
    AsyncRequest,
    AsyncResponse,
    Mode,
    RequestRecord,
    RequestStatus,
    SyncRequest,
    SyncResponse,
)
from .store import store
from .work import process_input
from .worker import enqueue_async_request, worker_loop, validate_callback_url

app = FastAPI(title="Consuma.ai Sync/Async Service")


@app.on_event("startup")
async def startup_event():
    app.state.worker_task = asyncio.create_task(worker_loop())


@app.on_event("shutdown")
async def shutdown_event():
    task = app.state.worker_task
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


@app.get("/healthz")
async def healthz():
    return {"status": "ok", "time": datetime.utcnow().isoformat()}


@app.post("/sync", response_model=SyncResponse)
async def post_sync(req: SyncRequest):
    record = await store.create_request(Mode.sync, {"number": req.number})
    result = process_input(req.number)
    await store.update_request(
        record.id,
        result=result,
        completed_at=datetime.utcnow(),
        status=RequestStatus.completed,
    )
    return {"request_id": record.id, "result": result}


@app.post("/async", response_model=AsyncResponse)
async def post_async(req: AsyncRequest, background_tasks: BackgroundTasks):
    callback_url = req.callback_url
    if not validate_callback_url(str(callback_url)):
        raise HTTPException(status_code=400, detail="Callback URL not allowed")

    record = await store.create_request(Mode.async_, {"number": req.number}, callback_url)
    background_tasks.add_task(enqueue_async_request, record.id)

    return {"request_id": record.id, "status": "accepted"}


@app.get("/requests", response_model=List[RequestRecord])
async def get_requests(mode: Optional[Mode] = Query(None, description="sync or async")):
    return await store.list_requests(mode)


@app.get("/requests/{request_id}", response_model=RequestRecord)
async def get_request(request_id: str):
    rec = await store.get_request(request_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Request not found")
    return rec
