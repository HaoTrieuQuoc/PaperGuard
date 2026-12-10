"""Memory job lifecycle, report cache and on-demand grounded explanations."""
from __future__ import annotations

import json
import threading
import uuid


class MemoryJobsMixin:
    def _memory_sources(self, rep: dict) -> dict:
        """Refresh PDF availability on every read; metadata can outlive the original job."""
        for match in rep.get("matches", []) + rep.get("local_alerts", []) + rep.get("related", []):
            source_id = match.get("job_id")
            match["source_pdf_available"] = bool(
                source_id and source_id in self.jobs and (self.root / source_id / "input.pdf").is_file()
            )
        return rep

    # ------------------------------------------------------------------ paper memory (module 4)
    @staticmethod
    def _mem_summary(rep: dict) -> dict:
        from ..memory.matcher import SCHEMA
        m = rep.get("matches") or []
        loc = rep.get("local_alerts") or []
        top = m[0] if m else (loc[0] if loc else None)
        return {
            "available": rep.get("schema") == SCHEMA and bool(rep.get("available")),
            "matches": len(m),
            "local_alerts": len(loc),
            "top_similarity": m[0]["similarity_pct"] if m else (top["similarity_pct"] if top else 0.0),
            "max_lexical": top.get("max_lexical_pct", 0.0) if top else 0.0,
            "top_semantic": top.get("semantic_pct", 0.0) if top else 0.0,
            "corpus_papers": (rep.get("corpus") or {}).get("papers", 0),
            "query_chunks": rep.get("query_chunks", 0),
            "schema": rep.get("schema"),
            "top_title": top["title"] if top else None,
            "top_batch": (top.get("batch") or None) if top else None,
            "in_memory": bool(rep.get("in_memory")),
            "error": rep.get("error"),
        }

    def _save_memory(self, jid: str, rep: dict):
        target = self.root / jid / "memory.json"
        tmp = target.with_name(f"memory-{uuid.uuid4().hex}.tmp")
        tmp.write_text(json.dumps(rep, ensure_ascii=False), encoding="utf-8")
        tmp.replace(target)

    def memory(self, jid: str, rerun: bool = False) -> dict | None:
        """Reuse only reports matching corpus revision, pipeline schema and configuration."""
        with self.lock:
            guard = self.memory_locks.setdefault(jid, threading.RLock())
        with guard:
            res = self.result(jid)
            if res and (res.get("format") or {}).get("rejected"):
                return {"schema": "pg-memory-2.0", "available": False, "skipped": True, "error": None,
                        "in_memory": False, "matches": [], "local_alerts": [], "related": []}
            from ..memory import SCHEMA, check_paper_memory, get_store, config_fingerprint

            if not self.mem_cfg.get("enabled", True):
                return {"schema": SCHEMA, "available": False, "error": "Paper Memory đang tắt (memory.enabled: false).",
                        "in_memory": False, "matches": [], "related": []}
            f = self.root / jid / "memory.json"
            if f.exists() and not rerun:
                try:
                    rep = json.loads(f.read_text(encoding="utf-8"))
                except (ValueError, OSError):
                    rep = {}
                if rep.get("schema") == SCHEMA and not rep.get("error") and rep.get("config_fingerprint") == config_fingerprint(self.mem_cfg):
                    try:
                        store = get_store(self.mem_cfg, self.root.parent)
                        stats = store.stats()
                        if (rep.get("corpus") or {}).get("revision") == stats["revision"]:
                            rep["in_memory"] = bool(store.has_paper(paper_id=f"job:{jid}"))
                            from ..memory.explainer import attach_rag_settings
                            return self._memory_sources(attach_rag_settings(rep, self.mem_cfg))
                    except Exception:
                        pass
            if not res:
                return None
            rep = check_paper_memory(res["paper"], self.mem_cfg, self.root.parent, paper_id=f"job:{jid}")
            self._save_memory(jid, rep)
            job = self.jobs.get(jid)
            if job:
                job["memory"] = self._mem_summary(rep)
                self._save(job)
            return self._memory_sources(rep)

    def save_to_memory(self, jid: str) -> dict:
        with self.lock:
            guard = self.memory_locks.setdefault(jid, threading.RLock())
        with guard:
            job = self.jobs.get(jid)
            res = self.result(jid) if job else None
            if not job or not res:
                raise ValueError("Chưa có kết quả bài nộp để lưu vào Paper Memory.")
            if (res.get("format") or {}).get("rejected"):
                raise ValueError("Không thể lưu bài bị từ chối vào Paper Memory.")
            from ..memory import get_store, save_job_to_memory

            saved = save_job_to_memory(res["paper"], job, self.mem_cfg, self.root.parent)
            f = self.root / jid / "memory.json"
            if f.exists():
                try:
                    rep = json.loads(f.read_text(encoding="utf-8"))
                except (ValueError, OSError):
                    rep = {}
                rep["in_memory"] = True
                rep["config_fingerprint"] = "invalidated"
                self._save_memory(jid, rep)
                job["memory"] = self._mem_summary(rep)
                self._save(job)
            return saved

    def remove_from_memory(self, jid: str) -> bool:
        with self.lock:
            guard = self.memory_locks.setdefault(jid, threading.RLock())
        with guard:
            from ..memory import get_store, remove_job_from_memory

            removed = remove_job_from_memory(jid, self.mem_cfg, self.root.parent)
            f = self.root / jid / "memory.json"
            job = self.jobs.get(jid)
            if f.exists():
                try:
                    rep = json.loads(f.read_text(encoding="utf-8"))
                except (ValueError, OSError):
                    rep = {}
                rep["in_memory"] = False
                rep["config_fingerprint"] = "invalidated"
                self._save_memory(jid, rep)
                if job:
                    job["memory"] = self._mem_summary(rep)
                    self._save(job)
            return removed

    def explain_memory(self, jid: str, paper_id: str, evidence_id: str) -> dict:
        from ..memory.explainer import explain_match, explanation_key, chain_models, evidence_fallback
        with self.lock:
            guard = self.memory_locks.setdefault(jid, threading.RLock())
        with guard:
            rep = self.memory(jid)
            if not rep or not rep.get("available"):
                raise ValueError("Chưa có kết quả xác minh Memory hợp lệ.")
            match = next((m for m in rep["matches"] + rep.get("local_alerts", []) if m["paper_id"] == paper_id), None)
            if match is None:
                raise ValueError("Bài nguồn không có bằng chứng ngữ nghĩa vượt ngưỡng.")
            evidence = next((e for e in match["evidence"] if e["evidence_id"] == evidence_id), None)
            if evidence is None:
                raise ValueError("Bằng chứng không thuộc bài nguồn này.")
            single = {"paper_id": paper_id, "evidence": [evidence]}
            active = chain_models(self.mem_cfg)
            provider, model = active[0]  # chain head, for logs only
            cached = evidence.get("explanation")
            # Any provider in the chain may have produced the cached answer (fallback included).
            if cached and cached.get("cache_key") in {explanation_key(single, m, p) for p, m in active}:
                return cached
            try:
                result = explain_match(single, self.mem_cfg)
            except RuntimeError as exc:
                import logging
                cause = exc.__cause__
                # No raw payloads, snippets, credentials or upstream response headers in logs.
                reason = type(cause).__name__ if cause else type(exc).__name__
                if isinstance(cause, json.JSONDecodeError):
                    reason = "invalid_json"
                elif isinstance(cause, ValueError):
                    reason = {"Ungrounded quotation": "ungrounded_quote", "Unknown evidence": "unknown_evidence"}.get(str(cause), "invalid_or_incomplete_output")
                if isinstance(cause, ValueError) and str(cause).endswith(": length"):
                    reason = "output_token_limit"
                root_cause = cause
                for _ in range(6):
                    nested = getattr(root_cause, "__cause__", None)
                    if nested is None:
                        break
                    root_cause = nested
                root_type = type(root_cause).__name__ if root_cause else None
                root_errno = getattr(root_cause, "errno", None)
                verify_code = getattr(root_cause, "verify_code", None)
                status = getattr(getattr(cause, "response", None), "status_code", None)
                logging.getLogger(__name__).warning(
                    "Memory explanation unavailable provider=%s model=%s cause=%s upstream_status=%s root_cause=%s errno=%s tls_verify_code=%s",
                    provider, model, reason, status, root_type, root_errno, verify_code)
                detail = {"output_token_limit": "Model hết ngân sách token trước khi hoàn tất. Kiểm tra max tokens và reasoning của OpenRouter.",
                          "ConnectError": "Không thiết lập được kết nối HTTPS tới API. Kiểm tra mạng/DNS và chứng chỉ; không phải lỗi trích dẫn.",
                          "invalid_json": "Model trả JSON không hợp lệ.",
                          "ungrounded_quote": "Model tạo trích dẫn không khớp đoạn gốc.",
                          "unknown_evidence": "Model dẫn sai mã bằng chứng.",
                          "invalid_or_incomplete_output": "Model trả nội dung chưa hoàn chỉnh hoặc sai cấu trúc.",
                          "RemoteProtocolError": "Kết nối bị ngắt trước khi nhận đủ phản hồi."}.get(reason, "")
                return evidence_fallback(single, (str(exc) + " " + detail).strip())
            evidence["explanation"] = result
            self._save_memory(jid, rep)
            return result

