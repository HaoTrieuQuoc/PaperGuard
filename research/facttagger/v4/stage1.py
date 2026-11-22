"""Stage 1: name mention -> Model / Dataset / Metric / None.

  python stage1.py train                 train on dev (distant table labels + dev hand labels), choose on val, save model
  python stage1.py eval --split val      mention-level report on val (distant silver) and on hand-labelled gold names

Train = dev split only. Val = early checks and the None-prior. Test is never read here (assert in names.py).
"""
from __future__ import annotations

import argparse, json, pickle, re, sys
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import names as N  # noqa: E402

D = N.LP / "facts_v4"
MODEL_PATH = HERE / "results" / "stage1.pkl"
SLOT = {"model": "Model", "dataset": "Dataset", "metric": "Metric"}


def vec(rows_feats):
    return [{f: 1.0 for f in fs} for fs in rows_feats]


def hand_rows(split):
    """names of the hand-labelled gold triples as typed mentions (in-sentence only)."""
    out = []
    parts = ("dev", "devb", "devc") if split == "dev" else (split,)
    for l in (ln for p in parts for ln in open(D / f"gold_{p}.jsonl", encoding="utf-8")):
        g = json.loads(l)
        txt = g["text"]
        ms = N.all_mentions(txt)
        for t in g["triples"]:
            for k, typ in SLOT.items():
                nm = t[k]
                if not nm or nm.startswith("<"):
                    continue
                i = txt.find(nm)
                if i < 0:
                    continue
                for m in ms:
                    if m["s"] < i + len(nm) and m["e"] > i:
                        out.append({"text": txt, **m, "label": typ, "gold": True})
    return out


def load_split(split):
    return pickle.load(open(D / f"names_{split}.pkl", "rb"))


def make_xy(rows):
    X = vec([N.features(r["text"], r) for r in rows])
    y = [r["label"] for r in rows]
    return X, y


def train():
    dev = load_split("dev")
    N.assert_not_test({r["pid"] for r in dev})
    hand = hand_rows("dev")
    rows = dev + hand * 4
    w = np.array([1.0 if r["label"] != "None" or r.get("src") in ("own", "global") else 0.4 for r in rows])
    w[len(dev):] = 3.0
    X, y = make_xy(rows)
    dv = DictVectorizer()
    Xm = dv.fit_transform(X)
    best = None
    val = load_split("val")
    Xv, yv = make_xy(val)
    for C in (0.3, 1.0, 3.0):
        clf = LogisticRegression(C=C, max_iter=400, class_weight=None)
        clf.fit(Xm, y, sample_weight=w)
        pv = clf.predict(dv.transform(Xv))
        f1 = macro_f1(yv, pv)
        print(f"C={C}: val macro-F1 (distant labels) {f1:.3f}")
        if best is None or f1 > best[0]:
            best = (f1, C, clf)
    MODEL_PATH.parent.mkdir(exist_ok=True)
    pickle.dump({"dv": dv, "clf": best[2], "C": best[1]}, open(MODEL_PATH, "wb"))
    print("saved, C =", best[1], "val macro-F1", round(best[0], 3), "train rows", len(rows), dict(Counter(y)))


def macro_f1(y, p):
    out = []
    for t in ("Model", "Dataset", "Metric", "None"):
        tp = sum(a == t and b == t for a, b in zip(y, p))
        fp = sum(a != t and b == t for a, b in zip(y, p))
        fn = sum(a == t and b != t for a, b in zip(y, p))
        pr = tp / (tp + fp) if tp + fp else 0.0
        rc = tp / (tp + fn) if tp + fn else 0.0
        out.append(2 * pr * rc / (pr + rc) if pr + rc else 0.0)
    return float(np.mean(out))


class Typer:
    def __init__(self, path=MODEL_PATH):
        b = pickle.load(open(path, "rb"))
        self.dv, self.clf = b["dv"], b["clf"]
        self.classes = list(self.clf.classes_)

    def proba(self, text, ms):
        if not ms:
            return np.zeros((0, len(self.classes)))
        return self.clf.predict_proba(self.dv.transform(vec([N.features(text, m) for m in ms])))


def report(y, p, title):
    print(f"--- {title}")
    for t in ("Model", "Dataset", "Metric", "None"):
        tp = sum(a == t and b == t for a, b in zip(y, p))
        fp = sum(a != t and b == t for a, b in zip(y, p))
        fn = sum(a == t and b != t for a, b in zip(y, p))
        pr = tp / (tp + fp) if tp + fp else 0.0
        rc = tp / (tp + fn) if tp + fn else 0.0
        f = 2 * pr * rc / (pr + rc) if pr + rc else 0.0
        print(f"  {t:8s} support {tp + fn:5d}  P {pr:.3f}  R {rc:.3f}  F1 {f:.3f}")
    print("  accuracy", round(float(np.mean([a == b for a, b in zip(y, p)])), 3), " macro-F1", round(macro_f1(y, p), 3))


def evaluate(split):
    ty = Typer()
    rows = load_split(split) if split != "test" else None
    if rows is not None:
        X, y = make_xy(rows)
        p = ty.clf.predict(ty.dv.transform(X))
        report(y, list(p), f"{split}: distant table labels (silver)")
    hand = hand_rows(split)
    if hand:
        X, y = make_xy(hand)
        p = ty.clf.predict(ty.dv.transform(X))
        report(y, list(p), f"{split}: names of hand-labelled facts (gold, Claude)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["train", "eval"])
    ap.add_argument("--split", default="val")
    a = ap.parse_args()
    train() if a.cmd == "train" else evaluate(a.split)


# ------------------------------------------------------------------------------------------ full tagger
class NameTagger:
    """Typer + the paper's own table vocabulary + one vote per name across the paper.
    Variants (for ablation): table (override by table vocabulary), smooth (average over same name), alpha (None scale)."""

    def __init__(self, table=True, smooth=True, alpha=1.0):
        self.ty, self.table, self.smooth, self.alpha = Typer(), table, smooth, alpha
        self.cache = {}

    def paper(self, pid, sents):
        """sents: list[str] body sentences -> {(k, s): (type, p)} with p = prob of the chosen type."""
        import build_train as BT
        key = (pid, self.table, self.smooth, self.alpha)
        if key in self.cache:
            return self.cache[key]
        doc = json.load(open(N.LP / "latex" / f"{pid}.json", encoding="utf-8"))
        vocab = BT.paper_vocab(doc)[1] if self.table else {"Model": set(), "Dataset": set(), "Metric": set()}
        allm, probs = [], []
        for k, t in enumerate(sents):
            ms = N.all_mentions(t)
            pr = self.ty.proba(t, ms)
            for m, p in zip(ms, pr):
                allm.append((k, m)); probs.append(p)
        P = np.array(probs) if probs else np.zeros((0, len(self.ty.classes)))
        ni = self.ty.classes.index("None")
        if len(P):
            P[:, ni] *= self.alpha
        if self.smooth and len(P):
            groups = {}
            for i, (_, m) in enumerate(allm):
                groups.setdefault(N.norm(m["text"]), []).append(i)
            P2 = P.copy()
            for ix in groups.values():
                P2[ix] = 0.5 * P[ix] + 0.5 * P[ix].mean(0)
            P = P2
        out = {}
        for (k, m), p in zip(allm, P):
            p = p / p.sum()
            hits = []
            typ, conf = self.ty.classes[int(p.argmax())], float(p.max())
            if self.table:
                hits = BT.match(N.norm(m["text"]), vocab)
                if hits:
                    typ, conf = Counter(hits).most_common(1)[0][0], 1.0
            pd = {c: float(pp) for c, pp in zip(self.ty.classes, p)}
            if self.table and hits:
                pd = {c: (1.0 if c == typ else 0.0) for c in self.ty.classes}
            out[(k, m["s"])] = (typ, conf, m, pd)
        self.cache[key] = out
        return out


def eval_gold(split, **kw):
    tg = NameTagger(**kw)
    gold = [json.loads(l) for l in open(D / f"gold_{split}.jsonl", encoding="utf-8")]
    sp = json.load(open(N.LP / "splits.json"))
    N.assert_not_test(set()) if split != "test" else None
    cands = [json.loads(l) for l in open(D / f"cands_{split}.jsonl", encoding="utf-8")]
    by_pid = {}
    for c in cands:
        by_pid.setdefault(c["pid"], []).append(c["text"])
    ys, ps = [], []
    for g in gold:
        res = tg.paper(g["pid"], by_pid[g["pid"]])
        k = by_pid[g["pid"]].index(g["text"])
        for t in g["triples"]:
            for key, typ in SLOT.items():
                nm = t[key]
                if not nm or nm.startswith("<") or nm not in g["text"]:
                    continue
                i = g["text"].find(nm)
                best = [v for (kk, s), v in res.items() if kk == k and v[2]["s"] < i + len(nm) and v[2]["e"] > i]
                ys.append(typ)
                ps.append(best[0][0] if best else "None")
    return ys, ps
