"""Rule tests on a hand-built PaperIR (no model needed): every rule must fire on the error it targets and stay
silent on the correct version."""
import copy

import pytest

from paperguard.format_engine.core import run_rules
from paperguard.ir.builder import Block


def blk(id, page, bbox, label, text, size=9.96, bold=0.0, lines=None):
    b = Block()
    b.id, b.page, b.bbox, b.label, b.text = id, page, bbox, label, text
    b.order = page * 1000 + int(bbox[1])          # same reading-order key as the sections/captions below
    b.words = text.split()
    b.word_ids = list(range(len(b.words)))
    b.size, b.bold, b.italic, b.confidence, b.opaque = size, bold, 0.0, 0.99, False
    b.fonts = {"CMR10": len(b.words)}
    b.lines = lines or [{"text": text, "bbox": bbox, "size": size, "bold_first": bold > 0.5,
                         "bold": [bold > 0.5] * len(b.words), "word_ids": b.word_ids}]
    return b


def section(id, page, number, title, level, y, size=11.96, canonical=None, numbered=True):
    return {"id": id, "block": id, "page": page, "bbox": [134.8, y, 300, y + 12], "text": f"{number} {title}" if number else title,
            "number": number, "number_dot": False, "level": level, "title": title, "canonical": canonical,
            "font_size": size, "bold": 1.0, "style_known": True, "numbered": numbered, "order": page * 1000 + int(y)}


def caption(id, page, kind, number, label, y, sep=".", size=8.97, side=None):
    return {"id": id, "block": id, "page": page, "bbox": [134.8, y, 480, y + 20], "kind": kind, "label": label,
            "number": number, "separator": sep, "text": f"{label} {number}{sep} Caption text.", "font_size": size,
            "label_bold": True, "inferred": False, "style_known": True, "order": page * 1000 + int(y),
            "object": "o" if side else None,
            "object_side": side, "object_gap": 8.0 if side else None, "other_side_gap": None}


@pytest.fixture()
def good_ir():
    body = [blk(f"p{p}-b{k}", p, [134.77, 120 + 80 * k, 480.6, 190 + 80 * k], "body_text",
                "Body text mentions Fig. 1 and Table 1 and Eq. (1) " + "word " * 40) for p in (1, 2, 3) for k in range(3)]
    body += [blk(f"p{p}-h", p, [134.77, 40, 300, 50], "ignore", f"{p} A. Author et al.") for p in (2, 3)]   # running heads
    body.append(blk("p1-a", 1, [200, 90, 400, 110], "author_block", "A. Author", lines=[
        {"text": t, "bbox": [200, 90 + 7 * k, 400, 96 + 7 * k], "size": 9.96, "bold_first": False}
        for k, t in enumerate(["A. Author", "University of Testing, Hanoi, Vietnam", "a.author@test.edu"])]))
    body.append(blk("p3-d", 3, [134.77, 250, 480.6, 262], "body_text",
                    "Disclosure of Interests. The authors have no competing interests."))
    return {
        "file_name": "good.pdf", "n_pages": 3, "metadata": {},
        "security": {"encrypted": False, "needs_pass": False, "can_print": True, "can_copy": True, "can_modify": True},
        "links": [{"page": 1, "uri": "https://orcid.org/0000-0002-1825-0097", "bbox": [300, 90, 310, 100]}],
        "fonts": [{"name": "CMR10", "type": "Type1", "embedded": True, "pages": [1, 2, 3]}],
        "pages": [{"page": p, "width": 612.0, "height": 792.0, "rotation": 0, "n_words": 400, "regions": [],
                   "label_counts": {}} for p in (1, 2, 3)],
        "blocks": body,
        "body": {"font_size": 9.96, "fonts": {"CMR10": 3000}, "text_width": 345.83, "text_left": 134.77,
                 "text_right": 480.6, "text_bounds": {str(p): [134.77, 480.6] for p in (1, 2, 3)}},
        "front": {
            "title": {"text": "A Good Title for Testing", "blocks": ["p1-b0"], "page": 1, "bbox": [150, 60, 460, 80],
                      "font_size": 14.35, "bold": 1.0, "style_known": True},
            "authors": {"text": "A. Author University of Testing, Hanoi, Vietnam a.author@test.edu", "blocks": ["p1-a"],
                        "page": 1, "bbox": [200, 90, 400, 110]},
            "abstract": {"text": "Abstract. " + "word " * 180, "blocks": ["p1-b2"], "page": 1, "bbox": [150, 120, 460, 200],
                         "lead_in": "Abstract.", "lead_bold": True, "style_known": True, "n_words": 180, "font_size": 8.97},
            "keywords": {"text": "Keywords: a · b · c", "blocks": ["p1-b3"], "page": 1, "bbox": [150, 205, 460, 215],
                         "lead_in": "Keywords:", "separator": "·", "separators": {"·": 2}, "items": ["a", "b", "c"],
                         "font_size": 8.97},
        },
        "sections": [section("s1", 1, "1", "Introduction", 1, 230, canonical="introduction"),
                     section("s2", 2, "2", "Method", 1, 100, canonical="method"),
                     section("s3", 2, "2.1", "Background", 2, 190, size=9.96),
                     section("s4", 3, "3", "Conclusion", 1, 100, canonical="conclusion"),
                     section("s5", 3, None, "References", 1, 270, canonical="references", numbered=False)],
        "captions": [caption("c1", 2, "figure", 1, "Fig.", 500, side="above"),
                     caption("c2", 2, "table", 1, "Table", 600, side="below")],
        "objects": [],
        "equations": [{"number": 1, "page": 2, "bbox": [400, 400, 480, 410], "block": "p2-b0", "order": 1}],
        "mentions": [{"kind": "figure", "number": 1, "page": 1, "block": "p1-b0", "bbox": [0, 0, 1, 1], "text": "Fig. 1", "order": 0, "in_caption": False},
                     {"kind": "table", "number": 1, "page": 1, "block": "p1-b0", "bbox": [0, 0, 1, 1], "text": "Table 1", "order": 0, "in_caption": False},
                     {"kind": "equation", "number": 1, "page": 1, "block": "p1-b0", "bbox": [0, 0, 1, 1], "text": "Eq. (1)", "order": 0, "in_caption": False}],
        "references": {"entries": [{"number": n, "style": "n.", "text": f"{n}. Smith, J., Doe, A.: {t}. In: Conf. pp. 1–10 (20{10 + n})",
                                    "page": 3, "bbox": [134.8, 420 + 12 * n, 480, 430 + 12 * n], "block": "p3-b9"}
                                   for n, t in enumerate(["Deep residual learning for image recognition",
                                                          "Attention is all you need in sequence models",
                                                          "Layout analysis of scanned historical documents",
                                                          "Graph neural networks for molecule property prediction",
                                                          "Efficient transformers with sparse attention patterns"], 1)],
                       "style": "n.", "styles": {"n.": 5}, "font_size": 8.97, "heading": "s5"},
    }


def statuses(ir, template):
    rep = run_rules(ir, template)
    return {r["rule_id"]: r for r in rep["rules"]}, rep


def test_good_paper_has_no_errors(good_ir, template):
    template = copy.deepcopy(template)
    template["rules"]["N-REF-15"] = {"min_refs": 5}            # the fixture paper cites 5 works
    st, rep = statuses(good_ir, template)
    assert rep["summary"]["error"] == 0, [r for r in rep["rules"] if r["status"] == "error"]
    failing = {k: v["measured"] for k, v in st.items() if v["status"] == "fail"}
    assert not failing, failing


MUTATIONS = [
    ("N-PAGE-11", lambda ir: ir["blocks"].append(blk("p2-w", 2, [250, 400, 360, 440], "ignore", "DRAFT"))),
    ("N-PAGE-15", lambda ir: ir["security"].update(encrypted=True, can_copy=False)),
    ("N-SEC-12", lambda ir: ir["sections"][3].update(title="Results", text="3 Results", canonical=None)),
    ("N-SEC-17", lambda ir: ir["sections"][1].update(title="Method.", text="2 Method.")),
    ("N-CAP-13", lambda ir: ir["captions"][0].update(text="Fig. 1. " + "word " * 90)),
    ("N-FRONT-11", lambda ir: ir["front"]["title"].update(text=" ".join(["Word"] * 25))),
    ("F-SEC-03", lambda ir: ir["sections"][3].update(number="4")),                       # 1, 2, 4
    ("F-SEC-04", lambda ir: ir["sections"][2].update(number="2.3")),
    ("F-SEC-05", lambda ir: ir["sections"][0].update(number_dot=True)),
    ("F-SEC-01", lambda ir: ir["sections"][0].update(title="Background", canonical=None)),  # no Introduction
    ("F-SEC-09", lambda ir: ir["sections"][2].update(number="2.1.1", level=3)),
    ("F-CAP-01", lambda ir: ir["captions"][0].update(label="Figure")),
    ("F-CAP-03", lambda ir: ir["captions"][0].update(number=2)),
    ("F-CAP-05", lambda ir: ir["captions"][1].update(object_side="above")),             # caption under the table
    ("F-CAP-06", lambda ir: ir["captions"][0].update(object_side="below")),             # caption over the figure
    ("F-TYPO-08", lambda ir: ir["captions"][0].update(font_size=10.0)),                 # caption 10 pt (was F-CAP-07)
    ("F-CAP-09", lambda ir: ir["mentions"].pop(0)),                                      # Fig. 1 never cited
    ("F-CAP-10", lambda ir: ir["mentions"].append({**ir["mentions"][0], "number": 7})),
    ("F-FRONT-01", lambda ir: ir["front"].update(title=None)),
    ("F-FRONT-02", lambda ir: ir["front"]["title"].update(font_size=12.0)),
    ("F-FRONT-05", lambda ir: ir["front"].update(abstract=None)),
    ("F-FRONT-06", lambda ir: ir["front"]["abstract"].update(n_words=60)),
    ("F-FRONT-08", lambda ir: ir["front"].update(keywords=None)),
    ("F-TYPO-01", lambda ir: ir["body"].update(font_size=11.0)),
    ("F-TYPO-04", lambda ir: ir["fonts"].append({"name": "Arial", "type": "TrueType", "embedded": False, "pages": [1]})),
    ("F-PAGE-01", lambda ir: ir["pages"][0].update(width=700.0)),
    ("F-PAGE-04", lambda ir: ir["body"].update(text_width=400.0)),
    ("F-EQ-01", lambda ir: ir["equations"].append({**ir["equations"][0], "number": 3, "order": 2})),
    ("F-REF-02", lambda ir: ir["references"]["entries"][2].update(number=7)),
    ("F-REF-04", lambda ir: ir["references"]["entries"][1].update(text="2. Smith, J.: No year here. In: Conf.")),
    # found by the end-to-end test set (research/datasets/Test_Dataset)
    ("F-PAGE-08", lambda ir: ir["pages"][1].update(n_words=0, image_cover=1.0)),            # scanned page
    ("F-REF-01", lambda ir: (ir["sections"].pop(), ir["references"].update(entries=[]))),   # no bibliography at all
    ("F-EQ-02", lambda ir: ir.update(equations=[])),                                         # Eq. (1) cited, no formula
    # added from the camera-ready review comments
    ("N-FRONT-20", lambda ir: _author_block(ir, ["1st Mira Stone", "2nd Ravi Chen", "University X", "m@x.edu"])),
    ("N-FRONT-21", lambda ir: (_author_block(ir, ["Mira Stone", "University X"]), ir["front"]["authors"].update(text="Mira Stone"))),
    ("N-FRONT-22", lambda ir: _author_block(ir, ["Mira Stone", "AVR3", "m@x.edu"])),
    ("N-REF-12", lambda ir: ir["blocks"].append(blk("p2-z", 2, [134.8, 700, 480, 712], "body_text",
                                                    "As in [1], the method of (Reimer et al., 2026) is used."))),
    ("N-TYPO-07", lambda ir: ir["blocks"].append(blk("p2-q", 2, [134.8, 720, 480, 732], "body_text",
                                                     'Drivers report "knowing what is going on" in every scene.'))),
    ("F-CAP-12", lambda ir: ir["objects"].append({"id": "p1-o9", "page": 1, "bbox": [134.8, 600, 480, 700],
                                                  "kind": "figure", "area_frac": 0.1, "caption": None})),
    # rule review 2026-11-22
    ("F-PAGE-06", lambda ir: ir["objects"].append({"id": "p2-o9", "page": 2, "bbox": [100, 300, 520, 400],
                                                   "kind": "table", "area_frac": 0.1, "caption": None})),   # was N-PAGE-14
    ("N-WRITE-01", lambda ir: ir["blocks"].append(blk("p2-d", 2, [134.8, 700, 480, 712], "body_text",
                                                      "Our model reaches an F1 of 0,85 on the test set."))),
    ("N-WRITE-02", lambda ir: ir["blocks"].append(blk("p2-v", 2, [134.8, 700, 480, 712], "body_text",
                                                      "Kết quả cho thấy mô hình đạt độ chính xác cao trên tập kiểm thử."))),
    ("N-WRITE-03", lambda ir: ir["blocks"].append(blk("p2-a", 2, [134.8, 700, 480, 712], "body_text",
                                                      "The QZX layer feeds QZX features to a second QZX block."))),
    ("N-FRONT-23", lambda ir: ir["front"]["abstract"].update(text=ir["front"]["abstract"]["text"] + " As shown in [3].")),
    ("N-CAP-14", lambda ir: ir["blocks"].append(blk("p2-f", 2, [134.8, 700, 480, 712], "body_text",
                                                    "Training is slow. Fig. 1 shows the pipeline."))),
    ("N-REF-13", lambda ir: ir["blocks"].append(blk("p2-c", 2, [134.8, 700, 480, 712], "body_text",
                                                    "We follow the method[2] for training."))),
    ("N-REF-14", lambda ir: ir["blocks"].append(blk("p2-u", 2, [134.8, 700, 480, 712], "body_text",
                                                    "Code is at https://github.com/x/y for everyone."))),
    ("N-REF-15", lambda ir: None),                                       # the fixture cites 5 works (< 10)
]


def _author_block(ir, lines):
    ir["blocks"] = ir["blocks"] + [blk("p1-x", 1, [200, 90, 400, 110], "author_block", " ".join(lines), lines=[
        {"text": t, "bbox": [200, 90 + 7 * k, 400, 96 + 7 * k], "size": 9.96, "bold_first": False} for k, t in enumerate(lines)])]
    ir["front"]["authors"]["blocks"] = ["p1-x"]


@pytest.mark.parametrize("rule_id,mutate", MUTATIONS, ids=[m[0] for m in MUTATIONS])
def test_rule_detects_injected_error(good_ir, template, rule_id, mutate):
    ir = copy.deepcopy(good_ir)
    ir["blocks"] = good_ir["blocks"]
    mutate(ir)
    st, _ = statuses(ir, template)
    assert st[rule_id]["status"] == "fail", st[rule_id]


def test_disabled_and_not_applicable(good_ir, template):
    t = copy.deepcopy(template)
    t["rules"]["F-FRONT-04"] = {"enabled": False}
    ir = copy.deepcopy(good_ir)
    ir["blocks"] = good_ir["blocks"]
    ir["captions"] = [c for c in ir["captions"] if c["kind"] != "table"]
    st, _ = statuses(ir, t)
    assert st["F-FRONT-04"]["status"] == "disabled"
    assert st["F-CAP-04"]["status"] == "not_applicable"
    assert st["F-PAGE-07"]["status"] == "not_applicable"      # no page limit configured


def test_numbering_gap_next_to_an_unreadable_page_is_not_reported(good_ir, template):
    """Section 2 sits on a scanned page: "1 … 3" is not a numbering error, F-PAGE-08 reports the page instead."""
    ir = copy.deepcopy(good_ir)
    ir["blocks"] = good_ir["blocks"]
    ir["sections"] = [s for s in ir["sections"] if s["page"] != 2]
    ir["sections"][1].update(number="3", text="3 Conclusion")
    st, _ = statuses(ir, template)
    assert st["F-SEC-03"]["status"] == "fail"                      # a real gap while every page is readable
    ir["pages"][1].update(n_words=0, image_cover=1.0)
    st, _ = statuses(ir, template)
    assert st["F-SEC-03"]["status"] == "pass" and st["F-PAGE-08"]["status"] == "fail"


def test_page1_teaser_figure_is_a_suggestion(good_ir, standard_template):
    ir = copy.deepcopy(good_ir)
    ir["blocks"] = good_ir["blocks"]
    ir["captions"][0]["page"] = 1
    for m in ir["mentions"]:
        m["page"] = 2
    r = {x["rule_id"]: x for x in run_rules(ir, standard_template)["rules"]}["F-CAP-11"]
    assert r["status"] == "fail" and r["tier"] == "advisory"
    t = copy.deepcopy(standard_template)
    t["rules"]["F-CAP-11"].update(page1="error", force=True)     # a profile that scores placement
    r = {x["rule_id"]: x for x in run_rules(ir, t)["rules"]}["F-CAP-11"]
    assert r["status"] == "fail" and r["tier"] == "core"


def test_every_rule_has_a_fix_guide():
    from paperguard.format_engine import rules  # noqa: F401
    from paperguard.format_engine.core import RULES
    from paperguard.format_engine.guides import GUIDES

    assert set(RULES) == set(GUIDES)
    assert all(g.get("why") and g.get("fix") and g.get("issue") for g in GUIDES.values())


def test_standard_mode_scores_core_rules_only(good_ir, standard_template):
    """Standard mode: `disabled` rules do not run, advisory rules are info-level and never change the score."""
    rep = run_rules(good_ir, standard_template)
    st = {r["rule_id"]: r for r in rep["rules"]}
    core, off = set(standard_template["core"]), set(standard_template["disabled"])
    assert rep["mode"] == "standard" and not core & off
    assert all(st[r]["status"] == "disabled" for r in off)
    assert all(st[r]["tier"] == "core" for r in core)
    assert all(f["severity"] == "info" for f in rep["findings"] if f["tier"] == "advisory")

    ir = copy.deepcopy(good_ir)                       # an advisory failure leaves the score unchanged
    ir["captions"][0]["separator"] = ":"
    rep2 = run_rules(ir, standard_template)
    assert {r["rule_id"]: r["status"] for r in rep2["rules"]}["F-CAP-02"] == "fail"
    assert rep2["score"] == rep["score"]


def test_rules_running_in_standard_mode_have_plain_guides(standard_template):
    from paperguard.format_engine import rules  # noqa: F401
    from paperguard.format_engine.core import RULES
    from paperguard.format_engine.guides_plain import PLAIN

    running = set(RULES) - set(standard_template["disabled"]) - set(standard_template.get("elsewhere") or {}) \
        - set(standard_template.get("merged") or {})
    assert running <= set(PLAIN)


def test_core_rule_with_only_a_style_hint_is_not_scored(good_ir, standard_template):
    """'Abstract—' instead of 'Abstract.' is a hint: shown as a suggestion, never costs points."""
    base = run_rules(good_ir, standard_template)
    ir = copy.deepcopy(good_ir)
    ir["front"]["abstract"]["lead_in"] = "Abstract—"
    rep = run_rules(ir, standard_template)
    r = {x["rule_id"]: x for x in rep["rules"]}["F-FRONT-05"]
    assert r["status"] == "fail" and r["tier"] == "advisory"
    assert rep["score"] == base["score"]


def test_rules_owned_by_another_module_never_run(good_ir, template):
    """Duplicates, DOIs and citation links belong to References: Format must not report them a second time."""
    rep = run_rules(good_ir, template)                 # even in strict mode
    st = {r["rule_id"]: r for r in rep["rules"]}
    for rid in template["elsewhere"]:
        if rid in st:
            assert st[rid]["status"] == "disabled" and "References" in st[rid]["reason"]


def test_numbering_names_the_neighbour_and_trusts_sub_sections(good_ir, template):
    """User report (BrushNet): headings 2 and 3 were merged into paragraphs, so "4 Method" was said to be "2"."""
    ir = copy.deepcopy(good_ir)
    ir["sections"][1].update(number="4", text="4 Method")
    ir["sections"][3].update(number="5", text="5 Conclusion")            # 1, 4, 5: true jump (2 known via 2.1, 3 missing)
    msgs = [f["message"] for f in run_rules(ir, template)["findings"] if f["rule_id"] == "F-SEC-03"]
    assert msgs == ["Sau mục 1 là mục 4: thiếu mục 3."]                  # "2.1" exists, so section 2 does

    ir_out = copy.deepcopy(good_ir)
    ir_out["sections"][1].update(number="4", text="4 Method")            # 1, 4, 3: 4 is outlier, 3 stays valid (no cascade)
    msgs_out = [f["message"] for f in run_rules(ir_out, template)["findings"] if f["rule_id"] == "F-SEC-03"]
    assert len(msgs_out) == 1 and "4" in msgs_out[0]

    ir = copy.deepcopy(good_ir)
    del ir["sections"][1]                                                # heading "2" lost, "2.1" still there
    st, _ = statuses(ir, template)
    assert st["F-SEC-03"]["status"] == "pass" and st["F-SEC-04"]["status"] == "pass"


def test_missing_figure_number_is_reported_once(good_ir, template):
    ir = copy.deepcopy(good_ir)
    ir["captions"][0].update(number=2, text="Fig. 2. Caption text.")    # Fig. 1 missing, text still cites Fig. 1
    rep = run_rules(ir, template)
    by = {}
    for f in rep["findings"]:
        by.setdefault(f["rule_id"], []).append(f["message"])
    assert by["F-CAP-03"] == ["Hình đầu tiên mang số 2, đáng lẽ bắt đầu từ 1."]
    assert "F-CAP-10" not in by


def test_anonymous_option_checks_for_author_leaks(good_ir, standard_template):
    """N-FRONT-24 runs only when the uploader ticks "anonymous"; then an author block is an error."""
    st = {r["rule_id"]: r for r in run_rules(good_ir, standard_template)["rules"]}
    assert st["N-FRONT-24"]["status"] == "disabled"
    t = copy.deepcopy(standard_template)
    t["rules"]["N-FRONT-24"] = {"force": True}
    t["rules"]["F-FRONT-04"] = {"enabled": False}
    rep = run_rules(good_ir, t)
    st = {r["rule_id"]: r for r in rep["rules"]}
    assert st["N-FRONT-24"]["status"] == "fail" and st["N-FRONT-24"]["tier"] == "core"
    strict = {r["rule_id"]: r for r in run_rules(good_ir, {**standard_template, "mode": "strict"})["rules"]}
    assert strict["N-FRONT-24"]["status"] == "not_applicable"     # never flags a normal paper, even in strict mode


def test_scanned_page_is_a_banner_not_a_score(good_ir, standard_template):
    base = run_rules(good_ir, standard_template)
    ir = copy.deepcopy(good_ir)
    ir["blocks"] = good_ir["blocks"]
    ir["pages"][1].update(n_words=0, image_cover=1.0)
    rep = run_rules(ir, standard_template)
    assert [w["rule_id"] for w in rep["warnings"]] == ["F-PAGE-08"]
    assert rep["score"] == base["score"]


def test_merged_rules_never_run(good_ir, template):
    st = {r["rule_id"]: r for r in run_rules(good_ir, template)["rules"]}       # strict mode
    for old, new in template["merged"].items():
        if old in st:
            assert st[old]["status"] == "disabled" and st[old]["merged_into"] == new


def test_cm_super_fonts_are_one_serif_typeface(good_ir, template):
    """SFRM/SFTI/SFBX (cm-super, T1) and CMR are all Computer Modern: not "several font families"."""
    ir = copy.deepcopy(good_ir)
    ir["blocks"] = good_ir["blocks"]
    ir["body"]["fonts"] = {"ABC+SFRM1000": 600, "CMR10": 200, "SFTI1000": 100, "SFBX1000": 80, "CMSS10": 20}
    st, _ = statuses(ir, template)
    assert st["F-TYPO-03"]["status"] == "pass", st["F-TYPO-03"]


def test_sets_and_intervals_are_not_decimal_commas(good_ir, template):
    ir = copy.deepcopy(good_ir)
    ir["blocks"] = good_ir["blocks"] + [blk("p2-s", 2, [134.8, 700, 480, 712], "body_text",
                                            "Each bit x is in {0,1} and the score lies in [0,1] or (0,1).")]
    st, _ = statuses(ir, template)
    assert st["N-WRITE-01"]["status"] == "pass", st["N-WRITE-01"]


def test_sequence_outlier_does_not_cascade():
    from paperguard.format_engine.rules._numbering import check_sequence

    def make_items(nums):
        return [{"number": n, "page": 3, "bbox": [134.8, 100 + i * 12, 480, 110 + i * 12], "block": f"b{i}"}
                for i, n in enumerate(nums)]

    # Outlier at start: [25, 2, 3, 4, 5] -> only [25] flagged (expected 1), no cascade on 2..5
    f_start = check_sequence(make_items([25, 2, 3, 4, 5]), "Tài liệu")
    assert len(f_start) == 1
    assert f_start[0].actual == "25" and f_start[0].expected == "1"

    # Outlier in middle: [1, 2, 25, 4, 5] -> only [25] flagged (expected 3), no cascade on 4..5
    f_mid = check_sequence(make_items([1, 2, 25, 4, 5]), "Tài liệu")
    assert len(f_mid) == 1
    assert f_mid[0].actual == "25" and f_mid[0].expected == "3"

    # Genuine missing number: [1, 2, 4, 5] -> 1 gap finding for 3
    f_gap = check_sequence(make_items([1, 2, 4, 5]), "Tài liệu")
    assert len(f_gap) == 1
    assert f_gap[0].expected == "3" and f_gap[0].actual == "4"

    # Duplicate: [1, 2, 2, 3] -> 1 duplicate finding, 3 valid
    f_dup = check_sequence(make_items([1, 2, 2, 3]), "Tài liệu")
    assert len(f_dup) == 1
    assert "trùng" in f_dup[0].message


def test_link_captions_prefers_lncs_side_for_consecutive_figures_and_tables():
    from paperguard.ir.builder import _link_captions

    # Consecutive figures: Fig 1 (y:100..220) -> gap 20 -> Cap 1 (y:240..260) -> gap 8 -> Fig 2 (y:268..388) -> gap 16 -> Cap 2 (y:404..424)
    # Even though Cap 1 is closer to Fig 2 (8pt) than Fig 1 (20pt), figure captions prefer object ABOVE.
    ir_fig = {
        "blocks": [
            blk("c1", 2, [134.8, 240, 480, 260], "caption", "Fig. 1. First figure."),
            blk("c2", 2, [134.8, 404, 480, 424], "caption", "Fig. 2. Second figure."),
        ],
        "objects": [
            {"id": "fig1", "page": 2, "bbox": [134.8, 100, 480, 220], "kind": "figure", "area_frac": 0.1, "caption": None},
            {"id": "fig2", "page": 2, "bbox": [134.8, 268, 480, 388], "kind": "figure", "area_frac": 0.1, "caption": None},
        ],
        "captions": [
            {"id": "c1", "block": "c1", "page": 2, "bbox": [134.8, 240, 480, 260], "kind": "figure"},
            {"id": "c2", "block": "c2", "page": 2, "bbox": [134.8, 404, 480, 424], "kind": "figure"},
        ],
    }
    _link_captions(ir_fig)
    assert ir_fig["captions"][0]["object"] == "fig1" and ir_fig["captions"][0]["object_side"] == "above"
    assert ir_fig["captions"][1]["object"] == "fig2" and ir_fig["captions"][1]["object_side"] == "above"

    # Consecutive tables: Cap 1 -> Table 1 -> gap 8 -> Cap 2 -> gap 20 -> Table 2
    # Even though Cap 2 is closer to Table 1 (8pt) than Table 2 (20pt), table captions prefer object BELOW.
    ir_tab = {
        "blocks": [
            blk("t1", 2, [134.8, 100, 480, 120], "caption", "Table 1. First table."),
            blk("t2", 2, [134.8, 248, 480, 268], "caption", "Table 2. Second table."),
        ],
        "objects": [
            {"id": "tab1", "page": 2, "bbox": [134.8, 130, 480, 240], "kind": "table", "area_frac": 0.1, "caption": None},
            {"id": "tab2", "page": 2, "bbox": [134.8, 288, 480, 398], "kind": "table", "area_frac": 0.1, "caption": None},
        ],
        "captions": [
            {"id": "t1", "block": "t1", "page": 2, "bbox": [134.8, 100, 480, 120], "kind": "table"},
            {"id": "t2", "block": "t2", "page": 2, "bbox": [134.8, 248, 480, 268], "kind": "table"},
        ],
    }
    _link_captions(ir_tab)
    assert ir_tab["captions"][0]["object"] == "tab1" and ir_tab["captions"][0]["object_side"] == "below"
    assert ir_tab["captions"][1]["object"] == "tab2" and ir_tab["captions"][1]["object_side"] == "below"

    # Genuinely misplaced figure caption ABOVE its figure -> falls back to "below" so F-CAP-06 flags it
    ir_bad = {
        "blocks": [blk("c1", 2, [134.8, 100, 480, 120], "caption", "Fig. 1. Misplaced above.")],
        "objects": [{"id": "fig1", "page": 2, "bbox": [134.8, 132, 480, 250], "kind": "figure", "area_frac": 0.1, "caption": None}],
        "captions": [{"id": "c1", "block": "c1", "page": 2, "bbox": [134.8, 100, 480, 120], "kind": "figure"}],
    }
    _link_captions(ir_bad)
    assert ir_bad["captions"][0]["object"] == "fig1" and ir_bad["captions"][0]["object_side"] == "below"


def test_blank_page_flagged_in_core_even_with_stray_page_number(good_ir, standard_template):
    ir = copy.deepcopy(good_ir)
    # Add page 4: completely blank (0 words) and page 5: only a stray page number ("5")
    ir["n_pages"] = 5
    ir["pages"].append({"page": 4, "width": 612.0, "height": 792.0, "rotation": 0, "n_words": 0, "regions": [], "label_counts": {}})
    ir["pages"].append({"page": 5, "width": 612.0, "height": 792.0, "rotation": 0, "n_words": 1, "regions": [], "label_counts": {}})
    ir["blocks"] = list(good_ir["blocks"]) + [blk("p5-h", 5, [290, 40, 310, 50], "ignore", "5")]
    st, rep = statuses(ir, standard_template)
    assert st["N-PAGE-10"]["status"] == "fail"
    assert st["N-PAGE-10"]["severity"] == "warning"
    assert len([f for f in rep["findings"] if f["rule_id"] == "N-PAGE-10"]) == 2


def test_misspelled_abstract_keywords_and_caption_labels_detected(good_ir, standard_template):
    from paperguard.ir.builder import _captions, _front_matter

    # 1. Abstract & Keywords with special chars / typos
    blocks = [
        blk("a1", 1, [150, 120, 460, 200], "abstract_block", "Abtr@ct. " + "word " * 160, size=8.97),
        blk("k1", 1, [150, 210, 460, 222], "keywords_block", "Keyw0rds: alpha · beta · gamma", size=8.97),
    ]
    fm = _front_matter(blocks)
    assert fm["abstract"]["lead_in"] == "Abtr@ct." and fm["abstract"]["lead_typo"] is True
    assert fm["keywords"]["lead_in"] == "Keyw0rds:" and fm["keywords"]["lead_typo"] is True

    blocks_typo2 = [blk("a2", 1, [150, 120, 460, 200], "abstract_block", "abtracct. " + "word " * 160, size=8.97)]
    fm2 = _front_matter(blocks_typo2)
    assert fm2["abstract"]["lead_in"] == "abtracct." and fm2["abstract"]["lead_typo"] is True

    # 2. Captions classified by LayoutNet as "caption" with misspelled/non-LNCS labels
    cap_blocks = [
        blk("c1", 2, [134.8, 240, 480, 260], "caption", "fix 1. Overview of our network.", size=8.97, bold=1.0),
        blk("c2", 2, [134.8, 340, 480, 360], "caption", "Tbl 1. Quantitative results.", size=8.97, bold=1.0),
        blk("c3", 2, [134.8, 440, 480, 460], "caption", "F1g. 2. Ablation study.", size=8.97, bold=1.0),
        blk("c4", 2, [134.8, 500, 480, 520], "caption", "(a) Input image", size=8.97, bold=0.0),  # sub-caption without num -> skip
    ]
    caps = _captions(cap_blocks, {"font_size": 9.96})
    assert [(c["label"], c["kind"], c["number"], c["label_typo"]) for c in caps] == [
        ("fix", "figure", 1, True),
        ("Tbl", "table", 1, True),
        ("F1g.", "figure", 2, True),
    ]

    # Verify F-FRONT-05, F-FRONT-08, and F-CAP-01 all fail in standard mode (core)
    ir = copy.deepcopy(good_ir)
    ir["blocks"] = list(good_ir["blocks"])
    ir["front"]["abstract"] = fm["abstract"]
    ir["front"]["keywords"] = fm["keywords"]
    ir["captions"] = [
        {**caps[0], "object": "o1", "object_side": "above", "object_gap": 8.0, "other_side_gap": None},
        {**caps[1], "object": "o2", "object_side": "below", "object_gap": 8.0, "other_side_gap": None},
    ]
    st, rep = statuses(ir, standard_template)
    f_abs = [f for f in rep["findings"] if f["rule_id"] == "F-FRONT-05"]
    f_kw = [f for f in rep["findings"] if f["rule_id"] == "F-FRONT-08"]
    f_cap = [f for f in rep["findings"] if f["rule_id"] == "F-CAP-01"]
    assert st["F-FRONT-05"]["status"] == "fail" and "Abtr@ct." in f_abs[0]["message"]
    assert st["F-FRONT-08"]["status"] == "fail" and "Keyw0rds:" in f_kw[0]["message"]
    assert st["F-CAP-01"]["status"] == "fail" and len(f_cap) == 2
