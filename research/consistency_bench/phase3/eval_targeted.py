"""Targeted multi-observation benchmark (DEVELOPMENT fixtures, hand-written; not natural data, not held-out).

  python eval_targeted.py [--out results.json]

Each case: one sentence + the tables of a made-up paper, and the expected frame:
  type      expected claim_type
  obs       expected observation values (as printed), in sentence order
  cells     expected alignment {value: "table_id:rRcC"} (values not listed must NOT be aligned)
  verdicts  expected pin verdict per aligned value ("match" | "typo")
The tables mirror real structures seen in the LNCS corpus (configurations x datasets with an aggregate column;
methods x datasets; per-metric columns). Labels are given by construction, so they test the rules, not the corpus.

Metrics: claim-type accuracy; observation precision / recall / F1 (value sets); exact observation-count accuracy;
alignment precision / recall over (value -> cell) pairs; exact cell accuracy among expected alignments; verdict
accuracy among correct alignments; number of cases with any wrong alignment.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "platform" / "backend" / "src"))
from paperguard.consistency import anchor, claim_frames as CF     # noqa: E402
from paperguard.consistency.numbers import parse_number           # noqa: E402
from paperguard.consistency.tables import Table, TableCell        # noqa: E402

PLAIN_CAP = ("Table 1: Performance with growing number of datasets. We train our FooNet under a strict multi-dataset "
             "setting. ◦ : method w/o our FooNet, • : method w/ our FooNet. Single: single-dataset training, mAP is "
             "the mean AP across datasets.")
PLAIN = ("table-1", "Table 1", PLAIN_CAP, ["COCO", "LVIS", "O365", "mAP"], [
    ("◦", "Single", ["45.6", "33.6", "32.2", "37.1"]),
    ("◦", "C+L+O", ["44.2", "29.1", "27.4", "33.6"]),
    ("•", "L", ["37.2", "33.3", "13.4", "28.0"]),
    ("•", "L+C", ["46.0", "33.2", "14.2", "31.1"]),
    ("•", "L+C+O", ["51.8", "39.9", "33.2", "41.6"]),
    ("•", "L+C+O+D", ["51.9", "40.9", "33.3", "42.0"])])
METHODS = ("table-2", "Table 2", "Table 2: Detection AP on COCO and LVIS. Avg is the mean AP across datasets.",
           ["COCO", "LVIS", "Avg"], [
               (None, "ResNet-50", ["41.2", "30.5", "35.9"]),
               (None, "DeiT-S", ["45.3", "38.0", "41.7"]),
               (None, "ViT-B", ["47.0", "39.0", "43.0"])])
METRICS = ("table-3", "Table 3", "Table 3: Segmentation on Cityscapes.", ["mIoU", "PQ"], [
    (None, "Mask2Former", ["82.1", "66.6"]),
    (None, "OneFormer", ["83.0", "67.2"])])

CASES = [
    ("progression", [PLAIN], "Starting from training on a single dataset, LVIS, the performance on COCO improved from "
     "37.2% to 46.0%, 51.8%, and 51.9%.", "performance_progression", ["37.2%", "46.0%", "51.8%", "51.9%"],
     {"37.2%": "table-1:r3c0", "46.0%": "table-1:r4c0", "51.8%": "table-1:r5c0", "51.9%": "table-1:r6c0"}, {}),
    ("progression_with_typo", [PLAIN], "The performance on COCO improved from 37.2% to 46.0%, 51.3%, and 51.9%.",
     "performance_progression", ["37.2%", "46.0%", "51.3%", "51.9%"],
     {"37.2%": "table-1:r3c0", "46.0%": "table-1:r4c0", "51.3%": "table-1:r5c0", "51.9%": "table-1:r6c0"},
     {"51.3%": "typo"}),
    ("progression_two_errors", [PLAIN], "The performance on COCO improved from 37.2% to 46.9%, 51.3%, and 51.9%.",
     "performance_progression", ["37.2%", "46.9%", "51.3%", "51.9%"], {}, {}),
    ("progression_no_context", [PLAIN], "The performance improved from 37.2% to 46.0%, 51.8%, and 51.9%.",
     "performance_progression", ["37.2%", "46.0%", "51.8%", "51.9%"], {}, {}),
    ("ordered_list", [PLAIN], "On COCO, the four configurations score 37.2, 46.0, 51.8, and 51.9.",
     "ordered_list", ["37.2", "46.0", "51.8", "51.9"],
     {"37.2": "table-1:r3c0", "46.0": "table-1:r4c0", "51.8": "table-1:r5c0", "51.9": "table-1:r6c0"}, {}),
    ("short_list_no_context", [PLAIN], "The results were 37.2 and 46.0.", "ordered_list", ["37.2", "46.0"], {}, {}),
    ("range", [PLAIN], "On COCO, AP ranged from 37.2 to 51.9 across the configurations.", "numerical_range",
     ["37.2", "51.9"], {}, {}),
    ("from_to", [METHODS], "Replacing the backbone, DeiT-S raises the COCO AP from 41.2 to 45.3.",
     "from_to_comparison", ["41.2", "45.3"], {"45.3": "table-2:r2c0"}, {}),
    ("method_per_value", [METHODS], "On COCO, ResNet-50 achieves 41.2 AP, while DeiT-S achieves 45.3 AP.",
     "explicit_model_comparison", ["41.2", "45.3"], {"41.2": "table-2:r1c0", "45.3": "table-2:r2c0"}, {}),
    ("method_per_value_typo", [METHODS], "On COCO, ResNet-50 achieves 41.2 AP, while DeiT-S achieves 45.8 AP.",
     "explicit_model_comparison", ["41.2", "45.8"], {"41.2": "table-2:r1c0", "45.8": "table-2:r2c0"},
     {"45.8": "typo"}),
    ("respectively", [METHODS], "DeiT-S reaches 45.3 and 38.0 AP on COCO and LVIS, respectively.",
     "multi_dataset_result", ["45.3", "38.0"], {"45.3": "table-2:r2c0", "38.0": "table-2:r2c1"}, {}),
    ("paired_datasets", [METHODS], "ViT-B obtains 47.0 on COCO and 39.0 on LVIS.", "multi_dataset_result",
     ["47.0", "39.0"], {"47.0": "table-2:r3c0", "39.0": "table-2:r3c1"}, {}),
    ("vs_mention_order", [METHODS], "On COCO, ViT-B clearly beats ResNet-50 (47.0 vs. 41.2).",
     "explicit_model_comparison", ["47.0", "41.2"], {"47.0": "table-2:r3c0", "41.2": "table-2:r1c0"}, {}),
    ("aggregate", [METHODS], "DeiT-S obtains a mean AP of 41.7 across datasets.", "aggregate_result", ["41.7"],
     {"41.7": "table-2:r2c2"}, {}),
    ("same_value_other_context", [METHODS], "ViT-B reaches 45.3 on LVIS.", "single_result", ["45.3"], {}, {}),
    ("metric_columns", [METRICS], "OneFormer obtains 83.0 mIoU and 67.2 PQ.", "multi_dataset_result",
     ["83.0", "67.2"], {"83.0": "table-3:r2c0", "67.2": "table-3:r2c1"}, {}),
    ("unknown_method", [METHODS], "Our detector reaches 45.3 AP on COCO.", "single_result", ["45.3"], {}, {}),
]


def make_table(spec):
    tid, label, cap, headers, rows = spec
    t = Table(table_id=tid, label=label, number=int(label.split()[-1]), page=5, bbox=[0, 0, 100, 100], caption=cap,
              caption_bbox=None)
    for i, (mk, lb, vals) in enumerate(rows, start=1):
        parts = ([("Method", mk)] if mk else []) + [("Method", lb)]
        for j, v in enumerate(vals):
            t.cells.append(TableCell(value=parse_number(v), text=v, bbox=[10 * j, 10 * i, 10 * j + 8, 10 * i + 8],
                                     row=i, col=j, row_label=f"{mk} {lb}" if mk else lb, groups=[], group_headers=[],
                                     label_header="Method", col_header=[headers[j]],
                                     row_text=f"{lb} {' '.join(vals)}", label_parts=parts))
    return t


class Sent:
    def __init__(self, text, block="b1"):
        self.text, self.page, self.block = text, 5, block
        self.section_kind, self.section_title = "experiments", "4 Experiments"

    def boxes(self, s, e):
        return [(5, [0.0, 0.0, 1.0, 1.0])]


def run_case(tables, text):
    frames, texts, cells, _ = CF.frame_claims([make_table(t) for t in tables], [Sent(text)], anchor.num_agree)
    fr = frames[0] if frames else None
    pins = {t["value_text"]: (f"{c['table']['table_id']}:r{c['table']['row']}c{c['table']['col']}", t["_verdict"])
            for t, c in zip(texts, cells)}
    return fr, pins


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    rows, tp_o = [], 0
    n_type = n_count = 0
    o_pred = o_gold = o_tp = 0
    a_pred = a_gold = a_tp = 0
    v_ok = v_n = 0
    wrong_cases = 0
    for name, tables, text, typ, obs, cells, verdicts in CASES:
        fr, pins = run_case(tables, text)
        got_type = fr.claim_type if fr else None
        got_obs = [o.text for o in fr.observations] if fr else []
        n_type += got_type == typ
        n_count += len(got_obs) == len(obs)
        o_pred += len(got_obs)
        o_gold += len(obs)
        o_tp += len(set(got_obs) & set(obs))
        a_pred += len(pins)
        a_gold += len(cells)
        ok_pairs = [v for v, (cid, _) in pins.items() if cells.get(v) == cid]
        a_tp += len(ok_pairs)
        wrong = [v for v, (cid, _) in pins.items() if cells.get(v) != cid]
        wrong_cases += bool(wrong)
        for v in ok_pairs:
            v_n += 1
            v_ok += pins[v][1] == verdicts.get(v, "match")
        rows.append({"case": name, "type": typ, "got_type": got_type, "obs": obs, "got_obs": got_obs,
                     "cells": cells, "got_cells": {v: c for v, (c, _) in pins.items()},
                     "verdicts": {v: vd for v, (_, vd) in pins.items()}, "wrong_alignments": wrong})
        flag = "ok " if got_type == typ and not wrong and set(pins) == set(cells) else "ERR"
        print(f"{flag} {name:28s} type {got_type} / {typ}; aligned {sorted(pins)} / {sorted(cells)}"
              + (f"; WRONG {wrong}" if wrong else ""))
    n = len(CASES)
    p = o_tp / o_pred if o_pred else 0
    r = o_tp / o_gold if o_gold else 0
    ap_ = a_tp / a_pred if a_pred else 1.0
    ar = a_tp / a_gold if a_gold else 1.0
    summ = {"cases": n, "claim_type_accuracy": n_type / n, "observation_precision": p, "observation_recall": r,
            "observation_f1": 2 * p * r / (p + r) if p + r else 0, "exact_count_accuracy": n_count / n,
            "alignment_precision": ap_, "alignment_recall": ar, "exact_cell_accuracy": a_tp / a_gold if a_gold else 1,
            "verdict_accuracy": v_ok / v_n if v_n else 1, "cases_with_wrong_alignment": wrong_cases}
    print(json.dumps(summ, indent=1))
    if a.out:
        json.dump({"summary": summ, "cases": rows}, open(a.out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
