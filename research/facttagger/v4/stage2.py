"""Stage 2 (v2): for every result number, pick its Model / Dataset / Metric among the names of the same paragraph
within 2 sentences before / after (or none). Also emits value-less triples (names without a number).

v2 over v1: every name-like mention is a candidate for every slot (its stage-1 probability is a feature, so a name the
typer called None can still be recovered); table-cell evidence (cells that hold the same number name the model /
dataset / metric) is a feature, with feature dropout in training; order / number-between features for sentences with
several names and numbers; the paper's own method name replaces the bare "<OURS>" fallback.

  python stage2.py train
  python stage2.py predict --split val|test --out FILE

Train = dev only (distant table labels + dev hand labels). Test is read only by `predict --split test`.
"""
from __future__ import annotations

import argparse, contextlib, io, json, pickle, random, re, sys
from collections import Counter, defaultdict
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
        self.sents = list(U.latex_sentences(doc))
        self.texts = [s.text for s in self.sents]
        self.tables = U.latex_tables(doc)
        self.typed = tagger().paper(pid, self.texts)        # {(k, s): (type, conf, mention, {class: prob})}
        self.by_k = defaultdict(list)                       # typed (non-None) mentions
        self.all_k = defaultdict(list)                      # every name-like mention with class probabilities
        for (k, s), (typ, conf, m, pd) in self.typed.items():
            c = {"type": typ, "conf": conf, **m, "k": k, "p": pd}
            self.all_k[k].append(c)
            if typ != "None":
                self.by_k[k].append(c)
        for k in self.all_k:
            self.all_k[k].sort(key=lambda c: c["s"])
        front = [c for k, cs in self.by_k.items() if self.sents[k].section_kind in ("abstract", "introduction", "front")
                 for c in cs if c["type"] == "Model"]
        cnt = Counter(N.norm(c["text"]) for c in front)
        self.own = None
        if cnt:
            top, n = cnt.most_common(1)[0]
            if n >= 2:
                self.own = next(c["text"] for c in front if N.norm(c["text"]) == top)
        self._facts = None
        self._cells = {}
        self.nums = {}
        for k, t in enumerate(self.texts):
            if self.sents[k].section_kind in ("references", "back"):
                continue
            vs = [(s, e, n) for s, e, n in sentence_values(t.replace("[CITE]", "      "))]
            if vs:
                self.nums[k] = vs

    def window(self, k, slot=None):
        """mentions of the same paragraph within +-WIN sentences; for a slot: typed so or p(slot) >= 0.03."""
        out = []
        for j in range(k - WIN, k + WIN + 1):
            if 0 <= j < len(self.sents) and self.sents[j].block == self.sents[k].block:
                out += self.all_k.get(j, [])
        if slot:
            out = [c for c in out if c["type"] == slot or c["p"].get(slot, 0) >= 0.03]
        return out

    def facts(self):
        if self._facts is None:
            with contextlib.redirect_stdout(io.StringIO()):
                self._facts = CF.build_facts(self.tables, AN.table_records(self.tables))
        return self._facts

    def tbl(self, num):
        """names of the table cells that hold this number: ({slot: set(norm)}, number of cells)."""
        key = val_key(num[2].text)
        if key not in self._cells:
            sets, n = {sl: set() for sl in SLOTS}, 0
            for f in self.facts().values():
                if val_key(f.value_text) == key:
                    n += 1
                    for sl, nm in (("Model", f.model), ("Dataset", f.dataset), ("Metric", f.metric)):
                        if nm:
                            sets[sl].add(N.norm(nm))
            self._cells[key] = (sets, n)
        return self._cells[key]


def _match(cn, names):
    return any(cn == x or (len(cn) >= 4 and len(x) >= 4 and (x.startswith(cn) or cn.startswith(x))) for x in names)


def cand_feats(P: Paper, k, num, cand, slot, use_tbl=True):
    s, e, n = num
    t = P.texts[k]
    j = cand["k"]
    d = j - k
    ty = slot
    pz = cand["p"].get(slot, 0.0)
    f = {f"{ty}|dk={d}": 1, f"{ty}|p={int(pz * 10)}": 1, f"{ty}|pval": pz, f"{ty}|typed={cand['type'] == slot}": 1,
         f"{ty}|samesent={d == 0}": 1}
    cn = N.norm(cand["text"])
    if use_tbl:
        sets, ncell = P.tbl(num)
        if ncell:
            hit = _match(cn, sets[slot])
            f[f"{ty}|tbl_hit={hit}"] = 1
            f[f"{ty}|tbl_hit_n={hit}|{min(ncell, 3)}"] = 1
            other = [x for x in SLOTS if x != slot and any(_match(N.norm(c["text"]), sets[x]) for c in P.window(k))]
            f[f"{ty}|tbl_other_slots={len(other)}"] = 1
        else:
            f[f"{ty}|tbl_none"] = 1
    if d == 0:
        gap = (cand["s"] - e) if cand["s"] >= e else (s - cand["e"])
        side = "after" if cand["s"] >= e else "before"
        f[f"{ty}|side={side}"] = 1
        f[f"{ty}|gap={min(8, int(np.log2(abs(gap) + 1)))}|{side}"] = 1
        lo, hi = (e, cand["s"]) if side == "after" else (cand["e"], s)
        between = t[lo:hi].lower()
        for w in re.findall(r"[a-z]+", between)[:6]:
            f[f"{ty}|btw={w}"] = 1
        f[f"{ty}|paren_between={'(' in between}"] = 1
        f[f"{ty}|comma_between={between.count(',')}"] = 1
        f[f"{ty}|semi_between={';' in between or 'while' in between or ' and ' in between}"] = 1
        nb = sum(1 for (a, b, _) in P.nums.get(k, []) if lo <= a and b <= hi and (a, b) != (s, e))
        f[f"{ty}|nums_between={min(nb, 3)}"] = 1
        same_s = [c for c in P.window(k, slot) if c["k"] == k]
        order = sorted(same_s, key=lambda c: c["s"])
        nums = sorted(P.nums.get(k, []), key=lambda x: x[0])
        ci = [i for i, c in enumerate(order) if c is cand]
        ni = [i for i, x in enumerate(nums) if x[0] == s]
        if ci and ni:
            f[f"{ty}|order_eq={ci[0] == ni[0]}|{min(len(order), 4)}|{min(len(nums), 4)}"] = 1
            f[f"{ty}|order_d={max(-3, min(3, ci[0] - ni[0]))}"] = 1
        near = sorted(same_s, key=lambda c: min(abs(c["s"] - e), abs(s - c["e"])))
        f[f"{ty}|near_rank={min([i for i, c in enumerate(near) if c is cand], default=9)}"] = 1
    else:
        f[f"{ty}|lens={min(5, len(P.texts[j]) // 60)}"] = 1
        near = sorted([c for c in P.window(k, slot) if c["k"] == j], key=lambda c: c["s"])
        f[f"{ty}|rank_in_sent={min([i for i, c in enumerate(near) if c is cand], default=9)}"] = 1
        f[f"{ty}|other_in_own_sent={len(near) > 1}"] = 1
    f[f"{ty}|n_same={min(len(P.window(k, slot)), 6)}"] = 1
    f[f"{ty}|numsame_in_sent_of_cand={len(P.nums.get(j, []))}"] = 1
    f[f"{ty}|sec={P.sents[k].section_kind}"] = 1
    f[f"{ty}|ours_sent={bool(PRON.search(t))}"] = 1
    f[f"{ty}|is_own={bool(P.own) and N.norm(P.own) == cn}"] = 1
    return f


def best_cells(P: Paper, facts, k, num):
    """table cells holding this number, scored by how many of their names the (typed) window states."""
    key = val_key(num[2].text)
    names = {sl: set() for sl in SLOTS}
    for c in P.window(k):
        if c["type"] in names:
            names[c["type"]].add(N.norm(c["text"]))
    out = []
    for f in facts.values():
        if val_key(f.value_text) != key:
            continue
        sc, hit = 0, {}
        for slot, name in (("Model", f.model), ("Dataset", f.dataset), ("Metric", f.metric)):
            nm = N.norm(name) if name else ""
            if nm and any(nm == x or (len(x) >= 4 and (nm.startswith(x) or x.startswith(nm))) for x in names[slot]):
                sc += 1
                hit[slot] = nm
        out.append((sc, hit, f))
    out.sort(key=lambda x: -x[0])
    return out


def distant_examples(P: Paper, rng):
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
            use = rng.random() < 0.5                         # table-feature dropout: also learn the text cues alone
            for slot in SLOTS:
                hv = hit.get(slot)
                for c in P.window(k, slot):
                    cn = N.norm(c["text"])
                    lab = int(bool(hv) and (cn == hv or (len(cn) >= 4 and (hv.startswith(cn) or cn.startswith(hv)))))
                    ex.append((cand_feats(P, k, num, c, slot, use), lab, "distant"))
    return ex


def hand_examples(P: Paper, split):
    gold = [g for g in (json.loads(l) for l in open(D / f"gold_{split}.jsonl", encoding="utf-8")) if g["pid"] == P.pid]
    ex = []
    for g in gold:
        if g["text"] not in P.texts:
            continue
        k = P.texts.index(g["text"])
        for num in P.nums.get(k, []):
            trip = [t for t in g["triples"] if t["value"] and val_key(t["value"]) == val_key(num[2].text)]
            for slot in SLOTS:
                for c in P.window(k, slot):
                    lab = 0
                    for t in trip:
                        nm = t[slot.lower()]
                        if nm and not nm.startswith("<") and N.norm(nm) and len(N.norm(c["text"])) >= 2 and \
                                (N.norm(nm) in N.norm(c["text"]) or N.norm(c["text"]) in N.norm(nm)):
                            lab = 1
                    ex.append((cand_feats(P, k, num, c, slot), lab, "hand"))
    return ex


def gate_feats(P: Paper, k, num, pick, pmax):
    s, e, n = num
    t = P.texts[k]
    f = {"unit=" + (n.unit or "none"): 1, "dec=%d" % min(n.decimals, 4): 1, "sec=" + P.sents[k].section_kind: 1,
         "nnum=%d" % min(len(P.nums.get(k, [])), 6): 1, "nslots=%d" % len(pick): 1,
         "pm=%.1f" % pmax.get("Model", 0): 1, "pd=%.1f" % pmax.get("Dataset", 0): 1, "pme=%.1f" % pmax.get("Metric", 0): 1,
         "ours=%d" % bool(PRON.search(t)): 1, "ncell=%d" % min(P.tbl(num)[1], 3): 1}
    for slot in SLOTS:
        f[f"has_{slot}={slot in pick}"] = 1
    left = re.findall(r"[a-z]+", t[max(0, s - 50):s].lower())[-4:]
    right = re.findall(r"[a-z]+", t[e:e + 50].lower())[:4]
    for i, w in enumerate(reversed(left), 1):
        f[f"L{i}={w}"] = 1
    for i, w in enumerate(right, 1):
        f[f"R{i}={w}"] = 1
    if re.match(r"\s*(?:%|points?|pp|dB|ms|M\b)", t[e:e + 6]):
        f["unit_after"] = 1
    if re.search(r"(?:\+|-|−|by|of|gain|improv\w*|boost\w*|increase\w*|drop\w*|decreas\w*)\s*$", t[max(0, s - 18):s].lower()):
        f["delta_before"] = 1
    return f


def train():
    sp = json.load(open(N.LP / "splits.json"))
    N.assert_not_test(sp["dev"] + sp["val"])
    rng = random.Random(7)
    X, y, w = [], [], []
    for pid in sp["dev"]:
        try:
            P = Paper(pid)
            ex = distant_examples(P, rng)
        except Exception as e:                      # noqa: BLE001
            print(pid, "ERR", repr(e)[:80]); continue
        for f, l, src in ex:
            X.append(f); y.append(l); w.append(1.0)
    for part in ("dev", "devb", "devc"):
        for pid in {json.loads(l)["pid"] for l in open(D / f"gold_{part}.jsonl", encoding="utf-8")}:
            P = Paper(pid)
            for f, l, src in hand_examples(P, part) * 3:
                X.append(f); y.append(l); w.append(3.0)
    print("train examples", len(y), "positives", int(sum(y)))
    dv = DictVectorizer()
    clf = LogisticRegression(C=1.0, max_iter=800)
    clf.fit(dv.fit_transform(X), y, sample_weight=w)
    MODEL.parent.mkdir(exist_ok=True)
    pickle.dump({"dv": dv, "clf": clf, "thr": {s: 0.5 for s in SLOTS}, "null_thr": 0.9}, open(MODEL, "wb"))
    lk = Linker()
    GX, GY, GW = [], [], []
    gold = {}
    cd = []
    for part in ("dev", "devb", "devc"):
        for l in open(D / f"gold_{part}.jsonl", encoding="utf-8"):
            g = json.loads(l); gold[g["text"]] = g
        cd += [json.loads(l) for l in open(D / f"cands_{part}.jsonl", encoding="utf-8")]
    papers = {}
    for c in cd:
        P = papers.setdefault(c["pid"], Paper(c["pid"]))
        if c["text"] not in P.texts:
            continue
        k = P.texts.index(c["text"])
        keys = {val_key(t["value"]) for t in gold.get(c["text"], {"triples": []})["triples"] if t["value"]}
        for num in P.nums.get(k, []):
            row = lk.gate_row(P, k, num)
            if row is not None:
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
                 "thr": {s: 0.5 for s in SLOTS}, "null_thr": 0.9}, open(MODEL, "wb"))
    print("saved", MODEL)


class Linker:
    def __init__(self, thr=None, null_thr=None, gate_thr=None, model_path=None):
        b = pickle.load(open(model_path or MODEL, "rb"))
        self.dv, self.clf = b["dv"], b["clf"]
        self.gdv, self.gate = b.get("gdv"), b.get("gate")
        self.gate_thr = gate_thr if gate_thr is not None else b.get("gate_thr", 0.5)
        self.thr = thr or b["thr"]
        self.null_thr = null_thr if null_thr is not None else b["null_thr"]

    def slot_probs(self, P: Paper, k, num):
        """{slot: [(prob, candidate)]} over the window."""
        out = {}
        for slot in SLOTS:
            cs = P.window(k, slot)
            if not cs:
                out[slot] = []
                continue
            pr = self.clf.predict_proba(self.dv.transform([cand_feats(P, k, num, c, slot) for c in cs]))[:, 1]
            out[slot] = list(zip(pr, cs))
        return out

    def pick(self, P: Paper, k, num, thr):
        sp = self.slot_probs(P, k, num)
        pick, pmax, used = {}, {}, set()
        # one mention fills at most one slot: assign slots in order of their best probability
        order = sorted(((max([p for p, _ in v], default=0), s) for s, v in sp.items()), reverse=True)
        for _, slot in order:
            cs = [(p, c) for p, c in sp[slot] if (c["k"], c["s"]) not in used]
            if not cs:
                pmax[slot] = 0.0
                continue
            p, c = max(cs, key=lambda x: x[0])
            pmax[slot] = float(p)
            if p >= thr[slot]:
                pick[slot] = c
                used.add((c["k"], c["s"]))
        return pick, pmax

    def gate_row(self, P: Paper, k, num):
        if not P.window(k):
            return None
        pick, pmax = self.pick(P, k, num, {s: 0.5 for s in SLOTS})
        return gate_feats(P, k, num, pick, pmax)

    def predict(self, P: Paper, k):
        """triples of sentence k: valued ones per number, value-less ones from names without a linked number."""
        out, used = [], set()
        for num in P.nums.get(k, []):
            pick, pmax = self.pick(P, k, num, self.thr)
            ours = bool(PRON.search(P.texts[k]))
            if "Model" not in pick and ours:
                pick["Model"] = {"text": P.own or "<OURS>", "ours": True}
            if not pick:
                continue                                    # no name linked: not a fact
            if self.gate is not None and P.window(k):
                if self.gate.predict_proba(self.gdv.transform([gate_feats(P, k, num, pick, pmax)]))[0, 1] < self.gate_thr:
                    continue
            for c in pick.values():
                used.add((c.get("k"), c.get("s")))
            out.append({"model": pick.get("Model", {}).get("text"), "dataset": pick.get("Dataset", {}).get("text"),
                        "metric": pick.get("Metric", {}).get("text"), "value": num[2].text,
                        "ours": pick.get("Model", {}).get("ours", False)})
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
