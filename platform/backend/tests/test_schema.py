"""pg-consistency-2.0 records: validation and JSON round trip."""
import json

import pytest

from paperguard.consistency import schema as S
from paperguard.consistency.schema import (Alignment, CellRecord, ClaimFrame, ColumnInfo, Field, Observation, RowInfo,
                                           TableRecord, Verdict)


def _table():
    cols = [ColumnInfo("c0", 0, "COCO [19]", ["COCO [19]"], "evaluation_dataset",
                       dataset=Field.of("COCO", "header", "c0", "COCO [19]", method="vocab_dataset"),
                       metric=Field.of("AP", "caption", "t1", "mAP is the mean AP", inherited=True, method="caption_aggregate",
                                       confidence=0.9),
                       aggregation=Field.missing("not_applicable"), unit=Field.missing("not_reported"), confidence=0.9),
            ColumnInfo("c1", 1, "mAP", ["mAP"], "aggregate_metric", dataset=Field.missing("not_applicable"),
                       metric=Field.of("AP", "caption", "t1", "mean AP", inherited=True),
                       aggregation=Field.of("mean over datasets", "caption", "t1", "mean AP across datasets"),
                       unit=Field.missing("not_reported"))]
    rows = [RowInfo("r1", 1, "L+C", "training_configuration",
                    model=Field.of("Plain-DNet", "legend", "t1", "• : method w/ our Plain-DNet", inherited=True),
                    model_variant=Field.missing("not_reported"),
                    training_configuration=Field.of("L+C", "row_label", "r1", "L+C"),
                    training_datasets=Field.missing("unresolved", "letters", ["LVIS", "COCO"]))]
    cells = [CellRecord("r1c0", "r1", "c0", "46.0", 46.0, 46.0, "", 11, [1, 2, 3, 4]),
             CellRecord("r1c1", "r1", "c1", "32.3", 32.3, 32.3, "", 11, [5, 6, 7, 8])]
    return TableRecord("table-1", "paper", 11, "Table 1", "cap", cols, rows, cells)


def test_valid_table_and_round_trip():
    t = _table()
    assert t.validate() == []
    back = S.loads(S.dumps(t))
    assert isinstance(back, TableRecord)
    assert isinstance(back.columns[0], ColumnInfo) and isinstance(back.columns[0].metric, Field)
    assert back.columns[0].metric.source.kind == "caption"
    assert S.to_dict(back) == S.to_dict(t)
    json.loads(S.dumps(t))                                  # plain JSON


def test_observations_carry_row_column_cell():
    obs = _table().observations()
    assert len(obs) == 2
    o = obs[0]
    assert o.provenance["cell_id"] == "r1c0" and o.provenance["row_id"] == "r1" and o.provenance["column_id"] == "c0"
    assert o.context["evaluation_dataset"].value == "COCO"
    assert o.context["training_configuration"].value == "L+C"
    assert o.context["split"].status == "not_reported"      # never inferred
    assert o.validate() == []
    back = S.loads(S.dumps(o))
    assert back.context["metric"].status == "inherited"


@pytest.mark.parametrize("f, msg", [
    (Field("COCO", "extracted", None), "needs a source"),
    (Field(None, "inherited", S.Source("caption")), "needs a value"),
    (Field("COCO", "unresolved"), "must not carry a value"),
    (Field(None, "guessed"), "not in"),
    (Field("x", "extracted", S.Source("telepathy")), "unknown source kind"),
])
def test_field_rules(f, msg):
    assert any(msg in e for e in f.validate())


def test_config_row_cannot_be_its_own_model():
    r = RowInfo("r", 0, "L+C", "training_configuration", model=Field.of("L+C", "row_label", "r", "L+C"))
    assert any("training configuration" in e for e in r.validate())


def test_table_cell_references_checked():
    t = _table()
    t.cells.append(CellRecord("x", "r9", "c0", "1"))
    with pytest.raises(S.SchemaError):
        S.check(t)


def test_claim_alignment_verdict_round_trip():
    o = Observation("s1_o1", 46.0, 46.0, "%", "46.0%", {"evaluation_dataset": Field.of("COCO", "sentence", "s1", "COCO")},
                    {"document_id": "p", "sentence_id": "s1", "span": [10, 15]}, "sentence")
    c = ClaimFrame("s1", "p", "s1", "sec5", "performance_progression", "…", {"metric": Field.missing("unresolved")}, [o],
                   {"pattern": "from_to"}, [[10, 15]])
    a = Alignment("a1", "s1_o1", "p:r1c0", "text_to_table", "semantic_role", ["evaluation_dataset"], [], ["metric"], 0.8)
    v = Verdict("v1", "UNRESOLVED", "text_to_table", ["46.0%", "46.0"], "rounding", "unknown:metric",
                [{"page": 11}], "metric not stated", 0.5, "info", "a1")
    for rec in (c, a, v):
        assert rec.validate() == []
        back = S.loads(S.dumps(rec))
        assert type(back) is type(rec) and S.to_dict(back) == S.to_dict(rec)
    assert isinstance(S.loads(S.dumps(c)).observations[0].context["evaluation_dataset"], Field)


def test_contradiction_needs_compatible_context():
    v = Verdict("v", "CONTRADICTED", "text_to_table", ["1", "2"], "rounding", "different:evaluation_dataset", [{"page": 1}])
    assert any("compatible" in e for e in v.validate())
    v.context_compatibility = "compatible"
    assert v.validate() == []


def test_alignment_rules():
    a = Alignment("a", "o", "e", "text_to_table", "m", ["metric"], ["metric"], [], 0.5)
    assert any("both" in e for e in a.validate())
    assert any("alignment_type" in e for e in Alignment("a", "o", "e", "x", "m").validate())
