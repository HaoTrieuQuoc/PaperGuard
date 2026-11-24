"""Job manager: one worker thread runs the pipeline (one GPU), every job lives in data/jobs/<id>/.

Files per job: input.pdf, job.json (status, stage, timings), result.json (PaperIR + format report),
references.json (Check References, filled in the background by the online verification),
pages/<n>@<scale>.png (rendered on demand for the viewer). Jobs survive a server restart.
"""
from __future__ import annotations

import hashlib
import json
import queue
import shutil
import threading
import time
import traceback
import uuid
from pathlib import Path

from ..pipeline import STAGES, run_pipeline
from ..references import verify_online
from ..references.checker import entry_flags, needs_attention, reparse
from ..references.sources import Client


def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


class JobManager:
    def __init__(self, data_dir: str, engine, templates: dict, pool=None, refs_cfg: dict | None = None,
                 cons_cfg: dict | None = None, mem_cfg: dict | None = None):
        self.cons_cfg = cons_cfg or {}
        self.mem_cfg = mem_cfg or {}
        self.root = Path(data_dir) / "jobs"
        self.root.mkdir(parents=True, exist_ok=True)
        self.engine = engine
        self.templates = templates
        self.pool = pool
        self.jobs: dict[str, dict] = {}
        self.q: queue.Queue = queue.Queue()
        self.lock = threading.Lock()
        self.refs_cfg = refs_cfg or {}
        self.ref_q: queue.Queue = queue.Queue()       # online verification: network-bound, its own worker
        self.ref_locks: dict[str, threading.Lock] = {}
        for d in sorted(self.root.iterdir()):
            f = d / "job.json"
            if f.exists():
                try:
                    job = json.loads(f.read_text(encoding="utf-8"))
                except (ValueError, OSError):
                    continue
                if job["status"] in ("queued", "running"):     # interrupted by a restart
                    job.update(status="failed", error="Server restarted while the job was running.")
                if job.get("summary") and "passed" not in job["summary"]:
                    rf = d / "result.json"
                    if rf.exists():
                        try:
                            res = json.loads(rf.read_text(encoding="utf-8"))
                            fmt_sum = res.get("format", {}).get("summary", {})
                            job["summary"]["passed"] = fmt_sum.get("core", {}).get("pass", fmt_sum.get("pass", 0))
                            job["summary"]["core"] = fmt_sum.get("core")
                        except Exception:
                            pass
                if job.get("status") == "done" and "consistency" not in job:
                    cf = d / "consistency.json"
                    if cf.exists():
                        try:
                            crep = json.loads(cf.read_text(encoding="utf-8"))
                            if str(crep.get("schema", "")).startswith("pg-consistency-2."):
                                job["consistency"] = self._cons_summary(crep)
                        except Exception:
                            pass
                if job.get("status") == "done" and ("memory" not in job or "top_batch" not in (job.get("memory") or {})):
                    mf = d / "memory.json"
                    if mf.exists():
                        try:
                            mrep = json.loads(mf.read_text(encoding="utf-8"))
                            if str(mrep.get("schema", "")).startswith("pg-memory-"):
                                job["memory"] = self._mem_summary(mrep)
                        except Exception:
                            pass
                self.jobs[job["id"]] = job
        self.worker = threading.Thread(target=self._loop, daemon=True, name="paperguard-worker")
        self.worker.start()
        self.ref_worker = threading.Thread(target=self._ref_loop, daemon=True, name="paperguard-references")
        self.ref_worker.start()
        for job in self.list()[::-1]:                 # resume verifications cut short by a restart
            rep = self.references(job["id"]) if job["status"] == "done" else None
            if rep and rep.get("online", {}).get("status") in ("pending", "running"):
                self.verify_references(job["id"])
            elif rep and job.get("references"):        # keep the "Cần xem lại" badge on the current rule
                n = sum(needs_attention(e) for e in rep["entries"])
                if job["references"].get("attention") != n:
                    job["references"]["attention"] = n
                    self._save(job)

    # ------------------------------------------------------------------ public
    def submit(self, pdf_bytes: bytes, filename: str, template_id: str, overrides: dict | None = None,
               batch: str = "") -> dict:
        sha = hashlib.sha256(pdf_bytes).hexdigest()
        key = json.dumps(overrides or {}, sort_keys=True)
        with self.lock:
            for job in self.jobs.values():          # same file + template + options + batch: reuse the finished result
                if job["sha256"] == sha and job["template"] == template_id and job.get("overrides_key") == key \
                        and job.get("batch", "") == batch and job["status"] == "done" and "references" in job:
                    return job
        jid = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
        d = self.root / jid
        d.mkdir(parents=True)
        (d / "input.pdf").write_bytes(pdf_bytes)
        job = {"id": jid, "file_name": filename, "sha256": sha, "size_bytes": len(pdf_bytes), "template": template_id,
               "overrides": overrides or {}, "overrides_key": key, "batch": batch, "status": "queued", "stage": None,
               "stages": STAGES, "created_at": _now(), "started_at": None, "finished_at": None, "error": None,
               "timings": None, "summary": None}
        with self.lock:
            self.jobs[jid] = job
        self._save(job)
        self.q.put(jid)
        return job

    def get(self, jid: str) -> dict | None:
        return self.jobs.get(jid)

    def list(self) -> list[dict]:
        return sorted(self.jobs.values(), key=lambda j: j["created_at"], reverse=True)

    def result(self, jid: str) -> dict | None:
        f = self.root / jid / "result.json"
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None

    def references(self, jid: str) -> dict | None:
        """Check References report: the live file once verification started, else the offline part."""
        f = self.root / jid / "references.json"
        for k in range(10):                           # the writer may be swapping the file in right now (Windows)
            if not f.exists():
                break
            try:
                return json.loads(f.read_text(encoding="utf-8"))
            except (PermissionError, json.JSONDecodeError):
                time.sleep(0.03 * (k + 1))
        res = self.result(jid)
        return (res or {}).get("references")

    @staticmethod
    def _ref_summary(rep: dict) -> dict:
        """What the job list, the overview and the Excel export show about References."""
        return {"status": rep["online"]["status"], **rep["summary"]["by_status"],
                "attention": rep["summary"].get("attention"), "counts": rep["summary"].get("counts"),
                "unresolved": len(rep["citations"]["unresolved"])}

    def verify_references(self, jid: str, force: bool = False) -> bool:
        job = self.jobs.get(jid)
        if not job or job["status"] != "done":
            return False
        rep = self.references(jid)
        if not rep or not rep.get("entries"):
            return False
        if not self.refs_cfg.get("online", True):         # offline checks only: say so instead of "pending" forever
            rep["online"].update(status="offline", error="Tra cứu trực tuyến đang tắt (references.online: false).")
            self._save_refs(jid, rep)
            job["references"] = self._ref_summary(rep)
            self._save(job)
            return False
        if force:
            rep["online"].update(status="pending", done=0, error=None)
            for e in rep["entries"]:
                e["parsed"] = reparse(e["text"])          # pick up parser fixes made since the upload
                e.update(status="PENDING", match=None, diffs=[], confidence=None)
                e["flags"] = [x for x in e["flags"] if x["kind"] in ("duplicate", "self_citation")] + \
                    entry_flags(e["text"], e["parsed"])
            self._save_refs(jid, rep)
        self.ref_q.put(jid)
        return True

    def _save_refs(self, jid: str, rep: dict, attempts: int = 20) -> bool:
        """Atomic write. On Windows the rename fails while a reader (the API) has the file open, so retry briefly."""
        lock = self.ref_locks.setdefault(jid, threading.Lock())
        with lock:
            tmp = self.root / jid / "references.json.tmp"
            tmp.write_text(json.dumps(rep, ensure_ascii=False), encoding="utf-8")
            for k in range(attempts):
                try:
                    tmp.replace(self.root / jid / "references.json")
                    return True
                except PermissionError:
                    time.sleep(0.05 * (k + 1))
            return False

    def _ref_loop(self):
        while True:
            jid = self.ref_q.get()
            try:
                self._verify_one(jid)
            except Exception:                         # e.g. the job folder was deleted mid-run: keep the worker alive
                traceback.print_exc()

    def _verify_one(self, jid: str):
        if jid not in self.jobs:
            return
        rep = self.references(jid)
        if not rep or rep.get("online", {}).get("status") == "done":
            return
        cfg = self.refs_cfg
        client = Client(cfg.get("cache_dir", str(self.root.parent / "refcache")), cfg.get("contact_email"),
                        float(cfg.get("timeout_s", 12)), cfg.get("openalex_api_key"),
                        bool(cfg.get("semantic_scholar")), cfg.get("semantic_scholar_api_key"))
        last = [0.0]

        def progress(r):                             # write at most ~3 times a second, always the last state
            now = time.monotonic()
            if now - last[0] > 0.3 or r["online"]["status"] != "running" or r["online"]["done"] == r["online"]["total"]:
                last[0] = now
                self._save_refs(jid, r, attempts=3)      # a skipped progress write is fine; the final one retries
        try:
            verify_online(rep, client, int(cfg.get("workers", 6)), progress)
        except Exception as e:                        # never let one paper stop the worker
            rep["online"].update(status="offline", error=f"{type(e).__name__}: {e}")
        self._save_refs(jid, rep)
        job = self.jobs.get(jid)
        if job:
            job["references"] = self._ref_summary(rep)
            self._save(job)

    # ------------------------------------------------------------------ consistency (module 2)
    @staticmethod
    def _cons_summary(rep: dict) -> dict:
        f = rep.get("findings") or []
        return {"available": bool(rep.get("available")), "findings": len(f),
                "incompatible": sum(x.get("label") == "INCOMPATIBLE" for x in f),
                "unusual": sum(x.get("label") == "UNUSUAL" for x in f), "error": rep.get("error") or
                (None if rep.get("available") else rep.get("reason"))}

    def _save_consistency(self, jid: str, rep: dict):
        (self.root / jid / "consistency.json").write_text(json.dumps(rep, ensure_ascii=False), encoding="utf-8")

    def consistency(self, jid: str, rerun: bool = False) -> dict | None:
        """consistency.json; computed on demand for jobs checked before the module existed (no LayoutNet rerun)."""
        from ..consistency import SCHEMA
        from ..consistency.fields.explain import add_explanations
        from ..pipeline import run_consistency

        f = self.root / jid / "consistency.json"
        if rerun:
            (self.root / jid / "fields.json").unlink(missing_ok=True)
        if f.exists() and not rerun:
            rep = json.loads(f.read_text(encoding="utf-8"))
            if rep.get("schema") == SCHEMA and not rep.get("error"):
                return add_explanations(rep)          # reports saved before why/fix existed
        res = self.result(jid)
        if not res or (res.get("format") or {}).get("rejected"):
            return None
        rep = run_consistency(res["paper"], self.pdf_path(jid), None, self.root / jid, self.cons_cfg)
        self._save_consistency(jid, rep)
        job = self.jobs.get(jid)
        if job:
            job["consistency"] = self._cons_summary(rep)
            self._save(job)
        return rep

    # ------------------------------------------------------------------ paper memory (module 4)
    @staticmethod
    def _mem_summary(rep: dict) -> dict:
        m = rep.get("matches") or []
        loc = rep.get("local_alerts") or []
        top = m[0] if m else (loc[0] if loc else None)
        return {
            "available": bool(rep.get("available")),
            "matches": len(m),
            "local_alerts": len(loc),
            "top_similarity": m[0]["similarity_pct"] if m else (top["similarity_pct"] if top else 0.0),
            "max_lexical": top.get("max_lexical_pct", 0.0) if top else 0.0,
            "top_title": top["title"] if top else None,
            "top_batch": (top.get("batch") or None) if top else None,
            "in_memory": bool(rep.get("in_memory")),
            "error": rep.get("error"),
        }

    def _save_memory(self, jid: str, rep: dict):
        (self.root / jid / "memory.json").write_text(json.dumps(rep, ensure_ascii=False), encoding="utf-8")

    def memory(self, jid: str, rerun: bool = False) -> dict | None:
        """memory.json; computed on demand for jobs checked before Module 4 existed (no LayoutNet rerun)."""
        from ..memory import SCHEMA, check_paper_memory, get_store

        if not self.mem_cfg.get("enabled", True):
            return {"schema": SCHEMA, "available": False, "error": "Paper Memory đang tắt (memory.enabled: false).",
                    "in_memory": False, "matches": [], "related": []}
        f = self.root / jid / "memory.json"
        if f.exists() and not rerun:
            rep = json.loads(f.read_text(encoding="utf-8"))
            if rep.get("schema") == SCHEMA and not rep.get("error"):
                try:
                    store = get_store(self.mem_cfg, self.root.parent)
                    rep["in_memory"] = bool(store.has_paper(paper_id=f"job:{jid}"))
                    rep["corpus"] = store.stats()
                except Exception:
                    pass
                return rep
        res = self.result(jid)
        if not res:
            return None
        rep = check_paper_memory(res["paper"], self.mem_cfg, self.root.parent, paper_id=f"job:{jid}")
        self._save_memory(jid, rep)
        job = self.jobs.get(jid)
        if job:
            job["memory"] = self._mem_summary(rep)
            self._save(job)
        return rep

    def save_to_memory(self, jid: str) -> dict:
        from ..memory import get_store, save_job_to_memory

        job = self.jobs.get(jid)
        res = self.result(jid) if job else None
        if not job or not res:
            raise ValueError("Chưa có kết quả bài nộp để lưu vào Paper Memory.")
        saved = save_job_to_memory(res["paper"], job, self.mem_cfg, self.root.parent)
        f = self.root / jid / "memory.json"
        if f.exists():
            rep = json.loads(f.read_text(encoding="utf-8"))
            rep["in_memory"] = True
            rep["corpus"] = get_store(self.mem_cfg, self.root.parent).stats()
            self._save_memory(jid, rep)
            job["memory"] = self._mem_summary(rep)
            self._save(job)
        return saved

    def remove_from_memory(self, jid: str) -> bool:
        from ..memory import get_store, remove_job_from_memory

        removed = remove_job_from_memory(jid, self.mem_cfg, self.root.parent)
        f = self.root / jid / "memory.json"
        job = self.jobs.get(jid)
        if f.exists():
            rep = json.loads(f.read_text(encoding="utf-8"))
            rep["in_memory"] = False
            rep["corpus"] = get_store(self.mem_cfg, self.root.parent).stats()
            self._save_memory(jid, rep)
            if job:
                job["memory"] = self._mem_summary(rep)
                self._save(job)
        return removed

    def result_path(self, jid: str) -> Path:
        return self.root / jid / "result.json"

    def pdf_path(self, jid: str) -> Path:
        return self.root / jid / "input.pdf"

    def _verifying(self, jid: str) -> bool:
        return (self.references(jid) or {}).get("online", {}).get("status") == "running"

    def delete(self, jid: str) -> bool:
        job = self.jobs.get(jid)
        if not job or job["status"] == "running" or self._verifying(jid):
            return False
        with self.lock:
            self.jobs.pop(jid, None)
        shutil.rmtree(self.root / jid, ignore_errors=True)
        return True

    def delete_all(self) -> dict:
        """Remove every finished or failed job; running/queued ones are kept so the worker is not disturbed."""
        removed, kept = [], []
        for jid, job in list(self.jobs.items()):
            busy = job["status"] in ("queued", "running") or self._verifying(jid)
            if busy:
                kept.append(jid)
            elif self.delete(jid):
                removed.append(jid)
        return {"deleted": len(removed), "kept": kept}

    def queue_position(self, jid: str) -> int:
        queued = [j for j in self.list()[::-1] if j["status"] == "queued"]
        return next((i for i, j in enumerate(queued) if j["id"] == jid), -1)

    # ------------------------------------------------------------------ worker
    def _save(self, job):
        (self.root / job["id"] / "job.json").write_text(json.dumps(job, ensure_ascii=False, indent=1), encoding="utf-8")

    def _loop(self):
        while True:
            jid = self.q.get()
            job = self.jobs.get(jid)
            if job is None:
                continue
            job.update(status="running", started_at=_now(), stage=STAGES[0])
            self._save(job)
            try:
                template = self._template(job)

                def on_stage(name):
                    job["stage"] = name

                res = run_pipeline(self.pdf_path(jid), self.engine, template, self.pool, on_stage,

                                   self.cons_cfg, self.root / jid)

                cons = res.get("consistency")
                if cons is not None:
                    self._save_consistency(jid, cons)
                    job["consistency"] = self._cons_summary(cons)
                res["job"] = {k: job[k] for k in ("id", "file_name", "template", "created_at")}
                res["engine"] = self.engine.info
                self.result_path(jid).write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
                fmt = res["format"]
                front = res["paper"].get("front", {})
                job.update(status="done", stage=None, timings=res["timings"], summary={
                    "findings": fmt["summary"]["findings"],
                    "by_severity": fmt["summary"].get("issues_by_severity", fmt["summary"]["by_severity"]), "pages": res["paper"]["n_pages"],
                    "title": (front.get("title") or {}).get("text"), "authors": (front.get("authors") or {}).get("names", []),
                    "rejected": fmt.get("rejected"),
                    "passed": fmt["summary"].get("core", {}).get("pass", fmt["summary"].get("pass", 0)),
                    "core": fmt["summary"].get("core")})
                refs = res.get("references") or {}
                job["references"] = self._ref_summary(refs) if refs else {"status": "skipped"}
                if self.mem_cfg.get("enabled", True):
                    try:
                        from ..memory import check_paper_memory
                        mrep = check_paper_memory(res["paper"], self.mem_cfg, self.root.parent, paper_id=f"job:{jid}")
                        self._save_memory(jid, mrep)
                        job["memory"] = self._mem_summary(mrep)
                    except Exception:
                        pass
                self._save(job)
                self.verify_references(jid)           # online part runs on its own worker; Format is already shown
            except Exception as e:
                job.update(status="failed", error=f"{type(e).__name__}: {e}", trace=traceback.format_exc(limit=5))
            job["finished_at"] = _now()
            self._save(job)

    def _template(self, job):
        import copy

        t = copy.deepcopy(self.templates[job["template"]])
        for rid, params in (job.get("overrides") or {}).items():
            if rid == "_mode":                       # "strict": every rule on and scored
                t["mode"] = params
                continue
            t.setdefault("rules", {}).setdefault(rid, {}).update(params)
        return t
