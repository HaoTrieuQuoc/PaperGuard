"""Model 1 (AI Field Tagger) – silver span labels for every LaTeX body sentence, to be hand-corrected.

  python build_silver.py                -> data/silver_{dev,val}.jsonl, data/stats.json
  python build_silver.py --split test   -> data/silver_test.jsonl (evaluation only, never used for training)

Sources, highest priority first (a character belongs to one span only):
  gold   names / values of the Claude-labelled fact triples (facts_v4/gold_*.jsonl)
  regex  OPTIMIZER, HPARAM_NAME / HPARAM_VALUE, SPLIT, STAGE (rules.py)
  table  MODEL / DATASET / METRIC names of the paper's own LaTeX tables
  lex    names typed in >= 2 TRAIN (dev) papers' tables (never val / test names)
  value  result numbers next to a METRIC span (VALUE)
Labels follow LABEL_GUIDE.md.
"""
from __future__ import annotations

import argparse, contextlib, io, json, re, sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
RES = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(RES / "facttagger" / "v4"))
sys.path.insert(0, str(RES / "latex_fusion"))
import rules as R  # noqa: E402
import latex_signals as LS  # noqa: E402
import names as N  # noqa: E402
import build_train as BT  # noqa: E402
import unified as U  # noqa: E402
from paperguard.consistency.claim_frames import sentence_values  # noqa: E402

DATA = HERE / "data"
FACTS = U.OUT / "facts_v4"
SKIP = ("references", "back")
SLOT = {"model": "MODEL", "dataset": "DATASET", "metric": "METRIC"}
TYPE2LAB = {"Model": "MODEL", "Dataset": "DATASET", "Metric": "METRIC"}


def gold_rows(split):
    parts = {"dev": ("dev", "devb", "devc"), "val": ("val",), "test": ("test",)}[split]
    out = defaultdict(list)
    for p in parts:
        f = FACTS / f"gold_{p}.jsonl"
        if f.exists():
            for l in open(f, encoding="utf-8"):
                g = json.loads(l)
                out[(g["pid"], g["text"])].extend(g["triples"])
    return out


def add(spans, s, e, lab, src):
    """keep the span unless it overlaps one already taken (earlier = higher priority)."""
    if e <= s or any(a < e and s < b for a, b, _, _ in spans):
        return False
    spans.append((s, e, lab, src))
    return True


def find_all(text, sub):
    """whole-word, case-insensitive occurrences ("IoU" is not found inside "mIoU")."""
    if not sub:
        return
    for m in re.finditer(r"(?<![\w-])" + re.escape(sub) + r"(?![\w-]|\.\d)", text, re.I):
        yield m.start(), m.end()


def dev_lexicon(dev_ids):
    """names typed (Model / Dataset / Metric) in the tables of >= 2 dev papers."""
    seen = defaultdict(lambda: defaultdict(set))
    for pid in dev_ids:
        doc = json.load(open(U.OUT / "latex" / f"{pid}.json", encoding="utf-8"))
        with contextlib.redirect_stdout(io.StringIO()):
            _, v, _ = BT.paper_vocab(doc)
        for t, xs in v.items():
            for x in xs:
                seen[t][x].add(pid)
    return {t: {x for x, ps in d.items() if len(ps) >= 2} for t, d in seen.items()}


def own_names(doc, sents):
    """exact table names of the paper (raw surface form -> label) and its normalised vocabulary."""
    tables = U.latex_tables(doc)
    with contextlib.redirect_stdout(io.StringIO()):
        sem = BT.AN.table_records(tables)
        facts = BT.CF.build_facts(tables, sem)
    raw, v = {}, {"Model": set(), "Dataset": set(), "Metric": set()}
    for f in facts.values():
        for t, nm, ok in (("Model", f.model, True), ("Dataset", f.dataset, True),
                          ("Metric", f.metric, f.col_role in ("metric", "aggregate_metric"))):
            if not nm or not ok:
                continue
            nm = R.CITE.sub("", nm).strip()
            n = N.norm(nm)
            if len(n) < 2 or n in BT.BAD_MODEL or not re.match(r"[A-Za-z0-9]", nm) or len(re.findall(r"[A-Za-z]", nm)) < 2:
                continue
            v[t].add(n)
            raw.setdefault(nm, TYPE2LAB[t])
    return raw, v


def annotate(text, gold, own, lex, names):
    spans = []
    cites = [(m.start(), m.end()) for m in R.CITE.finditer(text)]
    for a, b in cites:                                    # block citations
        spans.append((a, b, "_CITE", "cite"))
    # 1 gold triples
    for t in gold:
        for k, lab in SLOT.items():
            nm = t.get(k)
            # fact triples sometimes hold a description ("model trained without this term"): a MODEL / DATASET
            # name must look like a name (a capital or a digit), a METRIC may be a lower-case phrase
            if nm and not nm.startswith("<") and (lab == "METRIC" or re.search(r"[A-Z0-9]", nm)) \
                    and len(nm.split()) <= 4:
                for s, e in find_all(text, nm):
                    add(spans, s, e, lab, "gold")
        v = t.get("value")
        if v:
            for s, e in find_all(text, v):
                add(spans, s, e, "VALUE", "gold")
    # 2 regex fields
    for s, e, lab in R.find(text):
        add(spans, s, e, lab, "regex")
    # 3 paper-level names: macro, title, exact table names, agreeing text context (propagated to every mention)
    for s, e, lab, src in LS.find_names(text, names):
        add(spans, s, e, lab, src)
    # 4 fuzzy table names, then the dev lexicon
    for m in N.all_mentions(text):
        nm = N.norm(m["text"])
        if len(nm) < 2 or (m.get("lex") and m["text"].islower() and len(m["text"]) <= 4):   # "depth map" is not mAP
            continue
        for vocab, src in ((own, "table"), (lex, "lex")):
            hits = BT.match(nm, vocab)
            if hits:
                add(spans, m["s"], m["e"], TYPE2LAB[Counter(hits).most_common(1)[0][0]], src)
                break
    # 4b a name right before a citation is a cited method ("ALBEF [CITE] proposes"), unless typed otherwise
    for m in re.finditer(r"(?<![\w-])" + LS.NAME + r"(?=\s*\[(?:CITE|[\d,\s–-]+)\])", text):
        nm = m.group(1)
        if nm.split()[0] in LS.STOP or LS.ADJ.search(nm) or not re.search(r"[A-Z].*[A-Za-z0-9]", nm) or len(nm) < 2:
            continue
        if re.match(r"\s*\[[^\]]*\]\s+(?:dataset|datasets|benchmark|corpus)", text[m.end():]) or                 re.search(r"(?:et\s+al\.?|[Ff]ollowing|[Ss]ee)\s*$", text[:m.start()]):
            continue
        add(spans, m.start(1), m.end(1), "MODEL", "cite")
    # 5 standard metric names
    clean = R.CITE.sub(lambda m: " " * len(m.group(0)), text)
    vals = [x for x in sentence_values(clean)]
    for s, e in LS.metric_spans(clean, bool(vals)):
        add(spans, s, e, "METRIC", "metric")
    # 6 result numbers: next to a METRIC span, or after a result cue in a sentence that names a field
    mets = [(s, e) for s, e, lab, _ in spans if lab == "METRIC"]
    named = any(lab in ("MODEL", "DATASET", "METRIC") for _, _, lab, _ in spans)
    for s, e, n in vals:
        near = any(abs(s - b) <= 40 or abs(a - e) <= 40 for a, b in mets)
        cue = named and LS.VALUE_CUE.search(clean[max(0, s - 30):s]) and re.search(r"[.%]", text[s:e])
        if near or cue:
            add(spans, s, e, "VALUE", "value")
    return sorted([x for x in spans if x[2] != "_CITE"])


def run(split, lex, dev_ids):
    sp = json.load(open(U.OUT / "splits.json"))
    ids = sp[split]
    if split != "test":
        N.assert_not_test(ids)
    gold = gold_rows(split)
    DATA.mkdir(exist_ok=True)
    stats = Counter()
    with open(DATA / f"silver_{split}.jsonl", "w", encoding="utf-8") as f:
        for pid in ids:
            doc = json.load(open(U.OUT / "latex" / f"{pid}.json", encoding="utf-8"))
            with contextlib.redirect_stdout(io.StringIO()):
                sents = U.latex_sentences(doc)
                own_raw, own = own_names(doc, sents)
            body = [s.text for s in sents if s.section_kind not in SKIP]
            names = LS.paper_names(pid, doc.get("title", ""), body, own_raw)
            for k, s in enumerate(sents):
                if s.section_kind in SKIP or len(s.text) < 15:
                    continue
                g = gold.get((pid, s.text), [])
                spans = annotate(s.text, g, own, lex, names)
                for _, _, lab, src in spans:
                    stats[f"{lab}|{src}"] += 1
                stats["sentences"] += 1
                stats["gold_sentences"] += bool(g)
                f.write(json.dumps({"pid": pid, "k": k, "section": s.section_kind, "text": s.text,
                                    "has_gold": bool(g),
                                    "spans": [{"s": a, "e": b, "label": lab, "src": src} for a, b, lab, src in spans]},
                                   ensure_ascii=False) + "\n")
    return stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default=None, help="dev, val or test (default: dev and val)")
    a = ap.parse_args()
    sp = json.load(open(U.OUT / "splits.json"))
    lex = dev_lexicon(sp["dev"])
    out = {}
    for split in ([a.split] if a.split else ["dev", "val"]):
        st = run(split, lex, sp["dev"])
        out[split] = dict(sorted(st.items()))
        print(split, json.dumps(out[split], ensure_ascii=False))
    json.dump(out, open(DATA / f"stats{'_' + a.split if a.split else ''}.json", "w"), indent=1)


if __name__ == "__main__":
    main()
