"""Ported from the TTG study (research/ttg/runs/rerank_ctx): one-digit typos and the page prior."""
from types import SimpleNamespace

from paperguard.consistency import checker
from paperguard.consistency.linker import page_prior
from paperguard.consistency.numbers import parse_number, typo_reason


def test_typo_reason_one_digit_off():
    assert typo_reason(parse_number("85.07"), parse_number("85.97")) == "sai một chữ số"     # middle digit
    assert typo_reason(parse_number("84.69"), parse_number("84.62")) == "sai một chữ số"     # last digit, 7 units
    assert typo_reason(parse_number("84.64"), parse_number("84.62")).startswith("lệch")      # near_miss still first
    assert typo_reason(parse_number("46.8"), parse_number("64.8")).startswith("đảo")
    assert typo_reason(parse_number("92.3"), parse_number("92.30")) is None                  # same value
    assert typo_reason(parse_number("75.2"), parse_number("85.2")) is None                   # leading digit
    assert typo_reason(parse_number("85.07"), parse_number("85.97"), 100, 1) is None         # different scales


def _cell(tid, page):
    return {"table": {"table_id": tid}, "page": page}


def test_nearest_table_keeps_the_table_on_the_sentence_page():
    cand = [_cell("table-1", 3), _cell("table-1", 3), _cell("table-4", 9)]
    assert [c["table"]["table_id"] for c in checker._nearest_table({"page": 4}, cand)] == ["table-1", "table-1"]


def test_nearest_table_leaves_ties_and_far_tables_alone():
    cand = [_cell("table-1", 3), _cell("table-2", 5)]
    assert checker._nearest_table({"page": 4}, cand) == cand          # both one page away
    cand = [_cell("table-1", 1), _cell("table-2", 9)]
    assert checker._nearest_table({"page": 5}, cand) == cand          # the closest is still 4 pages away
    assert checker._nearest_table({"page": None}, cand) == cand


def test_nearest_table_switch(monkeypatch):
    cand = [_cell("table-1", 3), _cell("table-4", 9)]
    monkeypatch.setattr(checker, "PAGE_PRIOR", False)
    assert checker._nearest_table({"page": 3}, cand) == cand


def test_linker_page_prior_moves_mass_to_the_near_table():
    near, far = SimpleNamespace(page=4), SimpleNamespace(page=8)
    p_null, ps = page_prior(0.2, [0.4, 0.4], [far, near], 4, 1.0)
    assert ps[1] > ps[0] and abs(p_null + sum(ps) - 1) < 1e-9
    assert page_prior(0.2, [0.4, 0.4], [far, near], None, 1.0) == (0.2, [0.4, 0.4])


# ---------------------------------------------------------------- ttg_linker (no model needed)
from paperguard.consistency import anchor, ttg_linker as TL  # noqa: E402


def _rk(**kw):
    d = dict(k=5, max_rank=5, max_margin=5.0, one_digit=True, elsewhere="table")
    d.update(kw)
    return SimpleNamespace(**d)


def test_ttg_mask_and_query_follow_training_format():
    n = parse_number("85.2%")
    assert TL.mask("accuracy of 85.2% on X", 12, 17, n) == "accuracy of [NUM]% on X"
    assert TL.query("b", "a" * 400) == "a" * 300 + " [SEP] b"
    assert TL.query("b", "") == "b"


def test_ttg_decide_supported_contradiction_unlinked():
    num = {("t1", 1, 1): parse_number("85.97"), ("t1", 2, 1): parse_number("80.10")}
    ranked = [(("t1", 1, 1), 2.0), (("t1", 2, 1), 1.0)]
    assert TL.decide(parse_number("85.97"), ranked, num, anchor.num_agree, _rk())[0] == "SUPPORTED"
    d, key, why = TL.decide(parse_number("85.07"), ranked, num, anchor.num_agree, _rk())
    assert (d, key, why) == ("CONTRADICTION", ("t1", 1, 1), "sai một chữ số")
    assert TL.decide(parse_number("85.07"), ranked, num, anchor.num_agree, _rk(one_digit=False))[0] == "UNLINKED"
    assert TL.decide(parse_number("60.50"), ranked, num, anchor.num_agree, _rk())[0] == "UNLINKED"


def test_ttg_value_elsewhere():
    num = {("t1", 1, 1): parse_number("85.97"), ("t1", 2, 1): parse_number("85.07"), ("t2", 1, 1): parse_number("85.07")}
    n = parse_number("85.07")
    assert TL.elsewhere(n, "CONTRADICTION", ("t1", 1, 1), num, anchor.num_agree, "table") == "SUPPORTED_ELSEWHERE"
    del num[("t1", 2, 1)]
    assert TL.elsewhere(n, "CONTRADICTION", ("t1", 1, 1), num, anchor.num_agree, "table") == "REVIEW"
    assert TL.elsewhere(n, "CONTRADICTION", ("t1", 1, 1), num, anchor.num_agree, "off") == "CONTRADICTION"


def test_ttg_zscore_and_extremes():
    z = TL.zscore([1.0, 2.0, 3.0])
    assert abs(sum(z)) < 1e-9 and z[0] < z[1] < z[2]
    assert TL.zscore([2.0, 2.0]) == [0.0, 0.0]
    cell = lambda r, v: SimpleNamespace(row=r, col=0, value=parse_number(v))
    t = SimpleNamespace(table_id="t1", cells=[cell(1, "1.0"), cell(2, "5.0"), cell(3, "3.0")])
    assert TL.column_extremes([t]) == {("t1", 1, 0), ("t1", 2, 0)}
