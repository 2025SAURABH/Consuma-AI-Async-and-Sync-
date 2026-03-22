import argparse
import asyncio
import time
from statistics import median, quantiles

import httpx


def latencies_summary(latencies_ms):
    if not latencies_ms:
        return {"p50_ms": 0, "p95_ms": 0, "p99_ms": 0}
    p50 = median(latencies_ms)
    q = quantiles(latencies_ms, n=100)
    return {"p50_ms": p50, "p95_ms": q[94], "p99_ms": q[98]}


async def send_sync(client, url, number):
    start = time.monotonic()
    resp = await client.post(url + "/sync", json={"number": number}, timeout=10.0)
    end = time.monotonic()
    return resp.status_code < 300, (end - start) * 1000


async def send_async(client, url, number, callback_url):
    start = time.monotonic()
    resp = await client.post(url + "/async", json={"number": number, "callback_url": callback_url}, timeout=10.0)
    end = time.monotonic()
    body = resp.json() if resp.status_code < 300 else {}
    return resp.status_code < 300, (end - start) * 1000, body.get("request_id")


async def run_mix(target_url, callback_url, count, concur, mode):
    async with httpx.AsyncClient() as client:
        semaphore = asyncio.Semaphore(concur)

        sync_latencies = []
        async_latencies = []
        async_time_to_callback = []
        send_results = []

        async_ids = []

        async def run_one(i):
            async with semaphore:
                number = i + 1  # Use i+1 to avoid 0
                if mode in ("sync", "both"):
                    ok, lat = await send_sync(client, target_url, number)
                    sync_latencies.append(lat)
                    send_results.append(ok)
                if mode in ("async", "both"):
                    ok, lat, request_id = await send_async(client, target_url, number, callback_url)
                    async_latencies.append(lat)
                    send_results.append(ok)
                    if ok and request_id:
                        async_ids.append((request_id, time.monotonic()))

        tasks = [asyncio.create_task(run_one(i)) for i in range(count)]
        await asyncio.gather(*tasks)

        # poll callbacks
        for request_id, sent_ts in async_ids:
            got = False
            for _ in range(20):  # Reduced from 60 to 20 (10 seconds max wait)
                await asyncio.sleep(0.5)
                try:
                    r = await client.get(f"{target_url}/requests/{request_id}", timeout=5.0)
                    if r.status_code != 200:
                        continue
                    status = r.json().get("status")
                    if status in ["callback_delivered", "callback_failed"]:
                        got = True
                        done_ts = time.monotonic()
                        async_time_to_callback.append((done_ts - sent_ts) * 1000)
                        break
                except Exception:
                    continue  # Ignore network errors during polling
            if not got:
                async_time_to_callback.append(None)

        summary = {
            "total_sent": len(send_results),
            "success": sum(1 for x in send_results if x),
            "failure": sum(1 for x in send_results if not x),
            "sync_latency": latencies_summary(sync_latencies),
            "async_latency": latencies_summary(async_latencies),
            "async_callback_ms": {
                "p50_ms": median([x for x in async_time_to_callback if x is not None]) if any(x is not None for x in async_time_to_callback) else 0,
                "count": len(async_time_to_callback),
                "failed_wait": sum(1 for x in async_time_to_callback if x is None),
            },
        }

        return summary


def main():
    parser = argparse.ArgumentParser(description="Consuma.ai load generator")
    parser.add_argument("--target", default="http://localhost:8000", help="API base URL")
    parser.add_argument("--callback", default="http://localhost:9000/callback", help="callback URL")
    parser.add_argument("--count", type=int, default=100, help="Total requests per mode")
    parser.add_argument("--concurrency", type=int, default=20)
    parser.add_argument("--mode", choices=["sync", "async", "both"], default="both")
    args = parser.parse_args()

    try:
        result = asyncio.run(run_mix(args.target, args.callback, args.count, args.concurrency, args.mode))
        print("Load test summary:")
        print(result)
    except KeyboardInterrupt:
        print("\nLoad test interrupted by user")
    except Exception as e:
        print(f"Load test failed: {e}")


if __name__ == "__main__":
    main()
