"""Corpus-level table-parse health (no labels needed): run tables.build_tables on every paper and count the
symptoms of known parse failures. Used before/after a change to tables.py.

  python parse_stats.py <ir_dir> <pdf_dir> <out.json> [--limit N] [--workers 6]

Symptoms (per numeric cell unless said otherwise):
  no_row_label / no_col_header   the cell could not be tied to a row label / a column header
  label_cut_bracket              its row label ends with "[" or "(": a citation "[6]" was split off the label
  int_in_label_col               an integer cell in the first column of a table whose other columns are decimals
                                 (often a citation or a setting that should be part of the label)
  broken_number                  the cell text is a number written in pieces ("92 . 34")
  pm_only_rows (per table)       a row made only of "±" signs: the spreads were set on their own line
  tables_without_header          the parser found no header row
  captions_without_table         a "Table N" caption with no parsed table
"""
import argparse, contextlib, io, json, re, sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "platform" / "backend" / "src"))


def one(args):
    pid, ir_dir, pdf_dir = args
    from paperguard.consistency.document import words_from_pdf
    from paperguard.consistency.tables import build_tables
    c = Counter()
    try:
        ir = json.load(open(Path(ir_dir) / f"{pid}.json", encoding="utf-8"))
        pdf = str(Path(pdf_dir) / f"{pid}.pdf")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            words = words_from_pdf(pdf)
            tables = build_tables(ir, words, pdf)
    except Exception as e:
        c["error"] += 1
        return pid, c
    caps = {str(x.get("number")) for x in ir.get("captions", []) if x.get("kind") == "table" and x.get("number") is not None}
    got = {str(t.number) for t in tables}
    c["captions"] += len(caps)
    c["captions_without_table"] += len(caps - got)
    c["tables"] += len(tables)
    for t in tables:
        c["tables_without_header"] += t.header_rows == 0
        rows = {}
        for x in t.cells:
            rows.setdefault(x.row, []).append(x)
        dec_cols = Counter(x.col for x in t.cells if x.value is not None and x.value.decimals > 0)
        for x in t.cells:
            if x.value is None:
                continue
            c["cells"] += 1
            c["decimal_cells"] += x.value.decimals > 0 or "%" in (x.value.unit or "")
            c["no_row_label"] += not (x.row_label or "").strip()
            c["no_col_header"] += not any((h or "").strip() for h in (x.col_header or []))
            c["label_cut_bracket"] += (x.row_label or "").rstrip().endswith(("[", "("))
            c["broken_number"] += bool(re.search(r"\d \. \d", x.text))
            c["int_in_label_col"] += (x.col == min(y.col for y in t.cells) and x.value.decimals == 0
                                      and "%" not in (x.value.unit or "") and sum(dec_cols.values()) > 3
                                      and dec_cols.get(x.col, 0) == 0)
        c["pm_only_rows"] += sum(1 for r in rows.values() if all(set(x.text.replace(" ", "")) <= set("±") for x in r))
    return pid, c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ir_dir"); ap.add_argument("pdf_dir"); ap.add_argument("out")
    ap.add_argument("--limit", type=int, default=0); ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    pids = sorted(p.stem for p in Path(a.ir_dir).glob("*.json") if (Path(a.pdf_dir) / f"{p.stem}.pdf").exists())
    if a.limit:
        pids = pids[:a.limit]
    per, tot = {}, Counter()
    with ProcessPoolExecutor(a.workers) as ex:
        for pid, c in ex.map(one, [(p, a.ir_dir, a.pdf_dir) for p in pids], chunksize=4):
            per[pid] = dict(c); tot += c
    n = max(tot["cells"], 1)
    summary = {"papers": len(pids), **{k: tot[k] for k in sorted(tot)},
               "rates_per_cell": {k: round(tot[k] / n, 4) for k in ("no_row_label", "no_col_header", "label_cut_bracket",
                                                                    "broken_number", "int_in_label_col")}}
    json.dump({"summary": summary, "per_paper": per}, open(a.out, "w"), indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
