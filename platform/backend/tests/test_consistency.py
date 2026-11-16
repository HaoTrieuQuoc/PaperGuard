"""Module 2 Consistency: number reading, comparison rules, and an end-to-end paper with an injected mismatch."""
import fitz
import pytest
import os
import tempfile

from paperguard.consistency import check_paper
from paperguard.consistency.numbers import near_miss, overlap, parse_number

PCT = 1.0


def test_rounding_intervals():
    a, b = parse_number("92"), parse_number("92.9")
    assert not overlap(a.interval(), b.interval())           # 92.9 rounds to 93
    assert overlap(parse_number("0.887").interval(100), parse_number("88.7%").interval())
    assert not overlap(parse_number("3e-4").interval(), parse_number("5e-4").interval())
    assert parse_number("1,024").value == 1024 and parse_number("50K").value == 50000
    assert parse_number("85.1±0.3").std == 0.3


def test_near_miss():
    assert near_miss(parse_number("0.1473"), parse_number("0.1472"), 1, 1)
    assert near_miss(parse_number("92.31"), parse_number("92.13"), 1, 1)       # adjacent swap
    assert not near_miss(parse_number("0.1386"), parse_number("0.8163"), 1, 1)


def _paper(abstract: str, body: str, concl: str, rows):
    """A one-column paper: PDF + the PaperIR JSON LayoutNet would give for it."""
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    blocks, y = [], 80
    def put(text, label, x=80, size=10):
        nonlocal y
        r = fitz.Rect(x, y, 515, y + 60)
        page.insert_textbox(r, text, fontsize=size)
        blocks.append((label, r))
        y += 70
    put("Abstract. " + abstract, "abstract_block")
    put("1 Introduction", "section_heading")
    put(body, "body_text")
    put("Table 1. Results on CIFAR-10.", "caption")
    ty = y
    for k, row in enumerate([("Method", "Accuracy", "F1")] + rows):
        for j, cell in enumerate(row):
            page.insert_text((90 + j * 140, ty + 12 * k), cell, fontsize=9)
    page.draw_line((85, ty - 10), (480, ty - 10))
    page.draw_line((85, ty + 3), (480, ty + 3))
    tb = fitz.Rect(85, ty - 10, 480, ty + 12 * len(rows) + 4)
    y = ty + 12 * len(rows) + 30
    put("5 Conclusion", "section_heading")
    put(concl, "body_text")
    path = os.path.join(tempfile.gettempdir(), "pg_cons_test.pdf")   # Windows has no /tmp
    doc.save(path)
    words = {}
    with fitz.open(path) as d:
        from paperguard.parsing.pdf_parser import extract_words
        ws = extract_words(d[0])
    ir_blocks = []
    for k, (label, r) in enumerate(blocks):
        mine = [w for w in ws if r.contains(fitz.Point((w["bbox"][0] + w["bbox"][2]) / 2, (w["bbox"][1] + w["bbox"][3]) / 2))]
        if mine:
            ir_blocks.append({"id": f"p1-b{k}", "page": 1, "label": label, "text": " ".join(w["text"] for w in mine),
                              "bbox": [min(w["bbox"][0] for w in mine), min(w["bbox"][1] for w in mine),
                                       max(w["bbox"][2] for w in mine), max(w["bbox"][3] for w in mine)]})
    tws = [w for w in ws if tb.contains(fitz.Point((w["bbox"][0] + w["bbox"][2]) / 2, (w["bbox"][1] + w["bbox"][3]) / 2))]
    ir_blocks.append({"id": "p1-bt", "page": 1, "label": "table", "text": "", "bbox": list(tb)})
    cap = next(b for b in ir_blocks if b["label"] == "caption")
    secs = [{"block": b["id"], "level": 1, "number": b["text"].split()[0], "title": " ".join(b["text"].split()[1:]),
             "canonical": b["text"].split()[1].lower()} for b in ir_blocks if b["label"] == "section_heading"]
    paper = {"file_name": "t.pdf", "pages": [{"page": 1, "width": 595, "height": 842}], "blocks": ir_blocks,
             "sections": secs, "captions": [{"id": cap["id"], "kind": "table", "number": 1, "page": 1, "bbox": cap["bbox"],
                                            "text": cap["text"]}],
             "objects": [{"id": "p1-o0", "page": 1, "bbox": list(tb), "kind": "table", "caption": cap["id"]}]}
    assert tws
    return paper, path


ROWS = [("ResNet-18", "88.10", "86.40"), ("PG-Net (ours)", "92.30", "90.70")]


def test_consistent_paper_has_no_findings():
    paper, pdf = _paper("Our method achieves an accuracy of 92.3% on CIFAR-10.",
                        "We propose PG-Net, a network for images.", "PG-Net reaches 92.3% accuracy on CIFAR-10.", ROWS)
    rep = check_paper(paper, pdf_path=pdf)
    assert rep["summary"]["n_supported"] >= 2
    assert rep["findings"] == []


def test_injected_mismatch_is_a_contradiction():
    paper, pdf = _paper("Our method achieves an accuracy of 94.1% on CIFAR-10.",
                        "We propose PG-Net, a network for images.", "PG-Net reaches 92.3% accuracy on CIFAR-10.", ROWS)
    rep = check_paper(paper, pdf_path=pdf)
    f = [x for x in rep["findings"] if x["verdict"] == "contradiction"]
    assert f and f[0]["severity"] == "high"
    outl = [c for c in f[0]["claims"] if c["is_outlier"]]
    assert outl and outl[0]["section_kind"] == "abstract" and outl[0]["page"] == 1 and outl[0]["highlights"]


def test_fraction_vs_percent_agree():
    paper, pdf = _paper("Our method achieves an accuracy of 0.923 on CIFAR-10.",
                        "We propose PG-Net, a network for images.", "Nothing else.", ROWS)
    assert check_paper(paper, pdf_path=pdf)["findings"] == []


# ---------------------------------------------------------------- list alignment ("0.64, 0.82 and 0.77 on the three datasets")
def _claim(kind, value, model, metric, k, dataset=None, row=0, x=0.0):
    from paperguard.consistency.numbers import parse_number
    c = {"record_kind": kind, "source": "rules", "page": 10, "bbox": [x, 100.0 + row, x + 20, 108.0 + row],
         "value_text": value, "_num": parse_number(value), "percent_context": False, "markers": {"bound": None, "aggregate": None},
         "model": {"key": model.lower(), "text": model, "ours": False, "how": "sentence" if kind == "text" else "row"},
         "metric": {"key": metric, "text": metric.upper(), "how": "before"}, "dataset": dataset, "split": None,
         "conf": 0.85, "caveats": [], "role": "absolute_result", "conditions": [],
         "section_kind": "experiments" if kind == "text" else "table", "section_title": "4 Experiments"}
    if kind == "text":
        c.update(block="p10-b9", evidence=f"{model} reduces the perturbation rates of ... on the three datasets",
                 evidence_span=[10 * k, 10 * k + 6], table_ref="table-1", dataset_multi=True)
    else:
        c["table"] = {"table_id": "table-1", "table_label": "Table 1", "caption": "Table 1. Results", "row_label": f"{model}(adv)",
                      "col_header": metric.upper(), "group": dataset["text"], "row": row, "col": 0, "page": 10}
    return c


def _check_lists(text_vals, cell_vals, extra_text=()):
    from paperguard.consistency import checker, extract
    ds = [{"key": d.lower(), "text": d, "how": "group"} for d in ("CIFAR10", "CIFAR100", "ImageNet")]
    cells = [_claim("table", v, "OBD", "rpr", 0, ds[i], row=2 + 9 * i, x=367.0) for i, v in enumerate(cell_vals)]
    text = [_claim("text", v, "OBD", "rpr", k) for k, v in enumerate(list(text_vals) + list(extra_text))]
    return checker.check(text + cells, [], extract.PaperVocab(), {"skipped": {}})


def test_list_alignment_matches_and_flags_wrong_value():
    ok = _check_lists(["0.6402", "0.8197", "0.7659"], ["0.6402", "0.8197", "0.7659"])
    assert ok["summary"]["n_list_aligned"] == 3 and ok["summary"]["n_supported"] == 3 and not ok["findings"]
    bad = _check_lists(["0.7402", "0.8197", "0.7659"], ["0.6402", "0.8197", "0.7659"])
    assert [f["verdict"] for f in bad["findings"]] == ["contradiction"]
    assert "CIFAR10" in bad["findings"][0]["title"]


def test_list_alignment_two_errors_and_second_metric_run():
    # 0.7402 (wrong digit) and 0.8179 (swapped digits): one exact + one near miss still identify the row
    two = _check_lists(["0.7402", "0.8179", "0.7659"], ["0.6402", "0.8197", "0.7659"])
    assert sorted(f["verdict"] for f in two["findings"]) == ["contradiction", "contradiction"]
    # the sentence goes on with three MRFR values the extractor also tagged as RPR: they must stay unaligned
    run = _check_lists(["0.6402", "0.8197", "0.7659"], ["0.6402", "0.8197", "0.7659"], ["0.1428", "0.0436", "0.0941"])
    assert run["summary"]["n_list_aligned"] == 3 and not any(f["verdict"] == "contradiction" for f in run["findings"])


def test_list_alignment_needs_evidence_from_the_row():
    # no value of the sentence agrees with the row: nothing is pinned, nothing is claimed
    none = _check_lists(["0.1111", "0.2222", "0.3333"], ["0.6402", "0.8197", "0.7659"])
    assert none["summary"]["n_list_aligned"] == 0 and not any(f["verdict"] == "contradiction" for f in none["findings"])


def test_context_guard_variants_and_labels():
    from paperguard.consistency import extract
    from paperguard.consistency.checker import _context_guard
    vocab = extract.PaperVocab()
    from paperguard.consistency import vocab as V
    vocab.datasets.update({V.norm("IN-C"): "IN-C", V.norm("IN-Patch"): "IN-Patch"})

    def claim(ev, value, model, ds):
        i = ev.index(value)
        return {"evidence": ev, "evidence_span": [i, i + len(value)], "model": {"text": model},
                "dataset": {"key": V.norm(ds), "text": ds}}
    ev = "accuracy under IN-Patch for ResNet-50 increases from 60.0% to 65.4% with CutOut"
    assert _context_guard(claim(ev, "65.4%", "ResNet-50", "IN-Patch"), vocab)          # after "from ... to"
    assert _context_guard(claim(ev, "60.0%", "ResNet-50", "IN-Patch"), vocab) is None  # the base value is fine
    ev = "IN-C accuracy of dense ResNet-50 with CutOut: 41.3% or AutoAugment: 45.1%"
    assert _context_guard(claim(ev, "41.3%", "ResNet-50", "IN-C"), vocab)              # a variant of the row
    ev = "95% sparse vs. MobileNetV2, IN-C: 32.2%, IN-Patch: 53.0%"
    assert _context_guard(claim(ev, "32.2%", "MobileNetV2", "IN-Patch"), vocab)        # labelled with another dataset
    assert _context_guard(claim(ev, "53.0%", "MobileNetV2", "IN-Patch"), vocab) is None


# ---------------------------------------------------------------- table-anchored claims (anchor.py)
class _Sent:
    def __init__(self, text, page=1, block="p1-b5", kind="front"):
        self.text, self.page, self.block, self.section_kind, self.section_title = text, page, block, kind, ""

    def boxes(self, s, e):
        return [(self.page, [0.0, 0.0, 1.0, 1.0])]


def _table(rows, headers, groups=None, caption="Table 2. Results"):
    from paperguard.consistency.tables import Table, TableCell
    t = Table(table_id="table-2", label="Table 2", number=2, page=11, bbox=[0, 0, 1, 1], caption=caption, caption_bbox=None)
    for i, (label, vals) in enumerate(rows):
        for j, v in enumerate(vals):
            t.cells.append(TableCell(value=parse_number(v), text=v, bbox=[0, 0, 1, 1], row=i, col=j, row_label=label,
                                     groups=[groups[j]] if groups else [], group_headers=[], label_header="",
                                     col_header=[headers[j]], row_text=f"{label} {' '.join(vals)}"))
    return t


def _anchor(sentence, table):
    from paperguard.consistency import anchor
    return anchor.anchor_claims([table], [_Sent(sentence)], anchor.num_agree)


def test_anchor_reads_metric_and_method_from_the_table():
    t = _table([("IGNN", ["97.6", "71.2"]), ("PPRGNN", ["98.9", "72.0"])], ["micro-F1", "macro-F1"])
    texts, cells, _ = _anchor("PPRGNN achieves a test micro-F1 of 98.9% on PPI.", t)
    assert len(texts) == 1 and cells[0]["value_text"] == "98.9"
    texts, cells, _ = _anchor("PPRGNN achieves a test micro-F1 of 97.6% on PPI.", t)   # 97.6 is IGNN's value
    assert len(texts) == 1 and cells[0]["value_text"] == "98.9"


def test_anchor_needs_the_dataset_when_the_row_has_several():
    t = _table([("BunCa", ["14.31", "8.99"])], ["R@20", "R@20"], groups=["iFashion", "NetEase"])
    texts, cells, _ = _anchor("BunCa reaches a Recall@20 of 8.99 on iFashion.", t)
    assert cells and cells[0]["value_text"] == "14.31"          # the iFashion cell, not the equal NetEase cell
    texts, _, skipped = _anchor("BunCa reaches a Recall@20 of 8.99.", t)
    assert not texts                                           # no dataset named: no claim either way


def test_num_agree_scales_only_fraction_and_percent():
    from paperguard.consistency.anchor import num_agree
    assert num_agree(parse_number("0.964"), parse_number("96.4%")) and not num_agree(parse_number("1%"), parse_number("100%"))
    assert not num_agree(parse_number("1%"), parse_number("0%")) and num_agree(parse_number("92.1"), parse_number("92.10"))


def test_anchor_ignores_category_rows_and_counts():
    t = _table([("Sparse", ["47.0"]), ("MFDG", ["66.50"])], ["Acc"])
    assert not _anchor("Sparse DNNs reach 30 percent [22, 47] in this setting.", t)[0]
    texts = _anchor("MFDG is trained on 18,000 dialogues and reaches 66.50 Acc.", t)[0]
    assert [c["value_text"] for c in texts] == ["66.50"]        # the count before "dialogues" is not a cell value


def test_multirow_labels_and_transposed_tables():
    from paperguard.consistency import anchor
    from paperguard.consistency.tables import Table, TableCell
    t = Table(table_id="table-1", label="Table 1", number=1, page=11, bbox=[0, 0, 1, 1], caption="Table 1: sMAPE",
              caption_bbox=None)
    data = [("", "1", ["1.98", "1.35"]), ("NOAA", "3", ["3.10", "3.21"]), ("", "5", ["3.46", "3.71"]),
            ("", "1", ["0.29", "0.20"]), ("Molene", "3", ["0.47", "0.38"]), ("", "5", ["0.60", "0.56"])]
    for i, (label, step, vals) in enumerate(data):
        parts = [("Datasets", label)] if label else []
        for j, v in enumerate([step] + vals):
            t.cells.append(TableCell(value=parse_number(v), text=v, bbox=[j, i, j + 1, i + 1], row=i, col=j,
                                     row_label=label, groups=[], group_headers=[], label_header="", label_parts=parts,
                                     col_header=[["Steps", "LSTM", "STVNN"][j]], row_text=" ".join(vals)))
    assert anchor._row_labels(t) == {0: "NOAA", 1: "NOAA", 2: "NOAA", 3: "Molene", 4: "Molene", 5: "Molene"}
    assert anchor._transposed(t) and sorted(anchor._lead_cells(t)) == [0, 1, 2, 3, 4, 5]
    texts, cells, _ = _anchor("On NOAA, the one-step sMAPE of STVNN is 1.67.", t)
    assert [c["value_text"] for c in cells] == ["1.35"]               # STVNN column, NOAA block, 1 step
    texts, cells, _ = _anchor("On Molene, the three-step sMAPE of STVNN is 0.38.", t)
    assert [c["value_text"] for c in cells] == ["0.38"] and texts[0]["_verdict"] == "match"


def _words(lines, page=1):
    """[(y, [(x, text), ...]), ...] -> Words 6 pt high, 5 pt per character."""
    from paperguard.consistency.document import Word
    out = []
    for y, items in lines:
        for x, text in items:
            out.append(Word(text, [x, y, x + 5 * len(text), y + 6], page, 0, 0, len(out), "table"))
    return out


def _build(lines, number=3):
    from paperguard.consistency.tables import build_table
    region = {"caption": {"number": number, "page": 1, "text": f"Table {number}: x", "bbox": None},
              "bbox": [0, 0, 600, 400], "page": 1}
    return build_table(region, _words(lines))


def test_table_ablation_marks_name_the_rows():
    t = _build([(10, [(10, "OT-ODE"), (60, "Align"), (120, "CD"), (170, "P2M")]),
                (20, [(20, "✓"), (70, "✗"), (120, "49.33"), (170, "44.22")]),
                (30, [(20, "✓"), (70, "✓"), (120, "2.11"), (170, "0.65")])])
    rows = {c.row_label for c in t.cells}
    assert rows == {"with OT-ODE; without Align", "with OT-ODE, Align"}
    assert {c.text for c in t.cells} == {"49.33", "44.22", "2.11", "0.65"}       # the marks are not values


def test_table_spread_columns_and_spanning_headers():
    t = _build([(10, [(10, "task"), (80, "SGPD"), (180, "Euler")]),
                (20, [(10, "(i)"), (70, "0.421"), (100, "(0.1)"), (170, "0.459"), (200, "(0.12)")]),
                (30, [(10, "(ii)"), (70, "0.056"), (100, "(0.01)"), (170, "0.057"), (200, "(0.009)")])])
    got = {(c.row_label, c.col_header[-1]): c.text for c in t.cells}
    assert got == {("(i)", "SGPD"): "0.421", ("(i)", "Euler"): "0.459", ("(ii)", "SGPD"): "0.056", ("(ii)", "Euler"): "0.057"}
    t = _build([(10, [(110, "Cora"), (230, "Pubmed")]),
                (20, [(80, "2C"), (110, "6C"), (140, "12C"), (200, "2C"), (230, "6C"), (260, "12C")]),
                (30, [(10, "GCN"), (80, "61.8"), (110, "77.5"), (140, "80.7"), (200, "64.5"), (230, "76.5"), (260, "78.5")])])
    assert [tuple(c.col_header) for c in t.cells][:3] == [("Cora", "2C"), ("Cora", "6C"), ("Cora", "12C")]


def test_own_method_and_named_plus_ours_rows():
    from paperguard.consistency import anchor
    sents = [_Sent("In this paper we propose DiffusAL, a novel active learning method.")] + \
            [_Sent("DiffusAL is fast.")] * 3
    assert anchor.own_method_names(sents) == {"diffusal"}
    assert anchor.own_method_names(sents[:2]) == set()          # named once or twice: not the paper's method
    t = _table([("DivideMix [26]", ["70.80"]), ("DivideMix-Ours", ["72.41"])], ["IDN 0.4"])
    texts, cells, _ = _anchor("DivideMix with our estimator reaches 72.41% at IDN 0.4.", t)
    assert [c["value_text"] for c in cells] == ["72.41"] and texts[0]["_verdict"] == "match"


def test_claim_matcher_columns_direction_units_and_table_refs():
    from paperguard.consistency import anchor
    # a method that heads a column, the row names the task; "Tarn-to-Brittany" is not "Brittany -> Tarn"
    t = _table([("Tarn → Brittany", ["98.8"]), ("Brittany → Tarn", ["92.0"])], ["MAD"])
    texts, cells, _ = _anchor("MAD reaches 92.0% accuracy for the Tarn-to-Brittany HAR transfer.", t)
    assert [c["value_text"] for c in cells] == ["98.8"]
    assert anchor._direction_ok("Tarn → Brittany", "from Tarn to Brittany") and not anchor._direction_ok(
        "Tarn → Brittany", "Brittany-to-Tarn")
    # a time is compared only with a time column; a sentence that names Table 2 is not about Table 2's neighbour
    t = _table([("PWC-SVM", ["10.5"])], ["Validation"])
    assert not _anchor("PWC-SVM needs only 0.44 s on the validation set.", t)[0]
    t = _table([("WRN-50-2", ["69.9"])], ["Sparse-RS"])
    assert not _anchor("In Table 3, WRN-50-2 reaches 49.0% against Sparse-RS.", t)[0]
    # names the PDF split apart still match
    assert anchor._name_regex("ZI P -dLBM").search("ZIP-dLBM obtains 0.31")


def test_typo_rescue_links_a_misprint_right_after_the_row_name():
    t = _table([("LoA-Trans-B", ["87.75", "90.60", "84.81"])], ["val", "testA", "testB"])
    texts, cells, _ = _anchor("For example, LoA-Trans-B achieves a score of 90.06 in Pr@0.5.", t)
    assert [c["value_text"] for c in cells] == ["90.60"] and texts[0]["_verdict"] == "typo" and texts[0]["_force_b"]
    t = _table([("Baseline+KD", ["74.5%"])], ["Top-1 Acc."])
    assert not _anchor("It surpasses Baseline+KD (74.5%), TF-TAS+KD (74.7%) and DisWOT (75.3%).", t)[0][1:]


def test_paper_abbreviations_name_rows_and_columns():
    from paperguard.consistency import anchor
    sents = [_Sent("We report the Annualized Rate of Return (ARR) and the Annualized Sharpe Ratio (ASR)."),
             _Sent("The baseline uses linear regression (LR) on top of the features.")]
    abbr = anchor.abbreviations(sents)
    assert abbr["ARR"] == "Annualized Rate of Return" and abbr["LR"] == "linear regression"
    assert "(e.g" not in "".join(abbr)
    # "with linear regression" names the row "NonLinCTFA + LR"
    rx = anchor._alias_regex("NonLinCTFA + LR", frozenset(), abbr)
    assert rx.search("NonLinCTFA with linear regression obtains 0.95") and rx.search("NonLinCTFA + LR")
    # the long form of a column header counts as the sentence naming that column
    t = _table([("AGDRL", ["0.46", "1.64"])], ["ARR", "ASR"])
    rows = anchor.build_rows([t], abbr=abbr)
    sent_words = anchor._tokens(anchor._expand("AGDRL achieves an annualized return of 0.25", abbr, long=False))
    best = max(rows[0]["cells"], key=lambda x: len(x["col"] & sent_words))
    assert best["cell"].text == "0.46"


def test_own_method_name_reaches_the_ours_row():
    from paperguard.consistency import anchor
    sents = [_Sent("We propose PQ-SAM, a post-training quantization method for SAM.")] + \
            [_Sent("PQ-SAM keeps the accuracy of SAM.")] * 4
    t = _table([("RepQ-ViT [23]", ["0.707"]), ("Ours", ["0.721"])], ["AP"])
    texts, cells, _ = anchor.anchor_claims([t], sents + [_Sent("In automatic mode, PQ-SAM reaches an AP of 0.745.")],
                                           anchor.num_agree)
    assert [c["value_text"] for c in cells] == ["0.721"]                      # pinned to the "Ours" row
    # an ablation row "Ours w/o X" is not the paper's method
    t = _table([("Ours w/o blending", ["0.955"])], ["AP"])
    assert not anchor.anchor_claims([t], sents + [_Sent("PQ-SAM reaches an AP of 0.745.")], anchor.num_agree)[0]


def test_metric_rows_and_method_header_are_not_transposed():
    from paperguard.consistency import anchor
    from paperguard.consistency.tables import Table, TableCell
    t = Table(table_id="table-1", label="Table 1", number=1, page=3, bbox=[0, 0, 1, 1], caption="Table 1", caption_bbox=None)
    for i, (m, ds) in enumerate([("NHA", ""), ("FLARE", "INSTA"), ("HeadGaS (Ours)", "")]):
        parts = [("Method", m)] + ([("dataset", ds)] if ds else [])
        for j, h in enumerate(["L2 ↓", "PSNR ↑"]):
            v = f"{30 + i + j}.5"
            t.cells.append(TableCell(value=parse_number(v), text=v, bbox=[j, i, j + 1, i + 1], row=i, col=j, row_label=m,
                                     groups=[], group_headers=[], label_header="", label_parts=parts, col_header=[h],
                                     row_text=v))
    assert not anchor._transposed(t)                 # rows are methods: "Method" heads the label column
    rows = anchor.build_rows([_table([("MSE", ["0.5"]), ("NonLinCTFA", ["0.9"])], ["QM9"])])
    assert {r["name"] for r in rows if r["axis"] == "row"} == {"NonLinCTFA"}   # a metric-labelled row is not a method
