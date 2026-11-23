"""Paper Memory storage: Qdrant (local embedded or remote server) for vectors + SQLite for metadata/text."""
from __future__ import annotations

import sqlite3
import threading
import time
import uuid
from pathlib import Path

import numpy as np
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, FieldCondition, Filter, MatchValue, PointStruct, VectorParams

COLLECTION = "paper_sections"


def make_point_id(paper_id: str, chunk_idx: int) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"paperguard:{paper_id}:{chunk_idx}"))


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


class MemoryStore:
    """Thread-safe local Qdrant + SQLite store living under data/memory/."""

    def __init__(self, root_dir: str | Path, dim: int = 384, backend: str = "local",
                 remote_url: str | None = None, api_key: str | None = None):
        self.root = Path(root_dir)
        self.root.mkdir(parents=True, exist_ok=True)
        self.dim = dim
        self.backend = backend
        self._lock = threading.RLock()

        self._db_path = self.root / "memory.db"
        self._conn = sqlite3.connect(str(self._db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._init_schema()

        if backend == "remote" and remote_url:
            self._qdrant = QdrantClient(url=remote_url, api_key=api_key)
        else:
            qdir = self.root / "qdrant"
            qdir.mkdir(parents=True, exist_ok=True)
            self._qdrant = QdrantClient(path=str(qdir))
        self._ensure_collection()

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

    def close(self):
        with self._lock:
            self._qdrant.close()
            self._conn.close()

    def stats(self) -> dict:
        with self._lock:
            rows = self._conn.execute("SELECT source, COUNT(*) AS n FROM papers GROUP BY source").fetchall()
            by_source = {r["source"]: int(r["n"]) for r in rows}
            n_chunks = int(self._conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0])
            return {
                "backend": self.backend,
                "papers": sum(by_source.values()),
                "by_source": by_source,
                "chunks": n_chunks,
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
        sha = meta.get("sha256") or ""
        source = meta.get("source") or "submission"
        batch = meta.get("batch") or ""
        now = meta.get("created_at") or _now()

        with self._lock:
            old_ids = [r[0] for r in self._conn.execute(
                "SELECT point_id FROM chunks WHERE paper_id = ?", (paper_id,)
            ).fetchall()]
            if old_ids:
                self._qdrant.delete(collection_name=COLLECTION, points_selector=old_ids)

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

            for i in range(0, len(points), 256):
                self._qdrant.upsert(collection_name=COLLECTION, points=points[i:i + 256])

            return self.has_paper(paper_id=paper_id) or {"paper_id": paper_id, "n_chunks": len(chunks)}

    def delete_paper(self, paper_id: str) -> bool:
        with self._lock:
            old_ids = [r[0] for r in self._conn.execute(
                "SELECT point_id FROM chunks WHERE paper_id = ?", (paper_id,)
            ).fetchall()]
            if old_ids:
                self._qdrant.delete(collection_name=COLLECTION, points_selector=old_ids)
            with self._conn:
                cur = self._conn.execute("DELETE FROM papers WHERE paper_id = ?", (paper_id,))
            return cur.rowcount > 0

    def search_chunks(self, vector: np.ndarray, limit: int = 25,
                      exclude_sha256: str | None = None, exclude_paper_id: str | None = None) -> list[dict]:
        must_not = []
        if exclude_sha256:
            must_not.append(FieldCondition(key="sha256", match=MatchValue(value=exclude_sha256)))
        if exclude_paper_id:
            must_not.append(FieldCondition(key="paper_id", match=MatchValue(value=exclude_paper_id)))
        flt = Filter(must_not=must_not) if must_not else None

        with self._lock:
            res = self._qdrant.query_points(
                collection_name=COLLECTION,
                query=vector.tolist(),
                limit=limit,
                query_filter=flt,
                with_payload=True,
            )
            return [
                {"point_id": str(pt.id), "score": float(pt.score), **(pt.payload or {})}
                for pt in res.points
            ]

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
        placeholders = ",".join("?" for _ in point_ids)
        with self._lock:
            rows = self._conn.execute(
                f"SELECT * FROM chunks WHERE point_id IN ({placeholders})", point_ids
            ).fetchall()
            return {r["point_id"]: dict(r) for r in rows}
