# Score Model 1 (or the rule silver baseline) against the hand-labelled split. Test is scored ONCE, after training;
# nothing from this run may feed back into training, selection or the dictionaries.
#   python eval_test.py --model runs/v1/model [--split test]      -> writes runs/.../pred_<split>.jsonl + score
#   python eval_test.py --silver [--split test]                    -> rule baseline (data/silver_<split>.jsonl)
import argparse, json, os
from pathlib import Path

HERE = Path(__file__).parent
TYPES = ("DATASET", "MODEL", "METRIC", "STAGE", "OPTIMIZER", "HPARAM_NAME", "HPARAM_VALUE", "VALUE")


def load(p):
    return [json.loads(l) for l in open(p, encoding="utf-8")]


def predict(model_dir, rows, bs=32):
    import torch
    from transformers import AutoModelForTokenClassification, AutoTokenizer
    cfg = json.load(open(os.path.join(model_dir, "fieldtagger_config.json")))
    labels, max_len = cfg["labels"], cfg["max_len"]
    tok = AutoTokenizer.from_pretrained(model_dir)
    model = AutoModelForTokenClassification.from_pretrained(model_dir).eval()
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    model.to(dev)
    out = []
    for i in range(0, len(rows), bs):
        texts = [r["text"] for r in rows[i:i + bs]]
        enc = tok(texts, truncation=True, max_length=max_len, padding=True, return_offsets_mapping=True,
                  return_tensors="pt")
        offs = enc.pop("offset_mapping").tolist()
        with torch.no_grad():
            pred = model(**{k: v.to(dev) for k, v in enc.items()}).logits.argmax(-1).cpu().tolist()
        for o, p in zip(offs, pred):
            spans, cur = [], None
            for (a, b), q in zip(o, p):
                lab = labels[q]
                if a == b or lab == "O":
                    cur = None
                    continue
                pre, t = lab.split("-", 1)
                if pre == "B" or cur is None or cur["label"] != t:
                    cur = {"s": a, "e": b, "label": t}
                    spans.append(cur)
                else:
                    cur["e"] = b
            out.append(spans)
        if i % (bs * 50) == 0:
            print(f"{i}/{len(rows)}", flush=True)
    return out


def score(gold_rows, pred_spans):
    per = {t: [0] * 6 for t in TYPES}
    ov = lambda x, y: x[0] == y[0] and x[1] < y[2] and y[1] < x[2]
    for r, ps in zip(gold_rows, pred_spans):
        gold = {(s["label"], s["s"], s["e"]) for s in r["spans"]}
        pred = {(s["label"], s["s"], s["e"]) for s in ps}
        for t in TYPES:
            gt, pt, c = {g for g in gold if g[0] == t}, {p for p in pred if p[0] == t}, per[t]
            c[0] += len(gt & pt); c[1] += len(pt - gt); c[2] += len(gt - pt)
            c[3] += sum(any(ov(g, p) for p in pt) for g in gt)
            c[4] += sum(not any(ov(g, p) for g in gt) for p in pt)
            c[5] += sum(not any(ov(g, p) for p in pt) for g in gt)
    f1 = lambda a, b, c: round(2 * a / (2 * a + b + c), 4) if a else 0.0
    pr = lambda a, b: round(a / max(a + b, 1), 4)
    tot = [sum(per[t][i] for t in TYPES) for i in range(6)]
    return {"exact_f1": f1(*tot[:3]), "exact_p": pr(tot[0], tot[1]), "exact_r": pr(tot[0], tot[2]),
            "overlap_f1": f1(*tot[3:]), "macro_exact_f1": round(sum(f1(*per[t][:3]) for t in TYPES) / len(TYPES), 4),
            "per_type": {t: {"exact_p": pr(c[0], c[1]), "exact_r": pr(c[0], c[2]), "exact_f1": f1(*c[:3]),
                             "overlap_f1": f1(*c[3:]), "gold": c[0] + c[2]} for t, c in per.items()}}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--model")
    ap.add_argument("--silver", action="store_true")
    ap.add_argument("--split", default="test", choices=["test", "val"])
    a = ap.parse_args()
    gold = load(HERE / "data" / f"hand_{a.split}.jsonl")
    if a.silver:
        sil = load(HERE / "data" / f"silver_{a.split}.jsonl")
        assert [(r["pid"], r["k"]) for r in sil] == [(r["pid"], r["k"]) for r in gold]
        pred, dst = [r["spans"] for r in sil], HERE / "runs" / f"silver_score_{a.split}.json"
    else:
        pred = predict(a.model, gold)
        run = Path(a.model).parent
        with open(run / f"pred_{a.split}.jsonl", "w", encoding="utf-8") as f:
            for r, ps in zip(gold, pred):
                f.write(json.dumps({"pid": r["pid"], "k": r["k"], "spans": ps}, ensure_ascii=False) + "\n")
        dst = run / f"score_{a.split}.json"
    res = score(gold, pred)
    dst.parent.mkdir(parents=True, exist_ok=True)
    json.dump(res, open(dst, "w"), indent=1)
    print(json.dumps(res, indent=1))
