"""Đề mục: mục bắt buộc, thứ tự, đánh số, kiểu chữ, viết hoa, độ sâu, đề mục mồ côi."""
import re

from ..core import Evidence, Finding, Outcome, ev, rule
from ._numbering import check_sequence, unreadable_pages
from .front import SMALL_WORDS, is_name_like

UNNUMBERED_OK = {"references", "acknowledgments", "disclosure", "appendix"}
NAMES = {"introduction": "Introduction", "conclusion": "Conclusion", "references": "References",
         "related_work": "Related Work", "method": "Method", "experiments": "Experiments",
         "acknowledgments": "Acknowledgments", "disclosure": "Disclosure of Interests", "appendix": "Appendix",
         "discussion": "Discussion"}


def _numeric(num):
    return num is not None and re.fullmatch(r"\d+(\.\d+)*", num) is not None


def _main(ctx):
    return [s for s in ctx.ir["sections"] if s["numbered"] and _numeric(s["number"])]


def where_missing(ctx, canonical):
    """Where a missing section belongs, so the viewer points there instead of page 1: the Introduction before the
    first heading; the Conclusion just before References (or after the last section); References at the end."""
    secs = ctx.ir["sections"]
    if not secs or canonical == "introduction":
        return ev(secs[0]) if secs else Evidence(1)
    refs = next((s for s in secs if s["canonical"] == "references"), None)
    if canonical == "conclusion" and refs:
        return ev(refs)
    last = max(secs, key=lambda s: s["order"])
    return ev(last) if last["page"] == ctx.ir["n_pages"] else Evidence(ctx.ir["n_pages"])


@rule("F-SEC-01", "sections", "Có đủ các mục bắt buộc",
      "Bài phải có các mục bắt buộc của template (mặc định: Introduction, Conclusion, References).",
      "PaperGuard LNCS template · Springer LNCS guidelines", "error")
def required_sections(ctx):
    req = ctx.p("F-SEC-01").get("required", ["introduction", "conclusion", "references"])
    have = {s["canonical"] for s in ctx.ir["sections"] if s["canonical"]}
    found, out = [], []
    for r in req:
        r = r if isinstance(r, dict) else {"section": r}
        names = [r["section"]] + r.get("alternatives", [])
        hit = next((n for n in names if n in have), None)
        if hit:
            found.append(NAMES.get(hit, hit))
            continue
        alt = f" (hoặc {', '.join(NAMES.get(a, a) for a in r.get('alternatives', []))})" if r.get("alternatives") else ""
        out.append(Finding(f"Thiếu mục “{NAMES.get(r['section'], r['section'])}”{alt}.", [where_missing(ctx, r["section"])],
                           expected=NAMES.get(r["section"], r["section"]), actual="không có", severity=r.get("severity"),
                           suggestion="Nếu mục có nhưng đặt tên khác, thêm từ đồng nghĩa vào template."))
    return Outcome(out, "có: " + ", ".join(found))


@rule("F-SEC-02", "sections", "Thứ tự các mục chuẩn",
      "Introduction là mục đánh số đầu tiên; Conclusion là mục nội dung cuối; References sau mọi mục nội dung.", "Springer LNCS guidelines · cấu trúc bài báo chuẩn", "warning")
def section_order(ctx):
    secs = ctx.ir["sections"]
    main = [s for s in _main(ctx) if s["level"] == 1]
    out = []
    find = lambda c: next((s for s in secs if s["canonical"] == c), None)
    intro, concl, refs = find("introduction"), find("conclusion"), find("references")
    if intro and main and main[0]["id"] != intro["id"]:
        out.append(Finding(f"Mục đầu tiên là “{main[0]['text']}”, không phải Introduction.", [ev(main[0])],
                           expected="1 Introduction", actual=main[0]["text"]))
    if concl and main:
        # a numbered "7 Acknowledgement" or "8 Ethical Statement" after the Conclusion is not content
        after = [s for s in main if s["order"] > concl["order"] and s["canonical"] not in UNNUMBERED_OK]
        if after:
            out.append(Finding(f"Còn mục nội dung “{after[0]['text']}” sau Conclusion.", [ev(after[0])],
                               expected="Conclusion là mục nội dung cuối", actual=after[0]["text"]))
    if refs:
        after = [s for s in main if s["order"] > refs["order"]]
        if after:
            out.append(Finding(f"Mục đánh số “{after[0]['text']}” nằm sau References.", [ev(after[0])],
                               severity="info", suggestion="Phụ lục sau References nên đánh số A, B, …"))
        if concl and concl["order"] > refs["order"]:
            out.append(Finding("Conclusion nằm sau References.", [ev(concl)], expected="trước References"))
    seq = [NAMES.get(s["canonical"], s["title"]) for s in secs if s["level"] == 1][:12]
    return Outcome(out, " → ".join(seq))


@rule("F-SEC-03", "sections", "Đề mục cấp 1 đánh số liên tục",
      "Các mục cấp 1 đánh số 1, 2, 3, … theo thứ tự từ trên xuống: sau mục 2 là mục 3, không nhảy số, không trùng.",
      "llncs.cls \section", "error")
def level1_numbering(ctx):
    secs = _main(ctx)
    l1 = [s for s in secs if s["level"] == 1 and s["number"].isdigit()]
    if not l1:
        return Outcome(na="Không có đề mục đánh số.")
    # a "3.1" heading proves section 3 exists even if its own heading was not detected
    implied = {int(s["number"].split(".")[0]) for s in secs if s["level"] == 2 and s["number"].split(".")[0].isdigit()}
    out = check_sequence(l1, "Mục", number=lambda s: int(s["number"]), known=implied, blind=unreadable_pages(ctx))
    return Outcome(out, " ".join(s["number"] for s in l1))


@rule("F-SEC-04", "sections", "Đề mục cấp 2 đánh số liên tục trong mục cha",
      "Trong mỗi mục, các mục con đánh số x.1, x.2, x.3, … theo thứ tự từ trên xuống và mang đúng số của mục cha.",
      "llncs.cls \subsection", "error")
def level2_numbering(ctx):
    secs = _main(ctx)
    l2 = [s for s in secs if s["level"] == 2]
    if not l2:
        return Outcome(na="Không có đề mục cấp 2.")
    out, groups, parent = [], {}, None
    l1_numbers = {s["number"] for s in secs if s["level"] == 1}
    for s in secs:
        if s["level"] == 1:
            parent = s["number"]
            continue
        if s["level"] != 2:
            continue
        a = s["number"].split(".")[0]
        # "3.4" under section 5 although section 3 has its own heading: placed under the wrong section
        if parent is not None and a != parent and a in l1_numbers and (not a.isdigit() or not parent.isdigit()
                                                                        or int(a) < int(parent)):
            out.append(Finding(f"Mục con “{s['text']}” nằm trong mục {parent} nhưng mang số của mục {a}.", [ev(s)],
                               expected=f"{parent}.x", actual=s["number"]))
            continue
        groups.setdefault(a, []).append(s)
    for a, kids in groups.items():
        out += check_sequence(kids, "Mục con", number=lambda s: int(s["number"].split(".")[1]),
                              fmt=lambda n, a=a: f"{a}.{n}", blind=unreadable_pages(ctx))
    return Outcome(out, f"{len(l2)} mục cấp 2")


@rule("F-SEC-05", "sections", "Định dạng số đề mục",
      "LNCS in số đề mục không có dấu chấm cuối: “1 Introduction”, “2.1 Data” (không phải “1. Introduction”).",
      "llncs.cls \\thesection", "warning")
def number_format(ctx):
    bad = [s for s in ctx.ir["sections"] if s["numbered"] and s["number_dot"]]
    if not bad:
        return Outcome(measured="không có dấu chấm sau số")
    return Outcome([Finding(f"Đề mục “{s['text']}” có dấu chấm sau số.", [ev(s)], expected=f"{s['number']} {s['title']}",
                            actual=s["text"]) for s in bad[:10]], f"{len(bad)} đề mục có dấu chấm")


@rule("F-SEC-06", "sections", "Chỉ References, Acknowledgments, Appendix được không đánh số",
      "Mọi mục nội dung khác phải đánh số; mục không số chỉ dành cho References, Acknowledgments, "
      "Disclosure of Interests và Appendix.", "llncs.cls \\section* usage", "warning")
def unnumbered(ctx):
    bad = [s for s in ctx.ir["sections"] if not s["numbered"] and s["canonical"] not in UNNUMBERED_OK
           and s["level"] == 1]
    if not bad:
        return Outcome(measured="mục không số đều hợp lệ")
    return Outcome([Finding(f"Mục “{s['text']}” không được đánh số.", [ev(s)], expected="có số",
                            confidence=0.8) for s in bad[:10]], f"{len(bad)} mục không số")


@rule("F-SEC-07", "sections", "Kiểu chữ đề mục",
      "Đề mục cấp 1: 12 pt đậm; cấp 2: 10 pt đậm.", "llncs.cls \\section (\\large\\bfseries), \\subsection (\\bfseries)",
      "warning")
def heading_style(ctx):
    p = ctx.p("F-SEC-07")
    sizes = {1: p.get("level1_pt", 12), 2: p.get("level2_pt", 10)}
    tol = p.get("tolerance_pt", 0.6)
    out = []
    for s in ctx.ir["sections"]:
        if s["level"] not in sizes or not s["numbered"]:
            continue
        if abs(s["font_size"] - sizes[s["level"]]) > tol:
            out.append(Finding(f"Đề mục cấp {s['level']} “{s['text'][:60]}” cỡ {s['font_size']:.1f} pt.", [ev(s)],
                               expected=f"{sizes[s['level']]} pt", actual=f"{s['font_size']:.1f} pt"))
        elif s["style_known"] and s["bold"] < 0.5:
            out.append(Finding(f"Đề mục “{s['text'][:60]}” không in đậm.", [ev(s)], expected="đậm", actual="thường",
                               confidence=0.85))
    return Outcome(out[:15], f"{sum(1 for s in ctx.ir['sections'] if s['numbered'])} đề mục đã kiểm tra")


@rule("F-SEC-08", "sections", "Đề mục viết hoa kiểu Title Case",
      "Đề mục cấp 1 và 2 viết hoa chữ cái đầu mọi từ chính (trừ mạo từ, giới từ, liên từ ngắn).",
      "Springer LNCS Author Guidelines (capitalization of headings)", "info")
def heading_case(ctx):
    bad = []
    for s in ctx.ir["sections"]:
        if s["level"] not in (1, 2):
            continue
        words = re.findall(r"[A-Za-z][A-Za-z'’-]*", s["title"])
        low = [w for i, w in enumerate(words) if i > 0 and w[0].islower() and w.lower() not in SMALL_WORDS and len(w) > 3
               and not is_name_like(w)]
        if low:
            bad.append((s, low))
    if not bad:
        return Outcome(measured="đúng Title Case")
    return Outcome([Finding(f"“{s['text'][:60]}”: chưa viết hoa {', '.join(low[:4])}.", [ev(s)], expected="Title Case")
                    for s, low in bad[:12]], f"{len(bad)} đề mục chưa Title Case")


@rule("F-SEC-09", "sections", "Tối đa 2 cấp đánh số",
      "llncs.cls chỉ đánh số đến cấp 2 (secnumdepth = 2); cấp 3, 4 là đề mục chạy (run-in) không số.",
      "llncs.cls \\subsubsection, \\paragraph", "warning")
def depth(ctx):
    deep = [s for s in ctx.ir["sections"] if s["numbered"] and s["level"] and s["level"] >= 3]
    if not deep:
        return Outcome(measured="không có đề mục đánh số cấp 3")
    return Outcome([Finding(f"Đề mục “{s['text'][:60]}” đánh số cấp {s['level']}.", [ev(s)], expected="≤ 2 cấp",
                            actual=s["number"]) for s in deep[:10]], f"{len(deep)} đề mục cấp ≥ 3")


@rule("F-SEC-10", "sections", "Không có đề mục mồ côi cuối trang",
      "Đề mục không được nằm cuối trang mà nội dung của nó bắt đầu ở trang sau.", "Quy tắc dàn trang (orphan heading)",
      "warning")
def orphan_heading(ctx):
    out = []
    by_page = {}
    for b in ctx.ir["blocks"]:
        if b.label != "ignore":
            by_page.setdefault(b.page, []).append(b)
    for s in ctx.ir["sections"]:
        if s.get("recovered"):
            continue                       # recovered from its paragraph block: the text under it is on the same page
        bs = by_page.get(s["page"], [])
        below = [b for b in bs if b.bbox[1] > s["bbox"][3] - 1 and b.id != s["block"]]
        if not below and s["page"] < ctx.ir["n_pages"]:
            out.append(Finding(f"Đề mục “{s['text'][:60]}” nằm cuối trang {s['page']}, nội dung sang trang sau.",
                               [ev(s)], suggestion="Dời đề mục sang trang sau (\\needspace hoặc \\newpage)."))
    return Outcome(out[:10], f"{len(out)} đề mục mồ côi")


CONCLUSION_RE = re.compile(r"conclu|summary|closing remarks|final remarks|outlook", re.I)
RELATED_RE = re.compile(r"related\s+work|background|literature|prior\s+work|preliminar|state of the art", re.I)
DISCLOSURE_RE = re.compile(r"^\s*(?:\d+(?:\.\d+)*\s+)?(disclosure of interests?|competing interests?|conflicts? of interests?|"
                           r"declaration of (?:competing )?interests?)\b", re.I)


@rule("N-SEC-11", "sections", "Có mục Related Work",
      "Bài nên có phần tổng quan công trình liên quan (Related Work, Background, Preliminaries…) để đặt đóng góp vào bối cảnh.",
      "Cấu trúc bài báo khoa học chuẩn", "info")
def related_work(ctx):
    hit = next((s for s in ctx.ir["sections"] if s["level"] in (1, 2) and RELATED_RE.search(s["title"])), None)
    if hit:
        return Outcome(measured=f"“{hit['text']}” trang {hit['page']}")
    return Outcome([Finding("Không thấy mục Related Work hoặc Background.", [Evidence(1)], expected="có mục Related Work",
                            actual="không có", confidence=0.8)])


@rule("N-SEC-12", "sections", "Có mục Conclusion",
      "Bài phải kết thúc phần nội dung bằng mục kết luận (Conclusion, Summary, Concluding Remarks, hoặc mục Discussion "
      "đứng cuối).",
      "Springer LNCS guidelines · cấu trúc bài báo chuẩn", "error")
def has_conclusion(ctx):
    secs = ctx.ir["sections"]
    if not secs:
        return Outcome(na="Không đọc được đề mục của bài.")
    hit = next((s for s in secs if s["level"] == 1 and (s["canonical"] == "conclusion" or CONCLUSION_RE.search(s["title"]))),
               None)
    if hit:
        return Outcome(measured=f"“{hit['text']}” trang {hit['page']}")
    # a closing "Discussion" section plays the same role (13 of the 80 published test papers end that way)
    content = [s for s in secs if s["level"] == 1 and s["canonical"] not in UNNUMBERED_OK]
    if content and re.match(r"(general\s+)?discussions?\b", content[-1]["title"], re.I):
        return Outcome(measured=f"kết thúc bằng “{content[-1]['text']}”")
    return Outcome([Finding("Thiếu mục kết luận (Conclusion).", [where_missing(ctx, "conclusion")], expected="Conclusion",
                            actual="không có",
                            suggestion="Nếu kết luận nằm trong mục khác (ví dụ “Discussion”), tách thành mục Conclusion riêng.")])


@rule("N-SEC-13", "sections", "Acknowledgments đặt trước References",
      "Lời cảm ơn (Acknowledgments) là mục không số, đặt sau Conclusion và trước References.",
      "llncs.cls · Springer LNCS Author Guidelines", "info")
def ack_position(ctx):
    find = lambda c: next((s for s in ctx.ir["sections"] if s["canonical"] == c), None)
    ack, refs = find("acknowledgments"), find("references")
    if not ack:
        return Outcome(na="Bài không có mục Acknowledgments.")
    if not refs or ack["order"] < refs["order"]:
        return Outcome(measured=f"Acknowledgments trang {ack['page']}")
    return Outcome([Finding("Acknowledgments nằm sau References.", [ev(ack)], expected="trước References",
                            actual="sau References")])


@rule("N-SEC-14", "sections", "Có Disclosure of Interests",
      "Từ 2023 Springer yêu cầu bài LNCS có đoạn “Disclosure of Interests” (khai báo xung đột lợi ích) trước References.",
      "Springer LNCS Author Guidelines (Disclosure of Interests)", "info")
def disclosure(ctx):
    hit = next((s for s in ctx.ir["sections"] if s["canonical"] == "disclosure"), None) or \
        next((b for b in ctx.blocks() if b.label != "references_block" and DISCLOSURE_RE.match(b.text)), None)
    if hit:
        page = hit["page"] if isinstance(hit, dict) else hit.page
        return Outcome(measured=f"có, trang {page}")
    return Outcome([Finding("Không thấy đoạn “Disclosure of Interests”.", [Evidence(ctx.ir["n_pages"])],
                            expected="có Disclosure of Interests", actual="không có", confidence=0.85,
                            suggestion="Thêm \begin{credits}…\subsubsection*{\discintname} … \end{credits} trước References.")])


@rule("N-SEC-16", "sections", "Không có đề mục rỗng",
      "Mỗi đề mục phải có nội dung bên dưới trước đề mục cùng cấp hoặc cấp cao hơn tiếp theo.",
      "Cấu trúc bài báo chuẩn", "info")
def empty_heading(ctx):
    secs = sorted(ctx.ir["sections"], key=lambda s: s["order"])
    content = sorted(b.order for b in ctx.ir["blocks"] if b.label not in ("ignore", "section_heading"))
    import bisect
    out = []
    for s, nxt in zip(secs, secs[1:]):
        if s["canonical"] == "references" or nxt["level"] > s["level"]:
            continue                                     # "3 Method" followed by "3.1 …" is normal
        i = bisect.bisect_right(content, s["order"])
        # a recovered heading lives inside its paragraph block, which then counts as content
        has = i < len(content) and content[i] < nxt["order"] or s.get("recovered")
        if not has:
            out.append(Finding(f"Đề mục “{s['text'][:60]}” không có nội dung, ngay sau là “{nxt['text'][:40]}”.", [ev(s)],
                               confidence=0.75))
    return Outcome(out[:10], f"{len(out)} đề mục rỗng")


def _run_in(ctx, s):
    """Text continues on the heading's line, right of it (in a block of its own, or in the paragraph block that
    swallowed the heading line): the heading runs into its paragraph."""
    x0, y0, x1, y1 = s["bbox"]
    mid = (y0 + y1) / 2
    return any(b.page == s["page"] and b.id != s["block"] and b.bbox[1] - 1 <= mid <= b.bbox[3] + 1
               and b.bbox[2] > x1 + 5 for b in ctx.ir["blocks"])


@rule("N-SEC-17", "sections", "Đề mục không kết thúc bằng dấu chấm",
      "Đề mục cấp 1 và 2 của LNCS không có dấu chấm cuối (chỉ đề mục chạy cấp 3, 4 mới kết thúc bằng dấu chấm).",
      "llncs.cls \section, \subsection", "info")
def heading_period(ctx):
    bad = [s for s in ctx.ir["sections"] if s["numbered"] and s["level"] in (1, 2)
           and s["title"].endswith(".") and not re.search(r"\b(?:al|etc|vs|e\.g|i\.e)\.$", s["title"])]
    # an unnumbered section-level heading on a line of its own ("Acknowledgements." above its paragraph); a run-in
    # heading with its text on the same line ("Acknowledgments. This work was…", llncs credits) keeps its period
    bad += [s for s in ctx.ir["sections"] if not s["numbered"] and s["level"] == 1 and s["text"].endswith(".")
            and not _run_in(ctx, s)]
    bad.sort(key=lambda s: s["order"])
    if not bad:
        return Outcome(measured="không đề mục nào có dấu chấm cuối")
    return Outcome([Finding(f"Đề mục “{s['text'][:60]}” kết thúc bằng dấu chấm.", [ev(s)], expected=s["text"].rstrip("."),
                            actual=s["text"]) for s in bad[:10]], f"{len(bad)} đề mục có dấu chấm cuối")
