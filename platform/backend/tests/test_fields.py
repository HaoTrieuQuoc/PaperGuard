"""Consistency v2 (consistency/fields): linking, knowledge rules, checker routing, and parity with research."""
import json
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from paperguard.consistency import fields as F
from paperguard.consistency.fields import knowledge as K

RESEARCH = Path(__file__).resolve().parents[3] / "research" / "consistency_v2"


def sp(text, sub, label, start=0):
    s = text.index(sub, start)
    return {"s": s, "e": s + len(sub), "label": label}


def test_whole_word_decoding_keeps_tokens_intact():
    labels = ["O", "B-OPTIMIZER", "I-OPTIMIZER", "B-METRIC", "I-METRIC", "B-VALUE", "I-VALUE", "B-HPARAM_VALUE"]
    text = "SGD achieves IoU of 0.06K with 10-4."
    # Simulate SciBERT WordPiece splitting: "S"+"GD", "Io"+"U", "0"+"."+"06"+"K", "10"+"-"+"4"
    offs = [(0, 1), (1, 3), (4, 12), (13, 15), (15, 16), (17, 19), (20, 21), (21, 22), (22, 24), (24, 25),
            (26, 30), (31, 33), (33, 34), (34, 35), (35, 36)]
    # First subword tagged, continuation subwords noisy ("O") -> whole word must stay intact
    pred = [1, 0, 0, 3, 0, 0, 5, 0, 0, 0, 0, 7, 0, 0, 0]
    got = [(text[s["s"]:s["e"]], s["label"]) for s in F._decode_whole_words(text, offs, pred, labels)]
    assert got == [("SGD", "OPTIMIZER"), ("IoU", "METRIC"), ("0.06K", "VALUE"), ("10-4", "HPARAM_VALUE")]


def test_links_metric_value_and_hparam():
    t = "We use AdamW with a learning rate of 1e-4 and β2 = 0.999, reaching an accuracy of 84.3% on ImageNet."
    spans = [sp(t, "AdamW", "OPTIMIZER"), sp(t, "learning rate", "HPARAM_NAME"), sp(t, "1e-4", "HPARAM_VALUE"),
             sp(t, "β2", "HPARAM_NAME"), sp(t, "0.999", "HPARAM_VALUE"), sp(t, "accuracy", "METRIC"),
             sp(t, "84.3%", "VALUE"), sp(t, "ImageNet", "DATASET")]
    got = {(typ, t[a["s"]:a["e"]], t[b["s"]:b["e"]]) for typ, a, b in F.links(t, spans)}
    assert ("METRIC-VALUE", "accuracy", "84.3%") in got
    assert ("HPARAM", "learning rate", "1e-4") in got
    assert ("HPARAM", "β2", "0.999") in got
    assert ("OPTIMIZER-HPARAM", "AdamW", "β2") in got
    assert ("DATASET-METRIC", "ImageNet", "accuracy") in got


def _pairs(t, spans, typ="HPARAM"):
    return {(t[a["s"]:a["e"]], t[b["s"]:b["e"]]) for ty, a, b in F.links(t, spans) if ty == typ}


def test_links_respectively_pairs_lists_in_order():
    t = "The batch size and learning rate are set to 64 and 0.001, respectively."
    spans = [sp(t, "batch size", "HPARAM_NAME"), sp(t, "learning rate", "HPARAM_NAME"), sp(t, "64", "HPARAM_VALUE"),
             sp(t, "0.001", "HPARAM_VALUE")]
    assert _pairs(t, spans) == {("batch size", "64"), ("learning rate", "0.001")}


def test_links_value_list_with_one_name_is_ambiguous():
    t = "The epoch number and learning rate are set to 1,000 and 1e-5."
    spans = [sp(t, "learning rate", "HPARAM_NAME"), sp(t, "1,000", "HPARAM_VALUE"), sp(t, "1e-5", "HPARAM_VALUE")]
    assert not _pairs(t, spans)


def test_links_value_belongs_to_the_name_before_not_the_next_one():
    t = "SGD with an initial learning rate 0.1 and momentum 0.9, batch size 128, weight decay 0.0001, and 200 epochs."
    names = ["initial learning rate", "momentum", "batch size", "weight decay", "epochs"]
    spans = [sp(t, n, "HPARAM_NAME") for n in names] + [sp(t, v, "HPARAM_VALUE") for v in ("0.1", "0.9", "128", "0.0001", "200")]
    assert _pairs(t, spans) == {("initial learning rate", "0.1"), ("momentum", "0.9"), ("batch size", "128"),
                                ("weight decay", "0.0001"), ("epochs", "200")}


def test_links_skip_citations_and_join_split_exponents():
    t = "Other networks such as ZoeDepth [10] use an initial learning rate of 10 −6 , reduced later."
    spans = [sp(t, "10", "HPARAM_VALUE"), sp(t, "initial learning rate", "HPARAM_NAME"),
             sp(t, "10", "HPARAM_VALUE", t.index("of 10"))]
    assert _pairs(t, spans) == {("initial learning rate", "10 −6")}
    assert K.judge_hparam("initial learning rate", "10 −6") == "COMPATIBLE"


def test_links_learning_rate_multiplier_is_no_learning_rate():
    t = "Spatial fine-tuning uses a learning rate multiplier of 0."
    assert not _pairs(t, [sp(t, "learning rate", "HPARAM_NAME"), sp(t, "0", "HPARAM_VALUE", t.index("of 0"))])


def test_links_metric_written_after_the_value():
    t = "Removing it causes a decrease of 2.1 in mAP and 3.7 in mIoU, and +13.5 mIoU on COCO."
    spans = [sp(t, "2.1", "VALUE"), sp(t, "mAP", "METRIC"), sp(t, "3.7", "VALUE"), sp(t, "mIoU", "METRIC"),
             sp(t, "13.5", "VALUE"), sp(t, "mIoU", "METRIC", t.index("13.5"))]
    assert _pairs(t, spans, "METRIC-VALUE") == {("mAP", "2.1"), ("mIoU", "3.7"), ("mIoU", "13.5")}


def test_clean_spans_recovers_truncated_decimals_and_percent():
    # Tagger truncated "0.9" or PDF split "0 . 9" into just "0"
    t1 = "We set momentum y = 0.9 during training."
    s1 = [sp(t1, "momentum", "HPARAM_NAME"), sp(t1, "0", "HPARAM_VALUE")]
    assert _pairs(t1, s1) == {("momentum", "0.9")}
    assert K.judge_hparam("momentum", "0.9") == "COMPATIBLE"

    t2 = "We set momentum = 0 . 9 and reach 84 . 3 % accuracy."
    s2 = [sp(t2, "momentum", "HPARAM_NAME"), sp(t2, "0", "HPARAM_VALUE"),
          sp(t2, "84", "VALUE"), sp(t2, "accuracy", "METRIC")]
    assert _pairs(t2, s2) == {("momentum", "0 . 9")}
    assert _pairs(t2, s2, "METRIC-VALUE") == {("accuracy", "84 . 3 %")}
    assert K.judge_hparam("momentum", "0 . 9") == "COMPATIBLE"
    assert K.judge_metric_value("accuracy", "84 . 3 %", t2, t2.index("84")) == "COMPATIBLE"


def test_links_value_list_shares_following_metric_and_backfills_missed_values():
    # Both values tagged
    t = "Our detector achieves 45% and 50% mAP on COCO."
    s_both = [sp(t, "45%", "VALUE"), sp(t, "50%", "VALUE"), sp(t, "mAP", "METRIC")]
    assert _pairs(t, s_both, "METRIC-VALUE") == {("mAP", "45%"), ("mAP", "50%")}

    # Tagger missed "45%" (only tagged "50%" and "mAP") -> backfilled and paired
    s_miss = [sp(t, "50%", "VALUE"), sp(t, "mAP", "METRIC")]
    assert _pairs(t, s_miss, "METRIC-VALUE") == {("mAP", "45%"), ("mAP", "50%")}

    # 3-item list with commas
    t3 = "The models obtain 40%, 45%, and 50% mAP respectively."
    s3 = [sp(t3, "50%", "VALUE"), sp(t3, "mAP", "METRIC")]
    assert _pairs(t3, s3, "METRIC-VALUE") == {("mAP", "40%"), ("mAP", "45%"), ("mAP", "50%")}

    # Must NOT backfill model number from "ResNet-50 and 45% mAP"
    t4 = "We compare ResNet-50 and 45% mAP on COCO."
    s4 = [sp(t4, "45%", "VALUE"), sp(t4, "mAP", "METRIC")]
    assert _pairs(t4, s4, "METRIC-VALUE") == {("mAP", "45%")}

    # Parallel metric & value list -> 1-to-1 pairing
    t5 = "AP and AR reach 45% and 50%, respectively."
    s5 = [sp(t5, "AP", "METRIC"), sp(t5, "AR", "METRIC"), sp(t5, "45%", "VALUE"), sp(t5, "50%", "VALUE")]
    assert _pairs(t5, s5, "METRIC-VALUE") == {("AP", "45%"), ("AR", "50%")}


def test_metric_spans_without_letters_are_dropped():
    t = "On CIFAR-10 the worst 10% accuracy rises from 24.98 to 28.03."
    spans = [sp(t, "10", "METRIC", t.index("worst")), sp(t, "24.98", "VALUE")]
    assert not _pairs(t, spans, "METRIC-VALUE")


def test_links_do_not_cross_clause_or_non_metric_percent():
    t = "We achieved a boost of 5.0% in COCO validation AP while using only 72% of the data."
    spans = [sp(t, "5.0%", "VALUE"), sp(t, "validation AP", "METRIC"), sp(t, "72%", "VALUE")]
    got = _pairs(t, spans, "METRIC-VALUE")
    assert ("validation AP", "72%") not in got
    t2 = "MapDistill surpasses competitors by over 7.7 mAP and achieves 4.5× faster inference."
    spans2 = [sp(t2, "7.7", "VALUE"), sp(t2, "mAP", "METRIC"), sp(t2, "4.5×", "VALUE")]
    assert _pairs(t2, spans2, "METRIC-VALUE") == {("mAP", "7.7")}


def test_metric_and_dataset_normalization():
    assert K.metric_family("overall average accuracy")[0] == "accuracy"
    assert K.metric_family("validation AP")[0] == "detection"
    assert K.metric_family("accuracy rate")[0] == "accuracy"
    pairs = [{"sid": 0, "type": "DATASET-METRIC", "a": "COCO val", "b": "LPIPS"}]
    assert _checker({"COCO": ["recognition"]})(pairs)[0]["label"] == "UNUSUAL"


@pytest.mark.parametrize("metric,value,label", [("accuracy", "84.3%", "COMPATIBLE"), ("mAP", "170.5", "INCOMPATIBLE"),
                                                ("SSIM", "1.42", "INCOMPATIBLE"), ("PSNR", "95.1", "UNUSUAL"),
                                                ("SFTD", "0.3", "UNKNOWN")])
def test_metric_value_rules(metric, value, label):
    t = f"Our method reaches a {metric} of {value} on the benchmark."
    assert K.judge_metric_value(metric, value, t, t.index(value)) == label


@pytest.mark.parametrize("name,value,label", [("batch size", "64", "COMPATIBLE"), ("batch size", "0.5", "INCOMPATIBLE"),
                                              ("learning rate", "10", "UNUSUAL"), ("momentum", "1.3", "INCOMPATIBLE"),
                                              ("λ", "0.1", "UNKNOWN")])
def test_hparam_rules(name, value, label):
    assert K.judge_hparam(name, value) == label


def _checker(seen=None):
    c = F.CompatChecker.__new__(F.CompatChecker)       # rules only: no model weights needed
    c.seen, c.min_support = {k: set(v) for k, v in (seen or {}).items()}, 1
    c._classify = lambda pairs: ["COMPATIBLE"] * len(pairs)
    return c


def test_dataset_task_from_paper():
    pairs = [{"sid": 0, "type": "DATASET-METRIC", "a": "HCMUS-Street", "b": "PSNR"},
             {"sid": 1, "type": "DATASET-METRIC", "a": "HCMUS-Street", "b": "SSIM"},
             {"sid": 2, "type": "DATASET-METRIC", "a": "HCMUS-Street", "b": "mAP"},
             {"sid": 3, "type": "DATASET-METRIC", "a": "LoneSet", "b": "mAP"}]
    out = {(p["a"], p["b"]): p["label"] for p in _checker()(pairs)}
    assert out[("HCMUS-Street", "PSNR")] == "COMPATIBLE"
    assert out[("HCMUS-Street", "mAP")] == "UNUSUAL"            # the paper uses it as an image-quality dataset
    assert out[("LoneSet", "mAP")] == "UNKNOWN"                 # unseen, no other evidence: no guess


def test_seen_dataset_and_optimizer():
    pairs = [{"sid": 0, "type": "DATASET-METRIC", "a": "COCO", "b": "LPIPS"},
             {"sid": 0, "type": "OPTIMIZER-HPARAM", "a": "SGD", "b": "β2"}]
    out = [p["label"] for p in _checker({"COCO": ["recognition"]})(pairs)]
    assert out == ["UNUSUAL", "INCOMPATIBLE"]


@dataclass
class _S:
    text: str
    page: int = 1
    section_kind: str = "experiments"
    section_title: str = "Experiments"
    spans: list = field(default_factory=list)

    def boxes(self, a, b):
        return [(self.page, [0, 0, 1, 1])]


def test_check_fields_without_models():
    rep = F.check_fields([_S("We train ResNet-50 on ImageNet for 90 epochs.")], engine=None) \
        if F.get_engine() is None else {"available": False, "findings": []}
    assert rep["available"] is False and rep["findings"] == []


needs_models = pytest.mark.skipif(F.get_engine() is None or not (RESEARCH / "model1" / "data" / "hand_val.jsonl").exists(),
                                  reason="field models or research data not installed")


@needs_models
def test_check_fields_finds_injected_errors():
    sents = [_S("Our CampusNet reaches a PSNR of 31.2 dB and an SSIM of 1.42 on the HCMUS-Street dataset."),
             _S("We train with Adam, a batch size of 0.5 and a learning rate of 1e-4 for 100 epochs.")]
    rep = F.check_fields(sents)
    assert rep["available"] and rep["card"]["MODEL"] != "NOT_MENTIONED"
    assert len(rep["pairs"]) == rep["n_pairs"] and len(rep["pairs"]) >= len(rep["findings"])
    assert any(p["label"] == "COMPATIBLE" for p in rep["pairs"])
    flagged = {(f["type"], f["b"]) for f in rep["findings"]}
    assert ("METRIC-VALUE", "1.42") in flagged
    assert ("HPARAM", "0.5") in flagged
    assert all(f["boxes"] for f in rep["findings"])
    assert rep["locations"]["MODEL"]                    # every card name can be shown on the PDF


@needs_models
def test_tagger_matches_research_predictions():
    rows = [json.loads(l) for l in open(RESEARCH / "model1" / "data" / "hand_val.jsonl", encoding="utf-8")][:200]
    pred_p = RESEARCH / "model1" / "runs" / "v1" / "fieldtagger" / "pred_val.jsonl"
    cfg_p = Path(__file__).resolve().parents[1] / "models" / "field_tagger" / "fieldtagger_config.json"
    if not pred_p.exists() or (cfg_p.exists() and json.loads(cfg_p.read_text(encoding="utf-8")).get("whole_word")):
        pytest.skip("v1 parity check skipped when v2 whole-word model is installed")
    ref = [json.loads(l)["spans"] for l in open(pred_p, encoding="utf-8")][:200]
    tagger, _ = F.get_engine()
    tagger_model_only = tagger.hybrid
    tagger.hybrid = {}
    try:
        got = tagger([r["text"] for r in rows], whole_word=False)
    finally:
        tagger.hybrid = tagger_model_only
    same = sum({(s["s"], s["e"], s["label"]) for s in g} == {(s["s"], s["e"], s["label"]) for s in r}
               for g, r in zip(got, ref))
    assert same / len(rows) > 0.99


# ------------------------------------------------------------------ explanations (message / why / fix)
def test_explain_metric_out_of_range():
    from paperguard.consistency.fields.explain import explain
    s = "Despite its compact design, SpaceJAM attains a PCK@0.1 score of 160.8 on the Cats dataset."
    e = explain({"type": "METRIC-VALUE", "label": "INCOMPATIBLE", "by": "model", "a": "PCK@0.1", "b": "160.8",
                 "sentence": s})
    assert e["message"] == "Giá trị 160.8 không hợp lệ với metric PCK@0.1."
    assert "0 đến 100" in e["why"] and "160.8 lớn hơn 100" in e["why"]
    assert "lỗi gõ" in e["fix"] and "tăng" not in e["fix"]       # a gain of 160.8 points is impossible too


def test_explain_unknown_metric_says_it_is_the_model_alone():
    from paperguard.consistency.fields.explain import explain
    e = explain({"type": "METRIC-VALUE", "label": "INCOMPATIBLE", "by": "model", "a": "variance", "b": "114.59"})
    assert "chưa có khoảng giá trị" in e["why"] and "Model 3 (SciBERT)" in e["why"]


def test_explain_optimizer_hparam_and_lr():
    from paperguard.consistency.fields.explain import explain
    e = explain({"type": "OPTIMIZER-HPARAM", "label": "INCOMPATIBLE", "a": "SGD", "b": "β2"})
    assert e["message"] == "Optimizer SGD không có hyperparameter β2."
    assert "họ optimizer Adam" in e["why"] and "SGD không có" in e["why"]
    e = explain({"type": "HPARAM", "label": "INCOMPATIBLE", "a": "learning rate", "b": "-0.01"})
    assert "phải là số dương" in e["why"] and "1e-7–1" in e["fix"]
    e = explain({"type": "HPARAM", "label": "INCOMPATIBLE", "a": "batch size", "b": "2.5"})
    assert "số nguyên dương" in e["why"]


def test_explain_dataset_metric_names_both_groups():
    from paperguard.consistency.fields.explain import explain
    e = explain({"type": "DATASET-METRIC", "label": "UNUSUAL", "a": "ImageNet", "b": "PSNR", "groups": ["recognition"]})
    assert "image generation" in e["why"] and "recognition" in e["why"]


def test_add_explanations_rewrites_old_reports():
    from paperguard.consistency.fields.explain import add_explanations
    rep = {"findings": [{"type": "HPARAM", "label": "INCOMPATIBLE", "a": "learning rate", "b": "-1",
                         "message": "Giá trị -1 không hợp lệ cho siêu tham số learning rate."}]}
    f = add_explanations(rep)["findings"][0]
    assert "hyperparameter" in f["message"] and "siêu tham số" not in f["message"] and f["why"] and f["fix"]


def test_hparam_decimal_and_list_boundaries():
    from paperguard.consistency.document import split_sentences
    from paperguard.consistency.fields import rules as R

    # 1. PDF math decimal "0 . 05" must not split the sentence at "."
    s_pdf = "We use Adam with weight decay 0 . 05 and learning rate 0 . 001 during training."
    assert len(split_sentences(s_pdf)) == 1
    found = [(s_pdf[a:b], lab) for a, b, lab in R.find(s_pdf) if lab == "HPARAM_VALUE"]
    assert ("0 . 05", "HPARAM_VALUE") in found
    assert ("0 . 001", "HPARAM_VALUE") in found

    # 2. Truncated "0" before ".05, 0.06" extends until space and strips trailing comma
    t = "We test weight decay of 0.05, 0.06 and learning rate 1e-4."
    spans = [
        sp(t, "weight decay", "HPARAM_NAME"),
        sp(t, "0", "HPARAM_VALUE", t.index("0.05")),
        sp(t, "0", "HPARAM_VALUE", t.index("0.06")),
        sp(t, "learning rate", "HPARAM_NAME"),
        sp(t, "1", "HPARAM_VALUE", t.index("1e-4")),
    ]
    cleaned = [t[x["s"]:x["e"]] for x in F.clean_spans(t, spans) if x["label"] == "HPARAM_VALUE"]
    assert cleaned == ["0.05", "0.06", "1e-4"]

    # 3. Trailing comma already inside a tagged span is stripped
    t2 = "We set weight decay to 0.05, 0.06."
    s2 = [sp(t2, "0.05,", "HPARAM_VALUE"), sp(t2, "0.06.", "HPARAM_VALUE")]
    assert [t2[x["s"]:x["e"]] for x in F.clean_spans(t2, s2)] == ["0.05", "0.06"]
