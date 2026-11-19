"""D. Human-verification set for the TTG evaluation (Test_Matcher v2 papers = excluded_v2).

Samples mentions that are NEVER used for training and writes a CSV for a person to check. Nothing is labelled by
the script itself: the `verdict` column is empty and must be filled by a human.
  * 120 linked mentions (tier strong / strong_disamb / medium), stratified by tier;
  * 40 NONE mentions.
For each linked mention the CSV shows the sentence (number in **bold**), the previous sentence, the proposed cell
(table, row, column, caption) and up to 3 other cells of the paper that print the same value.

Columns to fill:
  verdict      y = the proposed cell is the cell the sentence reports
               n = it is not (put the right cell_id in `correct_cell` if it is in the table, else leave it empty)
               none = the number is not reported in any table (also the expected answer for NONE rows)
               skip = cannot tell / extraction error
  correct_cell optional cell_id
  note         free text

  python make_review.py      -> research/datasets/TTG_v1/human_review_v2.csv
"""
from __future__ import annotations

import csv
import json
import random
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DS = HERE.parent / "datasets" / "TTG_v1"


def load(p):
    return [json.loads(l) for l in open(p, encoding="utf-8")]


def main():
    rng = random.Random(2026)
    cells = load(DS / "cells.jsonl")
    cell_of = {c["cell_id"]: c for c in cells}
    same_val = defaultdict(list)
    for c in cells:
        same_val[(c["pid"], c["value_text"].strip())].append(c["cell_id"])
    nat = [m for m in load(DS / "mentions.jsonl") if m["split"] == "excluded_v2"]
    pick = []
    for tier, n in (("strong", 50), ("strong_disamb", 25), ("medium", 45)):
        pool = [m for m in nat if m["tier"] == tier]
        pick += rng.sample(pool, min(n, len(pool)))
    pick += rng.sample([m for m in nat if m["label"] == "NONE"], 40)
    rng.shuffle(pick)
    out = DS / "human_review_v2.csv"
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["review_id", "mention_id", "tier", "sentence", "previous_sentence", "value",
                    "proposed_cell_id", "proposed_table", "proposed_row", "proposed_column", "caption",
                    "other_cells_same_value", "verdict", "correct_cell", "note"])
        for i, m in enumerate(pick, 1):
            sent = m["text"].replace("[NUM]", f"**{m['value_text']}**", 1)
            if m["label"] == "NONE":
                w.writerow([i, m["mention_id"], "NONE", sent, m.get("prev", ""), m["value_text"],
                            "", "", "", "", "", "", "", "", ""])
                continue
            c = cell_of[m["label"]]
            cap = c["text"].split("caption: ")[-1]
            others = [x for x in same_val[(m["pid"], c["value_text"].strip())] if x != c["cell_id"]][:3]
            other_txt = " || ".join(f"{x}: {cell_of[x]['table_label']} / {' › '.join(cell_of[x]['row_path'])} / "
                                    f"{' › '.join(cell_of[x]['col_path'])}" for x in others)
            w.writerow([i, m["mention_id"], m["tier"], sent, m.get("prev", ""), m["value_text"], c["cell_id"],
                        c["table_label"], " › ".join(c["row_path"]), " › ".join(c["col_path"]), cap, other_txt,
                        "", "", ""])
    print(out, len(pick))


if __name__ == "__main__":
    main()
