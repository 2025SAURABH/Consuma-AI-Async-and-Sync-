from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, HttpUrl, Field


class Mode(str, Enum):
    sync = "sync"
    async_ = "async"


class SyncRequest(BaseModel):
    number: int


class AsyncRequest(BaseModel):
    number: int
    callback_url: HttpUrl


class RequestStatus(str, Enum):
    pending = "pending"
    completed = "completed"
    callback_pending = "callback_pending"
    callback_delivered = "callback_delivered"
    callback_failed = "callback_failed"


from pydantic import Field

class RequestRecord(BaseModel):
    id: str
    mode: Mode
    payload: Dict[str, Any]
    callback_url: Optional[HttpUrl] = None
    result: Optional[Dict[str, Any]] = None
    created_at: datetime
    completed_at: Optional[datetime] = None
    callback_at: Optional[datetime] = None
    status: RequestStatus
    callback_attempts: int = 0
    callback_history: List[Dict[str, Any]] = Field(default_factory=list)


class SyncResponse(BaseModel):
    request_id: str
    result: Dict[str, Any]


class AsyncResponse(BaseModel):
    request_id: str
    status: str = "accepted"


class SummaryStats(BaseModel):
    total: int
    success: int
    failure: int
    p50_ms: float
    p95_ms: float
    p99_ms: float
