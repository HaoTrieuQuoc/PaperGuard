"""value_first.py: the value-first TTG decision (research/latex_fusion phase 1)."""
from paperguard.consistency import value_first as VF
from paperguard.consistency.anchor import num_agree
from paperguard.consistency.numbers import parse_number


def _masks(n, cells, gain=False, signed=None):
    from paperguard.consistency import ttg_linker as TL
    from paperguard.consistency.numbers import typo_reason
    signed = signed or [False] * len(cells)
    ag = [s == gain and num_agree(n, c) for c, s in zip(cells, signed)]
    ty = [s == gain and TL.compatible(n, c) and bool(typo_reason(n, c, *TL.factor(n, c))) for c, s in zip(cells, signed)]
    return ag, ty


def _decide(n, cells, sc, slot, nslot=None, labeled=None):
    rank = [0] * len(sc)
    for r, i in enumerate(sorted(range(len(sc)), key=lambda i: -sc[i])):
        rank[i] = r
    ag, ty = _masks(n, cells)
    return VF.decide(n, sc, rank, slot, nslot or [0] * len(sc), ag, ty, labeled or [True] * len(sc),
                     k=5, max_rank=5, max_margin=5.0)


def test_unique_value_links_even_low_in_ttg_rank():
    n = parse_number("45.31")
    cells = [parse_number(x) for x in ("40.12", "41.50", "45.31")]
    assert _decide(n, cells, sc=[3.0, 2.0, -4.0], slot=[0, 0, 0]) == ("SUPPORTED", 2)


def test_short_value_needs_a_named_field():
    n = parse_number("0.5")
    cells = [parse_number(x) for x in ("0.5", "0.9")]
    assert _decide(n, cells, sc=[1.0, 0.0], slot=[0, 0]) == (None, None)
    assert _decide(n, cells, sc=[1.0, 0.0], slot=[1, 0]) == ("SUPPORTED", 0)


def test_several_cells_with_the_value_pick_the_named_one():
    n = parse_number("72.4")
    cells = [parse_number(x) for x in ("72.4", "72.4", "60.0")]
    # cell 1 is far in the TTG rank but the sentence names its dataset and model
    assert _decide(n, cells, sc=[0.5, 0.0, 2.0], slot=[0, 3, 0]) == ("SUPPORTED", 1)


def test_misprint_flag_on_typo_compatible_top_cell():
    n = parse_number("45.13")                   # printed 45.31 in the table: swapped digits
    cells = [parse_number(x) for x in ("45.31", "38.20")]
    assert _decide(n, cells, sc=[2.0, 1.0], slot=[1, 0]) == ("CONTRADICTION", 0)


def test_no_flag_on_unlabeled_cell():
    n = parse_number("45.13")
    cells = [parse_number(x) for x in ("45.31", "38.20")]
    assert _decide(n, cells, sc=[2.0, 1.0], slot=[1, 0], labeled=[False, True]) == (None, None)


def test_gain_context():
    t = "Our method improves mAP by 2.1 points over the baseline."
    s = t.index("2.1")
    assert VF.is_gain(t, s, s + 3)
    t2 = "Our method reaches 52.1 mAP on COCO."
    s2 = t2.index("52.1")
    assert not VF.is_gain(t2, s2, s2 + 4)
    t3 = "53.2%), it can not handle the permutation-invariance of the instance masks."   # value opens the sentence
    assert not VF.is_gain(t3, 0, 4)
    t4 = "a gain of +1.8 mAP"
    assert VF.is_gain(t4, t4.index("1.8"), t4.index("1.8") + 3)
