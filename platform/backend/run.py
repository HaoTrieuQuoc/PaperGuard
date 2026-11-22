"""Start PaperGuard: python platform/backend/run.py  (API + built web UI on http://127.0.0.1:8000)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import uvicorn  # noqa: E402

from paperguard.config import load_settings  # noqa: E402

if __name__ == "__main__":
    srv = load_settings()["server"]
    uvicorn.run("paperguard.api.app:app", host=srv.get("host", "127.0.0.1"), port=int(os.environ.get("PORT") or srv["port"]), workers=1)
