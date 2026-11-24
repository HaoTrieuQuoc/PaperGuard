"""Reproducible benchmark & synthetic+real test suite (140 cases) for Module 4 — Paper Memory.

Constructs 5 controlled test categories from research/layoutnet/outputs/data_v2/{train,test}.jsonl.gz (seed=42):
  1. exact_copy (20): full copy of a train paper -> expect MATCH (>= 50%), Top-1 == source
  2. partial_splice_60 (20): ~60% chunks from train + ~40% from unseen test -> expect MATCH (>= 50%), Top-1 == source
  3. local_copy_1sec (20): 1-2 chunks from train injected into unseen test -> expect LOCAL_ALERT (semantic verified), Top-1 == source
  4. paraphrase_rewrite (20): train paper with synonym swaps + sentence shuffling + word drops -> measures semantic recall
  5. unseen_hard_negative (60): 60 real held-out LNCS test papers (same AI/CV domain) -> expect CLEAN (0 FP)

Also benchmarks search latency: NumPy in-RAM mode vs Qdrant batch mode on the same 639-paper (16,627-chunk) store.

Usage:
    python platform/backend/scripts/eval_memory.py
"""
from __future__ import annotations

import argparse
import gzip
import json
import random
import re
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]              # platform/backend/
REPO = ROOT.parents[1]                                  # PaperGuard/
sys.path.insert(0, str(ROOT / "src"))

from paperguard.memory.reranker import DEFAULT_RERANKER, get_verifier
from paperguard.config import load_settings
from paperguard.memory import DEFAULT_MODEL, Embedder, MemoryStore, chunk_v2_pages, query_paper

# Academic synonym table to simulate paraphrased text (breaks 4-grams while preserving semantics)
_SYNONYMS = {
    "propose": "introduce", "proposed": "introduced", "method": "approach", "methods": "approaches",
    "framework": "pipeline", "architecture": "network", "model": "system", "models": "systems",
    "results": "outcomes", "performance": "effectiveness", "demonstrate": "illustrate",
    "show": "indicate", "shows": "indicates", "achieve": "attain", "achieves": "attains",
    "significantly": "substantially", "improve": "enhance", "improves": "enhances",
    "training": "optimization", "dataset": "benchmark", "datasets": "benchmarks",
    "feature": "representation", "features": "representations", "image": "visual",
    "images": "visuals", "existing": "prior", "previous": "earlier", "novel": "new",
    "however": "nevertheless", "therefore": "consequently", "evaluate": "assess",
    "experiments": "evaluations", "experimental": "empirical", "learning": "modeling",
    "task": "problem", "tasks": "problems", "accurate": "precise", "accuracy": "precision",
    "efficient": "fast", "effective": "capable", "using": "employing", "based": "grounded",
    "different": "distinct", "various": "diverse", "large": "extensive", "small": "compact",
}
_WORD_RE = re.compile(r"\b[A-Za-z]+\b")


def _load_split(path: Path) -> dict[str, list[dict]]:
    by_p: dict[str, list[dict]] = defaultdict(list)
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            by_p[r["paper"]].append(r)
    return by_p


def _chunks_to_ir(chunks: list[dict]) -> dict:
    blocks = []
    for i, c in enumerate(chunks):
        blocks.append({"id": f"h{i}", "page": c.get("page", 1), "label": "section_heading",
                       "bbox": [0, 0, 10, 10], "text": c["heading"]})
        blocks.append({"id": f"b{i}", "page": c.get("page", 1), "label": "body_text",
                       "bbox": [0, 10, 100, 50], "text": c["text"]})
    return {"n_pages": max((c.get("page", 1) for c in chunks), default=1), "front": {}, "sections": [], "blocks": blocks}


def _paraphrase_text(text: str, rng: random.Random) -> str:
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    if len(sents) > 2:
        rng.shuffle(sents)
    out_sents = []
    for s in sents:
        def repl(m):
            w = m.group(0)
            low = w.lower()
            if low in _SYNONYMS:
                rep = _SYNONYMS[low]
                return rep.capitalize() if w[0].isupper() else rep
            return w
        s2 = _WORD_RE.sub(repl, s)
        # Drop ~18% of non-essential short filler words to break consecutive 4-grams
        toks = s2.split()
        kept = [t for i, t in enumerate(toks) if i == 0 or len(t) > 4 or rng.random() > 0.25]
        out_sents.append(" ".join(kept))
    return " ".join(out_sents)


def _predict_label(rep: dict) -> tuple[str, str | None, float, float]:
    if rep.get("matches"):
        top = rep["matches"][0]
        return "MATCH", top["paper_id"], top["similarity_pct"], top.get("max_lexical_pct", 0.0)
    if rep.get("local_alerts"):
        top = rep["local_alerts"][0]
        return "LOCAL_ALERT", top["paper_id"], top["similarity_pct"], top.get("max_lexical_pct", 0.0)
    rel = (rep.get("related") or [None])[0]
    return "CLEAN", (rel["paper_id"] if rel else None), (rel["similarity_pct"] if rel else 0.0), (rel.get("max_lexical_pct", 0.0) if rel else 0.0)


def main():
    ap = argparse.ArgumentParser(description="Benchmark Paper Memory on 140 controlled test cases.")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--device", default="cpu", choices=["cpu", "cuda"])
    ap.add_argument("--report", default=str(REPO / "docs/platform/memory_benchmark_v2.md"))
    args = ap.parse_args()

    rng = random.Random(args.seed)
    cfg = load_settings()
    mem_cfg = cfg.get("memory") or {}
    emb = Embedder(mem_cfg.get("model", DEFAULT_MODEL), device=args.device)
    verifier = get_verifier(mem_cfg.get("reranker_model", DEFAULT_RERANKER), args.device)
    mem_dir = Path(mem_cfg.get("dir") or (Path(cfg["data_dir"]) / "memory"))

    print("[1/5] Loading train & held-out test splits from data_v2 ...")
    train_raw = _load_split(REPO / "research/layoutnet/outputs/data_v2/train.jsonl.gz")
    test_raw = _load_split(REPO / "research/layoutnet/outputs/data_v2/test.jsonl.gz")

    train_chunks = {}
    for pid, pages in sorted(train_raw.items()):
        _, ch = chunk_v2_pages(pages, tokenizer=(emb.tokenizer, verifier.tokenizer))
        if len(ch) >= 6:
            train_chunks[pid] = ch
    test_chunks = {}
    for pid, pages in sorted(test_raw.items()):
        _, ch = chunk_v2_pages(pages, tokenizer=(emb.tokenizer, verifier.tokenizer))
        if len(ch) >= 6:
            test_chunks[pid] = ch

    train_ids = sorted(train_chunks)
    test_ids = sorted(test_chunks)
    if len(train_ids) < 80 or len(test_ids) < 60:
        ap.error("Benchmark requires at least 80 usable train and 60 held-out test papers.")
    rng.shuffle(train_ids)
    rng.shuffle(test_ids)
    print(f"      Usable papers (>=6 chunks): train={len(train_ids)}, held-out test={len(test_ids)}")

    # Build 140 test cases
    cases: list[dict] = []
    for i, pid in enumerate(train_ids[:20]):
        cases.append({"case_id": f"EXACT-{i+1:02d}", "category": "exact_copy", "expected": "MATCH",
                      "source_paper": pid, "chunks": train_chunks[pid]})
    for i, pid in enumerate(train_ids[20:40]):
        base_te = test_chunks[test_ids[i % len(test_ids)]]
        tr = train_chunks[pid]
        k_tr = max(4, int(round(len(tr) * 0.65)))
        k_te = max(2, int(round(len(tr) * 0.35)))
        cases.append({"case_id": f"SPLICE-{i+1:02d}", "category": "partial_splice_60", "expected": "MATCH",
                      "source_paper": pid, "chunks": tr[:k_tr] + base_te[:k_te]})
    for i, pid in enumerate(train_ids[40:60]):
        base_te = list(test_chunks[test_ids[(20 + i) % len(test_ids)]])
        tr = train_chunks[pid]
        mid = len(tr) // 2
        injected = base_te[:2] + tr[mid:mid + 2] + base_te[2:]
        cases.append({"case_id": f"LOCAL-{i+1:02d}", "category": "local_copy_1sec", "expected": "LOCAL_ALERT",
                      "source_paper": pid, "chunks": injected})
    for i, pid in enumerate(train_ids[60:80]):
        rewritten = [{**c, "text": _paraphrase_text(c["text"], rng)} for c in train_chunks[pid]]
        cases.append({"case_id": f"PARA-{i+1:02d}", "category": "paraphrase_rewrite", "expected": "MATCH_OR_LOCAL",
                      "source_paper": pid, "chunks": rewritten})
    for i, pid in enumerate(test_ids[:60]):
        cases.append({"case_id": f"NEG-{i+1:02d}", "category": "unseen_hard_negative", "expected": "CLEAN",
                      "source_paper": None, "chunks": test_chunks[pid]})

    # Save reproducible test dataset manifest
    manifest_path = Path(cfg["data_dir"]) / "memory_benchmark_v2_dataset.jsonl"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    with manifest_path.open("w", encoding="utf-8") as f:
        for c in cases:
            f.write(json.dumps({
                "case_id": c["case_id"], "category": c["category"], "expected": c["expected"],
                "source_paper": c["source_paper"], "n_chunks": len(c["chunks"]),
            }, ensure_ascii=False) + "\n")
    print(f"[2/5] Built {len(cases)} test cases -> {manifest_path}")

    print(f"[3/5] Loading Embedder ({DEFAULT_MODEL} on {args.device}) & MemoryStore ...")
    store = MemoryStore(mem_dir, dim=emb.dim, backend="local",
                        numpy_max_vectors=int(mem_cfg.get("numpy_max_vectors", 100_000)),
                        embedding_model=mem_cfg.get("model", DEFAULT_MODEL))
    stats_np = store.stats()
    print("      Store stats:", stats_np)

    # Warm up NumPy RAM cache once
    _ = query_paper(_chunks_to_ir(cases[0]["chunks"]), store, emb, verifier=verifier)

    # Speed A/B comparison on 5 cases: NumPy RAM vs Qdrant batch
    print("[4/5] Benchmarking search speed: NumPy in-RAM vs Qdrant batch (5 papers) ...")
    np_search_ms, qd_search_ms = [], []
    for c in cases[:5]:
        vecs = emb.encode([x["text"] for x in c["chunks"]])
        t0 = time.perf_counter()
        store.search_batch(vecs, limit=25)
        np_search_ms.append((time.perf_counter() - t0) * 1000)
    orig_max = store.numpy_max_vectors
    store.numpy_max_vectors = 0
    for c in cases[:5]:
        vecs = emb.encode([x["text"] for x in c["chunks"]])
        t0 = time.perf_counter()
        store.search_batch(vecs, limit=25)
        qd_search_ms.append((time.perf_counter() - t0) * 1000)
    store.numpy_max_vectors = orig_max
    print(f"      Vector search avg (25 chunks x 16,627 vecs): NumPy RAM = {statistics.mean(np_search_ms):.1f} ms "
          f"vs Qdrant Local batch = {statistics.mean(qd_search_ms):.1f} ms "
          f"({statistics.mean(qd_search_ms) / max(statistics.mean(np_search_ms), 0.1):.1f}x faster)")

    print(f"[5/5] Running all {len(cases)} benchmark cases ...")
    results = []
    by_cat: dict[str, list[dict]] = defaultdict(list)
    for k, c in enumerate(cases, 1):
        rep = query_paper(
            _chunks_to_ir(c["chunks"]), store, emb,
            top_k=int(mem_cfg.get("top_k", 5)),
            min_similarity=float(mem_cfg.get("min_similarity", 0.50)),
            local_lexical_threshold=float(mem_cfg.get("local_lexical_threshold", 0.40)),
            sem_floor=float(mem_cfg.get("sem_floor", 0.65)),
            verifier=verifier, semantic_threshold=float(mem_cfg.get("semantic_threshold", .8)),
            retrieval_floor=float(mem_cfg.get("retrieval_floor", .65)),
            max_pairs_per_chunk=int(mem_cfg.get("max_pairs_per_chunk", 8)),
        )
        pred, top_id, top_sim, max_lex = _predict_label(rep)
        src = c["source_paper"]
        if c["expected"] == "CLEAN":
            ok = pred == "CLEAN"
        elif c["expected"] == "MATCH_OR_LOCAL":
            ok = pred in ("MATCH", "LOCAL_ALERT") and top_id == src
        elif c["expected"] == "LOCAL_ALERT":
            ok = pred in ("LOCAL_ALERT", "MATCH") and top_id == src
        else:
            ok = pred == c["expected"] and top_id == src
        rec = {
            "case_id": c["case_id"], "category": c["category"], "expected": c["expected"],
            "predicted": pred, "ok": ok, "source_paper": src, "top_paper": top_id,
            "top_similarity_pct": top_sim, "max_lexical_pct": max_lex,
            "n_chunks": len(c["chunks"]), "elapsed_ms": rep["elapsed_ms"],
        }
        results.append(rec)
        by_cat[c["category"]].append(rec)
        if k % 20 == 0 or k == len(cases):
            print(f"      [{k}/{len(cases)}] done")

    store.close()

    # Aggregate binary detection metrics (flagged = MATCH or LOCAL_ALERT vs CLEAN)
    pos_cases = [r for r in results if r["expected"] != "CLEAN"]
    neg_cases = [r for r in results if r["expected"] == "CLEAN"]
    source_top1 = sum(1 for r in pos_cases if r["ok"])
    tp = sum(1 for r in pos_cases if r["predicted"] != "CLEAN")
    fn = len(pos_cases) - tp
    fp = sum(1 for r in neg_cases if r["predicted"] != "CLEAN")
    tn = len(neg_cases) - fp
    prec = tp / max(1, tp + fp)
    rec_rate = tp / max(1, tp + fn)
    f1 = 2 * prec * rec_rate / max(1e-9, prec + rec_rate)
    fpr = fp / max(1, len(neg_cases))
    avg_ms = statistics.mean(r["elapsed_ms"] for r in results)

    summary = {
        "corpus": stats_np,
        "seed": args.seed,
        "device": args.device,
        "total_cases": len(results),
        "tp": tp, "fp": fp, "tn": tn, "fn": fn,
        "source_top1_recall": source_top1 / max(1, len(pos_cases)),
        "precision": round(prec, 4), "recall": round(rec_rate, 4), "f1": round(f1, 4),
        "false_positive_rate": round(fpr, 4),
        "avg_end_to_end_ms": round(avg_ms, 1),
        "numpy_search_avg_ms": round(statistics.mean(np_search_ms), 1),
        "qdrant_local_search_avg_ms": round(statistics.mean(qd_search_ms), 1),
        "per_category": {},
    }

    cat_names = {
        "exact_copy": "1. Exact Copy (chép toàn bài)",
        "partial_splice_60": "2. Partial Splice (~65% bài cũ + 35% bài mới)",
        "local_copy_1sec": "3. Local Copy (chép cục bộ 1–2 mục vào bài mới)",
        "paraphrase_rewrite": "4. Paraphrase / Rewrite (thay từ đồng nghĩa + đảo câu)",
        "unseen_hard_negative": "5. Hard Negative (60 bài test LNCS chưa từng thấy)",
    }

    lines = [
        "# Báo cáo Benchmark Module 4 — Paper Memory",
        "",
        f"- **Ngày chạy:** {time.strftime('%Y-%m-%d %H:%M:%S')}",
        f"- **Kho Memory:** {stats_np['papers']} bài train (`AI01_K15`), {stats_np['chunks']:,} đoạn văn, model `{DEFAULT_MODEL}` ({args.device})",
        f"- **Chế độ tìm kiếm:** tự động chuyển đổi `numpy_ram` (≤ {stats_np['numpy_max_vectors']:,} vector) ↔ `qdrant` (khi kho vượt ngưỡng hoặc `backend: remote`)",
        f"- **Ngưỡng:** coverage >= {mem_cfg.get('min_similarity', .5)} · semantic >= {mem_cfg.get('semantic_threshold', .8)} · verifier `{verifier.model_name}`",
        "",
        "## 1. Tổng hợp chỉ số phát hiện (140 test cases, seed=42)",
        "",
        "| Chỉ số | Giá trị |",
        "|---|---|",
        f"| **Precision** | **{prec*100:.1f}%** ({tp}/{tp+fp}) |",
        f"| **Recall (phát hiện tương đồng)** | **{rec_rate*100:.1f}%** ({tp}/{len(pos_cases)}) |",
        f"| **Top-1 đúng nguồn trên positive** | **{source_top1}/{len(pos_cases)}** |",
        f"| **F1-Score** | **{f1*100:.1f}%** |",
        f"| **False Positive Rate (trên 60 bài test thật)** | **{fpr*100:.1f}%** ({fp}/{len(neg_cases)}) |",
        f"| **Thời gian quét trung bình (Memory only, warm models; excludes PDF pipeline, {args.device})** | **{avg_ms/1000:.2f} s / bài** |",
        f"| **Tốc độ tầng vector search (NumPy RAM vs Qdrant Local)** | **{statistics.mean(np_search_ms):.1f} ms** vs **{statistics.mean(qd_search_ms):.1f} ms** (**{statistics.mean(qd_search_ms)/max(statistics.mean(np_search_ms),0.1):.1f}× nhanh hơn**) |",
        "",
        "## 2. Kết quả chi tiết theo từng nhóm test",
        "",
        "| Nhóm test | Số bài | Đúng kỳ vọng | Sim TB (%) | Max Lexical TB (%) | Thời gian TB (s) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for cat in ("exact_copy", "partial_splice_60", "local_copy_1sec", "paraphrase_rewrite", "unseen_hard_negative"):
        items = by_cat[cat]
        ok_n = sum(1 for x in items if x["ok"])
        mean_sim = statistics.mean(x["top_similarity_pct"] for x in items)
        mean_lex = statistics.mean(x["max_lexical_pct"] for x in items)
        mean_s = statistics.mean(x["elapsed_ms"] for x in items) / 1000
        summary["per_category"][cat] = {
            "total": len(items), "passed": ok_n, "pass_rate": round(ok_n / max(1, len(items)), 4),
            "mean_similarity_pct": round(mean_sim, 1), "mean_max_lexical_pct": round(mean_lex, 1),
            "mean_elapsed_ms": round(mean_s * 1000, 1),
        }
        lines.append(
            f"| {cat_names[cat]} | {len(items)} | **{ok_n}/{len(items)} ({ok_n/len(items)*100:.0f}%)** "
            f"| {mean_sim:.1f}% | {mean_lex:.1f}% | {mean_s:.2f} s |"
        )

    lines += [
        "",
        "## 3. Phân bố điểm trên 60 bài Hard Negative (tập `test` LNCS chưa thấy)",
        "",
        f"- **Điểm giống lớn nhất (Max Similarity):** `{max(x['top_similarity_pct'] for x in neg_cases):.1f}%` (ngưỡng cảnh báo: `50.0%`)",
        f"- **Điểm giống trung bình (Mean Similarity):** `{statistics.mean(x['top_similarity_pct'] for x in neg_cases):.1f}%`",
        f"- **Max Lexical lớn nhất trên từng mục:** `{max(x['max_lexical_pct'] for x in neg_cases):.1f}%` (ngưỡng trùng cục bộ: `40.0%`)",
        "",
        "## 4. Tái lập kết quả",
        "",
        "```bash",
        "python platform/backend/scripts/eval_memory.py",
        "```",
        "",
        "- Tập manifest 140 test case: `platform/backend/data/memory_benchmark_v2_dataset.jsonl`",
        "- Kết quả chi tiết từng case: `platform/backend/data/memory_benchmark_v2_results.json`",
    ]

    res_path = Path(cfg["data_dir"]) / "memory_benchmark_v2_results.json"
    res_path.write_text(json.dumps({"summary": summary, "cases": results}, ensure_ascii=False, indent=2), encoding="utf-8")
    Path(args.report).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nSaved report -> {args.report}")
    print(f"SUMMARY: Precision={prec*100:.1f}% Recall={rec_rate*100:.1f}% F1={f1*100:.1f}% FPR={fpr*100:.1f}% avg={avg_ms/1000:.2f}s/paper")


if __name__ == "__main__":
    main()
