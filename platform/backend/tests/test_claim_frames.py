"""Phase 3: claim frames (several related numbers in one sentence) and their table evidence."""
import json
import os
from pathlib import Path

import pytest

from paperguard.consistency import anchor, claim_frames as CF, schema as S
from paperguard.consistency.numbers import parse_number
from paperguard.consistency.tables import Table, TableCell

CAP = ("Table 1: Performance with growing number of datasets. We train our FooNet under a strict multi-dataset "
       "setting. ◦ : method w/o our FooNet, • : method w/ our FooNet. Single: single-dataset training, mAP is the mean "
       "AP across datasets.")
CONFIG_ROWS = [("◦", "Single", ["45.6", "33.6", "32.2", "37.1"]), ("◦", "C+L+O", ["44.2", "29.1", "27.4", "33.6"]),
               ("•", "L", ["37.2", "33.3", "13.4", "28.0"]), ("•", "L+C", ["46.0", "33.2", "14.2", "31.1"]),
               ("•", "L+C+O", ["51.8", "39.9", "33.2", "41.6"]), ("•", "L+C+O+D", ["51.9", "40.9", "33.3", "42.0"])]
METHOD_ROWS = [(None, "ResNet-50", ["41.2", "30.5", "35.9"]), (None, "DeiT-S", ["45.3", "38.0", "41.7"]),
               (None, "ViT-B", ["47.0", "39.0", "43.0"])]


def table(rows, headers, caption, tid="table-1", label="Table 1"):
    t = Table(table_id=tid, label=label, number=int(label.split()[-1]), page=5, bbox=[0, 0, 1, 1], caption=caption,
              caption_bbox=None)
    for i, (mk, lb, vals) in enumerate(rows, start=1):
        parts = ([("Method", mk)] if mk else []) + [("Method", lb)]
        for j, v in enumerate(vals):
            t.cells.append(TableCell(value=parse_number(v), text=v, bbox=[0, 0, 1, 1], row=i, col=j,
                                     row_label=f"{mk} {lb}" if mk else lb, groups=[], group_headers=[],
                                     label_header="Method", col_header=[headers[j]], row_text=lb, label_parts=parts))
    return t


class Sent:
    def __init__(self, text, block="b1"):
        self.text, self.page, self.block, self.section_kind, self.section_title = text, 5, block, "experiments", ""

    def boxes(self, s, e):
        return [(5, [0.0, 0.0, 1.0, 1.0])]


@pytest.fixture
def configs():
    return table(CONFIG_ROWS, ["COCO", "LVIS", "O365", "mAP"], CAP)


@pytest.fixture
def methods():
    return table(METHOD_ROWS, ["COCO", "LVIS", "Avg"], "Table 2: Detection AP on COCO and LVIS. Avg is the mean AP "
                 "across datasets.", "table-2", "Table 2")


def run(tables, *texts):
    return CF.frame_claims(tables, [Sent(t) for t in texts], anchor.num_agree)


def pins(texts, cells):
    return {t["value_text"]: (c["table"]["row"], c["table"]["col"], t["_verdict"]) for t, c in zip(texts, cells)}


# ------------------------------------------------------------------------------------------------- 3B frames
def test_progression_is_one_frame_with_four_observations(configs):
    frames, texts, cells, _ = run([configs], "Starting from training on a single dataset, LVIS, the performance on COCO "
                                             "improved from 37.2% to 46.0%, 51.8%, and 51.9%.")
    assert len(frames) == 1
    f = frames[0]
    assert f.claim_type == "performance_progression" and len(f.observations) == 4
    assert f.comparison["order"] == [0, 1, 2, 3]
    assert f.context["evaluation_dataset"].value == "COCO"
    assert f.context["training_datasets"].value == "LVIS"          # "training on ... LVIS": not the evaluation set
    assert [o.provenance["span"] for o in f.observations] == f.evidence_spans
    assert f.validate() == []
    back = S.loads(S.dumps(f))
    assert isinstance(back, S.ClaimFrame) and len(back.observations) == 4


def test_plain_det_acceptance_mapping_and_shared_context(configs):
    frames, texts, cells, _ = run([configs], "Starting from training on a single dataset, LVIS, the performance on COCO "
                                             "improved from 37.2% to 46.0%, 51.8%, and 51.9%.")
    assert pins(texts, cells) == {"37.2%": (3, 0, "match"), "46.0%": (4, 0, "match"), "51.8%": (5, 0, "match"),
                                  "51.9%": (6, 0, "match")}
    f = frames[0]
    assert [o.context["training_configuration"].value for o in f.observations] == ["L", "L+C", "L+C+O", "L+C+O+D"]
    assert f.context["model"].value == "FooNet" and f.context["model"].status == "inherited"
    assert f.context["metric"].value == "AP"                        # from the caption, through the aligned cells
    assert f.context["model"].source.kind == "table_cell"
    assert all(c["table"]["col"] != 3 for c in cells)              # the mAP column stays apart


@pytest.mark.parametrize("text, ctype", [
    ("Performance increased from 37.2% to 46.0%.", "from_to_comparison"),
    ("Performance ranged from 37.2% to 51.9%.", "numerical_range"),
    ("The results were 37.2%, 46.0%, 51.8%, and 51.9%.", "ordered_list"),
    ("On COCO, ResNet-50 achieved 41.2%, while DeiT-S achieved 45.3%.", "explicit_model_comparison"),
    ("DeiT-S reaches 45.3 and 38.0 on COCO and LVIS, respectively.", "multi_dataset_result"),
    ("DeiT-S obtains a mean AP of 41.7 across datasets.", "aggregate_result"),
    ("DeiT-S reaches 45.3.", "single_result"),
])
def test_claim_types(methods, text, ctype):
    frames, _, _, _ = run([methods], text)
    assert frames[0].claim_type == ctype


# ------------------------------------------------------------------------------------------------- 3C alignment
def test_one_typo_in_a_series_is_a_typo_pin(configs):
    _, texts, cells, _ = run([configs], "The performance on COCO improved from 37.2% to 46.0%, 51.3%, and 51.9%.")
    p = pins(texts, cells)
    assert p["51.3%"] == (5, 0, "typo") and p["37.2%"][2] == "match"


def test_series_with_two_errors_stays_unaligned(configs):
    _, texts, _, _ = run([configs], "The performance on COCO improved from 37.2% to 46.9%, 51.3%, and 51.9%.")
    assert texts == []


def test_series_without_dataset_or_metric_stays_unaligned(configs):
    """Positions alone never decide: the sentence must name a compatible column."""
    _, texts, _, _ = run([configs], "The performance improved from 37.2% to 46.0%, 51.8%, and 51.9%.")
    assert texts == []


def test_range_is_never_aligned(configs):
    _, texts, _, _ = run([configs], "On COCO, AP ranged from 37.2 to 51.9 across the configurations.")
    assert texts == []


def test_same_number_other_context_is_not_aligned(methods):
    _, texts, _, _ = run([methods], "ViT-B reaches 45.3 on LVIS.")     # 45.3 is DeiT-S on COCO
    assert texts == []


def test_respectively_maps_names_in_order(methods):
    _, texts, cells, _ = run([methods], "DeiT-S reaches 45.3 and 38.0 AP on COCO and LVIS, respectively.")
    assert pins(texts, cells) == {"45.3": (2, 0, "match"), "38.0": (2, 1, "match")}


def test_method_per_value_and_typo(methods):
    _, texts, cells, _ = run([methods], "On COCO, ResNet-50 achieves 41.2 AP, while DeiT-S achieves 45.8 AP.")
    assert pins(texts, cells) == {"41.2": (1, 0, "match"), "45.8": (2, 0, "typo")}


def test_aggregate_goes_to_the_aggregate_column_only(methods):
    _, texts, cells, _ = run([methods], "DeiT-S obtains a mean AP of 41.7 across datasets.")
    assert pins(texts, cells) == {"41.7": (2, 2, "match")}
    _, texts, cells, _ = run([methods], "DeiT-S obtains 41.7 AP on COCO.")           # COCO is 45.3: far, not claimed
    assert texts == []


def test_unknown_method_is_not_aligned(methods):
    _, texts, _, _ = run([methods], "Our detector reaches 45.3 AP on COCO.")
    assert texts == []


# ------------------------------------------------------------------------------------------------- 3D context
def test_previous_sentence_gives_dataset_only_in_same_paragraph(methods):
    fr, _, _, _ = CF.frame_claims([methods], [Sent("We evaluate on COCO.", "b1"),
                                              Sent("ResNet-50 achieves 41.2, while DeiT-S achieves 45.3.", "b1")],
                                  anchor.num_agree)
    f = fr[-1]
    assert f.context["evaluation_dataset"].status == "inherited"
    assert f.context["evaluation_dataset"].source.kind == "previous_sentence"
    fr, _, _, _ = CF.frame_claims([methods], [Sent("We evaluate on COCO.", "b1"),
                                              Sent("ResNet-50 achieves 41.2, while DeiT-S achieves 45.3.", "b2")],
                                  anchor.num_agree)
    assert "evaluation_dataset" not in fr[-1].context                    # another paragraph: no inheritance


def test_split_and_configuration_never_inferred(methods):
    fr, _, _, _ = run([methods], "DeiT-S reaches 45.3 and 38.0 on COCO and LVIS, respectively.")
    f = fr[0]
    assert "split" not in f.context and all("split" not in o.context for o in f.observations)
    assert all("training_configuration" not in o.context for o in f.observations)


def test_switch_off(configs):
    old = CF.ENABLED
    try:
        CF.ENABLED = False
        assert run([configs], "The performance on COCO improved from 37.2% to 46.0%, 51.8%, and 51.9%.")[0] == []
    finally:
        CF.ENABLED = old


# ------------------------------------------------------------------------------------- optional: real paper
ROOT = Path(__file__).resolve().parents[3]
PID = "978-3-031-72652-1_13"
IR = Path(os.environ.get("PAPERGUARD_IR_DIR", "C:/tmp/m2v3/distant/ir")) / f"{PID}.json"
PDF = ROOT / "research" / "datasets" / "LNCS_Springer" / f"{PID}.pdf"


@pytest.mark.skipif(not (IR.exists() and PDF.exists()), reason="LNCS corpus / IR not on this machine")
def test_real_plain_det_paragraph():
    import paperguard.consistency as C
    ir = json.load(open(IR, encoding="utf-8"))
    rep = C.check_paper(ir, pdf_path=str(PDF), source="rules", use_linker=False)
    sup = [(s["text"]["value_text"], s["cell"]["value_text"]) for s in rep["supported"]
           if "improved from 37.2" in (s["text"].get("evidence") or "")]
    assert sorted(sup) == [("37.2%", "37.2"), ("46.0%", "46.0"), ("51.8%", "51.8"), ("51.9%", "51.9")]
    assert not any("45.6" in json.dumps(f, ensure_ascii=False) and "51.9" in json.dumps(f, ensure_ascii=False)
                   for f in rep["findings"])
