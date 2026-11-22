"""Model A (v4) silver labels, LaTeX tables first.

  python build_latex_facts.py --split dev [--limit N]   -> research/datasets/LatexPDF_v1/facts_v4/<split>/<pdf_id>.jsonl

1. LaTeX tables -> cell facts (model, dataset, metric, value) with the platform's table semantics (value from the table).
2. Each LaTeX body sentence is matched to those facts by the words it states (row model AND dataset or metric).
   - sentence prints the cell's number  -> triple with value
   - sentence states the names, no number of that cell -> triple with value = null (a fact without a value)
Only the three slots model / dataset / metric (split dropped). Labels are silver (rule-made), not human checked.
"""
import argparse, contextlib, io, json, sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "research" / "latex_fusion"))
import unified as U  # noqa: E402  (adds platform to sys.path)
from paperguard.consistency import anchor as AN, cell_facts as CF  # noqa: E402
from paperguard.consistency.numbers import find_numbers  # noqa: E402

OUT = U.OUT / "facts_v4"
SKIP_KINDS = ("related_work", "references", "back")


def span_of(text: str, name):
    if not name:
        return None
    i = text.lower().find(str(name).lower())
    return [i, i + len(name)] if i >= 0 else None


def label_paper(pid: str) -> dict:
    doc = json.load(open(U.OUT / "latex" / f"{pid}.json", encoding="utf-8"))
    sents, tables = U.latex_sentences(doc), U.latex_tables(doc)
    with contextlib.redirect_stdout(io.StringIO()):
        sem = AN.table_records(tables)
        facts = CF.build_facts(tables, sem)
        abbr = AN.abbreviations(sents)
    by_val = defaultdict(list)
    for f in facts.values():
        if f.model and (f.dataset or f.metric) and f.row_role not in ("training_configuration",):
            by_val[f.value_text.replace(" ", "")].append(f)
    cells = [f for fl in by_val.values() for f in fl]
    rows, n_val, n_null = [], 0, 0
    for s in sents:
        if s.section_kind in SKIP_KINDS or len(s.text) < 25:
            continue
        words = CF.sentence_words(s.text, abbr)
        nums = {t.text.replace(" ", "") if hasattr(t, "text") else str(t) for _, _, t in find_numbers(s.text)}
        triples, seen = [], set()
        for f in cells:
            base = AN._tokens(f.tokens.get("base") or "")
            if not base or not base <= words:
                continue
            ds_ok = bool(f.dataset) and CF._named(f, "dataset", words)
            met_ok = bool(f.metric) and f.col_role in ("metric", "aggregate_metric") and CF._named(f, "metric", words)
            stated = f.value_text.replace(" ", "") in nums
            # a value must be the cell's own number; a value-less fact needs the model AND dataset AND metric named
            if stated and not (ds_ok or met_ok):
                continue
            if not stated and not (ds_ok and met_ok):
                continue
            key = (f.model, f.dataset if ds_ok else None, f.metric if met_ok else None, f.value_text if stated else None)
            if key in seen:
                continue
            seen.add(key)
            triples.append({"model": f.model, "dataset": key[1], "metric": key[2], "value": key[3],
                            "spans": {k: span_of(s.text, v) for k, v in (("model", f.model), ("dataset", key[1]),
                                                                          ("metric", key[2]))},
                            "cell": f.cell_id, "table": f.table_label})
        if not triples:
            continue
        # a value-less triple is dropped when a valued one already covers the same model/dataset/metric
        valued = {(t["model"], t["dataset"], t["metric"]) for t in triples if t["value"]}
        triples = [t for t in triples if t["value"] or (t["model"], t["dataset"], t["metric"]) not in valued]
        n_val += sum(bool(t["value"]) for t in triples)
        n_null += sum(not t["value"] for t in triples)
        rows.append({"pid": pid, "sent": s.index, "section": s.section_kind, "text": s.text, "triples": triples})
    return {"rows": rows, "n_valued": n_val, "n_valueless": n_null, "n_sent": len(sents), "n_cells": len(facts)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    ids = json.load(open(U.OUT / "splits.json"))[a.split]
    if a.limit:
        ids = ids[:a.limit]
    out = OUT / a.split
    out.mkdir(parents=True, exist_ok=True)
    tot = [0, 0, 0, 0]
    for pid in ids:
        try:
            r = label_paper(pid)
        except Exception as ex:  # keep going, report
            print(pid, "ERR", repr(ex)[:120])
            continue
        with open(out / f"{pid}.jsonl", "w", encoding="utf-8") as f:
            for row in r["rows"]:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        tot[0] += len(r["rows"]); tot[1] += r["n_valued"]; tot[2] += r["n_valueless"]; tot[3] += 1
        print(pid, len(r["rows"]), r["n_valued"], r["n_valueless"], flush=True)
    print(f"{a.split}: papers {tot[3]} sentences {tot[0]} valued {tot[1]} valueless {tot[2]}")


if __name__ == "__main__":
    main()
