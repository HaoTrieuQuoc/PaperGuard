"""Score (model, dataset, metric, value|null) extraction against gold_<split>.jsonl (Claude silver labels).

  python score_triples.py rules --split val        baseline: the platform's rule extractor on the LaTeX sentences
  python score_triples.py file <pred.jsonl> --split val   any system: rows {"text", "triples": [{model,dataset,metric,value}]}

Universe = the candidate sentences of the split (cands_<split>.jsonl); predictions elsewhere are ignored, a labelled
candidate without a gold triple counts as "no fact". Value match = same first number. Slot match = one name contains
the other after normalisation; gold "-" expects no prediction; gold <OURS> accepts an "ours" model or none.
Levels: V  value found (sentence, number)       T  value + model + dataset + metric all right
        slots on found values: model / dataset / metric accuracy.   Value-less gold triples: S  (model, dataset, metric)
"""
import argparse, contextlib, io, json, re, sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "latex_fusion"))
D = HERE.parents[1] / "datasets" / "LatexPDF_v1" / "facts_v4"
NUM = re.compile(r"-?\d+(?:[.,]\d+)?")


def val_key(v):
    m = NUM.search(v or "")
    return round(float(m.group(0).replace(",", ".")), 6) if m else None


def norm(s):
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())


def slot_ok(gold, pred, ours_ok=False):
    if gold is None:
        return pred is None
    if gold == "<OURS>":
        return ours_ok or pred is None
    if pred is None:
        return False
    g, p = norm(gold), norm(pred)
    return bool(g) and bool(p) and (g in p or p in g)


def rule_predictions(split):
    import contextlib, io
    import unified as U
    from paperguard.consistency import extract
    ids = json.load(open(U.OUT / "splits.json"))[split]
    rows = defaultdict(list)
    for pid in ids:
        doc = json.load(open(U.OUT / "latex" / f"{pid}.json", encoding="utf-8"))
        sents, tables = U.latex_sentences(doc), U.latex_tables(doc)
        with contextlib.redirect_stdout(io.StringIO()):
            vocab = extract.PaperVocab()
            front = " ".join(s.text for s in sents if s.section_kind in ("abstract", "introduction", "front"))
            extract.learn_proposed(vocab, front); extract.learn_from_tables(tables, vocab)
            extract.learn_acronyms(sents, vocab); extract.learn_text_names(sents, vocab, front)
            text, _, _, _ = extract.text_claims(sents, vocab)
        for c in text:
            if c.get("role") not in (None, "absolute_result", "relative_change"):
                continue
            g = lambda k: (c.get(k) or {}).get("text") if c.get(k) else None
            mod = c.get("model")
            rows[c["evidence"]].append({"model": g("model"), "dataset": g("dataset"), "metric": g("metric"),
                                        "value": c["value_text"], "ours": bool(mod and mod.get("ours"))})
    return rows


def score(split, preds):
    gold = [json.loads(l) for l in open(D / f"gold_{split}.jsonl", encoding="utf-8")]
    universe = {json.loads(l)["text"] for l in open(D / f"cands_{split}.jsonl", encoding="utf-8")}
    gsent = {g["text"]: g["triples"] for g in gold}
    c = defaultdict(int)
    for text in universe:
        gt = gsent.get(text, [])
        pt = list(preds.get(text, []))
        used = set()
        for g in gt:
            if g["value"] is None:
                c["gold_null"] += 1
                # a value-less prediction: none of the rule/FactTagger baselines make one
                hit = [i for i, p in enumerate(pt) if p.get("value") is None and i not in used
                       and slot_ok(g["model"], p["model"], p.get("ours")) and slot_ok(g["dataset"], p["dataset"])
                       and slot_ok(g["metric"], p["metric"])]
                if hit:
                    used.add(hit[0]); c["null_tp"] += 1
                continue
            key = "rel" if g["relative"] else "abs"
            c["gold_" + key] += 1
            c["gold_val"] += 1
            cand = [i for i, p in enumerate(pt) if i not in used and p.get("value") and val_key(p["value"]) == val_key(g["value"])]
            if not cand:
                continue
            c["V_" + key] += 1
            c["V"] += 1

            def full(i):
                p = pt[i]
                return (slot_ok(g["model"], p["model"], p.get("ours")), slot_ok(g["dataset"], p["dataset"]),
                        slot_ok(g["metric"], p["metric"]))
            best = max(cand, key=lambda i: sum(full(i)))
            used.add(best)
            m, d, me = full(best)
            c["m"] += m; c["d"] += d; c["me"] += me
            c["T"] += m and d and me
            mr = m or bool(pt[best].get("ours"))          # relaxed: any "our method" prediction passes for the own-method name
            c["m_r"] += mr
            c["T_r"] += mr and d and me
            c["T_" + key] += m and d and me
        c["pred_val"] += sum(1 for p in pt if p.get("value"))
        c["pred_val_used"] += sum(1 for i, p in enumerate(pt) if p.get("value") and i in used)
        c["pred_null"] += sum(1 for p in pt if not p.get("value"))
    n_pred_t = c["pred_val"] + c["pred_null"]
    n_gold_t = c["gold_val"] + c["gold_null"]
    tp = c["T"] + c["null_tp"]
    P = tp / n_pred_t if n_pred_t else 0.0
    R = tp / n_gold_t if n_gold_t else 0.0
    Pv = c["V"] / c["pred_val"] if c["pred_val"] else 0.0
    Rv = c["V"] / c["gold_val"] if c["gold_val"] else 0.0
    f = lambda p, r: 2 * p * r / (p + r) if p + r else 0.0
    out = {"split": split, "sentences": len(universe), "gold_valued": c["gold_val"], "gold_valueless": c["gold_null"],
           "pred_valued": c["pred_val"], "pred_valueless": c["pred_null"],
           "value_P": round(Pv, 3), "value_R": round(Rv, 3), "value_F1": round(f(Pv, Rv), 3),
           "value_R_abs": round(c["V_abs"] / c["gold_abs"], 3) if c["gold_abs"] else None,
           "value_R_rel": round(c["V_rel"] / c["gold_rel"], 3) if c["gold_rel"] else None,
           "slot_acc_on_found": {k: round(c[k] / c["V"], 3) if c["V"] else None
                                 for k in ("m", "d", "me")},
           "end_to_end_R": {"value+model": round(c["m"] / c["gold_val"], 3), "value+dataset": round(c["d"] / c["gold_val"], 3),
                            "value+metric": round(c["me"] / c["gold_val"], 3)} if c["gold_val"] else None,
           "model_acc_relaxed_ours": round(c["m_r"] / c["V"], 3) if c["V"] else None,
           "triple_R_relaxed_ours": round(c["T_r"] / n_gold_t, 3) if n_gold_t else None,
           "triple_P": round(P, 3), "triple_R": round(R, 3), "triple_F1": round(f(P, R), 3),
           "triple_R_abs": round(c["T_abs"] / c["gold_abs"], 3) if c["gold_abs"] else None,
           "valueless_recall": round(c["null_tp"] / c["gold_null"], 3) if c["gold_null"] else None}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("system", choices=["rules", "file"])
    ap.add_argument("path", nargs="?")
    ap.add_argument("--split", default="val")
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.system == "rules":
        preds = rule_predictions(a.split)
    else:
        preds = defaultdict(list)
        for l in open(a.path, encoding="utf-8"):
            r = json.loads(l)
            preds[r["text"]] += r["triples"]
    res = score(a.split, preds)
    print(json.dumps(res, indent=1))
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
