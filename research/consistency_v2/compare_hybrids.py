"""Earlier hybrid against the deployed hybrid, same FieldCompat checkpoint, on data where it matters in use:
  A. the 40 clean test papers end to end (FieldTagger v2 -> PA1 -> checker): every alert on a published paper
     is counted, with the pair, so false alarms can be read;
  B. the 233 dataset-metric pairs of the extra 100-paper set (pairs_dm_extra_test.jsonl).
Earlier hybrid routing (model2/eval_pairs.py): rules for HPARAM / OPTIMIZER-HPARAM; classifier verdict as is for
METRIC-VALUE; DATASET-METRIC by the dev task rule when the dataset was seen in development, else the classifier.

  python research/consistency_v2/compare_hybrids.py
Output: research/consistency_v2/runs/compare_hybrids_20261128.json
"""
import copy
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "platform" / "backend" / "src"))
from paperguard.consistency import fields as F  # noqa: E402

K = F.K
tagger, checker = F.get_engine()


def earlier(pairs):
    need = []
    for i, p in enumerate(pairs):
        if p["type"] == "HPARAM":
            p["label"] = K.judge_hparam(p["a"], p["b"]) or "UNKNOWN"
        elif p["type"] == "OPTIMIZER-HPARAM":
            p["label"] = K.judge_optimizer(p["a"], p["b"]) or "UNKNOWN"
        elif p["type"] == "DATASET-METRIC":
            fam, _ = K.metric_family(p["b"])
            key = p["a"].strip()
            seen = checker.seen.get(key)
            if not fam:
                p["label"] = "UNKNOWN"
            elif seen:
                p["label"] = "COMPATIBLE" if K.TASK.get(fam, fam) in seen else "UNUSUAL"
            else:
                need.append(i)
        else:
            need.append(i)
    for i, lab in zip(need, checker._classify([pairs[i] for i in need]) if need else []):
        pairs[i]["label"] = lab
    return pairs


# ---------------- A. 40 clean test papers
rows = [json.loads(l) for l in open(ROOT / "research/consistency_v2/model1/data/hand_test.jsonl", encoding="utf-8")]
pred = tagger([r["text"] for r in rows])
by_paper = defaultdict(list)
for sid, (r, praw) in enumerate(zip(rows, pred)):
    text = r["text"]
    for ty, a, b in F.links(text, F.clean_spans(text, praw)):
        by_paper[r["pid"]].append({"sid": sid, "pid": r["pid"], "type": ty, "text": text,
                                   "a": text[a["s"]:a["e"]], "b": text[b["s"]:b["e"]],
                                   "a_span": (a["s"], a["e"]), "b_span": (b["s"], b["e"]),
                                   "marked": F.mark(text, (a["s"], a["e"]), (b["s"], b["e"]))})
res = {}
for name, fn in (("deployed", checker), ("earlier", earlier)):
    alerts, dist = [], Counter()
    for pl in by_paper.values():
        out = fn(copy.deepcopy(pl))
        for p in out:
            dist[(p["type"], p["label"])] += 1
            if p["label"] in ("UNUSUAL", "INCOMPATIBLE"):
                alerts.append({"pid": p["pid"], "type": p["type"], "label": p["label"], "a": p["a"], "b": p["b"],
                               "text": p["text"][:220]})
    res[name] = {"alerts_on_40_clean_papers": len(alerts), "alerts_per_paper": round(len(alerts) / 40, 3),
                 "papers_with_an_alert": len({a["pid"] for a in alerts}),
                 "alerts_by_type": dict(Counter(a["type"] for a in alerts)),
                 "verdicts": {f"{t}:{l}": c for (t, l), c in sorted(dist.items())}, "alerts": alerts}

# ---------------- B. extra 100-paper dataset-metric set
ext = [json.loads(l) for l in open(ROOT / "research/consistency_v2/model2/data/pairs_dm_extra_test.jsonl", encoding="utf-8")]
groups = defaultdict(list)
for r in ext:
    plain = r["text"].replace("<a> ", "").replace(" </a>", "").replace("<b> ", "").replace(" </b>", "")
    groups[r["pid"]].append({"sid": r["k"], "pid": r["pid"], "type": r["type"], "a": r["a"], "b": r["b"], "text": plain,
                             "b_span": (max(0, plain.find(r["b"])), 0), "marked": r["text"], "gold": r["label"], "src": r["src"]})
for name in ("deployed", "earlier"):
    items = []
    for pl in groups.values():
        real = [p for p in pl if p["src"] == "real"]
        gen = [p for p in pl if p["src"] != "real"]
        if name == "earlier":
            items += earlier(copy.deepcopy(pl))
        else:
            r_out = checker(copy.deepcopy(real)); items += r_out
            for g in gen:
                items.append(checker(copy.deepcopy(real) + [copy.deepcopy(g)])[-1])
    n = len(items)
    real_items = [p for p in items if p["src"] == "real"]
    res[name]["extra_set"] = {
        "pairs": n, "accuracy": round(sum(p["label"] == p["gold"] for p in items) / n, 4),
        "real_pairs_flagged_UNUSUAL": sum(p["label"] == "UNUSUAL" for p in real_items),
        "real_pairs": len(real_items),
        "generated_caught": sum(p["label"] == "UNUSUAL" for p in items if p["src"] != "real"),
        "generated": sum(p["src"] != "real" for p in items),
        "confusion": {f"{g}->{l}": c for (g, l), c in sorted(Counter((p["gold"], p["label"]) for p in items).items())}}

out = ROOT / "research/consistency_v2/runs/compare_hybrids_20261128.json"
out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
for name in ("deployed", "earlier"):
    r = res[name]
    print(name, {k: v for k, v in r.items() if k not in ("alerts", "verdicts")})
