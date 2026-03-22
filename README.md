# Consuma.ai Sync vs Async Callback Service

Python demo backend with two styles:
- `POST /sync`: inline response
- `POST /async`: async response + callback to `callback_url`
- `GET /requests` and `GET /requests/{id}` for trace
- `GET /healthz`

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Run service

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## Run callback listener (for async mode)

```bash
python -m loadgen.callback_server
```

Default callback URL: `http://localhost:9000/callback`

## Run load generator

```bash
python -m loadgen.generator --target http://localhost:8000 --callback https://httpbin.org/post --count 200 --concurrency 50 --mode both
```

Output includes total requests, success/failure, p50/p95/p99, and async callback timing.

## API reference

- `POST /sync` body `{ "number": 5 }` returns `{ "request_id", "result"}`
- `POST /async` body `{ "number": 5, "callback_url": "https://..."}` returns `{ "request_id", "status": "accepted"}`
- `GET /requests?mode=sync|async`
- `GET /requests/{id}`
- `GET /healthz`

## Notes

- Async pipeline: request persisted, queued, processed in background worker.
- Callback retry with exponential backoff + max retries.
- Callback URL must be HTTPS and not localhost for security.

## Running tests

```bash
pytest -q
```

## Running tests

Add tests in `tests/` and run:

```bash
pytest -q
```
