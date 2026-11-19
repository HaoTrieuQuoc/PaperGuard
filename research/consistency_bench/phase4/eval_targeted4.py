"""Phase 4 targeted benchmarks (DEVELOPMENT fixtures, hand-written, labels by construction; not natural data).

  python eval_targeted4.py [--out results.json]

D. Variant resolution: a sentence + a table with several rows of the same method. Expected: the exact cell per value,
   or AMBIGUOUS (no alignment) when the sentence does not say which variant.
   Metrics: exact cell accuracy on resolvable values, ambiguity recall (ambiguous values left unaligned), wrong
   alignments (a value pinned to another cell), unresolved rate.
E. Cross-text comparison: two sentences in different paragraphs + a table giving the method names.
   Expected outcome of the pair: consistent / inconsistent / not_comparable / unresolved.
   Metrics: outcome accuracy, confusion, false inconsistent (a non-inconsistent pair reported).
The structures mirror Test_Matcher v2 cases (3D-LLM variants, ViC-MAE pre-training data, "+ B-TTDM", dataset blocks).
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "platform" / "backend" / "src"))
from paperguard.consistency import anchor, claim_frames as CF, crosstext   # noqa: E402
from paperguard.consistency.numbers import parse_number                     # noqa: E402
from paperguard.consistency.tables import Table, TableCell                  # noqa: E402


def table(rows, headers, caption="Table 2: Results.", label="Table 2"):
    t = Table(table_id="table-2", label=label, number=2, page=5, bbox=[0, 0, 1, 1], caption=caption, caption_bbox=None)
    for i, (lb, vals) in enumerate(rows, start=1):
        parts = lb if isinstance(lb, list) else [lb]
        for j, v in enumerate(vals):
            t.cells.append(TableCell(value=parse_number(v), text=v, bbox=[0, 0, 1, 1], row=i, col=j,
                                     row_label=" ".join(parts), groups=[], group_headers=[], label_header="Method",
                                     col_header=[headers[j]], row_text=" ".join(parts),
                                     label_parts=[("Method", p) for p in parts]))
    return t


class Sent:
    def __init__(self, text, block="b1"):
        self.text, self.page, self.block, self.section_kind, self.section_title = text, 5, block, "experiments", ""

    def boxes(self, s, e):
        return [(5, [0.0, 0.0, 1.0, 1.0])]


LLM = [("3D-LLM(vg) [21]", ["13.29"]), ("3D-LLM(full) [21]", ["15.31"]), ("3D-LLM(full+sr) [21]", ["19.21"]),
       ("ReGround3D(full+sr)", ["28.98"])]
VIC = [(["MAE [34]", "IN1K"], ["50.3", "44.9"]), (["ViC-MAE", "IN1K+K400"], ["52.5", "46.4"]),
       (["ViC-MAE", "IN1K+K710+MiT"], ["53.2", "46.9"])]
TTDM = [("DDPM-IP", ["2.54", "7.07"]), ("+ B-TTDM", ["2.46", "6.69"])]
BLOCKS = [("MNIST FedFa| α =0.6", ["96.23"]), ("FCFL| α =0.3", ["96.06"]), ("CIFAR-10 FedFa| α =0.6", ["46.64"]),
          ("FCFL| α =0.3, r =0.6", ["46.12"]), ("Shakespeare FedFa| α =0.6", ["50.01"]), ("FCFL| α =0.1", ["50.55"])]
BACKBONES = [(["Deformable DETR [67]", "ResNet-50"], ["37.2"]), (["Deformable DETR [67]", "Swin-T"], ["41.9"]),
             (["SpatialFormer", "Ours-Small"], ["43.5"])]
OURS2 = [("GLNet-W32", ["29.8"]), ("GLNet-W48", ["29.4"]), ("HybrIK [15]", ["34.5"])]

# (name, rows, headers, sentence, {value: "rRcC" | "AMBIG"})
VARIANT_CASES = [
    ("3dllm_no_descriptor", LLM, ["Acc@0.25"], "Our ReGround3D achieves far superior performance to 3D-LLM (28.98 vs. "
     "19.21).", {"28.98": "r4c0", "19.21": "AMBIG"}),
    ("3dllm_descriptor", LLM, ["Acc@0.25"], "3D-LLM (full+sr) reaches 19.21 Acc@0.25.", {"19.21": "r3c0"}),
    ("3dllm_descriptor_vg", LLM, ["Acc@0.25"], "3D-LLM (vg) only reaches 13.29 Acc@0.25.", {"13.29": "r1c0"}),
    ("vicmae_pretrain", VIC, ["AP Box", "AP Mask"], "With the expanded dataset of IN1K+K710+MiT, ViC-MAE achieves 53.2 "
     "for box AP and 46.9 for mask AP.", {"53.2": "r3c0", "46.9": "r3c1"}),
    ("vicmae_other_pretrain", VIC, ["AP Box", "AP Mask"], "Pre-trained on IN1K+K400, ViC-MAE achieves 52.5 for box AP.",
     {"52.5": "r2c0"}),
    ("vicmae_no_pretrain", VIC, ["AP Box", "AP Mask"], "ViC-MAE achieves 53.2 for box AP.", {"53.2": "AMBIG"}),
    ("additive_row", TTDM, ["CIFAR", "FFHQ"], "The integration of B-TTDM with DDPM-IP reaches an FID of 2.46 for CIFAR "
     "and 6.69 for FFHQ.", {"2.46": "r2c0", "6.69": "r2c1"}),
    ("base_only_is_ambiguous", TTDM, ["CIFAR", "FFHQ"], "DDPM-IP reaches an FID of 7.07 for FFHQ.", {"7.07": "AMBIG"}),
    ("dataset_blocks", BLOCKS, ["Accuracy"], "Our FCFL reaches 96.06%, 46.12%, and 50.55% in MNIST, CIFAR-10, and "
     "Shakespeare respectively.", {"96.06%": "r2c0", "46.12%": "r4c0", "50.55%": "r6c0"}),
    ("backbone_named", BACKBONES, ["AP"], "Deformable DETR with Swin-T reaches 41.9 AP.", {"41.9": "r2c0"}),
    ("backbone_not_named", BACKBONES, ["AP"], "Deformable DETR reaches 41.9 AP.", {"41.9": "AMBIG"}),
    ("own_two_sizes", OURS2, ["PA-MPJPE"], "GLNet achieves 29.4 PA-MPJPE.", {"29.4": "AMBIG"}),
    ("own_size_named", OURS2, ["PA-MPJPE"], "GLNet-W48 achieves 29.4 PA-MPJPE.", {"29.4": "r2c0"}),
]

METH = ([("ResNet-50", ["41.2", "30.5"]), ("DeiT-S", ["45.3", "38.0"])], ["COCO", "LVIS"],
        "Table 2: Detection AP on COCO and LVIS.")
# (name, sentence a, sentence b, expected outcome of the (value a, value b) pair)
CROSS_CASES = [
    ("same_identity_typo", "DeiT-S reaches 47.3 AP on COCO.", "On COCO, DeiT-S obtains an AP of 47.8.", "inconsistent"),
    ("same_identity_equal", "DeiT-S reaches 47.3 AP on COCO.", "On COCO, DeiT-S obtains an AP of 47.3.", "consistent"),
    ("different_dataset", "DeiT-S reaches 47.3 AP on COCO.", "On LVIS, DeiT-S obtains an AP of 47.8.", "not_comparable"),
    ("different_method", "DeiT-S reaches 47.3 AP on COCO.", "On COCO, ResNet-50 obtains an AP of 47.8.", "not_comparable"),
    ("missing_dataset", "DeiT-S reaches 47.3 AP on COCO.", "DeiT-S obtains an AP of 47.8.", "unresolved"),
    ("missing_method", "DeiT-S reaches 47.3 AP on COCO.", "On COCO, the detector obtains an AP of 47.8.", "unresolved"),
    ("different_metric", "DeiT-S reaches 47.3 AP on COCO.", "On COCO, DeiT-S obtains an AR of 47.8.", "not_comparable"),
    ("swapped_digits", "DeiT-S reaches 47.38 AP on COCO.", "On COCO, DeiT-S obtains an AP of 47.83.", "inconsistent"),
    ("percent_vs_plain", "DeiT-S reaches 47.3% AP on COCO.", "On COCO, DeiT-S obtains an AP of 47.3.", "consistent"),
]


def run_variants():
    rows, n_res = [], Counter()
    for name, rws, hdr, sent, want in VARIANT_CASES:
        t = table(rws, hdr)
        _, texts, cells, _ = CF.frame_claims([t], [Sent(sent)], anchor.num_agree)
        got = {a["value_text"]: f"r{b['table']['row']}c{b['table']['col']}" for a, b in zip(texts, cells)}
        for v, exp in want.items():
            g = got.get(v)
            if exp == "AMBIG":
                n_res["ambig_total"] += 1
                n_res["ambig_ok"] += g is None
                n_res["wrong"] += g is not None
            else:
                n_res["res_total"] += 1
                n_res["res_ok"] += g == exp
                n_res["wrong"] += g is not None and g != exp
                n_res["unresolved"] += g is None
        ok = all((got.get(v) is None) if e == "AMBIG" else got.get(v) == e for v, e in want.items())
        rows.append({"case": name, "expected": want, "got": got, "ok": ok})
        print(f"{'ok ' if ok else 'ERR'} D {name:26s} expected {want} got {got}")
    return rows, n_res


def run_cross():
    rows, conf = [], Counter()
    for name, a, b, want in CROSS_CASES:
        t = table(*METH[:2], caption=METH[2])
        frames, _, _, _ = CF.frame_claims([t], [Sent(a, "b1"), Sent(b, "b2")], anchor.num_agree)
        _, out = crosstext.check(frames)
        got = out[0]["outcome"] if out else "no_pair"
        conf[(want, got)] += 1
        rows.append({"case": name, "expected": want, "got": got, "reasons": out[0]["reasons"] if out else []})
        print(f"{'ok ' if got == want else 'ERR'} E {name:26s} expected {want:15s} got {got}")
    return rows, conf


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    vrows, v = run_variants()
    crows, conf = run_cross()
    n_c = len(CROSS_CASES)
    summ = {
        "variant": {"cases": len(VARIANT_CASES), "values": v["res_total"] + v["ambig_total"],
                    "exact_cell_accuracy": v["res_ok"] / v["res_total"],
                    "ambiguity_kept": v["ambig_ok"] / v["ambig_total"], "wrong_alignments": v["wrong"],
                    "unresolved_rate_on_resolvable": v["unresolved"] / v["res_total"]},
        "cross_text": {"pairs": n_c, "outcome_accuracy": sum(k for (w, g), k in conf.items() if w == g) / n_c,
                       "false_inconsistent": sum(k for (w, g), k in conf.items() if g == "inconsistent" and w != g),
                       "confusion": {f"{w}->{g}": k for (w, g), k in conf.items()}},
        "note": "development fixtures (labels by construction); not natural, not held-out"}
    print(json.dumps(summ, indent=1))
    if a.out:
        json.dump({"summary": summ, "variant_cases": vrows, "cross_cases": crows}, open(a.out, "w", encoding="utf-8"),
                  indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
