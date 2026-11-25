"""Module 4 — Semantic Paper Memory and optional grounded explanations."""
from __future__ import annotations

import threading
import hashlib
import json
from pathlib import Path

from .chunker import chunk_paper_ir, chunk_v2_pages
DEFAULT_MODEL = "BAAI/bge-small-en-v1.5"


def get_embedder(model_name=DEFAULT_MODEL, device="cpu"):
    from .embedder import get_embedder as load
    return load(model_name, device)


def __getattr__(name):
    if name == "Embedder":
        from .embedder import Embedder
        return Embedder
    raise AttributeError(name)
from .matcher import SCHEMA, hybrid_chunk_score, lexical_overlap, query_paper
from .store import MemoryStore

_LOCK = threading.Lock()
_STORE: MemoryStore | None = None
_STORE_KEY: tuple | None = None


def config_fingerprint(cfg: dict) -> str:
    from .chunker import CHUNK_VERSION
    # No credentials in reports. Include only options that change retrieval decisions.
    def _norm(k, v):
        if v is None:
            return None
        if k in ("semantic_threshold", "local_lexical_threshold", "retrieval_floor", "min_similarity"):
            return float(v)
        if k in ("max_pairs_per_chunk", "per_chunk_hits", "top_k"):
            return int(v)
        return str(v)
    keys = ("model", "reranker_model", "semantic_threshold", "local_lexical_threshold", "retrieval_floor",
            "min_similarity", "max_pairs_per_chunk", "per_chunk_hits", "top_k")
    return hashlib.sha256(json.dumps([SCHEMA, CHUNK_VERSION, {k: _norm(k, cfg.get(k)) for k in keys}],
                                    sort_keys=True).encode()).hexdigest()


def get_store(cfg: dict, data_dir: str | Path) -> MemoryStore:
    global _STORE, _STORE_KEY
    mem_dir = Path(cfg.get("dir") or (Path(data_dir) / "memory"))
    backend = cfg.get("backend", "local")
    remote_url = cfg.get("remote_url")
    np_max = int(cfg.get("numpy_max_vectors", 100_000))
    model = cfg.get("model", DEFAULT_MODEL)
    dim = int(cfg.get("embedding_dim", 384))
    key = (str(mem_dir.resolve()), backend, remote_url, np_max, model, dim, cfg.get("api_key"))
    with _LOCK:
        if _STORE is None or _STORE_KEY != key:
            if _STORE is not None:
                _STORE.close()
                _STORE = None
            _STORE = MemoryStore(mem_dir, dim=dim, backend=backend, remote_url=remote_url, api_key=cfg.get("api_key"),
                                 numpy_max_vectors=np_max, embedding_model=model)
            _STORE_KEY = key
        return _STORE


def check_paper_memory(paper: dict, cfg: dict, data_dir: str | Path, *,
                       sha256: str | None = None, paper_id: str | None = None) -> dict:
    """Compare one PaperIR against the Paper Memory store (never raises)."""
    try:
        store = get_store(cfg, data_dir)
        emb = get_embedder(cfg.get("model", DEFAULT_MODEL), cfg.get("device", "cpu"))
        from .reranker import get_verifier, DEFAULT_RERANKER
        verifier = get_verifier(cfg.get("reranker_model", DEFAULT_RERANKER), cfg.get("device", "cpu"))
        rep = query_paper(
            paper, store, emb,
            sha256=sha256,
            paper_id=paper_id,
            top_k=int(cfg.get("top_k", 5)),
            min_similarity=float(cfg.get("min_similarity", 0.25)),
            local_lexical_threshold=float(cfg.get("local_lexical_threshold", 0.40)),
            sem_floor=float(cfg.get("sem_floor", 0.65)),
            verifier=verifier,
            semantic_threshold=float(cfg.get("semantic_threshold", 0.75)),
            retrieval_floor=float(cfg.get("retrieval_floor", 0.65)),
            max_pairs_per_chunk=int(cfg.get("max_pairs_per_chunk", 8)),
            per_chunk_hits=int(cfg.get("per_chunk_hits", 25)),
        )
        rep["config_fingerprint"] = config_fingerprint(cfg)
        from .explainer import attach_rag_settings
        return attach_rag_settings(rep, cfg)
    except Exception:
        import logging
        logging.getLogger(__name__).exception("Memory verification failed")
        return {"schema": SCHEMA, "available": False,
                "error": "Không thể xác minh ngữ nghĩa. Kiểm tra model, kết nối kho và log backend; chưa có kết luận.",
                "in_memory": False, "matches": [], "local_alerts": [], "related": []}


def save_job_to_memory(paper: dict, job: dict, cfg: dict, data_dir: str | Path) -> dict:
    """Index a finished job's PaperIR into Paper Memory under paper_id = job:<id>."""
    emb = get_embedder(cfg.get("model", DEFAULT_MODEL), cfg.get("device", "cpu"))
    from .reranker import get_verifier, DEFAULT_RERANKER
    verifier = get_verifier(cfg.get("reranker_model", DEFAULT_RERANKER), cfg.get("device", "cpu"))
    chunks = chunk_paper_ir(paper, tokenizer=(emb.tokenizer, verifier.tokenizer))
    if not chunks:
        raise ValueError("Bài báo không có đủ nội dung văn bản để lưu vào Paper Memory.")
    store = get_store(cfg, data_dir)
    vecs = emb.encode([c["text"] for c in chunks])
    front = paper.get("front") or {}
    meta = {
        "paper_id": f"job:{job['id']}",
        "sha256": job.get("sha256"),
        "title": (front.get("title") or {}).get("text") or (job.get("summary") or {}).get("title") or job["file_name"],
        "authors": (front.get("authors") or {}).get("text") or ", ".join((job.get("summary") or {}).get("authors") or []),
        "year": None,
        "field": "",
        "doi": "",
        "source_url": "",
        "source": "submission",
        "batch": job.get("batch") or "",
        "job_id": job["id"],
        "n_pages": int(paper.get("n_pages") or 0),
    }
    return store.upsert_paper(meta, chunks, vecs)


def remove_job_from_memory(job_id: str, cfg: dict, data_dir: str | Path) -> bool:
    store = get_store(cfg, data_dir)
    return store.delete_paper(f"job:{job_id}")


__all__ = [
    "SCHEMA", "DEFAULT_MODEL", "Embedder", "MemoryStore",
    "chunk_paper_ir", "chunk_v2_pages", "get_embedder", "get_store",
    "lexical_overlap", "hybrid_chunk_score", "query_paper",
    "check_paper_memory", "save_job_to_memory", "remove_job_from_memory",
]
