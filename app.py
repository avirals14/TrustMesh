from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from controller import Controller

app = FastAPI()
session = Controller()


@app.get("/api/state")
async def state():
    return await session.dispatch("state")


@app.get("/api/evidence")
async def evidence():
    return await session.dispatch("evidence")


@app.post("/api/{action}")
async def command(action: str, request: Request):
    if request.headers.get("X-TrustMesh") != "local":
        raise HTTPException(403, "Local dashboard required")
    try:
        body = await request.body()
        if len(body) > 16384:
            raise HTTPException(413, "Batch too large")
        return await session.dispatch(action, await request.json() if body else None)
    except RuntimeError as error:
        raise HTTPException(409, str(error)) from error
    except ValueError as error:
        raise HTTPException(400, str(error)) from error


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True))

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8765)
