"""Choose RE link thresholds for text values on the hand-labelled TRAIN papers, report them on the GOLD papers.
A link is predicted when the best candidate's probability >= threshold. Scored per slot: precision / recall / F1 of
links against the hand labels (slots marked "?" are skipped).
Usage: python sweep_re_thresholds.py <reprobs_dir>"""
import json
import sys
from pathlib import Path

here = Path(__file__).parent
SLOTS = ["MODEL", "DATASET", "METRIC"]
DEFAULT = {"MODEL": 0.65, "DATASET": 0.45, "METRIC": 0.6}
GRID = [round(x * 0.05, 2) for x in range(1, 20)]

hand = [json.loads(l) for l in open(here / "labels" / "hand.jsonl", encoding="utf-8")]
items = {"train": [], "gold": []}
for p in Path(sys.argv[1]).glob("*.json"):
    d = json.load(open(p, encoding="utf-8"))
    ents = {e["entity_id"]: e for e in d["entities"]}
    at = {(int(e["page"]), int(o)): e for e in d["entities"] for o in e["word_orders"]}
    for h in hand:
        if h["paper_id"] != d["paper_id"] or h.get("not_value"):
            continue
        v = at.get(tuple(h["value"]["keys"][0]))
        if v is None or v["entity_type"] != "VALUE" or v["entity_id"] not in d["re_res"]:
            continue
        rr = d["re_res"][v["entity_id"]]["re"]
        for T in SLOTS:
            s = (h.get("slots") or {}).get(T)
            if s and s.get("unknown"):
                continue
            alts = rr[T]["alts"]
            best = (alts[0][0], alts[0][1]) if alts else (None, 0.0)
            ok_head = False
            if s and best[0] in ents:
                want = {tuple(k) for k in s["keys"]}
                ok_head = bool({(int(ents[best[0]]["page"]), int(o)) for o in ents[best[0]]["word_orders"]} & want)
            items[d["split"]].append({"T": T, "gold_head": bool(s), "best_ok": ok_head, "p": best[1]})


def score(rows, T, thr):
    tp = sum(1 for r in rows if r["T"] == T and r["p"] >= thr and r["best_ok"])
    fp = sum(1 for r in rows if r["T"] == T and r["p"] >= thr and not r["best_ok"])
    pos = sum(1 for r in rows if r["T"] == T and r["gold_head"])
    p = tp / (tp + fp) if tp + fp else 0.0
    rc = tp / pos if pos else 0.0
    f = 2 * p * rc / (p + rc) if p + rc else 0.0
    return p, rc, f, tp, fp, pos


chosen = {}
print("| Khe | Ngưỡng cũ → mới | Gold trước (P / R / F1) | Gold sau (P / R / F1) |\n|---|---|---|---|")
for T in SLOTS:
    best = max(GRID, key=lambda t: (round(score(items["train"], T, t)[2], 4), t))
    chosen[T] = best
    a = score(items["gold"], T, DEFAULT[T])
    b = score(items["gold"], T, best)
    print(f"| {T} | {DEFAULT[T]} → {best} | {a[0]:.2f} / {a[1]:.2f} / {a[2]:.2f} ({a[3]}/{a[5]}) "
          f"| {b[0]:.2f} / {b[1]:.2f} / {b[2]:.2f} ({b[3]}/{b[5]}) |")
reach = {T: sum(1 for r in items["gold"] if r["T"] == T and r["best_ok"]) /
         max(1, sum(1 for r in items["gold"] if r["T"] == T and r["gold_head"])) for T in SLOTS}
print("\nTrần (ứng viên tốt nhất đúng, bất kể ngưỡng), gold:", {k: round(v, 2) for k, v in reach.items()})
json.dump(chosen, open(here / "re_text_thresholds.json", "w"), indent=1)
print("chosen", chosen)
