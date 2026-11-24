"""PaperGuard HTTP API.

    python platform/backend/run.py        (or: uvicorn paperguard.api.app:app --app-dir src, python -m paperguard.api)

Endpoints (all JSON unless noted), by route module:
  routes/system.py   GET  /api/health                      engine, model and device info
                     GET  /api/templates                   available format templates
                     GET  /api/rules                       rule catalogue of the format engine
                     POST /v1/layout                       raw LayoutNet inference (another instance can use this GPU)
  routes/jobs.py     POST /api/jobs                        upload a PDF (multipart: file, template, max_pages, anonymous, strict, batch)
                     POST /api/jobs/batch                  many PDFs and/or zips of PDFs at once (same options)
                     GET  /api/jobs, /api/jobs/{id}        recent jobs / status, stage, timings
                     GET  /api/batches                     batch labels in use
                     GET  /api/export                      class list as .xlsx or .csv (query: batch, format)
                     DELETE /api/jobs/{id}, /api/jobs      one job / every finished job
  routes/reports.py  GET  /api/jobs/{id}/result            PaperIR + format report
                     GET  /api/jobs/{id}/report            the same as a download, with verified references, no score
                     GET  /api/jobs/{id}/references        Check References (fills in while online verification runs)
                     POST /api/jobs/{id}/references/verify run the online verification again
                     GET  /api/jobs/{id}/consistency       Model 1 field card + Model 2 findings (/fields: same)
                     POST /api/jobs/{id}/consistency/rerun
  routes/media.py    GET  /api/jobs/{id}/pdf               original PDF
                     GET  /api/jobs/{id}/pages/{n}.png     rendered page (query: scale)
                     GET  /api/jobs/{id}/crop.png          one evidence region, outlined
"""
from __future__ import annotations

import os
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from ..config import ROOT, load_settings
from ..parsing.workers import create_parse_pool
from ..format_engine.core import load_template
from ..references import ligatures
from .deps import STATE
from .routes import jobs, media, reports, system


def _load_templates(folder):
    return {f.stem: load_template(f) for f in sorted(Path(folder).glob("*.yaml"))}


def _make_engine(cfg):
    """AI module 1: LayoutNet, loaded once per process (or a client for another instance's /v1/layout)."""
    lay = cfg["layout"]
    if lay.get("backend") == "remote":
        from ..layout.engine import RemoteLayoutEngine

        return RemoteLayoutEngine(lay["remote_url"])
    from ..layout.engine import LayoutEngine

    return LayoutEngine(lay["checkpoint"], device=lay.get("device", "auto"), fp16=lay.get("fp16", True),
                        batch_size=lay.get("batch_size", 8), fast_attention=lay.get("fast_attention", True),
                        cpu_threads=lay.get("cpu_threads", 4))


def _load_consistency_models():
    """AI module 2: Model 1 + Model 2, loaded once in the background so the first job does not wait for them."""
    from ..consistency import fields

    fields.get_engine()


@asynccontextmanager
async def lifespan(app: FastAPI):
    from ..services.jobs import JobManager

    cfg = load_settings()
    STATE["cfg"] = cfg
    STATE["templates"] = _load_templates(cfg["templates_dir"])
    workers = cfg.get("parsing", {}).get("workers", 1)
    pool = create_parse_pool(workers)
    try:
        STATE["pool"] = pool
        STATE["engine"] = _make_engine(cfg)
        if cfg.get("consistency", {}).get("enabled", True):
            threading.Thread(target=_load_consistency_models, daemon=True, name="paperguard-models").start()
        if cfg.get("memory", {}).get("enabled", True):
            def _warm_memory():
                from ..memory import DEFAULT_MODEL, get_embedder, get_store
                from ..memory.reranker import DEFAULT_RERANKER, get_verifier
                mcfg = cfg.get("memory") or {}
                try:
                    get_store(mcfg, cfg["data_dir"])
                    get_embedder(mcfg.get("model", DEFAULT_MODEL), mcfg.get("device", "cpu"))
                    get_verifier(mcfg.get("reranker_model", DEFAULT_RERANKER), mcfg.get("device", "cpu"))
                except Exception:
                    import logging
                    logging.getLogger(__name__).exception("Memory model warm-up failed; scans will report unavailable")
            threading.Thread(target=_warm_memory, daemon=True, name="paperguard-memory").start()
        tok = Path(cfg["layout"].get("checkpoint") or "") / "tokenizer.json"
        ligatures.load_vocabulary(str(tok) if tok.exists() else None)   # repairs "tra c ow" in reference titles
        STATE["jobs"] = JobManager(cfg["data_dir"], STATE["engine"], STATE["templates"], pool, cfg.get("references"),
                                   cons_cfg=cfg.get("consistency"), mem_cfg=cfg.get("memory"))
        yield
    finally:
        if pool:
            pool.shutdown(cancel_futures=True)


app = FastAPI(title="PaperGuard", version="0.1.0", lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=2048)   # result JSON shrinks ~8x
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])
for r in (system, jobs, reports, media):
    app.include_router(r.router)

# the built web UI (web/dist) is served at / when present
_dist = ROOT.parent / "web" / "dist"          # platform/web/dist
if _dist.exists():
    @app.get("/", include_in_schema=False)
    def index():
        # index.html must never be cached, or browsers keep loading the previous build's hashed bundles
        return FileResponse(_dist / "index.html", headers={"Cache-Control": "no-cache"})

    app.mount("/", StaticFiles(directory=_dist, html=True), name="web")
else:
    @app.get("/")
    def root():
        return Response("PaperGuard API đang chạy. Giao diện: cd web && npm run dev (http://localhost:5173).",
                        media_type="text/plain; charset=utf-8")
