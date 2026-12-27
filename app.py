from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from network import Network, ATTACKS

app = FastAPI()
net = Network()


@app.get("/api/state")
async def state():
    return net.state()


@app.get("/api/evidence")
async def evidence():
    return net.evidence


@app.post("/api/{action}")
async def command(action: str, request: Request):
    global net
    if request.headers.get("X-TrustMesh") != "local":
        raise HTTPException(403, "Local dashboard required")
    if net.status == "Running":
        if action != "stop":
            raise HTTPException(409, "Stop the active audit first")
        net.stop()
    elif action in ("standard", "complex", "recovery"):
        net.prepare(action)
    elif action == "run":
        net.start()
    elif action == "reset":
        net = Network()
    elif action in ATTACKS:
        net.attack(action)
    else:
        raise HTTPException(400, "Invalid action")
    return net.state()


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8765)
