"""Upload (one PDF, or many PDFs / zips), list, delete, batch labels and the class list export."""
from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import Response

from ...services import export
from ..deps import STATE, jobs, job_or_404, public

router = APIRouter()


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
        overrides["N-FRONT-24"] = {"force": True}             # check that nothing gives the authors away
    if strict:
        overrides["_mode"] = "strict"
    return template, overrides


def _max_upload():
    return STATE["cfg"]["server"].get("max_upload_mb", 60) * 1024 * 1024


@router.post("/api/jobs")
async def create_job(file: UploadFile = File(...), template: str = Form(None), max_pages: int | None = Form(None),
                     anonymous: bool = Form(False), strict: bool = Form(False), batch: str = Form("")):
    template, overrides = _options(template, max_pages, anonymous, strict)
    data = await file.read()
    if len(data) > _max_upload():
        raise HTTPException(413, "File quá lớn.")
    if not data.startswith(b"%PDF"):
        raise HTTPException(400, "File không phải PDF.")
    job = jobs().submit(data, file.filename or "paper.pdf", template, overrides, batch.strip()[:80])
    return public(job)


@router.post("/api/jobs/batch")
async def create_jobs(files: list[UploadFile] = File(...), template: str = Form(None),
                      max_pages: int | None = Form(None), anonymous: bool = Form(False), strict: bool = Form(False),
                      batch: str = Form("")):
    """Many papers at once: PDFs and zips of PDFs. Each PDF becomes its own job in the queue."""
    template, overrides = _options(template, max_pages, anonymous, strict)
    out, skipped = [], []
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
            out.append(public(jobs().submit(blob, fname, template, overrides, batch.strip()[:80])))
    return {"jobs": out, "skipped": skipped}


@router.get("/api/batches")
def batches():
    return sorted({j.get("batch") for j in jobs().list() if j.get("batch")})


@router.get("/api/export")
def export_list(batch: str = "", format: str = "xlsx"):
    # class order: by batch, then file name (students' files are usually named after them), then upload time
    jm = jobs()
    picked = sorted((j for j in jm.list() if not batch or j.get("batch") == batch),
                    key=lambda j: (j.get("batch") or "", j["file_name"].lower(), j["created_at"]))
    rows = []
    for n, j in enumerate(picked, 1):
        done = j["status"] == "done"
        rows.append(export.row(n, j, jm.result(j["id"]) if done else None, jm.references(j["id"]) if done else None))
    stem = "PaperGuard_" + (batch or "tat_ca")
    if format == "csv":
        body, media, ext = export.to_csv(rows), "text/csv; charset=utf-8", "csv"
    else:
        body, media = export.to_xlsx(rows, batch or "PaperGuard"), \
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ext = "xlsx"
    disp = f"attachment; filename=\"paperguard.{ext}\"; filename*=UTF-8''{quote(stem)}.{ext}"
    return Response(body, media_type=media, headers={"Content-Disposition": disp})


@router.get("/api/jobs")
def list_jobs(limit: int = 1000):
    return [public(j) for j in jobs().list()[:limit]]


@router.get("/api/jobs/{jid}")
def get_job(jid: str):
    return public(job_or_404(jid))


@router.post("/api/jobs/{jid}/retry")
def retry_job(jid: str):
    job = job_or_404(jid)
    if job["status"] in ("queued", "running"):
        raise HTTPException(409, "Bài này đang trong hàng đợi hoặc đang được xử lý.")
    if not jobs().pdf_path(jid).is_file():
        raise HTTPException(404, "Không tìm thấy file PDF gốc để chấm lại.")
    updated = jobs().retry(jid)
    if not updated:
        raise HTTPException(409, "Không thể chấm lại lúc này: bài đang chạy hoặc đang tra cứu tài liệu tham khảo.")
    return public(updated)


@router.delete("/api/jobs/{jid}")
def delete_job(jid: str):
    job_or_404(jid)
    if not jobs().delete(jid):
        raise HTTPException(409, "Không xoá được: bài đang chạy hoặc đang tra cứu tài liệu tham khảo.")
    return {"deleted": jid}


@router.delete("/api/jobs")
def delete_all_jobs():
    """Clear the job list (uploaded PDFs, results, rendered pages). Jobs still running are kept."""
    return jobs().delete_all()
