"""Metrics (agreement with the reference labels) + paper-level bootstrap confidence intervals."""
import random
from collections import defaultdict

import numpy as np

from .text_utils import ENT_TYPES, HEAD_TYPES, CORE_RELS, ROLES


def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return {"p": round(p, 4), "r": round(r, 4), "f1": round(f, 4), "tp": tp, "fp": fp, "fn": fn}


def bootstrap_f1(per_paper, n=1000, seed=0):
    """per_paper: list of (tp, fp, fn). 95% CI of micro F1 by resampling papers."""
    if not per_paper or n <= 0:
        return None
    rng = random.Random(seed)
    arr = np.array(per_paper, dtype=float)
    vals = []
    for _ in range(n):
        idx = [rng.randrange(len(arr)) for _ in range(len(arr))]
        tp, fp, fn = arr[idx].sum(0)
        p = tp / (tp + fp) if tp + fp else 0.0
        r = tp / (tp + fn) if tp + fn else 0.0
        vals.append(2 * p * r / (p + r) if p + r else 0.0)
    return [round(float(np.percentile(vals, 2.5)), 4), round(float(np.percentile(vals, 97.5)), 4)]


class Counter3:
    def __init__(self):
        self.c = defaultdict(lambda: [0, 0, 0])
        self.per_paper = defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))

    def add(self, pid, key, pred, gold):
        tp = len(pred & gold)
        for k, v in ((key, None), ("_micro", None)):
            self.c[k][0] += tp
            self.c[k][1] += len(pred - gold)
            self.c[k][2] += len(gold - pred)
            self.per_paper[k][pid][0] += tp
            self.per_paper[k][pid][1] += len(pred - gold)
            self.per_paper[k][pid][2] += len(gold - pred)

    def report(self, n_boot=1000):
        out = {k: prf(*v) for k, v in self.c.items()}
        for k in out:
            out[k]["ci95"] = bootstrap_f1(list(self.per_paper[k].values()), n_boot)
            out[k]["n_papers"] = len(self.per_paper[k])
        if "_micro" in out:
            out["_micro"]["per_paper_f1"] = {pid: prf(*v)["f1"] for pid, v in self.per_paper["_micro"].items()}
        return out


# ---------------------------------------------------------------- NER
def ner_sets(entities, types=ENT_TYPES):
    d = defaultdict(set)
    for e in entities:
        if e["type"] in types:
            d[e["type"]].add((e["start"], e["end"]))
    return d


def eval_ner_paper(cnt, pid, pred_ents, gold_ents, cnt_partial=None):
    P, G = ner_sets(pred_ents), ner_sets(gold_ents)
    for t in ENT_TYPES:
        cnt.add(pid, t, P[t], G[t])
    if cnt_partial is not None:     # word-level overlap (lenient)
        for t in ENT_TYPES:
            pw = {(w, t) for s, e in P[t] for w in range(s, e)}
            gw = {(w, t) for s, e in G[t] for w in range(s, e)}
            cnt_partial.add(pid, t, pw, gw)


# ---------------------------------------------------------------- RE
def gold_relations(paper):
    return {(r["head"], r["tail"], r["type"]) for r in paper["relations"] if r["re"]}


def pred_relations(links, which="re"):
    out = set()
    for vid, lk in links.items():
        for t in HEAD_TYPES:
            h = lk[which][t][0]
            if h is not None:
                out.add((h, vid, CORE_RELS[t]))
    return out


def eval_re_paper(cnt, pid, pred, gold, id_map=None):
    """id_map maps predicted entity ids -> gold entity ids (end-to-end setting)."""
    if id_map is not None:
        pred = {(id_map.get(h, "?" + h), id_map.get(t, "?" + t), ty) for h, t, ty in pred}
    for t in HEAD_TYPES:
        rt = CORE_RELS[t]
        cnt.add(pid, rt, {x for x in pred if x[2] == rt}, {x for x in gold if x[2] == rt})


# ---------------------------------------------------------------- FACT
def gold_facts(paper):
    out = set()
    for vid, f in paper["facts"].items():
        if f["status"] in ("complete", "complete_inherited"):
            s = f["slots"]
            if all(s[t]["entity_id"] for t in ("MODEL", "DATASET", "METRIC")):
                out.add((vid, s["MODEL"]["entity_id"], s["DATASET"]["entity_id"], s["METRIC"]["entity_id"]))
    return out


def pred_facts(facts, id_map=None, accepted_only=False):
    out = set()
    for f in facts:
        if not f["status"].startswith("complete"):
            continue
        if accepted_only and f["needs_review"]:
            continue
        s = f["slots"]
        tup = (f["value_id"], s["MODEL"]["entity_id"], s["DATASET"]["entity_id"], s["METRIC"]["entity_id"])
        if id_map is not None:
            tup = tuple(id_map.get(x, "?" + x) for x in tup)
        out.add(tup)
    return out


def eval_fact_paper(cnt, pid, pred, gold, key="fact_exact"):
    cnt.add(pid, key, pred, gold)


def role_and_slot_stats(paper, links, acc):
    """Value-role accuracy and per-slot accuracy (FACT head) on gold VALUEs."""
    for vid, f in paper["facts"].items():
        if vid not in links:
            continue
        lk = links[vid]
        if f["role"] in ROLES:
            pr = ROLES[int(np.argmax(lk["role"]))]
            acc["role_pairs"].append((f["role"], pr))
        for t in HEAD_TYPES:
            s = f["slots"][t]
            if not s["known"]:
                continue
            acc[f"slot_{t}"].append(int(s["entity_id"] == lk["fact"][t][0]))


def summarize_role(pairs):
    if not pairs:
        return {}
    labels_all = [r for r in ROLES if any(a == r or b == r for a, b in pairs)]
    conf = [[sum(a == g and b == p for a, b in pairs) for p in labels_all] for g in labels_all]
    labels = sorted({a for a, _ in pairs} | {b for _, b in pairs})
    acc = sum(a == b for a, b in pairs) / len(pairs)
    f1s = []
    for l in labels:
        tp = sum(a == l and b == l for a, b in pairs)
        fp = sum(a != l and b == l for a, b in pairs)
        fn = sum(a == l and b != l for a, b in pairs)
        f1s.append(prf(tp, fp, fn)["f1"])
    return {"accuracy": round(acc, 4), "macro_f1": round(float(np.mean(f1s)), 4), "n": len(pairs),
            "labels": labels_all, "confusion": conf}


def id_map_by_span(pred_ents, gold_ents):
    g = {(e["start"], e["end"], e["type"]): e["id"] for e in gold_ents}
    return {e["id"]: g[(e["start"], e["end"], e["type"])] for e in pred_ents if (e["start"], e["end"], e["type"]) in g}
