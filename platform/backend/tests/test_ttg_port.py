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


# ---------------------------------------------------------------- table parsing fixes (tables.py)
from paperguard.consistency import tables as T  # noqa: E402
from paperguard.consistency.document import Word  # noqa: E402


def _w(text, x0, x1, y0=100.0, y1=109.0):
    return Word(text=text, bbox=[x0, y0, x1, y1], page=1, block=0, line=0, order=0, label="table")


def test_split_citation_stays_in_the_label():
    row = [_w("Count", 175, 200), _w("[", 203, 206), _w("6", 206, 210), _w("]", 210, 213), _w("0.7724", 238, 264)]
    cells = T._cells(row, 3.2)
    assert [c.text for c in cells] == ["Count [ 6 ]", "0.7724"]
    assert cells[0].number is None and cells[1].number.value == 0.7724


def test_number_in_parentheses_stays_a_cell():
    row = [_w("86.89", 211, 232), _w("(", 235.7, 239.3), _w("+9.27", 239.3, 263.3), _w(")", 264.5, 268.1)]
    texts = [c.text for c in T._cells(row, 3.2)]
    assert "86.89" in texts and any("9.27" in t for t in texts)
    assert T._is_number_cell("( +9.27 )").value == 9.27
    assert T.STD_RE.match("(0.12)") and not T.STD_RE.match("(+9.27)")


def test_subscript_digit_is_part_of_the_name():
    row = [_w("S", 147.3, 152.4, 246.1, 255.1), _w("2", 152.4, 156.1, 244.3, 250.3),
           _w("-DHCN(AAAI'21)", 156.6, 230.1, 246.1, 255.1), _w("31.42", 253.2, 274.2, 246.1, 255.1)]
    cells = T._cells(row, 3.2)
    assert [c.text for c in cells] == ["S 2 -DHCN(AAAI'21)", "31.42"]


def test_integer_key_column_becomes_the_row_label():
    def cell(text, x):
        c = T.Cell(text, [x, 0, x + 10, 9], [])
        c.number = T._is_number_cell(text)
        return c
    rows = [[cell(k, 150), cell(v, 200), cell(w, 250)] for k, v, w in
            (("3", "31.63", ".9389"), ("4", "32.99", ".9552"), ("5", "33.68", ".9595"))]
    cols = [[r[0] for r in rows], [r[1] for r in rows], [r[2] for r in rows]]
    assert T._key_columns(cols, rows, 150) == {0}
    rows[0].insert(0, cell("CLIP", 100)); rows[1].insert(0, cell("BLIP", 100)); rows[2].insert(0, cell("Ours", 100))
    assert T._key_columns(cols, rows, 150) == set()          # a label column already names the rows


def test_slash_pair_is_two_values():
    cells = T._cells([_w("BERT", 100, 120), _w("80.9/77.7", 200, 236), _w("68.59", 250, 270)], 3.2)
    assert [c.text for c in cells] == ["BERT", "80.9", "77.7", "68.59"]
    left, right = cells[1], cells[2]
    assert (left.pair, right.pair) == (0, 1) and left.joined == "80.9/77.7"
    assert left.number.value == 80.9 and right.number.value == 77.7 and left.bbox[2] <= right.bbox[0]
    assert [c.text for c in T._cells([_w("86.7", 200, 216), _w("/35.5", 216.5, 236)], 3.2)] == ["86.7", "35.5"]


def test_integer_pairs_stay_labels():
    for t in ("96/96", "4/935", "0/100"):
        c = T._cells([_w(t, 100, 130)], 3.2)
        assert len(c) == 1 and c[0].number is None


def test_pair_headers_split():
    def half(v, k):
        return T.Cell(v, [0, 0, 1, 1], [], T._is_number_cell(v), pair=k)
    cols = [[half("80.9", 0), half("83.4", 0)], [half("77.7", 1), half("76.2", 1)]]
    hdr = [["MRPC", "(f1/acc)"], ["MRPC", "(f1/acc)"]]
    T._split_pair_headers(cols, hdr)
    assert hdr == [["MRPC", "(f1)"], ["MRPC", "(acc)"]]
    hdr = [["MNLI-m/mm"], ["MNLI-m/mm"]]
    T._split_pair_headers(cols, hdr)
    assert hdr == [["MNLI-m"], ["MNLI-mm"]]
