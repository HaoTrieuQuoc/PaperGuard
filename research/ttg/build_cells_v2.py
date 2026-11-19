"""A. Richer, value-blind cell descriptions: TTG_v1/cells_v2.jsonl (same cell_ids, same rows; only `text` changes).

What changes against cells.jsonl `text`:
  1. dataset: when the cell has no dataset field, look for a known dataset name (vocabulary = all dataset fields of
     the corpus + a few patterns such as "on the X dataset") in the column path, row path and caption.
  2. empty row label: "row: (unlabeled row r; above: <nearest labelled row above>)" instead of an empty field.
     Empty column label: "column: (unlabeled column c)".
  3. table context: "table columns: <up to 6 distinct column labels>" so cells of different tables that share a
     row and column name can still be told apart (val vs test tables, main vs ablation).
  4. order: the fields that identify the cell come first and the caption last (truncated to 120 characters), so
     that truncation removes caption words, not the row or column.
No value of any cell is written into the text (the model stays value-blind).

  python build_cells_v2.py
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DS = HERE.parent / "datasets" / "TTG_v1"
FIELDS = ("model", "variant", "dataset", "metric", "condition")


def field(text, k):
    m = re.search(rf"\| {k}: ([^|]*)", text)
    return m.group(1).strip() if m else ""


def main():
    cells = [json.loads(l) for l in open(DS / "cells.jsonl", encoding="utf-8")]
    vocab = Counter(field(c["text"], "dataset") for c in cells)
    vocab.pop("", None)
    names = sorted((n for n, k in vocab.items() if k >= 3 and len(n) >= 3), key=len, reverse=True)
    name_re = re.compile(r"(?<![A-Za-z0-9])(" + "|".join(re.escape(n) for n in names) + r")(?![A-Za-z0-9])")
    pat_re = re.compile(r"\bon (?:the )?([A-Z][\w\-+.]{2,30})(?: (?:dataset|benchmark|test set|val(?:idation)? set))")

    by_table = defaultdict(list)
    for c in cells:
        by_table[(c["pid"], c["table_id"])].append(c)
    row_label, table_cols = {}, {}
    for key, cs in by_table.items():
        rows = defaultdict(str)
        for c in cs:
            lab = " › ".join(p for p in c["row_path"] if p.strip())
            if lab:
                rows[c["row"]] = lab
        row_label[key] = rows
        seen, cols = set(), []
        for c in sorted(cs, key=lambda c: c["col"]):
            lab = " › ".join(p for p in c["col_path"] if p.strip())
            if lab and lab not in seen:
                seen.add(lab)
                cols.append(lab[:30])
        table_cols[key] = cols[:6]

    stats = Counter()
    out = open(DS / "cells_v2.jsonl", "w", encoding="utf-8")
    for c in cells:
        key = (c["pid"], c["table_id"])
        t = c["text"]
        caption = t.split("caption: ")[-1] if "caption: " in t else ""
        row = " › ".join(p for p in c["row_path"] if p.strip())
        if not row:
            above = [r for r in row_label[key] if r < c["row"]]
            near = row_label[key][max(above)] if above else ""
            row = f"(unlabeled row {c['row']}" + (f"; above: {near[:40]}" if near else "") + ")"
            stats["row_filled"] += 1
        col = " › ".join(p for p in c["col_path"] if p.strip()) or f"(unlabeled column {c['col']})"
        ours = re.search(r"\(proposed method: [^)]*\)", t)
        bits = [f"row: {row}{' ' + ours.group(0) if ours else ''}", f"column: {col}"]
        vals = {k: field(t, k) for k in FIELDS}
        if not vals["dataset"]:
            hay = " ".join([col, row, caption])
            m = name_re.search(hay) or pat_re.search(hay)
            if m:
                vals["dataset"] = m.group(1)
                stats["dataset_added"] += 1
        for k in FIELDS:
            if vals[k]:
                bits.append(f"{k}: {vals[k]}")
        bits.append(f"{c['table_label']}")
        if table_cols[key]:
            bits.append("table columns: " + "; ".join(table_cols[key]))
        bits.append(f"caption: {caption[:120]}")
        stats["dataset_any"] += bool(vals["dataset"])
        c2 = dict(c)
        c2["text"] = " | ".join(bits)
        out.write(json.dumps(c2, ensure_ascii=False) + "\n")
    out.close()
    n = len(cells)
    print({k: f"{v} ({v / n:.1%})" for k, v in stats.items()}, "of", n)


if __name__ == "__main__":
    main()
