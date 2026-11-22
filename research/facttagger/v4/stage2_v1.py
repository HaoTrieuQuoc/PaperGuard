"""Stage 2: for every result number, pick its Model / Dataset / Metric among the typed names of the same paragraph
within 2 sentences before / after (or none). Also emits value-less triples (names without a number).

  python stage2.py train      train on dev (distant: table cell with the same number whose names the window states;
                              plus dev hand labels), choose thresholds on val, save results/stage2.pkl
  python stage2.py predict --split val|test --out FILE    triples per labelled candidate sentence

Test is only read by `predict --split test` and only after the thresholds are frozen.
"""
from __future__ import annotations

import argparse, contextlib, io, json, pickle, re, sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "latex_fusion"))
import names as N  # noqa: E402
import stage1 as S1  # noqa: E402
import unified as U  # noqa: E402
from score_triples import val_key  # noqa: E402
from paperguard.consistency import anchor as AN, cell_facts as CF  # noqa: E402
from paperguard.consistency.claim_frames import sentence_values  # noqa: E402

D = N.LP / "facts_v4"
MODEL = HERE / "results" / "stage2.pkl"
WIN = 2
PRON = re.compile(r"\b(?:we|our|ours|us)\b", re.I)
SLOTS = ("Model", "Dataset", "Metric")
_TAG = None


def tagger():
    global _TAG
    if _TAG is None:
        _TAG = S1.NameTagger(table=True, smooth=True, alpha=0.25)
    return _TAG


class Paper:
    def __init__(self, pid):
        doc = json.load(open(N.LP / "latex" / f"{pid}.json", encoding="utf-8"))
        self.pid = pid
        self.sents = [s for s in U.latex_sentences(doc)]
        self.texts = [s.text for s in self.sents]
        self.tables = U.latex_tables(doc)
        self.typed = tagger().paper(pid, self.texts)        # {(k, s): (type, conf, mention)}
        self.by_k = defaultdict(list)
        for (k, s), (typ, conf, m) in self.typed.items():
            if typ != "None":
                self.by_k[k].append({"type": typ, "conf": conf, **m, "k": k})
        self.nums = {}
        for k, t in enumerate(self.texts):
            if self.sents[k].section_kind in ("references", "back"):
                continue
            vs = [(s, e, n) for s, e, n in sentence_values(t.replace("[CITE]", "      "))]
            if vs:
                self.nums[k] = vs

    def window(self, k):
        out = []
        for j in range(k - WIN, k + WIN + 1):
            if 0 <= j < len(self.sents) and self.sents[j].block == self.sents[k].block:
                out += self.by_k.get(j, [])
        return out

    def facts(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return CF.build_facts(self.tables, AN.table_records(self.tables))


def cand_feats(P: Paper, k, num, cand):
    s, e, n = num
    t = P.texts[k]
    j = cand["k"]
    d = j - k
    ty = cand["type"]
    f = {f"{ty}|dk={d}": 1, f"{ty}|conf": cand["conf"], f"{ty}|samesent={d == 0}": 1}
    if d == 0:
        gap = (cand["s"] - e) if cand["s"] >= e else (s - cand["e"])
        side = "after" if cand["s"] >= e else "before"
        f[f"{ty}|side={side}"] = 1
        f[f"{ty}|gap={min(8, int(np.log2(abs(gap) + 1)))}|{side}"] = 1
        between = t[min(e, cand['e']):max(s, cand['s'])].lower() if side == "after" else t[cand["e"]:s].lower()
        for w in re.findall(r"[a-z]+", between)[:6]:
            f[f"{ty}|btw={w}"] = 1
        f[f"{ty}|paren_between={'(' in between}"] = 1
        f[f"{ty}|comma_between={between.count(',')}"] = 1
        f[f"{ty}|semi_between={';' in between or 'while' in between or ' and ' in between}"] = 1
    else:
        f[f"{ty}|lens={min(5, len(P.texts[j]) // 60)}"] = 1
    same = [c for c in P.window(k) if c["type"] == ty]
    f[f"{ty}|n_same={min(len(same), 5)}"] = 1
    if d == 0:
        pos = sorted(same, key=lambda c: abs(c["s"] - s))
        f[f"{ty}|rank={min([i for i, c in enumerate(pos) if c is cand], default=9)}"] = 1
    else:
        near = sorted([c for c in same if c["k"] == j], key=lambda c: c["s"])
        f[f"{ty}|rank_in_sent={min([i for i, c in enumerate(near) if c is cand], default=9)}"] = 1
        f[f"{ty}|other_in_own_sent={len(near) > 1}"] = 1
    f[f"{ty}|numsame_in_sent_of_cand={len(P.nums.get(j, []))}"] = 1
    f[f"{ty}|sec={P.sents[k].section_kind}"] = 1
    f[f"{ty}|ours_sent={bool(PRON.search(t))}"] = 1
    return f


def best_cells(P: Paper, facts, k, num):
    """table cells holding this number, scored by how many of their names the window states."""
    key = val_key(num[2].text)
    win = P.window(k)
    names = {c["type"]: set() for c in win}
    for c in win:
        names.setdefault(c["type"], set()).add(N.norm(c["text"]))
    out = []
    for f in facts.values():
        if val_key(f.value_text) != key:
            continue
        sc, hit = 0, {}
        for slot, name in (("Model", f.model), ("Dataset", f.dataset), ("Metric", f.metric)):
            nm = N.norm(name) if name else ""
            ok = bool(nm) and any(nm == x or (len(x) >= 4 and (nm.startswith(x) or x.startswith(nm))) for x in names.get(slot, ()))
            if ok:
                sc += 1
                hit[slot] = nm
        out.append((sc, hit, f))
    out.sort(key=lambda x: -x[0])
    return out


def distant_examples(P: Paper):
    facts = P.facts()
    ex = []
    for k, nums in P.nums.items():
        for num in nums:
            cells = best_cells(P, facts, k, num)
            if not cells or cells[0][0] < 2 or "Model" not in cells[0][1]:
                continue
            if len(cells) > 1 and cells[1][0] == cells[0][0] and cells[1][1] != cells[0][1]:
                continue                                    # ambiguous: skip
            hit = cells[0][1]
            for c in P.window(k):
                cn = N.norm(c["text"])
                hv = hit.get(c["type"])
                lab = int(bool(hv) and (cn == hv or (len(cn) >= 4 and (hv.startswith(cn) or cn.startswith(hv)))))
                ex.append((cand_feats(P, k, num, c), lab, "distant"))
    return ex


def hand_examples(P: Paper, split):
    gold = [json.loads(l) for l in open(D / f"gold_{split}.jsonl", encoding="utf-8") if json.loads(l)["pid"] == P.pid]
    ex = []
    for g in gold:
        if g["text"] not in P.texts:
            continue
        k = P.texts.index(g["text"])
        for num in P.nums.get(k, []):
            trip = [t for t in g["triples"] if t["value"] and val_key(t["value"]) == val_key(num[2].text)]
            win = P.window(k)
            for c in win:
                lab = 0
                for t in trip:
                    nm = t[c["type"].lower()]
                    if nm and not nm.startswith("<") and N.norm(nm) and (N.norm(nm) in N.norm(c["text"]) or N.norm(c["text"]) in N.norm(nm)) and len(N.norm(c["text"])) >= 2:
                        lab = 1
                ex.append((cand_feats(P, k, num, c), lab, "hand"))
    return ex


def train():
    sp = json.load(open(N.LP / "splits.json"))
    N.assert_not_test(sp["dev"] + sp["val"])
    X, y, w = [], [], []
    for pid in sp["dev"]:
        try:
            P = Paper(pid)
            ex = distant_examples(P)
        except Exception as e:                      # noqa: BLE001
            print(pid, "ERR", repr(e)[:80]); continue
        for f, l, src in ex:
            X.append(f); y.append(l); w.append(1.0)
    gold_dev = {json.loads(l)["pid"] for l in open(D / "gold_dev.jsonl", encoding="utf-8")}
    for pid in gold_dev:
        P = Paper(pid)
        for f, l, src in hand_examples(P, "dev") * 3:
            X.append(f); y.append(l); w.append(3.0)
    print("train examples", len(y), "positives", int(sum(y)))
    dv = DictVectorizer()
    Xm = dv.fit_transform(X)
    clf = LogisticRegression(C=1.0, max_iter=500)
    clf.fit(Xm, y, sample_weight=w)
    MODEL.parent.mkdir(exist_ok=True)
    pickle.dump({"dv": dv, "clf": clf, "thr": {"Model": 0.5, "Dataset": 0.5, "Metric": 0.5}, "null_thr": 0.5}, open(MODEL, "wb"))
    # number gate: is this number a reported result? positives = distant cell matches + hand facts (dev), negatives = dev hand
    # sentences' numbers without a gold triple (dev only)
    lk = Linker()
    GX, GY, GW = [], [], []
    gold = {json.loads(l)["text"]: json.loads(l) for l in open(D / "gold_dev.jsonl", encoding="utf-8")}
    cd = [json.loads(l) for l in open(D / "cands_dev.jsonl", encoding="utf-8")]
    papers = {}
    for c in cd:
        P = papers.setdefault(c["pid"], Paper(c["pid"]))
        if c["text"] not in P.texts:
            continue
        k = P.texts.index(c["text"])
        keys = {val_key(t["value"]) for t in gold.get(c["text"], {"triples": []})["triples"] if t["value"]}
        for num in P.nums.get(k, []):
            row = lk.gate_row(P, k, num)
            if row is None:
                continue
            GX.append(row); GY.append(int(val_key(num[2].text) in keys)); GW.append(2.0)
    for pid in sp["dev"]:
        P = papers.get(pid) or Paper(pid)
        facts = P.facts()
        for k, nums in P.nums.items():
            for num in nums:
                cells = best_cells(P, facts, k, num)
                if cells and cells[0][0] >= 2 and "Model" in cells[0][1]:
                    row = lk.gate_row(P, k, num)
                    if row is not None:
                        GX.append(row); GY.append(1); GW.append(0.5)
    gdv = DictVectorizer()
    gate = LogisticRegression(C=1.0, max_iter=500)
    gate.fit(gdv.fit_transform(GX), GY, sample_weight=GW)
    print("gate rows", len(GY), "positives", sum(GY))
    pickle.dump({"dv": dv, "clf": clf, "gdv": gdv, "gate": gate, "gate_thr": 0.5,
                 "thr": {"Model": 0.5, "Dataset": 0.5, "Metric": 0.5}, "null_thr": 0.5}, open(MODEL, "wb"))
    print("saved", MODEL)


def gate_feats(P: Paper, k, num, pick, pmax):
    s, e, n = num
    t = P.texts[k]
    f = {"unit=" + (n.unit or "none"): 1, "dec=%d" % min(n.decimals, 4): 1, "sec=" + P.sents[k].section_kind: 1,
         "nnum=%d" % min(len(P.nums.get(k, [])), 6): 1, "nslots=%d" % len(pick): 1,
         "pm=%.1f" % pmax.get("Model", 0): 1, "pd=%.1f" % pmax.get("Dataset", 0): 1, "pme=%.1f" % pmax.get("Metric", 0): 1,
         "ours=%d" % bool(PRON.search(t)): 1}
    for slot in SLOTS:
        f[f"has_{slot}={slot in pick}"] = 1
    left = re.findall(r"[a-z]+", t[max(0, s - 50):s].lower())[-4:]
    right = re.findall(r"[a-z]+", t[e:e + 50].lower())[:4]
    for i, w in enumerate(reversed(left), 1):
        f[f"L{i}={w}"] = 1
    for i, w in enumerate(right, 1):
        f[f"R{i}={w}"] = 1
    if re.match(r"\s*(?:%|points?|pp|dB|ms|M)", t[e:e + 6]):
        f["unit_after"] = 1
    if re.search(r"(?:\+|-|−|by|of|gain|improv\w*|boost\w*|increase\w*|drop\w*|decreas\w*)\s*$", t[max(0, s - 18):s].lower()):
        f["delta_before"] = 1
    return f


class Linker:
    def __init__(self, thr=None, null_thr=None, gate_thr=None):
        b = pickle.load(open(MODEL, "rb"))
        self.dv, self.clf = b["dv"], b["clf"]
        self.gdv, self.gate = b.get("gdv"), b.get("gate")
        self.gate_thr = gate_thr if gate_thr is not None else b.get("gate_thr", 0.5)
        self.thr = thr or b["thr"]
        self.null_thr = null_thr if null_thr is not None else b["null_thr"]

    def gate_row(self, P: Paper, k, num):
        win = P.window(k)
        feats = [cand_feats(P, k, num, c) for c in win]
        if not feats:
            return None
        pr = self.clf.predict_proba(self.dv.transform(feats))[:, 1]
        pick, pmax = {}, {}
        for slot in SLOTS:
            cs = [(p, c) for p, c in zip(pr, win) if c["type"] == slot]
            if cs:
                p, c = max(cs, key=lambda x: x[0])
                pmax[slot] = float(p)
                if p >= 0.5:
                    pick[slot] = c
        return gate_feats(P, k, num, pick, pmax)

    def predict(self, P: Paper, k):
        """triples of sentence k: valued ones per number, value-less ones from names without a linked number."""
        out, used = [], set()
        for num in P.nums.get(k, []):
            win = P.window(k)
            feats = [cand_feats(P, k, num, c) for c in win]
            pr = self.clf.predict_proba(self.dv.transform(feats))[:, 1] if feats else []
            pick = {}
            for slot in SLOTS:
                cs = [(p, c) for p, c in zip(pr, win) if c["type"] == slot]
                if cs:
                    p, c = max(cs, key=lambda x: x[0])
                    if p >= self.thr[slot]:
                        pick[slot] = c
            ours = bool(PRON.search(P.texts[k]))
            if "Model" not in pick and ours:
                pick["Model"] = {"text": "<OURS>", "ours": True}
            if not pick:
                continue                                    # no name linked: not a fact
            if self.gate is not None:
                pmax = {sl: float(max([p for p, c in zip(pr, win) if c["type"] == sl], default=0)) for sl in SLOTS}
                if self.gate.predict_proba(self.gdv.transform([gate_feats(P, k, num, pick, pmax)]))[0, 1] < self.gate_thr:
                    continue
            for c in pick.values():
                used.add((c.get("k"), c.get("s")))
            out.append({"model": pick.get("Model", {}).get("text"), "dataset": pick.get("Dataset", {}).get("text"),
                        "metric": pick.get("Metric", {}).get("text"), "value": num[2].text,
                        "ours": pick.get("Model", {}).get("ours", False)})
        # value-less: the sentence names a model and (dataset or metric) and no number was linked to them
        if self.null_thr < 1.0:
            own = [c for c in P.by_k.get(k, []) if (c["k"], c["s"]) not in used and c["conf"] >= self.null_thr]
            mod = [c for c in own if c["type"] == "Model"]
            oth = [c for c in own if c["type"] in ("Dataset", "Metric")]
            if mod and oth and not P.nums.get(k):
                ds = next((c for c in oth if c["type"] == "Dataset"), None)
                me = next((c for c in oth if c["type"] == "Metric"), None)
                out.append({"model": mod[0]["text"], "dataset": ds["text"] if ds else None,
                            "metric": me["text"] if me else None, "value": None, "ours": False})
        return out


def predict(split, out_path, thr=None, null_thr=None, gate_thr=None):
    if split == "test":
        print("TEST benchmark run (frozen thresholds)")
    lk = Linker(thr, null_thr, gate_thr)
    cands = [json.loads(l) for l in open(D / f"cands_{split}.jsonl", encoding="utf-8")]
    papers = {}
    with open(out_path, "w", encoding="utf-8") as f:
        for c in cands:
            if c["pid"] not in papers:
                papers[c["pid"]] = Paper(c["pid"])
            P = papers[c["pid"]]
            k = P.texts.index(c["text"]) if c["text"] in P.texts else None
            tr = lk.predict(P, k) if k is not None else []
            f.write(json.dumps({"text": c["text"], "triples": tr}, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["train", "predict"])
    ap.add_argument("--split", default="val")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    if a.cmd == "train":
        train()
    else:
        predict(a.split, a.out or str(HERE / "results" / f"pred_{a.split}.jsonl"))
