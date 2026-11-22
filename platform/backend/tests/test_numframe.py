"""numframe.py helpers and the NumFrame-based field judgement of value_first.Cells.slots."""
from types import SimpleNamespace as NS

from paperguard.consistency import numframe as NF
from paperguard.consistency import value_first as VF
from paperguard.consistency.numbers import parse_number


def test_frame_input_marks_the_number_and_maps_offsets():
    prev, sent = "Our HQNet is fast.", "It outperforms Faster R-CNN (68.4 AP vs 43.9 AP)."
    s = sent.index("43.9")
    text, p_off, s_off = NF.frame_input(prev, sent, s, s + 4)
    assert "<num> 43.9 </num>" in text and text.startswith(prev + NF.SEP)
    a = sent.index("Faster")
    assert text[NF.map_sent(a, s, s + 4, s_off):NF.map_sent(a + 12, s, s + 4, s_off)] == "Faster R-CNN"
    b = sent.index(" AP)")                                  # after the number: shifted by both marks
    assert text[NF.map_sent(b + 1, s, s + 4, s_off):NF.map_sent(b + 3, s, s + 4, s_off)] == "AP"
    assert text[NF.map_prev(4, prev) + p_off:NF.map_prev(9, prev) + p_off] == "HQNet"


def test_decode_bio():
    text = "Faster R-CNN gets <num> 43.9 </num> AP"
    offs = [(0, 0), (0, 6), (7, 12), (13, 17), (18, 23), (24, 28), (29, 35), (36, 38), (0, 0)]
    labs = ["O", "B-MODEL", "I-MODEL", "O", "O", "O", "O", "B-METRIC", "O"]
    assert NF.decode(text, offs, labs) == {"MODEL": ["Faster R-CNN"], "DATASET": [], "METRIC": ["AP"], "COND": []}


def test_same_matches_spelling_variants():
    assert NF.same("Faster R-CNN", "Faster RCNN [CITE]")
    assert NF.same("box AP", "AP box")
    assert NF.same("CIDEr-R", "CIDEr-R ↑")
    assert not NF.same("COCO", "LVIS")
    assert NF.is_ours_phrase("our method") and NF.is_ours_phrase("Ours") and not NF.is_ours_phrase("their method")


def _cells():
    """Table 1: rows HQNet (Ours) / Faster RCNN, columns AP / AR."""
    keys, facts, src = [], {}, {}
    t = NS(label="Table 1")
    for r, (lab, model) in enumerate((("HQNet (Ours)", "HQNet"), ("Faster RCNN [CITE]", "Faster RCNN"))):
        for c, met in enumerate(("AP", "AR")):
            k = ("table-1", r, c)
            keys.append(k)
            facts[k] = NS(model=model, dataset=None, metric=met, condition=None, variant=None,
                          tokens={"base": model.lower().replace(" ", ""), "metric": {met.lower()}})
            src[k] = (t, NS(text="1.0", row_label=lab, col_header=[met], groups=[], value=parse_number("1.0")))
    return keys, VF.Cells(keys, facts, src)


def test_frame_names_the_row_and_flags_a_rival_row():
    keys, cells = _cells()
    frame = {"MODEL": ["Faster R-CNN"], "METRIC": ["AP"], "DATASET": [], "COND": []}
    slot, nslot = cells.slots(set(), "It outperforms Faster R-CNN (68.4 AP vs 43.9 AP).", "", frame)
    by = dict(zip(keys, zip(slot, nslot)))
    assert by[("table-1", 1, 0)] == (2, 2)                  # Faster RCNN / AP: both fields named
    assert by[("table-1", 0, 0)][0] < 0                     # HQNet / AP: the span names another row
    assert by[("table-1", 1, 1)][0] < 0                     # Faster RCNN / AR: the span names another column


def test_ours_phrase_names_the_proposed_row():
    keys, cells = _cells()
    slot, nslot = cells.slots(set(), "our method reaches 68.4 AP", "", {"MODEL": ["our method"], "METRIC": ["AP"]})
    assert dict(zip(keys, nslot))[("table-1", 0, 0)] == 2
