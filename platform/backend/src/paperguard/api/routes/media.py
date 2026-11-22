"""The original PDF, rendered pages and zoomed evidence crops."""
from __future__ import annotations

import re

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from ...services import render
from ..deps import jobs, job_or_404

router = APIRouter()
_CACHE = {"Cache-Control": "max-age=86400"}


@router.get("/api/jobs/{jid}/pdf")
def get_pdf(jid: str):
    job_or_404(jid)
    return FileResponse(jobs().pdf_path(jid), media_type="application/pdf")


@router.get("/api/jobs/{jid}/pages/{n}.png")
def page_png(jid: str, n: int, scale: float = 1.6):
    job_or_404(jid)
    try:
        f = render.page_png(jobs().pdf_path(jid), jobs().root / jid / "pages", n, scale)
    except render.NoSuchPage:
        raise HTTPException(404, "Không có trang này.")
    return FileResponse(f, media_type="image/png", headers=_CACHE)


@router.get("/api/jobs/{jid}/crop.png")
def crop_png(jid: str, page: int, x0: float, y0: float, x1: float, y1: float, color: str = "dc2626",
             margin: float = 36, scale: float = 2.5):
    """Zoomed view of one evidence region (PDF points) with the region outlined, for the issue detail panel."""
    job_or_404(jid)
    if not re.fullmatch(r"[0-9a-fA-F]{6}", color):       # goes into the cache file name: hex only
        raise HTTPException(400, "Màu không hợp lệ.")
    try:
        f = render.crop_png(jobs().pdf_path(jid), jobs().root / jid / "pages", page, x0, y0, x1, y1, color, margin, scale)
    except render.NoSuchPage:
        raise HTTPException(404, "Không có trang này.")
    return FileResponse(f, media_type="image/png", headers=_CACHE)
