"""PaperGuard HTTP API.

    uvicorn paperguard.api.app:app --app-dir src          (or: python -m paperguard.api)

Endpoints (all JSON unless noted):
  GET  /api/health                      engine + device info
  GET  /api/templates                   available format templates
  GET  /api/rules                       rule catalogue of the format engine
  POST /api/jobs                        upload a PDF (multipart: file, template, max_pages, anonymous, strict, batch)
  POST /api/jobs/batch                  upload many PDFs and/or zips of PDFs at once (same options, one batch label)
  GET  /api/jobs                        recent jobs
  GET  /api/batches                     batch labels in use
  GET  /api/export                      class list as .xlsx or .csv (query: batch, format): titles, authors, error counts
  GET  /api/jobs/{id}                   status / stage / timings
  GET  /api/jobs/{id}/result            PaperIR + format report
  GET  /api/jobs/{id}/references        Check References (fills in while online verification runs)
  POST /api/jobs/{id}/references/verify run the online verification again
  GET  /api/jobs/{id}/pages/{n}.png     rendered page (query: scale)
  GET  /api/jobs/{id}/pdf               original PDF
  DELETE /api/jobs/{id}
  DELETE /api/jobs                      delete every finished job
  POST /v1/layout                       raw LayoutNet inference (lets another instance use this one's GPU)
"""
from __future__ import annotations

import os
from concurrent.futures import ProcessPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from ..config import ROOT, load_settings
from ..references import ligatures
from ..format_engine.core import CATEGORIES, RULES, load_template
from . import export

STATE: dict = {}


def _load_templates(folder):
    out = {}
    for f in sorted(Path(folder).glob("*.yaml")):
        t = load_template(f)
        out[f.stem] = t
    return out


def _make_engine(cfg):
    lay = cfg["layout"]
    if lay.get("backend") == "remote":
        from ..layout.engine import RemoteLayoutEngine

        return RemoteLayoutEngine(lay["remote_url"])
    from ..layout.engine import LayoutEngine

    return LayoutEngine(lay["checkpoint"], device=lay.get("device", "auto"), fp16=lay.get("fp16", True),
                        batch_size=lay.get("batch_size", 8), fast_attention=lay.get("fast_attention", True))


def _warm(_):
    import paperguard.parsing.document  # noqa: F401  (import fitz/numpy/scipy in the worker before the first job)

    return os.getpid()


@asynccontextmanager
async def lifespan(app: FastAPI):
    from .jobs import JobManager

    cfg = load_settings()
    STATE["cfg"] = cfg
    STATE["templates"] = _load_templates(cfg["templates_dir"])
    workers = cfg.get("parsing", {}).get("workers", 4)
    pool = ProcessPoolExecutor(workers) if workers and workers > 1 else None
    if pool:
        list(pool.map(_warm, range(workers)))         # spawn the workers now, not on the first upload
    STATE["pool"] = pool
    STATE["engine"] = _make_engine(cfg)
    tok = Path(cfg["layout"].get("checkpoint") or "") / "tokenizer.json"
    ligatures.load_vocabulary(str(tok) if tok.exists() else None)   # repairs "tra c ow" in reference titles
    STATE["jobs"] = JobManager(cfg["data_dir"], STATE["engine"], STATE["templates"], pool, cfg.get("references"), cons_cfg=cfg.get("consistency"))
    yield
    if pool:
        pool.shutdown(cancel_futures=True)


app = FastAPI(title="PaperGuard", version="0.1.0", lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=2048)   # result JSON shrinks ~8x
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])


def _job_or_404(jid):
    job = STATE["jobs"].get(jid)
    if not job:
        raise HTTPException(404, "Không tìm thấy job.")
    return job


def _public(job):
    j = {k: v for k, v in job.items() if k not in ("trace", "overrides_key")}
    if j.get("summary"):
        j["summary"] = {k: v for k, v in j["summary"].items() if k != "score"}   # no scores: not a grading tool
    if job["status"] == "queued":
        j["queue_position"] = STATE["jobs"].queue_position(job["id"])
    return j


@app.get("/api/health")
def health():
    eng = STATE.get("engine")
    return {"status": "ok", "engine": eng.info if eng else None, "templates": list(STATE.get("templates", {})),
            "parse_workers": STATE["cfg"].get("parsing", {}).get("workers")}


@app.get("/api/templates")
def templates():
    return [{"id": k, **{f: t.get(f) for f in ("template_id", "name", "version", "description")},
             "page_limit": (t.get("rules", {}).get("F-PAGE-07") or {}).get("max_pages")}
            for k, t in STATE["templates"].items()]


@app.get("/api/rules")
def rules():
    from ..format_engine import rules as _  # noqa: F401  (register)

    return {"categories": CATEGORIES,
            "rules": [{"id": r.id, "category": r.category, "title": r.title, "description": r.description,
                       "reference": r.reference, "severity": r.severity} for r in RULES.values()]}


def _options(template, max_pages, anonymous, strict):
    cfg = STATE["cfg"]
    template = template or cfg.get("default_template", "springer_lncs")
    if template not in STATE["templates"]:
        raise HTTPException(400, f"Template không tồn tại: {template}")
    overrides = {}
    if max_pages:
        overrides["F-PAGE-07"] = {"max_pages": int(max_pages), "force": True}   # asked for, so checked and scored
    if anonymous:
        overrides["F-FRONT-04"] = {"enabled": False}
    if strict:
        overrides["_mode"] = "strict"
    return template, overrides


def _max_upload():
    return STATE["cfg"]["server"].get("max_upload_mb", 60) * 1024 * 1024


@app.post("/api/jobs")
async def create_job(file: UploadFile = File(...), template: str = Form(None), max_pages: int | None = Form(None),
                     anonymous: bool = Form(False), strict: bool = Form(False), batch: str = Form("")):
    template, overrides = _options(template, max_pages, anonymous, strict)
    data = await file.read()
    if len(data) > _max_upload():
        raise HTTPException(413, "File quá lớn.")
    if not data.startswith(b"%PDF"):
        raise HTTPException(400, "File không phải PDF.")
    job = STATE["jobs"].submit(data, file.filename or "paper.pdf", template, overrides, batch.strip()[:80])
    return _public(job)


@app.post("/api/jobs/batch")
async def create_jobs(files: list[UploadFile] = File(...), template: str = Form(None),
                      max_pages: int | None = Form(None), anonymous: bool = Form(False), strict: bool = Form(False),
                      batch: str = Form("")):
    """Many papers at once: PDFs and zips of PDFs. Each PDF becomes its own job in the queue."""
    template, overrides = _options(template, max_pages, anonymous, strict)
    jobs, skipped = [], []
    for f in files:
        data = await f.read()
        name = f.filename or "paper.pdf"
        if name.lower().endswith(".zip"):
            try:
                inner, skip = export.pdfs_in_zip(data, _max_upload())
            except Exception as e:                  # bad zip, too big, too many files
                skipped.append(f"{name}: {e}")
                continue
            skipped += [f"{name} › {s}" for s in skip]
        elif data.startswith(b"%PDF"):
            inner = [(name, data)] if len(data) <= _max_upload() else []
            if not inner:
                skipped.append(f"{name}: quá lớn")
        else:
            skipped.append(f"{name}: không phải PDF hoặc zip")
            continue
        for fname, blob in inner:
            jobs.append(_public(STATE["jobs"].submit(blob, fname, template, overrides, batch.strip()[:80])))
    return {"jobs": jobs, "skipped": skipped}


@app.get("/api/batches")
def batches():
    return sorted({j.get("batch") for j in STATE["jobs"].list() if j.get("batch")})


@app.get("/api/export")
def export_list(batch: str = "", format: str = "xlsx"):
    # class order: by batch, then file name (students' files are usually named after them), then upload time
    jobs = sorted((j for j in STATE["jobs"].list() if not batch or j.get("batch") == batch),
                  key=lambda j: (j.get("batch") or "", j["file_name"].lower(), j["created_at"]))
    rows = []
    for n, j in enumerate(jobs, 1):
        done = j["status"] == "done"
        rows.append(export.row(n, j, STATE["jobs"].result(j["id"]) if done else None,
                               STATE["jobs"].references(j["id"]) if done else None))
    stem = "PaperGuard_" + (batch or "tat_ca")
    if format == "csv":
        body, media, ext = export.to_csv(rows), "text/csv; charset=utf-8", "csv"
    else:
        body, media = export.to_xlsx(rows, batch or "PaperGuard"), \
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ext = "xlsx"
    disp = f"attachment; filename=\"paperguard.{ext}\"; filename*=UTF-8''{quote(stem)}.{ext}"
    return Response(body, media_type=media, headers={"Content-Disposition": disp})


@app.get("/api/jobs")
def list_jobs(limit: int = 1000):
    return [_public(j) for j in STATE["jobs"].list()[:limit]]


@app.get("/api/jobs/{jid}")
def get_job(jid: str):
    return _public(_job_or_404(jid))


@app.get("/api/jobs/{jid}/result")
def get_result(jid: str):
    job = _job_or_404(jid)
    if job["status"] != "done":
        raise HTTPException(409, f"Job đang ở trạng thái {job['status']}.")
    return FileResponse(STATE["jobs"].result_path(jid), media_type="application/json")


@app.get("/api/jobs/{jid}/references")
def get_references(jid: str):
    """Check References report; while verification runs, entries change from PENDING to their status."""
    job = _job_or_404(jid)
    if job["status"] != "done":
        raise HTTPException(409, f"Job đang ở trạng thái {job['status']}.")
    rep = STATE["jobs"].references(jid)
    if rep is None:
        if (job.get("summary") or {}).get("rejected"):
            raise HTTPException(404, "Bài không đúng mẫu LNCS nên không kiểm tra tài liệu tham khảo.")
        raise HTTPException(404, "Bài này chưa có kết quả References (được xử lý trước khi có module).")
    return JSONResponse(rep, headers={"Cache-Control": "no-store"})


@app.post("/api/jobs/{jid}/references/verify")
def reverify_references(jid: str):
    _job_or_404(jid)
    if not STATE["jobs"].verify_references(jid, force=True):
        raise HTTPException(409, "Không thể xác minh lại: bài chưa xong, không có tài liệu, hoặc tra cứu trực tuyến đang tắt.")
    return {"queued": jid}


@app.get("/api/jobs/{jid}/report")
def download_report(jid: str):
    job = _job_or_404(jid)
    if job["status"] != "done":
        raise HTTPException(409, "Chưa có kết quả.")
    name = Path(job["file_name"]).stem + "_paperguard.json"
    res = STATE["jobs"].result(jid)
    refs = STATE["jobs"].references(jid)
    if refs is not None:
        res["references"] = refs                   # the verified version, not the offline snapshot
    res["format"].pop("score", None)               # no scores in what lecturers download
    return JSONResponse(res, headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.get("/api/jobs/{jid}/pdf")
def get_pdf(jid: str):
    _job_or_404(jid)
    return FileResponse(STATE["jobs"].pdf_path(jid), media_type="application/pdf")


@app.get("/api/jobs/{jid}/pages/{n}.png")
def page_png(jid: str, n: int, scale: float = 1.6):
    import fitz

    _job_or_404(jid)
    scale = min(max(scale, 0.3), 4.0)
    cache = STATE["jobs"].root / jid / "pages" / f"{n}@{scale:.2f}.png"
    if not cache.exists():
        cache.parent.mkdir(exist_ok=True)
        with fitz.open(STATE["jobs"].pdf_path(jid)) as doc:
            if not 1 <= n <= doc.page_count:
                raise HTTPException(404, "Không có trang này.")
            doc[n - 1].get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False).save(cache)
    return FileResponse(cache, media_type="image/png", headers={"Cache-Control": "max-age=86400"})


@app.get("/api/jobs/{jid}/crop.png")
def crop_png(jid: str, page: int, x0: float, y0: float, x1: float, y1: float, color: str = "dc2626",
             margin: float = 36, scale: float = 2.5):
    """Zoomed view of one evidence region (PDF points) with the region outlined, for the issue detail panel."""
    import fitz
    from PIL import Image, ImageDraw

    _job_or_404(jid)
    key = f"crop_{page}_{x0:.0f}_{y0:.0f}_{x1:.0f}_{y1:.0f}_{color}.png"
    cache = STATE["jobs"].root / jid / "pages" / key
    if not cache.exists():
        cache.parent.mkdir(exist_ok=True)
        with fitz.open(STATE["jobs"].pdf_path(jid)) as doc:
            if not 1 <= page <= doc.page_count:
                raise HTTPException(404, "Không có trang này.")
            pg = doc[page - 1]
            r = pg.rect
            # keep a sensible width so a one-word box still shows its line
            cx = (x0 + x1) / 2
            half = max((x1 - x0) / 2 + margin, 120)
            clip = fitz.Rect(max(r.x0, cx - half), max(r.y0, y0 - margin), min(r.x1, cx + half), min(r.y1, y1 + margin))
            pix = pg.get_pixmap(matrix=fitz.Matrix(scale, scale), clip=clip, alpha=False)
            img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            d = ImageDraw.Draw(img)
            rgb = tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))
            box = [(x0 - clip.x0 - 3) * scale, (y0 - clip.y0 - 3) * scale, (x1 - clip.x0 + 3) * scale, (y1 - clip.y0 + 3) * scale]
            d.rectangle(box, outline=rgb, width=max(2, int(scale)))
            img.save(cache)
    return FileResponse(cache, media_type="image/png", headers={"Cache-Control": "max-age=86400"})


@app.delete("/api/jobs/{jid}")
def delete_job(jid: str):
    _job_or_404(jid)
    if not STATE["jobs"].delete(jid):
        raise HTTPException(409, "Không xoá được job đang chạy.")
    return {"deleted": jid}


@app.delete("/api/jobs")
def delete_all_jobs():
    """Clear the job list (uploaded PDFs, results, rendered pages). Jobs still running are kept."""
    return STATE["jobs"].delete_all()


# ---------------------------------------------------------------- Consistency (module 2)
def _cons_done_or_409(jid):
    job = _job_or_404(jid)
    if job["status"] != "done":
        raise HTTPException(409, f"Job đang ở trạng thái {job['status']}.")
    return job


@app.get("/api/jobs/{jid}/consistency")
def get_consistency(jid: str):
    _cons_done_or_409(jid)
    rep = STATE["jobs"].consistency(jid)
    if rep is None:
        raise HTTPException(404, "Bài không đúng mẫu LNCS nên không kiểm tra nhất quán.")
    return JSONResponse(rep, headers={"Cache-Control": "no-store"})


@app.post("/api/jobs/{jid}/consistency/rerun")
def rerun_consistency(jid: str):
    _cons_done_or_409(jid)
    rep = STATE["jobs"].consistency(jid, rerun=True)
    if rep is None:
        raise HTTPException(404, "Không chạy được.")
    return rep.get("summary") or {}


@app.post("/api/jobs/{jid}/consistency/facttagger")
async def upload_facttagger(jid: str, fact: UploadFile = File(...), ner: UploadFile | None = File(None)):
    """FactTagger output for this paper (run elsewhere, e.g. Kaggle): <pid>_fact.json (+ _ner.json), then re-check."""
    import json as _json

    _cons_done_or_409(jid)
    out = STATE["jobs"].root / jid / "facttagger" / "output"
    out.mkdir(parents=True, exist_ok=True)
    for up, suffix in ((fact, "_fact.json"), (ner, "_ner.json")):
        if up is None:
            continue
        data = await up.read()
        try:
            _json.loads(data)
        except ValueError:
            raise HTTPException(400, f"{up.filename} không phải JSON.")
        (out / f"facttagger{suffix}").write_bytes(data)
    rep = STATE["jobs"].consistency(jid, rerun=True)
    return {"source": (rep or {}).get("source"), "summary": (rep or {}).get("summary"),
            "warnings": (rep or {}).get("warnings")}


@app.get("/api/jobs/{jid}/facttagger/input.csv")
def facttagger_input(jid: str):
    """Word table to feed FactTagger for this paper (also written to data/jobs/<id>/facttagger/input/)."""
    _cons_done_or_409(jid)
    d = STATE["jobs"].root / jid / "facttagger" / "input"
    files = sorted(d.glob("*_words.csv")) if d.exists() else []
    if not files:
        STATE["jobs"].consistency(jid, rerun=True)
        files = sorted(d.glob("*_words.csv")) if d.exists() else []
    if not files:
        raise HTTPException(404, "Chưa tạo được bảng từ.")
    return FileResponse(files[0], media_type="text/csv", filename=files[0].name)


@app.post("/v1/layout")
def layout_infer(payload: dict):
    """Inference-only endpoint used by RemoteLayoutEngine."""
    from ..layout.engine import decode_remote_pages

    eng = STATE["engine"]
    if eng.info.get("backend") != "local":
        raise HTTPException(400, "Instance này không giữ model.")
    res = eng.predict(decode_remote_pages(payload["pages"]), n_pages=payload.get("n_pages"))
    for p in res["pages"]:
        p["label_probs"] = p["label_probs"].round(4).tolist()
        p["block_probs"] = {str(k): v.round(4).tolist() for k, v in p["block_probs"].items()}
    return JSONResponse(res)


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
