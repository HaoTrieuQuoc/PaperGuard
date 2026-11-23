"""Module 4 — Paper Memory: Qdrant + SQLite section store and hybrid similarity retrieval."""
from __future__ import annotations

import threading
from pathlib import Path

from .chunker import chunk_paper_ir, chunk_v2_pages
from .embedder import DEFAULT_MODEL, Embedder, get_embedder
from .matcher import SCHEMA, hybrid_chunk_score, lexical_overlap, query_paper
from .store import MemoryStore

_LOCK = threading.Lock()
_STORE: MemoryStore | None = None
_STORE_KEY: tuple | None = None


def get_store(cfg: dict, data_dir: str | Path) -> MemoryStore:
    global _STORE, _STORE_KEY
    mem_dir = Path(cfg.get("dir") or (Path(data_dir) / "memory"))
    backend = cfg.get("backend", "local")
    remote_url = cfg.get("remote_url")
    np_max = int(cfg.get("numpy_max_vectors", 100_000))
    key = (str(mem_dir.resolve()), backend, remote_url, np_max)
    with _LOCK:
        if _STORE is None or _STORE_KEY != key:
            _STORE = MemoryStore(mem_dir, backend=backend, remote_url=remote_url, api_key=cfg.get("api_key"),
                                 numpy_max_vectors=np_max)
            _STORE_KEY = key
        return _STORE


def check_paper_memory(paper: dict, cfg: dict, data_dir: str | Path, *,
                       sha256: str | None = None, paper_id: str | None = None) -> dict:
    """Compare one PaperIR against the Paper Memory store (never raises)."""
    try:
        store = get_store(cfg, data_dir)
        emb = get_embedder(cfg.get("model", DEFAULT_MODEL), cfg.get("device", "cpu"))
        return query_paper(
            paper, store, emb,
            sha256=sha256,
            paper_id=paper_id,
            top_k=int(cfg.get("top_k", 5)),
            min_similarity=float(cfg.get("min_similarity", 0.50)),
            local_lexical_threshold=float(cfg.get("local_lexical_threshold", 0.40)),
            sem_floor=float(cfg.get("sem_floor", 0.65)),
        )
    except Exception as e:
        return {"schema": SCHEMA, "available": False, "error": f"{type(e).__name__}: {e}",
                "in_memory": False, "matches": [], "local_alerts": [], "related": []}


def save_job_to_memory(paper: dict, job: dict, cfg: dict, data_dir: str | Path) -> dict:
    """Index a finished job's PaperIR into Paper Memory under paper_id = job:<id>."""
    chunks = chunk_paper_ir(paper)
    if not chunks:
        raise ValueError("Bài báo không có đủ nội dung văn bản để lưu vào Paper Memory.")
    store = get_store(cfg, data_dir)
    emb = get_embedder(cfg.get("model", DEFAULT_MODEL), cfg.get("device", "cpu"))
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
