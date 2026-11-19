"""Table semantics (Phase 2) and its use in anchor.py (Phase 2b).

The fixtures are built by hand with the structure of real tables (no PDF needed). The Plain-D^Net fixture mirrors
Table 1 of LNCS paper 978-3-031-72652-1_13; the same rules are checked on a second table with other names, so nothing
depends on that paper. An optional test reads the real paper when the corpus is on this machine.
"""
import json
import os
from pathlib import Path

import pytest

from paperguard.consistency import anchor, schema as S
from paperguard.consistency.numbers import parse_number
from paperguard.consistency.table_semantics import annotate, clean_header

PLAIN_CAPTION = ("Table 1: Performance with growing number of datasets . We train our Plain- D N et under a strict "
                 "multi-dataset setting: when the number of datasets increases, the total training iteration remains "
                 "the same. For example, we train O365 [29] for 450k iterations separately, then we train ‘C+L+O’ for "
                 "450k iterations too. ◦ : method w/o our Plain-D N et, • : method w/ our Plain-D N et. Single: "
                 "single-dataset training, mAP is the mean AP across datasets.")
PLAIN_ROWS = [("◦", "Single [44]", ["45.6", "33.6", "32.2", "61.0", "43.2"]),
              ("◦", "C+L+O+D", ["44.2", "29.1", "27.4", "59.4", "40.0"]),
              ("•", "L", ["37.2", "33.3", "13.4", "35.3", "29.8"]),
              ("•", "L+C", ["46.0", "33.2", "14.2", "35.7", "32.3"]),
              ("•", "L+C+O", ["51.8", "39.9", "33.2", "41.7", "41.7"]),
              ("•", "L+C+O+D", ["51.9", "40.9", "33.3", "63.4", "47.4"])]
PLAIN_HEADERS = ["COCO [19]", "LVIS [9]", "O365 [29]", "OID [35]", "mAP"]


def make_table(rows, headers, caption, label="Table 1", tid="table-1", markers=True):
    """rows: [(marker, label, values)] or [(label, values)]; headers: per column, a str or a top->bottom list."""
    from paperguard.consistency.tables import Table, TableCell
    t = Table(table_id=tid, label=label, number=int(label.split()[-1]) if label.split()[-1].isdigit() else None,
              page=11, bbox=[0, 0, 100, 100], caption=caption, caption_bbox=None)
    for i, row in enumerate(rows, start=1):
        mk, lb, vals = row if markers else (None, row[0], row[1])
        parts = ([("Method", mk)] if mk else []) + [("Method", lb)]
        for j, v in enumerate(vals):
            h = headers[j] if isinstance(headers[j], list) else [headers[j]]
            t.cells.append(TableCell(value=parse_number(v), text=v, bbox=[10 * j, 10 * i, 10 * j + 8, 10 * i + 8], row=i,
                                     col=j, row_label=f"{mk} {lb}" if mk else lb, groups=[], group_headers=[],
                                     label_header="Method", col_header=h, row_text=f"{lb} {' '.join(vals)}",
                                     label_parts=parts))
    return t


class Sent:
    def __init__(self, text, page=11):
        self.text, self.page, self.block, self.section_kind, self.section_title = text, page, "b1", "experiments", ""

    def boxes(self, s, e):
        return [(self.page, [0.0, 0.0, 1.0, 1.0])]


@pytest.fixture
def plain():
    return make_table(PLAIN_ROWS, PLAIN_HEADERS, PLAIN_CAPTION)


def _alnum(x):
    return "".join(ch for ch in str(x).lower() if ch.isalnum())


# ------------------------------------------------------------------------------------------------ Phase 2
def test_plain_det_columns(plain):
    rec = annotate(plain, document_id="paper")
    assert rec.validate() == []
    roles = [c.role for c in rec.columns]
    assert roles == ["evaluation_dataset"] * 4 + ["aggregate_metric"]
    coco = rec.columns[0]
    assert coco.dataset.value == "COCO" and coco.dataset.status == "extracted"
    assert coco.metric.value == "AP" and coco.metric.status == "inherited" and coco.metric.source.kind == "caption"
    agg = rec.columns[4]
    assert agg.metric.value == "AP" and agg.aggregation.known and "mean" in agg.aggregation.value
    assert agg.dataset.status == "not_applicable"                # mAP is not a dataset's result


def test_plain_det_rows_are_configurations_not_models(plain):
    rec = annotate(plain, document_id="paper")
    by = {r.label.split()[-1] if r.label.split()[-1] != "[44]" else "Single": r for r in rec.rows}
    for cfg in ("L", "L+C", "L+C+O", "L+C+O+D"):
        r = by[cfg]
        assert r.role == "training_configuration"
        assert r.training_configuration.value == cfg and r.training_configuration.source.kind == "row_label"
        assert _alnum(r.model.value) == "plaindnet" and r.model.source.kind == "legend"   # never the row label
        assert r.model.status == "inherited"
    assert by["Single"].role == "training_configuration"
    assert by["Single"].training_configuration.source.kind == "legend"
    assert by["Single"].model.status == "not_reported"           # "◦ : method w/o our Plain-DNet"
    assert by["Single"].model_variant.value.startswith("w/o")
    # what L / C / O / D stand for is not defined: unresolved, with candidates, never filled in
    assert by["L+C+O+D"].training_datasets.status == "unresolved"


def test_plain_det_four_coco_observations(plain):
    rec = annotate(plain, document_id="paper")
    obs = [o for o in rec.observations() if o.provenance["column_id"] == "table-1:c0"]
    got = {o.context["training_configuration"].value: o for o in obs if o.context["model"].known}
    assert sorted(got) == ["L", "L+C", "L+C+O", "L+C+O+D"]
    want = {"L": (37.2, 3), "L+C": (46.0, 4), "L+C+O": (51.8, 5), "L+C+O+D": (51.9, 6)}
    for cfg, (v, row) in want.items():
        o = got[cfg]
        assert o.value == v
        assert o.provenance["row_id"] == f"table-1:r{row}" and o.provenance["cell_id"] == f"table-1:r{row}c0"
        assert o.context["evaluation_dataset"].value == "COCO"
        assert o.context["metric"].value == "AP"
        assert o.context["aggregation"].status == "not_applicable"
        assert o.context["split"].status == "not_reported"        # never inferred
        assert o.validate() == []
    # the mAP column stays apart: its observations carry the aggregation and no dataset
    agg = [o for o in rec.observations() if o.provenance["column_id"] == "table-1:c4"]
    assert all(o.context["aggregation"].known and o.context["evaluation_dataset"].status == "not_applicable" for o in agg)


def test_round_trip_of_annotated_table(plain):
    rec = annotate(plain, document_id="paper")
    back = S.loads(S.dumps(rec))
    assert S.to_dict(back) == S.to_dict(rec)


def test_same_rules_on_other_names():
    cap = ("Table 3: Segmentation with more training sources. Avg is the mean mIoU across benchmarks. "
           "† : method w/ our SegX.")
    rows = [("†", "A", ["60.1", "55.0", "57.5"]), ("†", "A+B", ["63.4", "58.2", "60.8"])]
    t = make_table(rows, ["Cityscapes", "KITTI", "Avg"], cap, label="Table 3", tid="table-3")
    rec = annotate(t)
    assert [c.role for c in rec.columns] == ["evaluation_dataset", "evaluation_dataset", "aggregate_metric"]
    assert rec.columns[0].metric.value == "mIoU" and rec.columns[0].metric.source.kind == "caption"
    r = rec.rows[1]
    assert r.role == "training_configuration" and r.training_configuration.value == "A+B" and r.model.value == "SegX"


def test_metric_not_invented_without_evidence():
    rows = [("•", "L", ["37.2", "33.3"]), ("•", "L+C", ["46.0", "33.2"]), ("•", "L+C+O", ["51.8", "39.9"])]
    t = make_table(rows, ["COCO", "LVIS"], "Table 1: Results with growing number of datasets.")
    rec = annotate(t)
    assert all(c.role == "evaluation_dataset" for c in rec.columns)
    assert all(c.metric.status == "unresolved" and c.metric.value is None for c in rec.columns)
    assert all(r.model.status == "unresolved" for r in rec.rows)      # no legend, no "our X" in the caption


def test_aggregate_header_alone_is_a_metric():
    """'mAP' with no dataset columns next to it is the metric itself, not an aggregate."""
    t = make_table([("ResNet-50", ["38.1"]), ("Swin-T", ["42.0"])], ["mAP"], "Table 2: Detection on COCO.",
                   label="Table 2", tid="table-2", markers=False)
    rec = annotate(t)
    assert rec.columns[0].role == "metric" and rec.columns[0].dataset.value == "COCO"
    assert rec.columns[0].dataset.status == "inherited" and rec.columns[0].dataset.source.kind == "caption"


def test_parent_header_spans_its_block():
    hdr = [["MOT15", "FairMOT", "TASR"], ["FairMOT", "SATSR"], ["ByteTrack", "TASR"], ["ByteTrack", "SATSR"],
           ["MOT17", "FairMOT", "TASR"], ["FairMOT", "SATSR"], ["ByteTrack", "TASR"], ["ByteTrack", "SATSR"]]
    t = make_table([("AttackA", ["1.0"] * 8), ("AttackB", ["2.0"] * 8)], hdr, "Table 2: Attacks.", label="Table 2",
                   tid="table-2", markers=False)
    rec = annotate(t)
    tops = [c.header_path[0] for c in rec.columns]
    assert tops == ["MOT15"] * 4 + ["MOT17"] * 4
    assert sum("parent_header_spanned" in c.flags for c in rec.columns) == 6


def test_caption_abbreviation_names_the_metric():
    cap = ("Table 2: Comparison of standard accuracy (Std) and certified average UAP accuracy (UCert) on the full "
           "CIFAR-10 test sets.")
    t = make_table([("CW-UAT", ["94.91", "1.51"]), ("CITRUS", ["63.12", "39.88"])], ["Std [%]", "UCert [%]"], cap,
                   label="Table 2", tid="table-2", markers=False)
    rec = annotate(t)
    u = rec.columns[1]
    assert u.role == "metric" and u.metric.value == "UCert" and u.unit.value == "%"
    assert any("certified" in a for a in u.aliases)


def test_clean_header():
    assert clean_header("COCO [19]") == ("COCO", "")
    assert clean_header("UCert [%]") == ("UCert", "%")
    assert clean_header("PSNR ↑") == ("PSNR", "")


# ----------------------------------------------------------------------------------------------- Phase 2b
def _anchor(sentence, table):
    return anchor.anchor_claims([table], [Sent(sentence)], anchor.num_agree)


def test_single_dataset_phrase_is_not_the_single_row(plain):
    """The real false positive: “single dataset” matched the row “Single [44]” (or COCO taken for a method)."""
    texts, _, _ = _anchor("Starting from training on a single dataset, LVIS, the performance on COCO [19] improved "
                          "from 37.2% to 46.0%, 51.8%, and 51.9%.", plain)
    assert texts == []


def test_dataset_column_is_not_a_method_column(plain):
    rows = anchor.build_rows([plain], sem=anchor.table_records([plain]))
    assert not any(r["axis"] == "col" for r in rows)
    assert not any(r["name"] in ("Single", "L") for r in rows)          # plain word / single letter: not searched


def test_configuration_row_matched_as_printed(plain):
    texts, cells, _ = _anchor("With L+C+O, our detector reaches 51.8 AP on COCO.", plain)
    assert len(texts) == 1 and cells[0]["value_text"] == "51.8"
    assert texts[0]["_pin_method"] == "config_row"
    texts, cells, _ = _anchor("With L+C+O, our detector reaches 50.8 AP on COCO.", plain)
    assert len(texts) == 1 and cells[0]["value_text"] == "51.8"           # the cell the sentence describes


def test_aggregate_column_not_used_for_a_dataset_sentence(plain):
    # 47.4 is the mAP of L+C+O+D; a sentence about COCO must not be pinned to the mAP column
    texts, cells, _ = _anchor("With L+C+O+D, the COCO AP is 47.4.", plain)
    assert not any(c["table"]["col"] == 4 for c in cells)
    texts, cells, _ = _anchor("With L+C+O+D, the mean AP across datasets is 47.4.", plain)
    assert len(texts) == 1 and cells[0]["table"]["col"] == 4


def test_switches_restore_old_behaviour(plain):
    old = anchor.SEMANTICS
    try:
        anchor.SEMANTICS = False
        assert anchor.table_records([plain]) == {}
    finally:
        anchor.SEMANTICS = old


# ------------------------------------------------------------------------------------- optional: real paper
ROOT = Path(__file__).resolve().parents[3]
PID = "978-3-031-72652-1_13"
IR = Path(os.environ.get("PAPERGUARD_IR_DIR", "C:/tmp/m2v3/distant/ir")) / f"{PID}.json"
PDF = ROOT / "research" / "datasets" / "LNCS_Springer" / f"{PID}.pdf"


@pytest.mark.skipif(not (IR.exists() and PDF.exists()), reason="LNCS corpus / IR not on this machine")
def test_real_plain_det_table():
    import paperguard.consistency as C
    from paperguard.consistency import tables as T
    from paperguard.consistency.document import words_from_pdf
    ir = json.load(open(IR, encoding="utf-8"))
    t = next(t for t in T.build_tables(ir, words_from_pdf(str(PDF)), str(PDF)) if t.label == "Table 1")
    rec = annotate(t, document_id=PID)
    coco = [o for o in rec.observations() if o.provenance["column_id"] == f"{t.table_id}:c0"
            and o.context["model"].known]
    assert {o.context["training_configuration"].value: o.value for o in coco} == \
        {"L": 37.2, "L+C": 46.0, "L+C+O": 51.8, "L+C+O+D": 51.9}
    assert all(o.context["metric"].value == "AP" for o in coco)
    assert rec.columns[4].role == "aggregate_metric"
    rep = C.check_paper(ir, pdf_path=str(PDF), source="rules", use_linker=False)
    assert not any("45.6" in json.dumps(f, ensure_ascii=False) and "51.9" in json.dumps(f, ensure_ascii=False)
                   for f in rep["findings"])
