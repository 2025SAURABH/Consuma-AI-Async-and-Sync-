import asyncio
import logging
from datetime import datetime
from typing import Any

import httpx

from .schemas import RequestStatus
from .store import store
from .work import process_input

logger = logging.getLogger("consuma.worker")

queue: asyncio.Queue[str] = asyncio.Queue()

CALLBACK_MAX_RETRIES = 3
CALLBACK_RETRY_DELAY_BASE = 0.1


def validate_callback_url(callback_url: str) -> bool:
    if not callback_url.startswith(("https://", "http://")):
        return False
    # Allow localhost and 127.0.0.1 for testing
    if len(callback_url) > 2083:
        return False
    return True


async def enqueue_async_request(request_id: str):
    await queue.put(request_id)
    logger.debug("Enqueued async request %s", request_id)


async def handle_callback(request_id: str):
    rec = await store.get_request(request_id)
    if not rec:
        return
    if not rec.callback_url:
        return

    result_payload = {"request_id": request_id, "result": rec.result}
    attempts = rec.callback_attempts

    while attempts < CALLBACK_MAX_RETRIES:
        try:
            logger.info("Sending callback for %s to %s (attempt %s)", request_id, rec.callback_url, attempts + 1)
            async with httpx.AsyncClient(timeout=10.0) as client:
                r = await client.post(rec.callback_url, json=result_payload)
            timestamp = datetime.utcnow()
            rec = await store.update_request(
                request_id,
                callback_attempts=attempts + 1,
                callback_history=rec.callback_history
                + [{"at": timestamp.isoformat(), "status_code": r.status_code}],
            )
            if r.status_code < 300:
                await store.update_request(
                    request_id,
                    status=RequestStatus.callback_delivered,
                    callback_at=timestamp,
                )
                logger.info("Callback delivered for %s", request_id)
                return
            else:
                logger.warning("Callback failure %s for %s", r.status_code, request_id)
        except Exception as e:
            logger.warning("Callback exception for %s: %s", request_id, e)

        attempts += 1
        await store.update_request(request_id, status=RequestStatus.callback_failed, callback_attempts=attempts)
        await asyncio.sleep(CALLBACK_RETRY_DELAY_BASE * 2 ** min(attempts, 6))

    logger.error("Callback failed after max retries for %s", request_id)


async def worker_loop():
    logger.info("Async worker started")
    while True:
        request_id = await queue.get()
        logger.debug("Worker picked up %s", request_id)
        rec = await store.get_request(request_id)
        if not rec:
            queue.task_done()
            continue

        try:
            number = rec.payload["number"]
            out = process_input(number)
            await store.update_request(
                request_id,
                result=out,
                completed_at=datetime.utcnow(),
                status=RequestStatus.callback_pending if rec.callback_url else RequestStatus.completed,
            )
            rec = await store.get_request(request_id)
            if rec.callback_url:
                await handle_callback(request_id)
        except Exception as e:
            logger.exception("Work failure for %s: %s", request_id, e)
            await store.update_request(request_id, status=RequestStatus.callback_failed)

        queue.task_done()
