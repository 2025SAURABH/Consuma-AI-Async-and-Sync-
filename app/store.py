import asyncio
from datetime import datetime
from typing import Dict, List, Optional
from uuid import uuid4

from .schemas import RequestRecord, RequestStatus, Mode


class RequestStore:
    def __init__(self):
        self._lock = asyncio.Lock()
        self._requests: Dict[str, RequestRecord] = {}

    async def create_request(self, mode: Mode, payload: Dict, callback_url: Optional[str] = None) -> RequestRecord:
        async with self._lock:
            req_id = str(uuid4())
            rec = RequestRecord(
                id=req_id,
                mode=mode,
                payload=payload,
                callback_url=callback_url,
                created_at=datetime.utcnow(),
                status=RequestStatus.pending,
            )
            self._requests[req_id] = rec
            return rec

    async def update_request(self, request_id: str, **changes) -> Optional[RequestRecord]:
        async with self._lock:
            rec = self._requests.get(request_id)
            if not rec:
                return None
            updated = rec.copy(update=changes)
            self._requests[request_id] = updated
            return updated

    async def get_request(self, request_id: str) -> Optional[RequestRecord]:
        async with self._lock:
            return self._requests.get(request_id)

    async def list_requests(self, mode: Optional[Mode] = None) -> List[RequestRecord]:
        async with self._lock:
            if mode:
                return [r for r in self._requests.values() if r.mode == mode]
            return list(self._requests.values())

    async def clear(self):
        async with self._lock:
            self._requests.clear()


store = RequestStore()
