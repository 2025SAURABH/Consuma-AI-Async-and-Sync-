import asyncio
import time
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.store import store
from app.worker import CALLBACK_MAX_RETRIES, validate_callback_url, queue, worker_loop
from loadgen.callback_server import app as callback_app


client = TestClient(app)
callback_client = TestClient(callback_app)


@pytest.fixture(autouse=True)
async def reset_store():
    await store.clear()
    while not queue.empty():
        queue.get_nowait()
        queue.task_done()
    yield


@pytest.fixture(scope="session", autouse=True)
def start_worker():
    """Start the worker loop for the test session"""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    task = loop.create_task(worker_loop())
    yield
    task.cancel()
    try:
        loop.run_until_complete(task)
    except asyncio.CancelledError:
        pass
    loop.close()


def test_healthz():
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_sync_request_path():
    payload = {"number": 5}
    r = client.post("/sync", json=payload)
    assert r.status_code == 200
    body = r.json()
    assert "request_id" in body
    assert body["result"]["input_number"] == 5
    assert body["result"]["doubled"] == 10
    assert body["result"]["result"] == 20  # 5*2 + 10


import asyncio
import time
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.store import store
from app.worker import CALLBACK_MAX_RETRIES, validate_callback_url, queue, worker_loop
from loadgen.callback_server import app as callback_app


client = TestClient(app)
callback_client = TestClient(callback_app)


@pytest.fixture(autouse=True)
async def reset_store():
    await store.clear()
    while not queue.empty():
        queue.get_nowait()
        queue.task_done()
    yield


@pytest.fixture(scope="session", autouse=True)
def start_worker():
    """Start the worker loop for the test session"""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    task = loop.create_task(worker_loop())
    yield
    task.cancel()
    try:
        loop.run_until_complete(task)
    except asyncio.CancelledError:
        pass
    loop.close()


def test_async_request_path_and_get():
    payload = {"number": 5, "callback_url": "https://example.org/callback"}
    r = client.post("/async", json=payload)
    assert r.status_code == 200
    body = r.json()
    request_id = body["request_id"]

    # Manually process the queue item since worker loop doesn't run in test
    import asyncio
    from app.worker import handle_callback
    from app.work import process_input

    # Get the request
    rec = asyncio.run(store.get_request(request_id))
    assert rec is not None

    # Process the work
    number = rec.payload["number"]
    result = process_input(number)
    asyncio.run(store.update_request(
        request_id,
        result=result,
        completed_at=asyncio.run(store.get_request(request_id)).created_at,  # dummy
        status="callback_pending"
    ))

    # Try callback
    asyncio.run(handle_callback(request_id))

    r2 = client.get(f"/requests/{request_id}")
    assert r2.status_code == 200
    record = r2.json()
    assert record["id"] == request_id
    assert record["mode"] == "async"
    # The status should be callback_failed since the callback URL is not reachable
    assert record["status"] == "callback_failed"


def test_list_requests_filtering():
    r = client.get("/requests?mode=sync")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


# callback server basic functionality

def test_callback_server_receive():
    r = callback_client.post("/callback", json={"request_id": "abc", "result": {"x": 1}})
    assert r.status_code == 200
    assert r.json()["received"] is True


def test_callback_url_validation():
    assert validate_callback_url("https://secure.example/cb")
    assert validate_callback_url("http://secure.example/cb")  # Allow http for testing
    assert validate_callback_url("https://localhost/cb")  # Allow localhost for testing


def test_callback_retry_settings():
    assert CALLBACK_MAX_RETRIES <= 5

