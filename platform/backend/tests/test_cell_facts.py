"""Cell facts: one self-describing record per numeric cell, and the field-wise gate for mismatches."""
from paperguard.consistency import anchor, cell_facts as CFacts
from paperguard.consistency.numbers import parse_number
from paperguard.consistency.tables import Table, TableCell


def table(rows, headers, groups=None):
    t = Table(table_id="table-1", label="Table 1", number=1, page=3, bbox=[0, 0, 1, 1], caption="Table 1: Results.",
              caption_bbox=None)
    for i, (lb, vals) in enumerate(rows, start=1):
        for j, v in enumerate(vals):
            hdr = ([groups[j]] if groups else []) + [headers[j]]
            t.cells.append(TableCell(value=parse_number(v), text=v, bbox=[0, 0, 1, 1], row=i, col=j, row_label=lb,
                                     groups=[], group_headers=[], label_header="Method", col_header=hdr, row_text=lb,
                                     label_parts=[("Method", lb)]))
    return t


class Sent:
    def __init__(self, text):
        self.text, self.page, self.block, self.section_kind, self.section_title = text, 3, "b1", "experiments", ""

    def boxes(self, s, e):
        return [(3, [0.0, 0.0, 1.0, 1.0])]


def facts_of(t):
    return CFacts.build_facts([t], anchor.table_records([t]))


def test_every_numeric_cell_becomes_a_fact_with_row_and_column():
    t = table([("GEM", ["77.5", "64.8"]), ("DVBE", ["70.8", "53.2"])], ["B", "N"], groups=["CUB", "CUB"])
    f = facts_of(t)[("table-1", 2, 1)]
    assert (f.row, f.col, f.value_text) == (2, 1, "53.2")
    assert f.row_path[-1] == "DVBE" and f.col_path == ["CUB", "N"]
    d = f.to_dict()
    assert "R2" in d["ref"] and "C1" in d["ref"] and "CUB › N" in d["ref"] and "tokens" not in d


def test_mismatch_pinned_only_to_the_named_dataset_column():
    t = table([("BunCa", ["14.31", "8.99"])], ["R@20", "R@20"], groups=["iFashion", "NetEase"])
    texts, cells, _ = anchor.anchor_claims([t], [Sent("BunCa reaches a Recall@20 of 8.99 on iFashion.")],
                                           anchor.num_agree)
    assert cells and cells[0]["value_text"] == "14.31"
    assert cells[0]["cell_fact"]["cell_id"] == "table-1:r1c0"
    assert "Ô so sánh: Table 1 · hàng R1" in texts[0]["_pin_reason"]


def test_gate_conflict_when_a_sibling_dataset_is_named():
    t = table([("BunCa", ["14.31", "8.99"])], ["R@20", "R@20"], groups=["iFashion", "NetEase"])
    fs = facts_of(t)
    f = fs[("table-1", 1, 0)]
    words = CFacts.sentence_words("BunCa reaches a Recall@20 of 9.10 on NetEase.")
    assert CFacts.gate(f, fs, words, parse_number("9.10"), anchor.num_agree) == "fact_conflict:dataset"


def test_gate_value_elsewhere_and_not_unique():
    t = table([("GEM", ["77.5", "64.8"])], ["B", "N"])
    fs = facts_of(t)
    f = fs[("table-1", 1, 0)]
    w = CFacts.sentence_words("GEM reaches 64.8.")                      # no column named: N holds the value
    assert CFacts.gate(f, fs, w, parse_number("64.8"), anchor.num_agree) == "fact_value_elsewhere"
    assert CFacts.gate(f, fs, w, parse_number("70.1"), anchor.num_agree) == "fact_not_unique"


def test_gate_passes_the_unique_compatible_cell_and_typos():
    t = table([("GEM", ["77.5", "64.8"])], ["Acc", "F1"])
    fs = facts_of(t)
    f = fs[("table-1", 1, 0)]
    w = CFacts.sentence_words("GEM reaches an Acc of 75.7.")
    assert CFacts.gate(f, fs, w, parse_number("75.7"), anchor.num_agree) is None
    w = CFacts.sentence_words("GEM reaches 75.7.")
    assert CFacts.gate(f, fs, w, parse_number("75.7"), anchor.num_agree, typo=True) is None


def test_gate_switch_off():
    t = table([("GEM", ["77.5", "64.8"])], ["B", "N"])
    fs = facts_of(t)
    old = CFacts.GATE
    try:
        CFacts.GATE = False
        assert CFacts.gate(fs[("table-1", 1, 0)], fs, set(), parse_number("64.8"), anchor.num_agree) is None
    finally:
        CFacts.GATE = old
