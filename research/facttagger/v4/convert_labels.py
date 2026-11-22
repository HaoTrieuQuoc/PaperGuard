"""labels/<split>_labels.txt + facts_v4/cands_<split>.jsonl -> facts_v4/gold_<split>.jsonl (one row per labelled sentence).
Checks that every value / name appears in its sentence (case-insensitive); mismatches are reported, not dropped."""
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = HERE.parents[1] / "datasets" / "LatexPDF_v1" / "facts_v4"


def parse(split):
    cands = [json.loads(l) for l in open(D / f"cands_{split}.jsonl", encoding="utf-8")]
    out, bad = [], []
    for line in open(HERE / "labels" / f"{split}_labels.txt", encoding="utf-8"):
        if line.startswith("#") or not line.strip():
            continue
        idx, _, rest = line.partition(";")
        c = cands[int(idx)]
        trip = []
        for t in rest.split(" | "):
            f = [x.strip() for x in t.split(";")]
            assert len(f) == 4, (split, idx, t)
            m, d, me, v = f
            rel = v.endswith("~rel")
            v = v[:-4] if rel else v
            tr = {"model": m, "dataset": None if d == "-" else d, "metric": None if me == "-" else me,
                  "value": None if v == "-" else v, "relative": rel}
            low = c["text"].lower()
            for k in ("model", "dataset", "metric", "value"):
                x = tr[k]
                if x and not (k == "model" and x in ("<OURS>", "baseline", "FP")) and x.lower() not in low:
                    bad.append((int(idx), k, x))
            trip.append(tr)
        out.append({"idx": int(idx), "pid": c["pid"], "text": c["text"], "triples": trip, "checked_by": "claude"})
    return out, bad


if __name__ == "__main__":
    for split in sys.argv[1:]:
        rows, bad = parse(split)
        with open(D / f"gold_{split}.jsonl", "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        n = sum(len(r["triples"]) for r in rows)
        nv = sum(t["value"] is not None for r in rows for t in r["triples"])
        print(f"{split}: {len(rows)} sentences, {n} triples ({nv} with value, {n - nv} value-less), not-in-sentence {len(bad)}")
        for b in bad[:12]:
            print("   ", b)
