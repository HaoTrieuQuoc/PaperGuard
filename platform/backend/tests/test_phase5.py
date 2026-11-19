"""Phase 5: variant-aware anchor pins and condition synonyms."""
from paperguard.consistency import anchor, claim_frames as CF
from paperguard.consistency.numbers import parse_number
from paperguard.consistency.table_semantics import expand_conditions
from paperguard.consistency.tables import Table, TableCell


def table(rows, headers):
    t = Table(table_id="table-2", label="Table 2", number=2, page=5, bbox=[0, 0, 1, 1], caption="Table 2: Results.",
              caption_bbox=None)
    for i, (lb, vals) in enumerate(rows, start=1):
        parts = lb if isinstance(lb, list) else [lb]
        for j, v in enumerate(vals):
            t.cells.append(TableCell(value=parse_number(v), text=v, bbox=[0, 0, 1, 1], row=i, col=j,
                                     row_label=" ".join(parts), groups=[], group_headers=[], label_header="Method",
                                     col_header=[headers[j]], row_text=" ".join(parts),
                                     label_parts=[("Method", p) for p in parts]))
    return t


class Sent:
    def __init__(self, text):
        self.text, self.page, self.block, self.section_kind, self.section_title = text, 5, "b1", "experiments", ""

    def boxes(self, s, e):
        return [(5, [0.0, 0.0, 1.0, 1.0])]


def anchor_pins(t, text):
    texts, cells, sk = anchor.anchor_claims([t], [Sent(text)], anchor.num_agree)
    return [(a["value_text"], c["value_text"], a["_verdict"]) for a, c in zip(texts, cells)], sk


BACKBONES = [(["Deformable DETR [67]", "ResNet-50", "without Two-Stage"], ["37.2"]),
             (["Deformable DETR [67]", "ResNet-50", "with Two-Stage"], ["43.7"]),
             (["Deformable DETR [67]", "Swin-T", "without Two-Stage"], ["41.9"])]


def test_mismatch_not_pinned_to_an_unnamed_variant():
    t = table(BACKBONES, ["AP"])
    pins, sk = anchor_pins(t, "Deformable DETR reaches 41.8 AP.")
    assert pins == []                                       # three variants, none named: no contradiction
    assert sk["anchor:variant_not_named"] == 1


def test_match_still_supported_with_variants():
    t = table(BACKBONES, ["AP"])
    pins, _ = anchor_pins(t, "Deformable DETR with Swin-T reaches 41.9 AP.")
    assert ("41.9", "41.9", "match") in pins


def test_sibling_named_blocks_pin_to_plain_row():
    t = table([("DDPM-IP", ["7.07"]), ("+ B-TTDM", ["6.69"])], ["FID"])
    pins, sk = anchor_pins(t, "The integration of B-TTDM with DDPM-IP reaches an FID of 6.62.")
    assert not any(c == "7.07" for _, c, _ in pins)          # "B-TTDM" names the "+ B-TTDM" row, not DDPM-IP


def test_plain_row_of_a_family_stays_usable():
    t = table([("DDPM-IP", ["7.07"]), ("+ B-TTDM", ["6.69"])], ["FID"])
    pins, _ = anchor_pins(t, "DDPM-IP reaches an FID of 7.07.")
    assert ("7.07", "7.07", "match") in pins


def test_switch_off_restores_phase4():
    old = anchor.VARIANT_PINS
    try:
        anchor.VARIANT_PINS = False
        t = table(BACKBONES, ["AP"])
        pins, sk = anchor_pins(t, "Deformable DETR reaches 41.8 AP.")
        assert pins == [("41.8", "41.9", "typo")]           # Phase 4 behaviour: guessed the Swin-T row
    finally:
        anchor.VARIANT_PINS = old


def test_condition_synonyms():
    assert "without two-stage" in expand_conditions("in the one-stage setting")
    assert "with pre-training" in expand_conditions("ViT pre-trained on IN1K")
    assert expand_conditions("plain text") == "plain text"


def test_synonym_selects_the_variant_row_in_frames():
    t = table(BACKBONES, ["AP"])
    frames, texts, cells, _ = CF.frame_claims([t], [Sent("In the one-stage setting, Deformable DETR with ResNet-50 "
                                                         "reaches 37.2 AP.")], anchor.num_agree)
    got = {a["value_text"]: c["table"]["row"] for a, c in zip(texts, cells)}
    assert got.get("37.2") in (None, 1)                      # never the two-stage row
