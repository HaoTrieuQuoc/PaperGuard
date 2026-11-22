"""Candidate sentences for hand/LLM labelling of Model A (model, dataset, metric, value|null).

  python make_candidates.py --split val [--limit N]  -> LatexPDF_v1/facts_v4/cands_<split>.txt  (+ .jsonl)

Per paper: a vocabulary taken from its LaTeX tables (row models, datasets, metrics) as hints, then the body sentences
that carry a decimal / percent number or name a table model together with a dataset or metric word.
Line format to label:  <idx> | <sentence>      Label file line:  <idx> ; model ; dataset ; metric ; value  (| more triples)
"""
import argparse, contextlib, io, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "latex_fusion"))
import unified as U  # noqa: E402
from paperguard.consistency import anchor as AN, cell_facts as CF  # noqa: E402
from paperguard.consistency.numbers import find_numbers  # noqa: E402

OUT = U.OUT / "facts_v4"
SKIP = ("related_work", "references", "back", "method", "other")
DEC = re.compile(r"\d+\.\d+|\d+\s?%")


def build(pid):
    doc = json.load(open(U.OUT / "latex" / f"{pid}.json", encoding="utf-8"))
    sents, tables = U.latex_sentences(doc), U.latex_tables(doc)
    with contextlib.redirect_stdout(io.StringIO()):
        sem = AN.table_records(tables)
        facts = CF.build_facts(tables, sem)
        abbr = AN.abbreviations(sents)
    models, dsets, mets = {}, {}, {}
    for f in facts.values():
        if f.model:
            models[f.model] = 1
        if f.dataset:
            dsets[f.dataset] = 1
        if f.metric and f.col_role in ("metric", "aggregate_metric"):
            mets[f.metric] = 1
    named = [(AN._tokens(m), m) for m in models]
    nd = [AN._tokens(d) for d in dsets] + [AN._tokens(m) for m in mets]
    out = []
    for s in sents:
        if s.section_kind in SKIP or len(s.text) < 25:
            continue
        words = CF.sentence_words(s.text, abbr)
        has_num = bool(DEC.search(s.text))
        has_model = any(t and t <= words for t, _ in named)
        has_dm = any(t and t <= words for t in nd)
        if len(s.text) > 650 or re.match(r"\s*(In|Sec|Section)\.?\s+\d", s.text):
            continue
        if has_num or (has_model and has_dm):
            out.append({"pid": pid, "section": s.section_kind, "text": s.text})
    return list(models)[:25], list(dsets)[:20], list(mets)[:20], out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="val")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    ids = json.load(open(U.OUT / "splits.json"))[a.split]
    ids = ids[a.start:a.limit] if a.limit else ids[a.start:]
    name = a.split + a.tag
    OUT.mkdir(parents=True, exist_ok=True)
    rows, lines, n = [], [], 0
    for pid in ids:
        try:
            m, d, me, ss = build(pid)
        except Exception as ex:
            print(pid, "ERR", repr(ex)[:100]); continue
        lines.append(f"\n=== {pid}\nMODELS: {m}\nDATASETS: {d}\nMETRICS: {me}")
        for s in ss:
            rows.append(s)
            lines.append(f"{n} | [{s['section'][:4]}] {s['text']}")
            n += 1
        print(pid, len(ss), flush=True)
    (OUT / f"cands_{name}.txt").write_text("\n".join(lines), encoding="utf-8")
    with open(OUT / f"cands_{name}.jsonl", "w", encoding="utf-8") as f:
        for i, r in enumerate(rows):
            f.write(json.dumps({"idx": i} | r, ensure_ascii=False) + "\n")
    print("total", n)


if __name__ == "__main__":
    main()
