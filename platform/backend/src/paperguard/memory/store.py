"""Paper Memory storage: Qdrant (persistence + large-scale search) + SQLite (metadata/text) + NumPy RAM cache.

Search automatically uses fast in-RAM NumPy matmul when backend == "local" and total vectors <= numpy_max_vectors,
and switches seamlessly to batched Qdrant search when the corpus grows past that threshold or backend == "remote".
"""
from __future__ import annotations

import sqlite3
import threading
import time
import uuid
import json
from pathlib import Path

import numpy as np
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    QueryRequest,
    VectorParams,
)
from .chunker import CHUNK_VERSION

COLLECTION = "paper_sections"
DEFAULT_NUMPY_MAX_VECTORS = 100_000


def make_point_id(paper_id: str, chunk_idx: int) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"paperguard:{paper_id}:{chunk_idx}"))


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


class MemoryStore:
    """Thread-safe Qdrant + SQLite store with automatic NumPy RAM acceleration for small/medium corpora."""

    def __init__(self, root_dir: str | Path, dim: int = 384, backend: str = "local",
                 remote_url: str | None = None, api_key: str | None = None,
                 numpy_max_vectors: int = DEFAULT_NUMPY_MAX_VECTORS,
                 embedding_model: str = "BAAI/bge-small-en-v1.5"):
        self.root = Path(root_dir)
        self.root.mkdir(parents=True, exist_ok=True)
        self.dim = dim
        self.backend = backend
        self.numpy_max_vectors = int(numpy_max_vectors)
        self._lock = threading.RLock()

        self._db_path = self.root / "memory.db"
        self._conn = sqlite3.connect(str(self._db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._init_schema()
        with self._conn:
            self._conn.execute("CREATE TABLE IF NOT EXISTS memory_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            self._conn.execute("CREATE TABLE IF NOT EXISTS vector_outbox (id INTEGER PRIMARY KEY AUTOINCREMENT, body TEXT NOT NULL)")
        existing = dict(self._conn.execute("SELECT key, value FROM memory_meta"))
        if self._chunk_count() and existing.get("chunk_version") != CHUNK_VERSION:
            self._conn.close()
            raise ValueError("Legacy chunk index detected. Rebuild into data/memory_v2; keep the old directory as backup.")
        identity = f"{embedding_model}:{dim}"
        if existing.get("embedding") and existing["embedding"] != identity:
            self._conn.close()
            raise ValueError("Embedding model changed. Build a new Memory directory; do not mix embedding spaces.")
        with self._conn:
            self._conn.execute("INSERT OR IGNORE INTO memory_meta VALUES ('embedding', ?)", (identity,))
            self._conn.execute("INSERT OR IGNORE INTO memory_meta VALUES ('chunk_version', ?)", (CHUNK_VERSION,))
            self._conn.execute("INSERT OR IGNORE INTO memory_meta VALUES ('revision', ?)", (str(uuid.uuid4()),))

        if backend not in ("local", "remote") or (backend == "remote" and not remote_url):
            self._conn.close()
            raise ValueError("Remote Memory requires remote_url; backend must be local or remote.")
        if backend == "remote":
            self._qdrant = QdrantClient(url=remote_url, api_key=api_key)
        else:
            qdir = self.root / "qdrant"
            qdir.mkdir(parents=True, exist_ok=True)
            self._qdrant = QdrantClient(path=str(qdir))
        self._ensure_collection()

        # Lazy in-RAM NumPy matrix cache (synced from Qdrant, invalidated on upsert/delete)
        self._np_dirty = True
        self._np_mat: np.ndarray | None = None
        self._np_meta: list[dict] = []
        try:
            self._flush_outbox()
        except Exception:
            self.close()
            raise

    def _bump_revision(self):
        self._conn.execute("UPDATE memory_meta SET value = ? WHERE key = 'revision'", (str(uuid.uuid4()),))

    def _flush_outbox(self):
        """Idempotent durable replication. Interrupted writes are retried before serving a query."""
        rows = self._conn.execute("SELECT id, body FROM vector_outbox ORDER BY id").fetchall()
        for row in rows:
            self._np_dirty = True
            body = json.loads(row["body"])
            points = [PointStruct(**p) for p in body["points"]]
            for i in range(0, len(points), 256):
                self._qdrant.upsert(collection_name=COLLECTION, points=points[i:i + 256], wait=True)
            if body["delete"]:
                self._qdrant.delete(collection_name=COLLECTION, points_selector=body["delete"], wait=True)
            with self._conn:
                self._conn.execute("DELETE FROM vector_outbox WHERE id = ?", (row["id"],))

    def _init_schema(self):
        with self._conn:
            self._conn.executescript("""
                CREATE TABLE IF NOT EXISTS papers (
                    paper_id   TEXT PRIMARY KEY,
                    sha256     TEXT,
                    title      TEXT NOT NULL,
                    authors    TEXT,
                    year       INTEGER,
                    field      TEXT,
                    doi        TEXT,
                    source_url TEXT,
                    source     TEXT NOT NULL,
                    batch      TEXT,
                    job_id     TEXT,
                    n_pages    INTEGER DEFAULT 0,
                    n_chunks   INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_papers_sha ON papers(sha256);
                CREATE INDEX IF NOT EXISTS idx_papers_source ON papers(source);
                CREATE TABLE IF NOT EXISTS chunks (
                    point_id  TEXT PRIMARY KEY,
                    paper_id  TEXT NOT NULL REFERENCES papers(paper_id) ON DELETE CASCADE,
                    chunk_idx INTEGER NOT NULL,
                    heading   TEXT NOT NULL,
                    canonical TEXT,
                    page      INTEGER DEFAULT 1,
                    text      TEXT NOT NULL,
                    n_words   INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_chunks_paper ON chunks(paper_id);
            """)

    def _ensure_collection(self):
        if not self._qdrant.collection_exists(COLLECTION):
            self._qdrant.create_collection(
                collection_name=COLLECTION,
                vectors_config=VectorParams(size=self.dim, distance=Distance.COSINE),
            )
        else:
            params = self._qdrant.get_collection(COLLECTION).config.params.vectors
            if not isinstance(params, VectorParams) or params.size != self.dim:
                self._qdrant.close()
                self._conn.close()
                raise ValueError("Vector collection dimension does not match the configured embedding model.")

    def close(self):
        with self._lock:
            self._qdrant.close()
            self._conn.close()

    def _chunk_count(self) -> int:
        return int(self._conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0])

    def _use_numpy(self) -> bool:
        return self.backend == "local" and self._chunk_count() <= self.numpy_max_vectors

    def warm_cache(self):
        with self._lock:
            if self._use_numpy():
                self._ensure_numpy_cache()

    def _ensure_numpy_cache(self):
        if not self._np_dirty and self._np_mat is not None:
            return
        vecs: list[list[float]] = []
        meta: list[dict] = []
        offset = None
        while True:
            pts, offset = self._qdrant.scroll(
                collection_name=COLLECTION,
                limit=2048,
                offset=offset,
                with_payload=True,
                with_vectors=True,
            )
            for pt in pts:
                if pt.vector is None:
                    continue
                vecs.append(pt.vector)
                meta.append({"point_id": str(pt.id), **(pt.payload or {})})
            if offset is None:
                break
        if vecs:
            mat = np.asarray(vecs, dtype=np.float32)
            norms = np.linalg.norm(mat, axis=1, keepdims=True)
            norms[norms == 0] = 1.0
            self._np_mat = mat / norms
        else:
            self._np_mat = np.zeros((0, self.dim), dtype=np.float32)
        self._np_meta = meta
        self._np_dirty = False

    def stats(self) -> dict:
        with self._lock:
            self._flush_outbox()
            rows = self._conn.execute("SELECT source, COUNT(*) AS n FROM papers GROUP BY source").fetchall()
            by_source = {r["source"]: int(r["n"]) for r in rows}
            n_chunks = self._chunk_count()
            mode = "numpy_ram" if (self.backend == "local" and n_chunks <= self.numpy_max_vectors) else "qdrant"
            return {
                "backend": self.backend,
                "search_mode": mode,
                "numpy_max_vectors": self.numpy_max_vectors,
                "papers": sum(by_source.values()),
                "by_source": by_source,
                "chunks": n_chunks,
                "revision": self._conn.execute("SELECT value FROM memory_meta WHERE key = 'revision'").fetchone()[0],
            }

    def has_paper(self, paper_id: str | None = None, sha256: str | None = None) -> dict | None:
        with self._lock:
            if paper_id:
                row = self._conn.execute("SELECT * FROM papers WHERE paper_id = ?", (paper_id,)).fetchone()
                if row:
                    return dict(row)
            if sha256:
                row = self._conn.execute("SELECT * FROM papers WHERE sha256 = ?", (sha256,)).fetchone()
                if row:
                    return dict(row)
            return None

    def upsert_paper(self, meta: dict, chunks: list[dict], vectors: np.ndarray) -> dict:
        paper_id = str(meta["paper_id"])
        if len(chunks) != len(vectors):
            raise ValueError(f"chunks ({len(chunks)}) != vectors ({len(vectors)})")
        vectors = np.asarray(vectors, dtype=np.float32)
        if vectors.shape != (len(chunks), self.dim) or not np.isfinite(vectors).all():
            raise ValueError("Invalid vector shape or non-finite values.")
        if len({int(c['chunk_idx']) for c in chunks}) != len(chunks):
            raise ValueError("Duplicate chunk indices.")
        sha = meta.get("sha256") or ""
        source = meta.get("source") or "submission"
        batch = meta.get("batch") or ""
        now = meta.get("created_at") or _now()

        with self._lock:
            self._flush_outbox()
            old_ids = [r[0] for r in self._conn.execute(
                "SELECT point_id FROM chunks WHERE paper_id = ?", (paper_id,)
            ).fetchall()]
            with self._conn:
                self._conn.execute("DELETE FROM chunks WHERE paper_id = ?", (paper_id,))
                self._conn.execute(
                    """INSERT OR REPLACE INTO papers
                       (paper_id, sha256, title, authors, year, field, doi, source_url,
                        source, batch, job_id, n_pages, n_chunks, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        paper_id, sha or None, meta.get("title") or paper_id, meta.get("authors") or "",
                        meta.get("year"), meta.get("field") or "", meta.get("doi") or "",
                        meta.get("source_url") or "", source, batch, meta.get("job_id"),
                        int(meta.get("n_pages") or 0), len(chunks), now,
                    ),
                )
                points: list[PointStruct] = []
                for c, vec in zip(chunks, vectors):
                    pid = make_point_id(paper_id, int(c["chunk_idx"]))
                    self._conn.execute(
                        """INSERT INTO chunks (point_id, paper_id, chunk_idx, heading, canonical, page, text, n_words)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                        (pid, paper_id, int(c["chunk_idx"]), c["heading"], c.get("canonical") or "body",
                         int(c.get("page") or 1), c["text"], int(c["n_words"])),
                    )
                    points.append(PointStruct(
                        id=pid,
                        vector=vec.tolist(),
                        payload={
                            "paper_id": paper_id,
                            "sha256": sha,
                            "chunk_idx": int(c["chunk_idx"]),
                            "heading": c["heading"],
                            "source": source,
                            "batch": batch,
                        },
                    ))

                new_ids = {str(p.id) for p in points}
                self._conn.execute("INSERT INTO vector_outbox (body) VALUES (?)", (json.dumps({
                    "points": [p.model_dump() for p in points], "delete": [i for i in old_ids if i not in new_ids],
                }),))
                self._bump_revision()

            self._np_dirty = True
            self._flush_outbox()
            return self.has_paper(paper_id=paper_id) or {"paper_id": paper_id, "n_chunks": len(chunks)}

    def delete_paper(self, paper_id: str) -> bool:
        with self._lock:
            self._flush_outbox()
            old_ids = [r[0] for r in self._conn.execute(
                "SELECT point_id FROM chunks WHERE paper_id = ?", (paper_id,)
            ).fetchall()]
            with self._conn:
                cur = self._conn.execute("DELETE FROM papers WHERE paper_id = ?", (paper_id,))
                if cur.rowcount > 0:
                    self._conn.execute("INSERT INTO vector_outbox (body) VALUES (?)",
                                       (json.dumps({"points": [], "delete": old_ids}),))
                    self._bump_revision()
            if cur.rowcount > 0:
                self._np_dirty = True
            self._flush_outbox()
            return cur.rowcount > 0

    def search_batch(self, vectors: np.ndarray, limit: int = 25,
                     exclude_sha256: str | None = None, exclude_paper_id: str | None = None) -> list[list[dict]]:
        """Batch top-K cosine search: NumPy in-RAM when corpus <= numpy_max_vectors, else Qdrant batch query."""
        if limit < 1:
            raise ValueError("Search limit must be positive.")
        if len(vectors) == 0:
            return []
        with self._lock:
            self._flush_outbox()
            if len(vectors) > 32:
                out = []
                for start in range(0, len(vectors), 32):
                    out.extend(self.search_batch(vectors[start:start + 32], limit=limit,
                        exclude_sha256=exclude_sha256, exclude_paper_id=exclude_paper_id))
                return out
            if self._use_numpy():
                self._ensure_numpy_cache()
                mat = self._np_mat
                if mat is None or len(mat) == 0:
                    return [[] for _ in range(len(vectors))]
                q = np.asarray(vectors, dtype=np.float32)
                qn = np.linalg.norm(q, axis=1, keepdims=True)
                qn[qn == 0] = 1.0
                scores = (q / qn) @ mat.T                    # (Q, N) single BLAS matmul

                if exclude_sha256 or exclude_paper_id:
                    mask = np.array([
                        (bool(exclude_sha256) and m.get("sha256") == exclude_sha256)
                        or (bool(exclude_paper_id) and m.get("paper_id") == exclude_paper_id)
                        for m in self._np_meta
                    ], dtype=bool)
                    if mask.any():
                        scores[:, mask] = -2.0

                n = scores.shape[1]
                k = min(limit, n)
                out: list[list[dict]] = []
                for row in scores:
                    if k < n:
                        idx = np.argpartition(row, -k)[-k:]
                        idx = idx[np.argsort(row[idx])[::-1]]
                    else:
                        idx = np.argsort(row)[::-1]
                    hits = []
                    for i in idx:
                        sc = float(row[i])
                        if sc <= -1.5:
                            continue
                        hits.append({"score": sc, **self._np_meta[int(i)]})
                    out.append(hits)
                return out

            # Large-corpus / remote path: batched Qdrant RPC
            must_not = []
            if exclude_sha256:
                must_not.append(FieldCondition(key="sha256", match=MatchValue(value=exclude_sha256)))
            if exclude_paper_id:
                must_not.append(FieldCondition(key="paper_id", match=MatchValue(value=exclude_paper_id)))
            flt = Filter(must_not=must_not) if must_not else None
            reqs = [
                QueryRequest(query=v.tolist(), limit=limit, filter=flt, with_payload=True)
                for v in vectors
            ]
            responses = self._qdrant.query_batch_points(collection_name=COLLECTION, requests=reqs)
            return [
                [{"point_id": str(pt.id), "score": float(pt.score), **(pt.payload or {})} for pt in resp.points]
                for resp in responses
            ]

    def search_chunks(self, vector: np.ndarray, limit: int = 25,
                      exclude_sha256: str | None = None, exclude_paper_id: str | None = None) -> list[dict]:
        return self.search_batch(np.asarray([vector], dtype=np.float32), limit=limit,
                                 exclude_sha256=exclude_sha256, exclude_paper_id=exclude_paper_id)[0]

    def get_papers(self, paper_ids: list[str]) -> dict[str, dict]:
        if not paper_ids:
            return {}
        placeholders = ",".join("?" for _ in paper_ids)
        with self._lock:
            rows = self._conn.execute(
                f"SELECT * FROM papers WHERE paper_id IN ({placeholders})", paper_ids
            ).fetchall()
            return {r["paper_id"]: dict(r) for r in rows}

    def get_chunks(self, point_ids: list[str]) -> dict[str, dict]:
        if not point_ids:
            return {}
        point_ids = list(dict.fromkeys(point_ids))
        if len(point_ids) > 500:
            out = {}
            for start in range(0, len(point_ids), 500):
                out.update(self.get_chunks(point_ids[start:start + 500]))
            return out
        placeholders = ",".join("?" for _ in point_ids)
        with self._lock:
            rows = self._conn.execute(
                f"SELECT * FROM chunks WHERE point_id IN ({placeholders})", point_ids
            ).fetchall()
            return {r["point_id"]: dict(r) for r in rows}
