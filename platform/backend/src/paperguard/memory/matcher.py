"""Hybrid Paper Memory retrieval: batched vector search + lexical n-gram overlap -> Top-K + local overlap alerts."""
from __future__ import annotations

import re
import time
from collections import defaultdict

from .chunker import chunk_paper_ir

SCHEMA = "pg-memory-1.0"
SEM_FLOOR = 0.65            # same-field CV/AI papers sit around 0.55-0.68 cosine on BGE-small
LOCAL_LEXICAL_THRESHOLD = 0.40  # > 40% lexical overlap on any single section triggers local overlap alert
SHINGLE_K = 4
_TOK_RE = re.compile(r"[a-z0-9]{2,}")
_STOP = frozenset({
    "the", "and", "for", "that", "with", "this", "from", "are", "was", "were", "have", "has", "had",
    "not", "but", "our", "their", "which", "can", "also", "such", "these", "those", "into", "more",
    "than", "using", "used", "based", "each", "between", "both", "through", "where", "when", "while",
    "been", "being", "over", "under", "only", "most", "other", "show", "results", "paper", "method",
})


def _tokens(text: str) -> list[str]:
    return _TOK_RE.findall((text or "").lower())


def lexical_overlap(text_a: str, text_b: str) -> float:
    """Blended 4-gram containment + content-word Jaccard in [0, 1]."""
    ta, tb = _tokens(text_a), _tokens(text_b)
    if not ta or not tb:
        return 0.0
    if len(ta) >= SHINGLE_K and len(tb) >= SHINGLE_K:
        sa = {tuple(ta[i:i + SHINGLE_K]) for i in range(len(ta) - SHINGLE_K + 1)}
        sb = {tuple(tb[i:i + SHINGLE_K]) for i in range(len(tb) - SHINGLE_K + 1)}
        shingle = len(sa & sb) / max(1, min(len(sa), len(sb)))
    else:
        shingle = 0.0
    ca = {w for w in ta if w not in _STOP}
    cb = {w for w in tb if w not in _STOP}
    jaccard = (len(ca & cb) / len(ca | cb)) if (ca and cb) else 0.0
    return round(min(1.0, 0.65 * shingle + 0.35 * jaccard), 4)


def calibrated_semantic(cos: float, floor: float = SEM_FLOOR) -> float:
    if cos <= floor:
        return 0.0
    return min(1.0, (cos - floor) / (1.0 - floor))


def hybrid_chunk_score(cos: float, lex: float, floor: float = SEM_FLOOR,
                       local_lex: float = LOCAL_LEXICAL_THRESHOLD) -> tuple[float, float, str]:
    sem = calibrated_semantic(cos, floor)
    score = max(0.70 * sem + 0.30 * lex, lex)
    if lex > local_lex:
        kind = "exact"
    elif sem >= 0.50 and lex >= 0.12:
        kind = "high_overlap"
    elif sem >= 0.50:
        kind = "paraphrase"
    else:
        kind = "related"
    return round(min(1.0, score), 4), round(sem, 4), kind


def _snippet(text: str, limit: int = 240) -> str:
    return text if len(text) <= limit else text[:limit].rstrip() + "…"


def query_paper(paper: dict, store, embedder, *, sha256: str | None = None, paper_id: str | None = None,
                top_k: int = 5, min_similarity: float = 0.50, local_lexical_threshold: float = LOCAL_LEXICAL_THRESHOLD,
                related_floor: float = 0.15, per_chunk_hits: int = 25, sem_floor: float = SEM_FLOOR) -> dict:
    """Compare one PaperIR against Paper Memory; returns top_k matches >= min_similarity, local alerts (lexical > 40%), and related."""
    t0 = time.perf_counter()
    stats = store.stats()
    in_memory = bool(store.has_paper(paper_id=paper_id, sha256=sha256))
    q_chunks = chunk_paper_ir(paper)
    if not q_chunks:
        return {
            "schema": SCHEMA, "available": True, "in_memory": in_memory, "corpus": stats,
            "query_chunks": 0, "threshold": min_similarity, "local_lexical_threshold": local_lexical_threshold,
            "top_k": top_k, "matches": [], "local_alerts": [], "related": [],
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
        }

    q_vecs = embedder.encode([c["text"] for c in q_chunks])
    batch_hits = store.search_batch(q_vecs, limit=per_chunk_hits, exclude_sha256=sha256, exclude_paper_id=paper_id)

    # Best dense hit per (candidate_paper_id, query_chunk_idx)
    cand_hits: dict[str, dict[int, dict]] = defaultdict(dict)
    for qi, hits in enumerate(batch_hits):
        for h in hits:
            pid = h.get("paper_id")
            if not pid:
                continue
            prev = cand_hits[pid].get(qi)
            if prev is None or h["score"] > prev["score"]:
                cand_hits[pid][qi] = h

    if not cand_hits:
        return {
            "schema": SCHEMA, "available": True, "in_memory": in_memory, "corpus": stats,
            "query_chunks": len(q_chunks), "threshold": min_similarity,
            "local_lexical_threshold": local_lexical_threshold, "top_k": top_k,
            "matches": [], "local_alerts": [], "related": [],
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
        }

    # Shortlist: top 25 by overall dense score PLUS any paper having a single very high-cosine chunk (catches 1-section copy!)
    total_words = sum(c["n_words"] for c in q_chunks) or 1
    by_overall = sorted(
        cand_hits,
        key=lambda pid: sum(q_chunks[qi]["n_words"] * calibrated_semantic(h["score"], sem_floor)
                            for qi, h in cand_hits[pid].items()) / total_words,
        reverse=True,
    )[:25]
    by_peak = sorted(
        (pid for pid in cand_hits if max(h["score"] for h in cand_hits[pid].values()) >= 0.85),
        key=lambda pid: max(h["score"] for h in cand_hits[pid].values()),
        reverse=True,
    )[:15]
    ranked_pids = list(dict.fromkeys(by_overall + by_peak))

    point_ids = [h["point_id"] for pid in ranked_pids for h in cand_hits[pid].values()]
    chunk_map = store.get_chunks(point_ids)
    paper_map = store.get_papers(ranked_pids)

    scored = []
    for pid in ranked_pids:
        meta = paper_map.get(pid)
        if not meta:
            continue
        w_score = w_sem = w_lex = 0.0
        matched_chunks = 0
        local_hits = 0
        max_lex = 0.0
        evidence = []
        for qi, h in cand_hits[pid].items():
            target = chunk_map.get(h["point_id"])
            if not target:
                continue
            q = q_chunks[qi]
            lex = lexical_overlap(q["text"], target["text"])
            c_score, sem, kind = hybrid_chunk_score(h["score"], lex, sem_floor, local_lexical_threshold)
            w = q["n_words"]
            w_score += w * c_score
            w_sem += w * sem
            w_lex += w * lex
            if lex > max_lex:
                max_lex = lex
            if lex > local_lexical_threshold:
                local_hits += 1
            if c_score >= 0.35:
                matched_chunks += 1
            if c_score >= 0.20 or lex > local_lexical_threshold:
                evidence.append({
                    "query_heading": q["heading"],
                    "query_page": q["page"],
                    "query_bbox": q["bbox"],
                    "query_snippet": _snippet(q["text"]),
                    "match_heading": target["heading"],
                    "match_page": target["page"],
                    "match_snippet": _snippet(target["text"]),
                    "score": round(c_score, 4),
                    "semantic": round(sem, 4),
                    "raw_cosine": round(float(h["score"]), 4),
                    "lexical": round(lex, 4),
                    "kind": kind,
                })
        sim = round(w_score / total_words, 4)
        is_local = local_hits > 0
        if sim < related_floor and not is_local:
            continue
        evidence.sort(key=lambda e: (e["lexical"] > local_lexical_threshold, e["score"]), reverse=True)
        scored.append({
            "paper_id": pid,
            "title": meta["title"],
            "authors": meta.get("authors") or "",
            "year": meta.get("year"),
            "field": meta.get("field") or "",
            "doi": meta.get("doi") or "",
            "source_url": meta.get("source_url") or (f"https://doi.org/{meta['doi']}" if meta.get("doi") else ""),
            "source": meta.get("source") or "train_corpus",
            "batch": meta.get("batch") or "",
            "job_id": meta.get("job_id"),
            "similarity": sim,
            "similarity_pct": round(sim * 100, 1),
            "semantic_pct": round((w_sem / total_words) * 100, 1),
            "lexical_pct": round((w_lex / total_words) * 100, 1),
            "max_lexical_pct": round(max_lex * 100, 1),
            "local_overlap": is_local,
            "local_overlap_sections": local_hits,
            "matched_sections": matched_chunks,
            "total_sections": len(q_chunks),
            "evidence": evidence[:5],
        })

    scored.sort(key=lambda x: x["similarity"], reverse=True)
    matches = [x for x in scored if x["similarity"] >= min_similarity][:top_k]
    local_alerts = sorted(
        [x for x in scored if x["similarity"] < min_similarity and x["local_overlap"]],
        key=lambda x: (x["max_lexical_pct"], x["similarity"]),
        reverse=True,
    )[:top_k]
    local_ids = {x["paper_id"] for x in local_alerts}
    related = [x for x in scored if x["similarity"] < min_similarity and x["paper_id"] not in local_ids][:top_k]
    return {
        "schema": SCHEMA,
        "available": True,
        "in_memory": in_memory,
        "corpus": stats,
        "query_chunks": len(q_chunks),
        "threshold": min_similarity,
        "local_lexical_threshold": local_lexical_threshold,
        "top_k": top_k,
        "matches": matches,
        "local_alerts": local_alerts,
        "related": related,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
    }
