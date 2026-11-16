"""Component scores of a FactTagger run against the hand labels (labels/hand.jsonl, 15 gold papers, 1177 values).

  python eval_components.py <pred_dir> [<pred_dir> ...]      pred_dir/<pid>/<pid>/{ner,re,fact}/<pid>_*.json

Per hand-labelled text value:
  VALUE   the NER tagged the value's words as a VALUE entity
  ROLE    the fact's role equals the hand role (absolute_result / relative_change / hyperparameter / ...)
  NER[T]  for a hand slot T (MODEL / DATASET / METRIC / SPLIT): some entity of type T covers the slot's words
  RE[T]   the fact's slot T points at an entity covering the hand slot's words
          (also given NER: only where NER found the slot and the value)
  NULL[T] hand says no T in the sentence; the fact still fills T (a spurious slot)
  FACT    a hand absolute_result whose MODEL, DATASET, METRIC (those the hand gives) are all right
"""
import collections
import glob
import json
import os
import sys

HAND = os.path.join(os.path.dirname(os.path.abspath(__file__)), "labels", "hand.jsonl")
SLOTS = ["MODEL", "DATASET", "METRIC", "SPLIT"]


def keys(x):
    return {(int(p), int(o)) for p, o in (x or {}).get("keys") or []}


def load_pred(d, pid):
    base = os.path.join(d, pid, pid)
    if not os.path.isdir(base):
        return None
    ner = json.load(open(f"{base}/ner/{pid}_ner.json", encoding="utf-8"))
    fac = json.load(open(f"{base}/fact/{pid}_fact.json", encoding="utf-8"))
    ents = {e["entity_id"]: e for e in ner["entities"]}
    words = {eid: {(int(e["page"]), int(o)) for o in e.get("word_orders") or []} for eid, e in ents.items()}
    by_word = collections.defaultdict(list)
    for eid, ws in words.items():
        for w in ws:
            by_word[w].append(eid)
    facts = {f["value_id"]: f for f in fac["facts"]}
    return ents, words, by_word, facts


def evaluate(pred_dir):
    hand = [json.loads(l) for l in open(HAND, encoding="utf-8")]
    c = collections.Counter()
    cache = {}
    for h in hand:
        pid = h["paper_id"]
        if pid not in cache:
            cache[pid] = load_pred(pred_dir, pid)
        P = cache[pid]
        if P is None:
            continue
        ents, words, by_word, facts = P
        c["values"] += 1
        vk = keys(h["value"])
        v_ent = next((eid for w in vk for eid in by_word.get(w, []) if ents[eid]["entity_type"] == "VALUE"), None)
        c["VALUE_found"] += v_ent is not None
        fact = facts.get(v_ent) if v_ent else None
        c["fact_exists"] += fact is not None
        if fact is not None:
            c["ROLE_n"] += 1
            c["ROLE_ok"] += fact.get("role") == h.get("role")
        all_ok, need = True, False
        for T in SLOTS:
            g = (h.get("slots") or {}).get(T)
            pslot = ((fact or {}).get("slots") or {}).get(T)
            p_words = words.get((pslot or {}).get("entity_id"), set())
            if g is None:                                   # hand: no T in this sentence
                c[f"NULL_{T}_n"] += 1
                c[f"NULL_{T}_spurious"] += bool(pslot)
                continue
            if g.get("unknown"):
                continue
            gk = keys(g)
            if not gk:
                continue
            c[f"{T}_n"] += 1
            ner_hit = any(ents[e]["entity_type"] == T for w in gk for e in by_word.get(w, []))
            c[f"NER_{T}"] += ner_hit
            re_ok = bool(p_words & gk)
            c[f"RE_{T}"] += re_ok
            if ner_hit and v_ent:
                c[f"RE|NER_{T}_n"] += 1
                c[f"RE|NER_{T}"] += re_ok
            if T in ("MODEL", "DATASET", "METRIC") and h.get("role") == "absolute_result":
                need = True
                all_ok &= re_ok
        if h.get("role") == "absolute_result":
            c["abs_n"] += 1
            c["FACT_ok"] += need and all_ok
    return c


def pct(a, b):
    return f"{100 * a / b:5.1f}% ({a}/{b})" if b else "   -"


def main():
    runs = {os.path.basename(os.path.normpath(d)): evaluate(d) for d in sys.argv[1:]}
    names = list(runs)
    print(f"{'':28s}" + "".join(f"{n:>24s}" for n in names))

    def row(label, f):
        print(f"{label:28s}" + "".join(f"{f(runs[n]):>24s}" for n in names))
    row("values (hand)", lambda c: str(c["values"]))
    row("VALUE tagged by NER", lambda c: pct(c["VALUE_found"], c["values"]))
    row("value has a fact", lambda c: pct(c["fact_exists"], c["values"]))
    row("ROLE right (of facts)", lambda c: pct(c["ROLE_ok"], c["ROLE_n"]))
    for T in SLOTS:
        row(f"NER finds {T}", lambda c, T=T: pct(c[f"NER_{T}"], c[f"{T}_n"]))
        row(f"RE links {T} (end-to-end)", lambda c, T=T: pct(c[f"RE_{T}"], c[f"{T}_n"]))
        row(f"RE links {T} | NER ok", lambda c, T=T: pct(c[f"RE|NER_{T}"], c[f"RE|NER_{T}_n"]))
        row(f"spurious {T} (hand: none)", lambda c, T=T: pct(c[f"NULL_{T}_spurious"], c[f"NULL_{T}_n"]))
    row("FACT right (abs. results)", lambda c: pct(c["FACT_ok"], c["abs_n"]))


if __name__ == "__main__":
    main()
