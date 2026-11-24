"""Evaluate a labeled STS dataset and report threshold tradeoffs; never auto-tune on test.

JSONL input: {"id": "...", "category": "same_topic_negative", "text_a": "...",
              "text_b": "...", "similar": false}
Use a separate human-labeled validation set to select a threshold, then freeze it for test.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from paperguard.memory.reranker import DEFAULT_RERANKER, get_verifier


def metrics(rows, threshold):
    tp = sum(r["similar"] and r["score"] >= threshold for r in rows)
    fp = sum(not r["similar"] and r["score"] >= threshold for r in rows)
    fn = sum(r["similar"] and r["score"] < threshold for r in rows)
    tn = len(rows) - tp - fp - fn
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {"threshold": threshold, "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": precision, "recall": recall,
            "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
            "false_positive_rate": fp / (fp + tn) if fp + tn else 0.0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--output", type=Path, default=Path("memory_semantic_results.json"))
    parser.add_argument("--model", default=DEFAULT_RERANKER)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--threshold", type=float, default=.80)
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.dataset.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows or len({r["id"] for r in rows}) != len(rows):
        parser.error("Dataset must be nonempty with unique IDs.")
    for row in rows:
        if type(row.get("similar")) is not bool or any(not isinstance(row.get(k), str) or not row[k].strip() for k in ("text_a", "text_b", "category")):
            parser.error("Every case requires nonempty text_a/text_b/category and boolean similar.")
    verifier = get_verifier(args.model, args.device)
    start = time.perf_counter()
    scores = verifier.predict([(r["text_a"], r["text_b"]) for r in rows])
    scored = [{**r, "score": float(s)} for r, s in zip(rows, scores)]
    result = {"model": args.model, "device": args.device, "cases": len(rows),
              "elapsed_seconds": time.perf_counter() - start, "selected": metrics(scored, args.threshold),
              "threshold_sweep": [metrics(scored, t / 100) for t in range(65, 100, 5)],
              "by_category": {c: metrics([r for r in scored if r["category"] == c], args.threshold)
                              for c in sorted({r["category"] for r in rows})}, "results": scored}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result["selected"], indent=2))
    print(f"Saved {args.output}")


if __name__ == "__main__":
    main()
