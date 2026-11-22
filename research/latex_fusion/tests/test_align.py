"""Alignment of LaTeX and PDF tables, cells and sentences on small hand-made inputs."""
import sys
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import align as A  # noqa: E402


def pcell(text, row, col, label="", hdr=()):
    return NS(text=text, row=row, col=col, row_label=label, col_header=list(hdr), bbox=[0, 0, 1, 1])


def ptable(tid, number, caption, cells):
    return NS(table_id=tid, label=f"Table {number}", number=number, caption=caption, page=3, cells=cells)


def lcell(text, row, col, label="", hdr=(), tid="tex-table-1", part=-1):
    return {"text": text, "row": row, "col": col, "part": part, "row_label": label, "col_header": list(hdr),
            "group": None, "bold": False, "underline": False, "missing": False, "table_id": tid, "key": A.vkey(text)}


def lgroup(number, caption, cells, app=False):
    return {"id": f"tex-{number}", "number": number, "caption": caption, "in_appendix": app, "parts": ["tex-table-1"],
            "cells": cells, "src": {}}


def test_value_keys():
    assert A.vkey("−1.40%") == "-1.40" and A.vkey("1,250") == "1250" and A.vkey("51 . 55") == "51.55"
    assert A.vkey(".912") == "0.912" and A.vkey("-") is None and A.vkey("85.2 ± 0.3") == "85.2"


def test_tables_pair_by_values_and_caption():
    p1 = ptable("table-1", 1, "Results on ImageNet.", [pcell(v, 1, k) for k, v in enumerate(["76.1", "78.3", "92.9"])])
    p2 = ptable("table-2", 2, "Ablation of the loss.", [pcell(v, 1, k) for k, v in enumerate(["1.1", "2.2", "3.3"])])
    l1 = lgroup(2, "Ablation of the loss terms.", [lcell(v, 1, k) for k, v in enumerate(["1.1", "2.2", "3.3"])])
    l2 = lgroup(1, "Results on ImageNet.", [lcell(v, 1, k) for k, v in enumerate(["76.1", "78.3", "92.9"])])
    l3 = lgroup(7, "Supplementary timing.", [lcell("9.9", 1, 0)], app=True)
    pairs, lonly, ponly = A.table_pairs([l1, l2, l3], [p1, p2])
    got = {(p["latex"], p["pdf"]): p["status"] for p in pairs}
    assert got == {(0, 1): "aligned", (1, 0): "aligned"} and lonly == [2] and ponly == []


def test_caption_only_when_values_drifted():
    p = ptable("table-1", 1, "Comparison with prior work on KITTI.", [pcell("50.0", 1, 0), pcell("60.0", 1, 1)])
    l = lgroup(1, "Comparison with prior work on KITTI.", [lcell("51.0", 1, 0), lcell("61.0", 1, 1)])
    pairs, _, _ = A.table_pairs([l], [p])
    assert pairs[0]["status"] == "caption_only"


def test_repeated_values_resolved_by_row_and_column_maps():
    # 90.0 appears twice in each table; the unique values fix PDF row r -> LaTeX row r+1 and col c -> c+1
    pc = [pcell("81.1", 0, 0), pcell("90.0", 0, 1), pcell("82.2", 1, 0), pcell("90.0", 1, 1), pcell("70.5", 2, 0),
          pcell("33.3", 2, 1)]
    lc = [lcell("81.1", 1, 1, "A"), lcell("90.0", 1, 2, "A"), lcell("82.2", 2, 1, "B"), lcell("90.0", 2, 2, "B"),
          lcell("70.5", 3, 1, "C"), lcell("33.4", 3, 2, "C")]
    out = A.align_cells(lgroup(1, "", lc), ptable("table-1", 1, "", pc))
    by = {(o["pdf"]["row"], o["pdf"]["col"]): o for o in out}
    assert by[(0, 0)]["match"] == "exact_unique"
    assert by[(1, 1)]["match"] == "exact_struct" and by[(1, 1)]["latex"]["row_label"] == "B"
    assert by[(0, 1)]["latex"]["row_label"] == "A"
    assert by[(2, 1)]["match"] == "position" and by[(2, 1)]["value_differs"] and by[(2, 1)]["latex"]["text"] == "33.4"


def test_sentences_align_despite_citation_style():
    ls = [{"text": "Our method reaches 91.2% accuracy [CITE] on ImageNet."}, {"text": "Totally unrelated words here now."}]
    ps = [NS(text="Our method reaches 91.2% accuracy [12] on ImageNet."), NS(text="Something else entirely is said.")]
    out = A.align_sentences(ls, ps)
    assert out[0]["pdf"] == 0 and out[0]["status"] == "aligned" and out[1]["status"] == "none"


def test_token_f1():
    assert A.tf1("ResNet-50 [12]", "ResNet-50 [CITE]") == 1.0
    assert A.tf1("", "") == 1.0 and A.tf1("Ours", "") == 0.0
