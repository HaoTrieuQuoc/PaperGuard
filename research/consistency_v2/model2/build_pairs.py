# Build Model 2 pair data from the Model 1 hand labels (model1/data/hand_<split>.jsonl).
#   real pairs      fields that co-occur and are linked in one sentence; labelled with knowledge.py
#                   (COMPATIBLE / UNUSUAL / UNKNOWN; a real pair the rules call INCOMPATIBLE is logged and dropped)
#   corruptions     a COMPATIBLE real pair whose value / optimizer / metric is rewritten in the sentence, labelled
#                   by construction (INCOMPATIBLE or UNUSUAL)
# Output: data/pairs_<split>.jsonl, one row per pair: {pid, k, type, a, b, text (with <a>..</a> <b>..</b>), label, src}
#   python build_pairs.py --split dev|val|test
import argparse, json, random, re
from collections import Counter, defaultdict
from pathlib import Path

import knowledge as K

HERE = Path(__file__).parent
M1 = HERE.parent / "model1" / "data"


def load(split):
    return [json.loads(l) for l in open(M1 / f"hand_{split}.jsonl", encoding="utf-8")]


def mark(text, a, b):
    """a, b = (s, e); wrap both spans with markers."""
    (s1, e1, t1), (s2, e2, t2) = sorted([(a[0], a[1], "a"), (b[0], b[1], "b")])
    return (text[:s1] + f"<{t1}> " + text[s1:e1] + f" </{t1}>" + text[e1:s2] + f"<{t2}> " + text[s2:e2] + f" </{t2}>"
            + text[e2:])


def replace(text, span, new):
    s, e = span
    return text[:s] + new + text[e:], (s, s + len(new))


def shift(span, at, delta):
    return (span[0] + delta, span[1] + delta) if span[0] >= at else span


def links(r):
    t, sp = r["text"], sorted(r["spans"], key=lambda x: x["s"])
    by = defaultdict(list)
    for x in sp:
        by[x["label"]].append(x)
    out = []
    # METRIC -> VALUE: nearest metric to the left of the value, within 80 chars
    for v in by["VALUE"]:
        left = [m for m in by["METRIC"] if m["e"] <= v["s"] and v["s"] - m["e"] <= 80]
        if left:
            out.append(("METRIC-VALUE", left[-1], v))
    # HPARAM_NAME -> HPARAM_VALUE: first value after the name (no other name in between), or "300 epochs"
    names = by["HPARAM_NAME"]
    for v in by["HPARAM_VALUE"]:
        before = [n for n in names if n["e"] <= v["s"] and v["s"] - n["e"] <= 40]
        after = [n for n in names if n["s"] >= v["e"] and n["s"] - v["e"] <= 2]
        if after:
            out.append(("HPARAM", after[0], v))
        elif before:
            n = before[-1]
            if not any(n["e"] <= m["s"] < v["s"] for m in names if m is not n):
                out.append(("HPARAM", n, v))
    # OPTIMIZER x optimizer-specific HPARAM_NAME, same sentence
    for o in by["OPTIMIZER"]:
        for n in names:
            if K.judge_optimizer(t[o["s"]:o["e"]], t[n["s"]:n["e"]]) is not None:
                out.append(("OPTIMIZER-HPARAM", o, n))
    # DATASET x METRIC, same sentence
    for d in by["DATASET"]:
        for m in by["METRIC"]:
            out.append(("DATASET-METRIC", d, m))
    return out


def fmt_like(orig, x):
    """write x with the decimals / percent sign of the original value"""
    pct = "%" if orig.strip().endswith("%") else ""
    dec = len(orig.split(".")[1].rstrip("%").strip()) if "." in orig else (1 if abs(x) < 10 else 0)
    return f"{x:.{max(dec, 1) if abs(x) < 10 else dec}f}{pct}"


def corrupt_metric_value(rng, metric, value):
    fam, spec = K.metric_family(metric)
    x, unit = K.parse_value(value)
    if fam is None or x is None:
        return []
    kind, res = spec[1], []
    if kind == "bounded":
        res.append((fmt_like(value, rng.uniform(100.6, 199.9)) if (unit == "%" or x > 1) else
                    f"{rng.uniform(1.05, 9.9):.2f}", "INCOMPATIBLE"))
    elif kind == "unit01":
        res.append((f"{rng.uniform(1.05, 9.9):.{max(2, len(value.split('.')[-1]) if '.' in value else 2)}f}",
                    "INCOMPATIBLE"))
    else:                                  # negative values read as deltas / ranges in context: not used
        if fam == "psnr":
            res.append((f"{rng.uniform(75, 150):.2f}", "UNUSUAL"))
        if fam == "fid":
            res.append((f"{rng.uniform(600, 5000):.1f}", "UNUSUAL"))
    return res


def corrupt_hparam(rng, name, value):
    fam, spec = K.hparam_family(name)
    x, _ = K.parse_hvalue(value)
    if fam is None or x is None:
        return []
    kind = spec[1]
    if kind == "count":
        return [(f"{rng.choice([0.25, 0.5, 1.5, 2.5, 12.5, 0.75])}", "INCOMPATIBLE"),
                ("0", "INCOMPATIBLE"),
                (f"{int(spec[3] * rng.choice([3, 10, 50])):,}", "UNUSUAL")]
    if kind == "unit":
        res = [(f"{rng.uniform(1.1, 9.0):.{rng.choice([1, 2])}f}", "INCOMPATIBLE")]
        if spec[2] > 0:
            res.append((f"{rng.uniform(0.01, spec[2] * 0.6):.2f}", "UNUSUAL"))
        return res
    if kind == "lr":
        return [("0", "INCOMPATIBLE"),
                (f"{rng.choice([5, 10, 2.5, 50])}", "UNUSUAL"), (f"1e-{rng.choice([9, 10, 12])}", "UNUSUAL")]
    res = []
    res.append((f"{spec[3] * rng.choice([2, 5, 20]):g}", "UNUSUAL"))
    return res


def build(split, seed=13):
    rng = random.Random(seed)
    rows, out, dropped = load(split), [], []
    # metric families per dataset name, from the real pairs of this split
    ds_tasks = defaultdict(set)
    metrics_by_task = defaultdict(set)
    for r in rows:
        for typ, a, b in links(r):
            if typ == "DATASET-METRIC":
                fam, _ = K.metric_family(r["text"][b["s"]:b["e"]])
                if fam and fam != "cost":
                    ds_tasks[r["text"][a["s"]:a["e"]]].add(K.TASK.get(fam, fam))
                    metrics_by_task[K.TASK.get(fam, fam)].add(r["text"][b["s"]:b["e"]])
    for r in rows:
        t = r["text"]
        for typ, a, b in links(r):
            A, B = t[a["s"]:a["e"]], t[b["s"]:b["e"]]
            sa, sb = (a["s"], a["e"]), (b["s"], b["e"])
            if typ == "METRIC-VALUE":
                lab = K.judge_metric_value(A, B, t, b["s"])
            elif typ == "HPARAM":
                lab = K.judge_hparam(A, B)
            elif typ == "OPTIMIZER-HPARAM":
                lab = K.judge_optimizer(A, B)
            else:
                fam, _ = K.metric_family(B)
                if fam == "cost":
                    continue                      # FLOPs / latency fit every dataset: no pair
                lab = "COMPATIBLE" if fam else "UNKNOWN"
            base = {"pid": r["pid"], "k": r["k"], "type": typ}
            if lab is None:
                continue
            if lab == "INCOMPATIBLE":
                dropped.append({**base, "a": A, "b": B, "text": t})
                continue
            out.append({**base, "a": A, "b": B, "text": mark(t, sa, sb), "label": lab, "src": "real"})
            if lab != "COMPATIBLE":
                continue
            # corruptions
            if typ in ("METRIC-VALUE", "HPARAM"):
                if typ == "METRIC-VALUE" and K.is_delta(t, b["s"], B):
                    continue
                cands = corrupt_metric_value(rng, A, B) if typ == "METRIC-VALUE" else corrupt_hparam(rng, A, B)
                for new, nl in cands:
                    t2, sb2 = replace(t, sb, new)
                    sa2 = shift(sa, sb[1], len(new) - (sb[1] - sb[0]))
                    out.append({**base, "a": A, "b": new, "text": mark(t2, sa2, sb2), "label": nl, "src": "corrupt"})
            elif typ == "OPTIMIZER-HPARAM":
                new = "SGD" if K.ADAM.match(A) else rng.choice(["Adam", "AdamW"])
                nl = K.judge_optimizer(new, B)
                if nl != "COMPATIBLE":
                    t2, sa2 = replace(t, sa, new)
                    sb2 = shift(sb, sa[1], len(new) - (sa[1] - sa[0]))
                    out.append({**base, "a": new, "b": B, "text": mark(t2, sa2, sb2), "label": nl, "src": "corrupt"})
            else:
                own = ds_tasks.get(A, set())
                other = [task for task in metrics_by_task if task not in own]
                if other:
                    task = rng.choice(sorted(other))
                    new = rng.choice(sorted(metrics_by_task[task]))
                    t2, sb2 = replace(t, sb, new)
                    sa2 = shift(sa, sb[1], len(new) - (sb[1] - sb[0]))
                    out.append({**base, "a": A, "b": new, "text": mark(t2, sa2, sb2), "label": "UNUSUAL",
                                "src": "corrupt"})
    return out, dropped


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", required=True, choices=["dev", "val", "test"])
    a = ap.parse_args()
    out, dropped = build(a.split)
    (HERE / "data").mkdir(exist_ok=True)
    with open(HERE / "data" / f"pairs_{a.split}.jsonl", "w", encoding="utf-8") as f:
        for x in out:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    with open(HERE / "data" / f"dropped_{a.split}.jsonl", "w", encoding="utf-8") as f:
        for x in dropped:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    c = Counter((x["type"], x["label"]) for x in out)
    print(a.split, len(out), "pairs, dropped (real pair judged INCOMPATIBLE):", len(dropped))
    for typ in ["METRIC-VALUE", "HPARAM", "OPTIMIZER-HPARAM", "DATASET-METRIC"]:
        print(f"  {typ:17s}", {l: c[(typ, l)] for l in K.LABELS})
