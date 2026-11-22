"""Distant labels for name mentions from the paper's LaTeX tables (train = dev split, val = val split; never test).

  python build_train.py [--limit N]   -> LatexPDF_v1/facts_v4/names_<split>.pkl   (split in dev, val)

Per paper the LaTeX tables give row names (Model), dataset names and metric headers (Dataset / Metric) through the
platform's table semantics. A mention in a body sentence gets the type of the vocabulary entry it matches
(own paper first, then the training-set vocabulary seen in >= 2 papers), otherwise None. Hand labels (labels/*.txt)
are added by the trainer, not here.
"""
import argparse, contextlib, io, json, pickle, re, sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "latex_fusion"))
import names as N  # noqa: E402
import unified as U  # noqa: E402
from paperguard.consistency import anchor as AN, cell_facts as CF  # noqa: E402

OUT = U.OUT / "facts_v4"
SKIP = ("references", "back")
BAD_MODEL = {"", "ours", "our", "ourmethod", "baseline", "average", "avg", "mean", "method", "model"}


def paper_vocab(doc):
    sents, tables = U.latex_sentences(doc), U.latex_tables(doc)
    with contextlib.redirect_stdout(io.StringIO()):
        sem = AN.table_records(tables)
        facts = CF.build_facts(tables, sem)
    v = {"Model": set(), "Dataset": set(), "Metric": set()}
    raw = {}
    for f in facts.values():
        if f.model:
            v["Model"].add(N.norm(f.model))
        if f.dataset:
            v["Dataset"].add(N.norm(f.dataset)); raw[("Dataset", N.norm(f.dataset))] = f.dataset
        if f.metric and f.col_role in ("metric", "aggregate_metric"):
            v["Metric"].add(N.norm(f.metric)); raw[("Metric", N.norm(f.metric))] = f.metric
    for t in v:
        v[t] = {x for x in v[t] if len(x) >= 2 and x not in BAD_MODEL}
    return sents, v, raw


def match(nm, vocab):
    """type votes of one normalised mention against one paper vocabulary."""
    hits = []
    for t in ("Model", "Dataset", "Metric"):
        for x in vocab[t]:
            if nm == x or (len(nm) >= 4 and t != "Metric" and (x.startswith(nm) or nm.startswith(x)) and len(x) >= 4):
                hits.append(t)
                break
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    sp = json.load(open(U.OUT / "splits.json"))
    ids = {"dev": sp["dev"], "val": sp["val"]}
    N.assert_not_test(ids["dev"] + ids["val"])
    papers = {}
    for split, lst in ids.items():
        for pid in (lst[:a.limit] if a.limit else lst):
            doc = json.load(open(U.OUT / "latex" / f"{pid}.json", encoding="utf-8"))
            try:
                sents, v, raw = paper_vocab(doc)
            except Exception as ex:                      # noqa: BLE001
                print(pid, "ERR", repr(ex)[:80]); continue
            papers[pid] = (split, sents, v, raw)
            print(split, pid, {k: len(x) for k, x in v.items()}, flush=True)
    # training-set vocabulary seen in >= 2 papers (dev only: val never feeds training labels)
    seen = defaultdict(lambda: defaultdict(set))
    for pid, (split, _, v, _r) in papers.items():
        if split == "dev":
            for t, xs in v.items():
                for x in xs:
                    seen[t][x].add(pid)
    glob = {t: {x for x, ps in d.items() if len(ps) >= 2} for t, d in seen.items()}
    # lexicon of lower-case phrases: >= 3 dev papers, 3..30 characters, alphabetic words only
    cnt = Counter()
    rawform = {}
    for pid, (split, _, v, raw) in papers.items():
        if split == "dev":
            for key, r in raw.items():
                cnt[key] += 1; rawform[key] = r
    lex = sorted({re.sub(r"\s+", " ", rawform[k].strip().lower()) for k, c in cnt.items() if c >= 3
                  and re.fullmatch(r"[A-Za-z][A-Za-z ]{2,28}", rawform[k].strip())
                  and rawform[k].strip().lower() not in {"mean", "time", "clip", "mem", "params", "average", "total"}}, key=len, reverse=True)
    (HERE / "results").mkdir(exist_ok=True)
    json.dump(lex, open(N.LEX_PATH, "w", encoding="utf-8"), ensure_ascii=False)
    print("lexicon", len(lex), lex[:30])
    N._LEX = lex
    for split in ("dev", "val"):
        rows = []
        for pid, (sp_, sents, v, _r) in papers.items():
            if sp_ != split:
                continue
            for k, s in enumerate(sents):
                if s.section_kind in SKIP or len(s.text) < 15:
                    continue
                for m in N.all_mentions(s.text):
                    nm = N.norm(m["text"])
                    if len(nm) < 2:
                        continue
                    own, src = match(nm, v), "own"
                    if not own:
                        own, src = match(nm, glob), "global"
                    cnt = Counter(own)
                    lab = cnt.most_common(1)[0][0] if cnt else "None"
                    rows.append({"pid": pid, "k": k, "para": s.block, "kind": s.section_kind, "text": s.text, **m,
                                 "label": lab, "src": src if cnt else "none"})
        pickle.dump(rows, open(OUT / f"names_{split}.pkl", "wb"))
        c = Counter(r["label"] for r in rows)
        print(split, len(rows), dict(c))


if __name__ == "__main__":
    main()
