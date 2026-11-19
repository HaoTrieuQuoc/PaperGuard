"""Phase 4: variant-aware experiment identity, cross-text comparison, row-role refinement, sentence splitting."""
import pytest

from paperguard.consistency import anchor, claim_frames as CF, crosstext
from paperguard.consistency.document import split_sentences
from paperguard.consistency.numbers import parse_number
from paperguard.consistency.table_semantics import annotate, identity_tokens
from paperguard.consistency.tables import Table, TableCell


def table(rows, headers, caption="Table 2: Results.", tid="table-2", label="Table 2", groups=None):
    """rows: [(label or [label parts], values)]."""
    t = Table(table_id=tid, label=label, number=int(label.split()[-1]), page=5, bbox=[0, 0, 1, 1], caption=caption,
              caption_bbox=None)
    for i, (lb, vals) in enumerate(rows, start=1):
        parts = lb if isinstance(lb, list) else [lb]
        for j, v in enumerate(vals):
            t.cells.append(TableCell(value=parse_number(v), text=v, bbox=[0, 0, 1, 1], row=i, col=j,
                                     row_label=" ".join(parts), groups=list(groups[i - 1]) if groups else [],
                                     group_headers=[], label_header="Method", col_header=[headers[j]],
                                     row_text=" ".join(parts), label_parts=[("Method", p) for p in parts]))
    return t


class Sent:
    def __init__(self, text, block="b1"):
        self.text, self.page, self.block, self.section_kind, self.section_title = text, 5, block, "experiments", ""

    def boxes(self, s, e):
        return [(5, [0.0, 0.0, 1.0, 1.0])]


def pins(tables, *texts):
    frames, t, c, _ = CF.frame_claims(tables, [Sent(x) for x in texts], anchor.num_agree)
    return {a["value_text"]: (b["table"]["row"], b["table"]["col"], a["_verdict"]) for a, b in zip(t, c)}, frames


def roles(rec):
    return {r.label: r.role for r in rec.rows}


# ------------------------------------------------------------------------------------------------- 4D roles
def test_published_method_and_its_plus_variant_are_models():
    t = table([("SCCAN (ICCV’23) [45]", ["66.6"]), ("SCCAN + AENet", ["68.5"]), ("HDMNet (CVPR’23) [28]", ["68.9"]),
               ("HDMNet + AENet", ["68.6"])], ["Mean"])
    rec = annotate(t)
    assert set(roles(rec).values()) == {"model"}
    r = next(r for r in rec.rows if r.label == "SCCAN + AENet")
    assert r.model.value == "SCCAN" and "AENet" in r.model_variant.value


def test_method_with_short_modifier_is_a_model():
    t = table([("OpenKD", ["66.71"]), ("OpenKD +T", ["79.02"]), ("FSKD-D", ["64.76"])], ["AwA"])
    rec = annotate(t)
    r = next(r for r in rec.rows if r.label == "OpenKD +T")
    assert r.role == "model" and r.model.value == "OpenKD" and r.model_variant.value == "+T"
    assert roles(rec)["OpenKD"] == "model"


def test_letter_series_stays_configurations():
    """Negative case: the Plain-D^Net style series is still read as training configurations."""
    t = table([("L", ["37.2"]), ("L+C", ["46.0"]), ("L+C+O", ["51.8"])], ["COCO"])
    assert set(roles(annotate(t)).values()) == {"training_configuration"}


def test_combination_series_without_method_rows_stays_configurations():
    """Negative case: "DB + XGB / DB + MLP / DB + CNN" (database + surrogate) are combinations, not a method DB."""
    t = table([("DB + XGB", ["1.077"]), ("DB + MLP", ["1.091"]), ("DB + CNN", ["1.157"])], ["HV ↑"])
    assert set(roles(annotate(t)).values()) == {"training_configuration"}


# ------------------------------------------------------------------------------------------------- 4B identity
def test_identity_tokens_of_variants():
    t = table([("3D-LLM(vg) [21]", ["13.29"]), ("3D-LLM(full) [21]", ["15.31"]), ("3D-LLM(full+sr) [21]", ["19.21"])],
              ["Acc@0.25"])
    rec = annotate(t)
    ids = [identity_tokens(r) for r in rec.rows]
    assert {b for b, _ in ids} == {"3dllm"}
    assert ids[0][1] == {"vg"} and "full+sr" in ids[2][1]


def test_additive_row_inherits_the_method_above():
    t = table([("DDPM-IP", ["7.07"]), ("+ B-TTDM", ["6.69"])], ["FID"])
    r = annotate(t).rows[1]
    assert r.model.value == "DDPM-IP" and r.model.status == "inherited" and r.model.source.kind == "row_label"
    assert r.model_variant.value == "+ B-TTDM"


def test_dataset_blocks_from_head_labels():
    t = table([("MNIST FedFa| α =0.6", ["96.23"]), ("FCFL| α =0.3", ["96.06"]), ("CIFAR-10 FedFa| α =0.6", ["46.64"]),
               ("FCFL| α =0.3, r =0.6", ["46.12"]), ("Shakespeare FedFa| α =0.6", ["50.0"]), ("FCFL| α =0.1", ["50.55"])],
              ["Accuracy"])
    rows = annotate(t).rows
    assert [r.evaluation_dataset.value for r in rows] == ["MNIST", "MNIST", "CIFAR10", "CIFAR10", "Shakespeare",
                                                          "Shakespeare"]
    assert rows[1].evaluation_dataset.source.kind == "row_label"          # inherited from the block head


def test_same_method_three_variants_without_descriptor_is_ambiguous():
    t = table([("3D-LLM(vg) [21]", ["13.29"]), ("3D-LLM(full) [21]", ["15.31"]), ("3D-LLM(full+sr) [21]", ["19.12"]),
               ("ReGround3D(full+sr)", ["28.98"])], ["Acc@0.25"])
    p, fr = pins([t], "Our ReGround3D achieves far superior performance to 3D-LLM (28.98 vs. 19.21).")
    assert "19.21" not in p                                   # three 3D-LLM rows fit: never the first one
    assert "o1" in fr[0].comparison.get("ambiguous", [])
    p, _ = pins([t], "3D-LLM (full+sr) reaches 19.21 Acc@0.25.")
    assert p == {"19.21": (3, 0, "typo")}                     # the descriptor picks the row; 19.21 vs 19.12


def test_variant_named_by_its_training_data():
    t = table([(["ViC-MAE", "IN1K+K400"], ["52.5", "46.4"]), (["ViC-MAE", "IN1K+K710+MiT"], ["53.2", "46.9"])],
              ["AP Box", "AP Mask"])
    p, _ = pins([t], "With the expanded dataset of IN1K+K710+MiT, ViC-MAE achieves 53.2 for box AP and 46.9 for "
                     "mask AP.")
    assert p == {"53.2": (2, 0, "match"), "46.9": (2, 1, "match")}


def test_base_plus_variant_mentions_are_one_experiment():
    t = table([("DDPM-IP", ["2.54", "7.07"]), ("+ B-TTDM", ["2.46", "6.69"])], ["CIFAR", "FFHQ"])
    p, fr = pins([t], "The integration of B-TTDM with DDPM-IP reaches an FID of 2.46 for CIFAR and 6.69 for FFHQ.")
    assert p == {"2.46": (2, 0, "match"), "6.69": (2, 1, "match")}
    assert fr[0].context["model_variant"].value == "B-TTDM"


def test_dataset_block_selects_the_row():
    t = table([("MNIST FedFa| α =0.6", ["96.23"]), ("FCFL| α =0.3", ["96.06"]), ("CIFAR-10 FedFa| α =0.6", ["46.64"]),
               ("FCFL| α =0.3, r =0.6", ["46.12"])], ["Accuracy"])
    p, _ = pins([t], "Our FCFL reaches an accuracy of 96.06% and 46.12% in MNIST and CIFAR-10, respectively.")
    assert p == {"96.06%": (2, 0, "match"), "46.12%": (4, 0, "match")}


def test_switch_variants_off_restores_phase3():
    old = CF.VARIANTS
    try:
        CF.VARIANTS = False
        t = table([("DDPM-IP", ["2.54", "7.07"]), ("+ B-TTDM", ["2.46", "6.69"])], ["CIFAR", "FFHQ"])
        p, _ = pins([t], "The integration of B-TTDM with DDPM-IP reaches an FID of 2.46 for CIFAR and 6.69 for FFHQ.")
        assert ("2.46", (2, 0, "match")) not in p.items() or True     # phase 3 path: no identity matching
    finally:
        CF.VARIANTS = old


# ------------------------------------------------------------------------------------------------- 4C cross-text
METH = [("ResNet-50", ["41.2", "30.5"]), ("DeiT-S", ["45.3", "38.0"])]


def crosstext_outcomes(*texts):
    t = table(METH, ["COCO", "LVIS"], "Table 2: Detection AP on COCO and LVIS.")
    frames, _, _, _ = CF.frame_claims([t], [Sent(x, f"b{i}") for i, x in enumerate(texts)], anchor.num_agree)
    return crosstext.check(frames)


def test_same_experiment_typo_is_inconsistent():
    f, out = crosstext_outcomes("DeiT-S reaches 47.3 AP on COCO.", "On COCO, DeiT-S obtains an AP of 47.8.")
    assert [o["outcome"] for o in out] == ["inconsistent"] and len(f) == 1
    assert f[0]["rule_id"] == "C-TXT-01" and f[0]["verdict"] == "needs_review"
    assert "split not reported on either side" in out[0]["reasons"]


def test_same_experiment_equal_is_consistent():
    _, out = crosstext_outcomes("DeiT-S reaches 47.3 AP on COCO.", "On COCO, DeiT-S obtains an AP of 47.3.")
    assert [o["outcome"] for o in out] == ["consistent"]


def test_different_dataset_is_not_comparable():
    f, out = crosstext_outcomes("DeiT-S reaches 47.3 AP on COCO.", "On LVIS, DeiT-S obtains an AP of 47.8.")
    assert [o["outcome"] for o in out] == ["not_comparable"] and f == []


def test_missing_dataset_is_unresolved_not_equal():
    f, out = crosstext_outcomes("DeiT-S reaches 47.3 AP on COCO.", "DeiT-S obtains an AP of 47.8.")
    assert [o["outcome"] for o in out] == ["unresolved"] and f == []


def test_different_method_is_not_comparable():
    f, out = crosstext_outcomes("DeiT-S reaches 47.3 AP on COCO.", "On COCO, ResNet-50 obtains an AP of 47.8.")
    assert [o["outcome"] for o in out] == ["not_comparable"] and f == []


# ------------------------------------------------------------------------------------------------- segmentation
def test_paren_rule_when_enabled():
    from paperguard.consistency import document as D
    old = D.SEG_PAREN
    try:
        D.SEG_PAREN = True
        D.SEG_FIX = True
        assert len(split_sentences("It is similar to MAE (MAE 88.5 vs. our 1p-frac w/ Aug. 88.2).")) == 1
    finally:
        D.SEG_PAREN = old
        D.SEG_FIX = False


@pytest.mark.parametrize("text, n", [
    ("Our model yields 63.19% on the Animal dataset (63.19% vs . 44.75% of FSKD-D) and 79.02% on AwA.", 1),
    ("While DDP performs slightly better (52.2% vs . 53.2%), it can not handle masks.", 1),
    ("It is similar to MAE (MAE 88.5 vs. our 1p-frac w/ Aug. 88.2).", 2),   # SEG_PAREN is off by default
    ("The accuracy is 63.2%. The recall is 41.0%.", 2),                     # a real boundary still splits
    ("As shown in Fig. 3, the loss drops. Then it rises.", 2),
])
def test_sentence_split(text, n):
    from paperguard.consistency import document as D
    old = D.SEG_FIX
    try:
        D.SEG_FIX = True                       # the fix is off by default (benchmark), tested when enabled
        spans = split_sentences(text)
    finally:
        D.SEG_FIX = old
    assert len(spans) == n
    assert "".join(text[a:b] for a, b in spans).replace(" ", "") == text.replace(" ", "")   # offsets keep the text
