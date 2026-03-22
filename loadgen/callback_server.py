from fastapi import FastAPI, Request
import uvicorn

app = FastAPI()

received = []

@app.post("/callback")
async def callback(req: Request):
    data = await req.json()
    received.append(data)
    return {"received": True, "id": data.get("request_id")}

@app.get("/stats")
async def stats():
    return {"received": len(received), "last": received[-1] if received else None}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=9000)
