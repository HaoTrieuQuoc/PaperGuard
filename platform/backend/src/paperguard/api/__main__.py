"""python -m paperguard.api  ->  start the server with the host/port from configs/platform.yaml."""
import uvicorn

from ..config import load_settings

if __name__ == "__main__":
    srv = load_settings()["server"]
    uvicorn.run("paperguard.api.app:app", host=srv.get("host", "127.0.0.1"), port=srv.get("port", 8000), workers=1)
