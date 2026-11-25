"""Semantic Paper Memory: dense retrieval, cross-encoder verification, grounded evidence."""
from __future__ import annotations

import re
import time
from collections import defaultdict

from .chunker import chunk_paper_ir

SCHEMA = "pg-memory-2.0"
SEM_FLOOR = 0.65            # legacy helper default; v2 uses retrieval_floor
LOCAL_LEXICAL_THRESHOLD = 0.40  # legacy helper default; never a v2 alert gate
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
    """Display-only lexical signal: blended 4-gram containment + content-word Jaccard."""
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
                top_k: int = 5, min_similarity: float = 0.25, local_lexical_threshold: float = 0.40,
                related_floor: float = 0.15, per_chunk_hits: int = 25, sem_floor: float = SEM_FLOOR,
                verifier=None, semantic_threshold: float = 0.75, retrieval_floor: float = 0.65,
                max_pairs_per_chunk: int = 8) -> dict:
    """Retrieve, verify, then aggregate. A passage is flagged when semantic > 75% OR lexical > 40%."""
    import math
    from .reranker import get_verifier

    if not (0 < semantic_threshold <= 1 and 0 < min_similarity <= 1 and -1 <= retrieval_floor <= 1):
        raise ValueError("Invalid Memory thresholds.")
    if not (1 <= top_k <= 20 and 1 <= max_pairs_per_chunk <= 50 and 1 <= per_chunk_hits <= 100):
        raise ValueError("Invalid Memory search limits.")
    t0 = time.perf_counter()
    stats = store.stats()
    verifier = verifier or (get_verifier() if stats["chunks"] else None)
    chunks = chunk_paper_ir(paper, tokenizer=(getattr(embedder, "tokenizer", None), getattr(verifier, "tokenizer", None)))
    report = {
        "schema": SCHEMA, "available": True,
        # Ownership uses job identity. Identical content in ANOTHER job remains a valid candidate.
        "in_memory": bool(store.has_paper(paper_id=paper_id)) if paper_id else False,
        "corpus": stats, "query_chunks": len(chunks), "threshold": min_similarity,
        "semantic_threshold": semantic_threshold, "local_lexical_threshold": local_lexical_threshold,
        "top_k": top_k,
        "matches": [], "local_alerts": [], "related": [],
        "pipeline": {"embedding": getattr(embedder, "model_name", "test"),
                     "verifier": getattr(verifier, "model_name", "cross-encoder/stsb-roberta-base"),
                     "score_type": "verified_word_coverage", "verified_pairs": 0},
        "warnings": [],
    }
    if not chunks:
        report["warnings"].append("Không đủ văn bản để đối chiếu (đoạn cần ít nhất 25 từ).")
    if not stats["papers"]:
        report["warnings"].append("Kho Memory đang trống; chưa có cơ sở để kết luận về tương đồng.")
    if chunks and stats["chunks"]:
        vecs = embedder.encode([c["text"] for c in chunks])
        # SHA is deliberately not excluded: an identical file submitted as a different job must be detected.
        hits = store.search_batch(vecs, limit=per_chunk_hits, exclude_paper_id=paper_id)
        candidates = []
        for qi, row in enumerate(hits):
            if chunks[qi]["n_words"] < 25:
                continue
            # Preserve several source chunks per paper until AFTER cross-encoder verification.
            eligible = []
            by_source = defaultdict(int)
            for h in sorted((h for h in row if h["score"] >= retrieval_floor), key=lambda h: (-h["score"], h["point_id"])):
                if by_source[h["paper_id"]] >= 2:
                    continue
                eligible.append(h)
                by_source[h["paper_id"]] += 1
                if len(eligible) >= max_pairs_per_chunk:
                    break
            candidates.extend((qi, h) for h in eligible)
        targets = store.get_chunks(list({h["point_id"] for _, h in candidates}))
        candidates = [(qi, h) for qi, h in candidates if h["point_id"] in targets and targets[h["point_id"]]["n_words"] >= 25]
        if candidates:
            verifier = verifier or get_verifier()
            report["pipeline"]["verifier"] = verifier.model_name
            pairs = [(chunks[qi]["text"], targets[h["point_id"]]["text"]) for qi, h in candidates]
            scores = verifier.predict(pairs)
            if len(scores) != len(pairs) or any(not math.isfinite(float(v)) or not 0 <= v <= 1 for v in scores):
                raise ValueError("Semantic verifier returned invalid scores.")
            report["pipeline"]["verified_pairs"] = len(scores)
            best = defaultdict(dict)
            for (qi, h), sem in zip(candidates, scores):
                q, target = chunks[qi], targets[h["point_id"]]
                lex = lexical_overlap(q["text"], target["text"])
                if not (sem > semantic_threshold or lex > local_lexical_threshold):
                    continue
                pid = h["paper_id"]
                ev_score = round(float(max(sem, lex)), 4)
                previous = best[pid].get(qi)
                if previous is None or sem > previous["semantic"]:
                    best[pid][qi] = {
                        "evidence_id": f"q{qi}:{h['point_id']}",
                        "query_heading": q["heading"], "query_page": q["page"], "query_bbox": q["bbox"],
                        "query_snippet": q["text"], "match_heading": target["heading"],
                        "match_page": target["page"], "match_snippet": target["text"],
                        "score": ev_score, "semantic": round(float(sem), 4),
                        "raw_cosine": round(float(h["score"]), 4), "lexical": lex,
                        "kind": "exact" if q["text"].casefold() == target["text"].casefold()
                                else "high_overlap" if lex > local_lexical_threshold else "paraphrase",
                    }
            metas = store.get_papers(list(best))
            total_words = sum(c["n_words"] for c in chunks) or 1
            for pid, by_query in best.items():
                if pid not in metas:
                    continue
                meta = metas[pid]
                words = sum(chunks[qi]["n_words"] for qi in by_query)
                coverage = words / total_words
                mean_sem = sum(chunks[qi]["n_words"] * e["semantic"] for qi, e in by_query.items()) / words
                mean_lex = sum(chunks[qi]["n_words"] * e["lexical"] for qi, e in by_query.items()) / words
                evidence = sorted(by_query.values(), key=lambda e: (-e["semantic"], e["evidence_id"]))
                has_lexical_copy = any(e["lexical"] > local_lexical_threshold for e in evidence)
                if coverage < min_similarity and not has_lexical_copy and len(by_query) < 2 and coverage < 0.05:
                    continue
                item = {k: meta.get(k) or "" for k in ("paper_id", "title", "authors", "field", "doi", "source_url", "source", "batch")}
                item.update(year=meta.get("year"), job_id=meta.get("job_id"), similarity=round(coverage, 4),
                            similarity_pct=round(coverage * 100, 1), semantic_pct=round(mean_sem * 100, 1),
                            lexical_pct=round(mean_lex * 100, 1), max_lexical_pct=round(max(e["lexical"] for e in evidence) * 100, 1),
                            local_overlap=coverage < min_similarity, local_overlap_sections=len(by_query),
                            matched_sections=len(by_query), total_sections=len(chunks),
                            evidence=evidence[:10], evidence_count=len(evidence))
                report["matches" if coverage >= min_similarity else "local_alerts"].append(item)
            for key in ("matches", "local_alerts"):
                report[key].sort(key=lambda m: (-m["similarity"], -m["semantic_pct"], m["paper_id"]))
                report[key] = report[key][:top_k]
    report["elapsed_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    if store.stats().get("revision") != stats.get("revision"):
        raise RuntimeError("Memory corpus changed during verification; retry the scan.")
    return report
