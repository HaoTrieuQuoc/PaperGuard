"""Process-wide state built by the app's lifespan, and the small helpers every route uses."""
from __future__ import annotations

from fastapi import HTTPException

# cfg, templates, pool, engine (LayoutNet), jobs (services.jobs.JobManager)
STATE: dict = {}


def jobs():
    return STATE["jobs"]


def job_or_404(jid: str) -> dict:
    job = STATE["jobs"].get(jid)
    if not job:
        raise HTTPException(404, "Không tìm thấy job.")
    return job


def done_or_409(jid: str) -> dict:
    job = job_or_404(jid)
    if job["status"] != "done":
        raise HTTPException(409, f"Job đang ở trạng thái {job['status']}.")
    return job


def public(job: dict) -> dict:
    j = {k: v for k, v in job.items() if k not in ("trace", "overrides_key")}
    if j.get("summary"):
        j["summary"] = {k: v for k, v in j["summary"].items() if k != "score"}   # no scores: not a grading tool
    if job["status"] == "queued":
        j["queue_position"] = STATE["jobs"].queue_position(job["id"])
    return j
