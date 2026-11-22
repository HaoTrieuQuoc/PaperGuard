"""Decision study for phase 1 on the cached TTG scores (phase1.py capture). Val only (Claude-checked silver labels).

Per mention, cells are ranked by the TTG score  sc = z(logit) + w . features  (platform weights), plus in phase 1 a
slot score: which fields of the cell (model, dataset, condition, variant, metric, table label) the sentence or the
previous one names, minus a conflict when the sentence names another dataset / condition of the same method.

  baseline  the platform TTG decision (top-K agree -> match; typo in the top max_rank -> flag; value elsewhere drops)
            on the mentions the platform sends to TTG.
  phase1    every result-like mention (no "setting"/"dense" filter), value first:
              * cells holding the value -> a match on the best of them by sc + lam*slot, when it is the only one, or
                it beats the others by `gap`, or it is in the TTG top K;
              * no cell holds the value -> a flag on the best typo-compatible cell when it is in the TTG top
                max_rank (as baseline) or its slot score >= theta and no other typo cell has as many slots.

Scored like score_gold (claim-to-cell, result detection) with the pipeline's other claims kept, and by simulated
misprints: a gold-linked mention's value (text) or its cell (table) changed as eval_consistency.perturb does.
"""
from __future__ import annotations

import json, pickle, random, re, sys
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "platform" / "backend" / "src"))
GOLD = ROOT / "research" / "datasets" / "LatexPDF_v1" / "gold"

from paperguard.consistency import ttg_linker as TL                 # noqa: E402
from paperguard.consistency.anchor import num_agree, _tokens        # noqa: E402
from paperguard.consistency.numbers import parse_number, typo_reason  # noqa: E402
from eval_consistency import perturb                                 # noqa: E402
from score_gold import _occ, prf                                     # noqa: E402

FEATS = ("page", "ours", "colext", "rowlex", "collex")


# ---------------------------------------------------------------- per paper prep

class Paper:
    def __init__(self, d: dict):
        self.d = d
        self.keys = d.get("keys", [])
        self.cells = d["cells"]
        self.w = np.array([float(d["weights"].get(f, 0.0)) for f in FEATS], dtype=np.float32) if self.keys else None
        self.base_tok = {k: _tokens(c["tokens"].get("base") or "") for k, c in self.cells.items()}
        self.fam = defaultdict(list)                          # (table, base) -> keys: siblings of one method
        for k in self.keys:
            self.fam[(k[0], self.cells[k]["tokens"].get("base") or f"row{k[1]}")].append(k)
        self.printed = set()
        for c in self.cells.values():
            self.printed.add(c["num"].value)
        for m in d["mentions"]:
            self.printed.add(m["num"].value)
        for m in d["mentions"]:
            if len(self.keys):
                z = m["logits"]
                sd = z.std() or 1.0
                m["sc"] = (z - z.mean()) / sd + m["feats"] @ self.w
                m["order"] = np.argsort(-m["sc"], kind="stable")
                m["rank"] = np.empty(len(z), dtype=np.int32)
                m["rank"][m["order"]] = np.arange(len(z))
                m["slot"], m["nslot"] = self.slots(m)

    def slots(self, m):
        W = m["words"] | m["words_prev"]
        tl = set(re.findall(r"(?:Table|Tab\.)\s*(\d+)", m["text"] + " " + m["prev"]))
        slot, nslot = np.zeros(len(self.keys), dtype=np.float32), np.zeros(len(self.keys), dtype=np.int32)
        for i, k in enumerate(self.keys):
            c, tk = self.cells[k], self.cells[k]["tokens"]
            named = 0
            if self.base_tok[k] and self.base_tok[k] <= W:
                named += 1
            for fld in ("dataset", "condition", "variant", "metric"):
                t = tk.get(fld) or set()
                if t and t <= W:
                    named += 1
            tab = bool(tl) and re.search(r"(\d+)", c["table_label"] or "") is not None and \
                re.search(r"(\d+)", c["table_label"]).group(1) in tl
            conflict = 0
            for fld in ("dataset", "condition"):
                mine = tk.get(fld) or set()
                if mine and mine <= W:
                    continue
                for g in self.fam[(k[0], tk.get("base") or f"row{k[1]}")]:
                    other = (self.cells[g]["tokens"].get(fld) or set()) - mine
                    if g != k and other and other <= W:
                        conflict = 1
                        break
            nslot[i] = named
            slot[i] = named + 0.5 * tab - 1.5 * conflict
        return slot, nslot


GAIN_FILTER = True
GAIN_BEFORE = re.compile(r"(?:by|gains?(?: of)?|improvements?(?: of)?|increases?(?: of)?|boosts?(?: of)?|margin of|"
                         r"drops?(?: of)?|decreases?(?: of)?|reduces?(?: \w+)? by)\s*(?:about|around|up to|over|nearly|"
                         r"approximately|~)?\s*$", re.I)
GAIN_AFTER = re.compile(r"^\s*%?\s*(?:\(?\s*(?:absolute|relative)|improvements?|gains?|increases?|higher|better|lower|"
                        r"boosts?|drops?|points?|pp|p\.p\.)", re.I)


def is_gain(m, n=None) -> bool:
    """The sentence value is a difference ("improves by 2.1", "a 3.4% gain"), not a score."""
    s, e = m["span"]
    t = m["text"]
    return bool(GAIN_BEFORE.search(t[max(0, s - 30):s]) or GAIN_AFTER.match(t[e:e + 25]) or (s > 0 and t[s - 1] == "+"))


def signed(c) -> bool:
    return bool(re.match(r"^\s*[(\[]?\s*[+\-−↑↓]", c["text"]))


def _ok_kind(p: Paper, m, k) -> bool:
    return not GAIN_FILTER or m is None or is_gain(m) == signed(p.cells[k])


def agree_mask(p: Paper, n, m=None):
    return np.array([num_agree(n, p.cells[k]["num"]) and _ok_kind(p, m, k) for k in p.keys], dtype=bool)


def typo_mask(p: Paper, n, m=None):
    out = np.zeros(len(p.keys), dtype=bool)
    for i, k in enumerate(p.keys):
        if not _ok_kind(p, m, k):
            continue
        c = p.cells[k]["num"]
        ux, cx = "x" in (n.unit or "").lower() or "×" in (n.unit or ""), "x" in (c.unit or "").lower() or "×" in (c.unit or "")
        if ux != cx:                                          # a "4.5×" speed-up is not a score
            continue
        if TL.compatible(n, c) and typo_reason(n, c, *TL.factor(n, c)):
            out[i] = True
    return out


def labeled(p: Paper, i: int) -> bool:
    c = p.cells[p.keys[i]]
    return bool((c["row_label"] or "").strip()) or any((h or "").strip() for h in c["col_header"])


def inj_cases(p: Paper, m, gk, seed):
    """[(kind, value seen in the sentence, agree mask, typo mask, indexes of the cells that hold the true value)]."""
    out = []
    rng = random.Random(seed)
    vt = m["text"][m["span"][0]:m["span"][1]]
    core = re.search(r"\d+(?:\.\d+)?", vt).group(0)
    orig = m["num"]
    pt = perturb(core, rng, p.printed)
    if pt is None:
        return out
    n2 = parse_number(vt.replace(core, pt[1], 1))
    if n2 is not None:                                   # text misprint: the sentence value changes
        hold = {i for i, k in enumerate(p.keys) if num_agree(orig, p.cells[k]["num"])}
        out.append(("text", n2, agree_mask(p, n2, m), typo_mask(p, n2, m), hold))
    k0 = gk[0]                                           # table misprint: the gold cell changes
    ctext, cnum = p.cells[k0]["text"], p.cells[k0]["num"]
    cc = re.search(r"\d+(?:\.\d+)?", ctext)
    pt2 = perturb(cc.group(0), rng, p.printed) if cc else None
    new_c = parse_number(ctext.replace(cc.group(0), pt2[1], 1)) if pt2 else None
    if new_c is not None:
        p.cells[k0]["num"] = new_c
        try:
            out.append(("table", orig, agree_mask(p, orig, m), typo_mask(p, orig, m), {p.keys.index(k0)}))
        finally:
            p.cells[k0]["num"] = cnum
    return out


# ---------------------------------------------------------------- decisions

def decide_base(p: Paper, m, n, ag, ty) -> tuple[str, int | None]:
    sc, order = m["sc"], m["order"]
    top = order[:p.d["k"]]
    for i in top:
        if ag[i]:
            return "S", int(i)
    best = sc[order[0]]
    for r, i in enumerate(top):
        if r >= p.d["max_rank"] or best - sc[i] > p.d["max_margin"]:
            continue
        if ty[i]:
            if ag.any():                                      # STRICT_ELSEWHERE: the value is printed somewhere
                return "-", None
            if not labeled(p, i):
                return "-", None
            return "C", int(i)
    return "-", None


def decide_p1(p: Paper, m, n, ag, ty, prm) -> tuple[str, int | None]:
    lam, gap, theta, topk_ok = prm["lam"], prm["gap"], prm["theta"], prm["topk_ok"]
    r_ev, r_c = prm.get("r_ev", 10 ** 6), prm.get("r_c", 10 ** 6)
    tot = m["sc"] + lam * m["slot"]
    if ag.any():
        idx = np.flatnonzero(ag)
        best = idx[np.argmax(tot[idx])]
        others = [tot[i] for i in idx if i != best]
        # evidence the cell is meant, beyond the value: TTG rank or a named field (a short value needs both)
        rank_ev, slot_ev = m["rank"][best] < r_ev, m["slot"][best] >= 1
        short = len(re.sub(r"\D", "", n.text.split("±")[0])) < prm.get("short", 0)
        evidence = (rank_ev and slot_ev) if short else (rank_ev or slot_ev)
        if not evidence:
            return "-", None
        if len(idx) == 1 or (others and tot[best] - max(others) >= gap) or (topk_ok and m["rank"][best] < p.d["k"]):
            return "S", int(best)
        return "-", None
    idx = np.flatnonzero(ty)
    if not len(idx):
        return "-", None
    best = idx[np.argmax(tot[idx])]
    base_ok = m["rank"][best] < p.d["max_rank"] and m["sc"][m["order"][0]] - m["sc"][best] <= p.d["max_margin"]
    slot_ok = m["nslot"][best] >= theta and m["slot"][best] > 0 and m["rank"][best] < r_c and \
        not any(m["nslot"][i] >= m["nslot"][best] for i in idx if i != best)
    r_u = prm.get("typo_unique_r", 0)                    # the only typo-compatible cell in the TTG top r_u
    uniq = [i for i in idx if m["rank"][i] < r_u]
    uniq_ok = len(uniq) == 1 and uniq[0] == best and m["slot"][best] >= prm.get("uniq_slot", 0)
    if (base_ok or slot_ok or uniq_ok) and labeled(p, best):
        return "C", int(best)
    return "-", None


# ---------------------------------------------------------------- data

def load(split: str, mode: str, od: Path):
    gd = GOLD / split
    cands = [json.loads(l) for l in open(gd / "candidates.jsonl", encoding="utf-8")]
    if (gd / "labels.jsonl").exists():
        labels = {json.loads(l)["mid"]: json.loads(l) for l in open(gd / "labels.jsonl", encoding="utf-8")}
    else:
        # distant labels (dev): a mention whose value is in exactly one PDF cell links to it (94% on val, silver).
        # Other mentions are left out; the fact label is unknown ("result" placeholder, fact not reported).
        labels = {c["mid"]: {"mid": c["mid"], "cells": [c["candidates"][0]["id"]], "fact": "result", "distant": True}
                  for c in cands if len(c["candidates"]) == 1 and c["candidates"][0]["id"][0] != "latex"}
        cands = [c for c in cands if c["mid"] in labels]
    papers, preds = {}, {}
    for f in sorted(od.glob("*.pkl")):
        papers[f.stem] = Paper(pickle.load(open(f, "rb")))
        pf = gd / "pred" / f"{f.stem}.json"
        preds[f.stem] = json.load(open(pf, encoding="utf-8"))["modes"][mode] if pf.exists() else []
    return labels, cands, papers, preds


def core_occ(m):
    s, e = m["span"]
    mc = re.search(r"\d*\.\d+", m["text"][s:e])
    return (mc.group(0), _occ(m["text"], mc.group(0), s)) if mc else (None, None)


def eligible(m, which: str) -> bool:
    if which == "none":
        return False
    if which == "base":
        return not m["covered"] and not m["setting"] and not m["dense"] and not m["bound_std"]
    return not m["covered"] and not m["bound_std"]


# ---------------------------------------------------------------- study

def evaluate(split, mode, od, prm, which, labels, cands, papers, preds, seed=2026, verbose=False):
    gold_by = defaultdict(dict)                               # pid -> (sent, core, occ) -> (label, cand)
    for c in cands:
        gold_by[c["pdf_id"]][(c["pdf_sentence"], c["value"], c["occurrence"])] = (labels[c["mid"]], c)
    c2c, fact, inj = Counter(), Counter(), Counter()
    clean_flags = 0
    for pid, p in papers.items():
        pr = preds.get(pid, [])
        pipe = defaultdict(list)
        for x in pr:
            pipe[(x["pdf_sentence"], x["value"], x["occurrence"])].append(x)
        dec = {}
        for mi, m in enumerate(p.d["mentions"]):
            if not p.keys or not eligible(m, which):
                continue
            if "_ag" not in m:
                m["_ag"], m["_ty"] = agree_mask(p, m["num"], m), typo_mask(p, m["num"], m)
            ag, ty = m["_ag"], m["_ty"]
            d, i = decide_base(p, m, m["num"], ag, ty) if which == "base" else decide_p1(p, m, m["num"], ag, ty, prm)
            dec[mi] = (d, i)
            clean_flags += d == "C"
        # list guard: several values of one sentence pinned to one cell by a non-match -> dropped
        per = Counter((p.d["mentions"][mi]["sent"], i) for mi, (d, i) in dec.items() if d != "-")
        for mi, (d, i) in list(dec.items()):
            if d == "C" and per[(p.d["mentions"][mi]["sent"], i)] > 1:
                dec[mi] = ("-", None)
                clean_flags -= 1
        # scoring on gold mentions
        idx_of = {}
        for mi, m in enumerate(p.d["mentions"]):
            co, oc = core_occ(m)
            if co is not None:
                idx_of[(m["sent"], co, oc)] = mi
        for key, (lab, cand) in gold_by.get(pid, {}).items():
            gold = {tuple(c) for c in lab["cells"]}
            mi = idx_of.get(key)
            here = pipe.get(key, [])
            pcell = next((tuple(x["cell"]) for x in here if x["cell"]), None)
            is_res = any(not x["setting"] and x["model"] and x["metric"] for x in here)
            if mi is not None and mi in dec and dec[mi][0] != "-":
                pcell = tuple(p.keys[dec[mi][1]])
                is_res = True
            c2c["gold"] += bool(gold)
            c2c["pred"] += pcell is not None
            c2c["tp"] += bool(gold) and pcell in gold
            g_res = lab["fact"] == "result"
            fact["gold"] += g_res
            fact["pred"] += is_res
            fact["tp"] += g_res and is_res
            # simulated misprints on gold-linked mentions reachable in this table set
            if not gold or mi is None or not p.keys or which == "none":
                continue
            m = p.d["mentions"][mi]
            gk = [k for k in p.keys if tuple(k) in gold]
            if not gk:
                continue
            if "_inj" not in m:
                m["_inj"] = inj_cases(p, m, gk, f"{seed}:{pid}:{key}")
            for kind, n2, ag, ty, target in m["_inj"]:
                d, i = decide_base(p, m, n2, ag, ty) if which == "base" else decide_p1(p, m, n2, ag, ty, prm)
                inj[kind + "_n"] += 1
                inj[kind + "_caught"] += d == "C" and i in target
    return {"c2c": prf(c2c["tp"], c2c["pred"], c2c["gold"]), "fact": prf(fact["tp"], fact["pred"], fact["gold"]),
            "clean_flags": clean_flags, "inj": dict(inj),
            "inj_recall": round((inj["text_caught"] + inj["table_caught"]) / max(1, inj["text_n"] + inj["table_n"]), 3)}


GRID = {"lam": [0.5, 1.0, 2.0], "gap": [1.0, 2.0], "theta": [2, 3, 9], "topk_ok": [True],
        "r_ev": [5, 10, 20, 10 ** 6], "r_c": [10, 20], "short": [0, 3], "typo_unique_r": [0, 10, 20], "uniq_slot": [0, 1]}


def run(split, mode, od):
    labels, cands, papers, preds = load(split, mode, od)
    print(f"{split}/{mode}: {len(papers)} papers, {sum(len(p.d['mentions']) for p in papers.values())} mentions")
    base = evaluate(split, mode, od, None, "base", labels, cands, papers, preds)
    print("pipeline as run (pred files):", json.dumps(evaluate(split, mode, od, None, "none", labels, cands, papers, preds)))
    print("baseline :", json.dumps(base))
    rows = []
    for vals in product(*GRID.values()):
        prm = dict(zip(GRID, vals))
        r = evaluate(split, mode, od, prm, "p1", labels, cands, papers, preds)
        rows.append((prm, r))
    rows.sort(key=lambda x: (-(x[1]["c2c"]["F1"] + x[1]["fact"]["F1"] + x[1]["inj_recall"]), x[1]["clean_flags"]))
    for prm, r in rows[:12]:
        print(json.dumps(prm), "| c2c", r["c2c"]["P"], r["c2c"]["R"], r["c2c"]["F1"], "| fact", r["fact"]["F1"],
              "| inj", r["inj_recall"], r["inj"], "| clean flags", r["clean_flags"])
    out = HERE / "results" / f"phase1_sim_{split}_{mode}.json"
    out.write_text(json.dumps({"baseline": base, "grid": [{"params": a, **b} for a, b in rows]}, indent=1), encoding="utf-8")
