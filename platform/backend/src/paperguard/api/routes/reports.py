"""Results of one job: PaperIR + Format report, References (live while verifying), Consistency."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from ..deps import done_or_409, jobs, job_or_404

router = APIRouter()
_NO_STORE = {"Cache-Control": "no-store"}


@router.get("/api/jobs/{jid}/result")
def get_result(jid: str):
    done_or_409(jid)
    return FileResponse(jobs().result_path(jid), media_type="application/json")


@router.get("/api/jobs/{jid}/report")
def download_report(jid: str):
    job = job_or_404(jid)
    if job["status"] != "done":
        raise HTTPException(409, "Chưa có kết quả.")
    name = Path(job["file_name"]).stem + "_paperguard.json"
    res = jobs().result(jid)
    refs = jobs().references(jid)
    if refs is not None:
        res["references"] = refs                   # the verified version, not the offline snapshot
    res["format"].pop("score", None)               # no scores in what lecturers download
    return JSONResponse(res, headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/api/jobs/{jid}/references")
def get_references(jid: str):
    """Check References report; while verification runs, entries change from PENDING to their status."""
    job = done_or_409(jid)
    rep = jobs().references(jid)
    if rep is None:
        if (job.get("summary") or {}).get("rejected"):
            raise HTTPException(404, "Bài không đúng mẫu LNCS nên không kiểm tra tài liệu tham khảo.")
        raise HTTPException(404, "Bài này chưa có kết quả References (được xử lý trước khi có module).")
    return JSONResponse(rep, headers=_NO_STORE)


@router.post("/api/jobs/{jid}/references/verify")
def reverify_references(jid: str):
    job_or_404(jid)
    if not jobs().verify_references(jid, force=True):
        raise HTTPException(409, "Không thể xác minh lại: bài chưa xong, không có tài liệu, hoặc tra cứu trực tuyến đang tắt.")
    return {"queued": jid}


@router.get("/api/jobs/{jid}/consistency")
def get_consistency(jid: str):
    done_or_409(jid)
    rep = jobs().consistency(jid)
    if rep is None:
        raise HTTPException(404, "Bài không đúng mẫu LNCS nên không kiểm tra nhất quán.")
    return JSONResponse(rep, headers=_NO_STORE)


@router.get("/api/jobs/{jid}/fields")
def get_fields(jid: str):
    """Same report as /consistency (kept for older clients): field card + Model 3 findings."""
    return get_consistency(jid)


@router.post("/api/jobs/{jid}/consistency/rerun")
def rerun_consistency(jid: str):
    done_or_409(jid)
    rep = jobs().consistency(jid, rerun=True)
    if rep is None:
        raise HTTPException(404, "Không chạy được.")
    return {"available": rep.get("available"), "findings": len(rep.get("findings") or [])}


@router.get("/api/jobs/{jid}/memory")
def get_memory(jid: str):
    done_or_409(jid)
    rep = jobs().memory(jid)
    if rep is None:
        raise HTTPException(404, "Chưa có dữ liệu PaperIR để đối chiếu Paper Memory.")
    return JSONResponse(rep, headers=_NO_STORE)


@router.post("/api/jobs/{jid}/memory/rerun")
def rerun_memory(jid: str):
    done_or_409(jid)
    rep = jobs().memory(jid, rerun=True)
    if rep is None:
        raise HTTPException(404, "Không chạy được Paper Memory.")
    return JSONResponse(rep, headers=_NO_STORE)


@router.post("/api/jobs/{jid}/memory/save")
def save_memory(jid: str):
    done_or_409(jid)
    try:
        saved = jobs().save_to_memory(jid)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"saved": True, "paper": saved}


@router.delete("/api/jobs/{jid}/memory/save")
def delete_memory(jid: str):
    done_or_409(jid)
    return {"removed": jobs().remove_from_memory(jid)}


class MemoryExplanationRequest(BaseModel):
    paper_id: str = Field(min_length=1, max_length=300)
    evidence_id: str = Field(min_length=1, max_length=300)


@router.post("/api/jobs/{jid}/memory/explain")
def explain_memory(jid: str, request: MemoryExplanationRequest):
    from ...memory.explainer import ExplanationServiceError
    done_or_409(jid)
    try:
        return JSONResponse(jobs().explain_memory(jid, request.paper_id, request.evidence_id), headers=_NO_STORE)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except ExplanationServiceError as exc:
        headers = {"Retry-After": str(exc.retry_after)} if exc.retry_after else None
        raise HTTPException(exc.status_code, str(exc), headers=headers)
    except RuntimeError as exc:
        raise HTTPException(502, str(exc))
