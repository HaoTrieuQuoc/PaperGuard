"""Hình & bảng: nhãn caption, đánh số, vị trí caption, cỡ chữ, nhắc tới trong bài, hình/bảng thiếu caption."""
import re

from ..core import Evidence, Finding, Outcome, ev, rule
from ._numbering import check_sequence, unreadable_pages

KIND_VI = {"figure": "Hình", "table": "Bảng"}
LNCS_LABEL = {"figure": "Fig.", "table": "Table"}
ODD_SEPARATORS = ("?", ";", "!")


def _caps(ctx, kind=None):
    return [c for c in ctx.ir["captions"] if c["kind"] in ("figure", "table") and (kind is None or c["kind"] == kind)]


@rule("F-CAP-01", "captions", "Nhãn caption đúng kiểu LNCS",
      "Caption hình bắt đầu bằng “Fig. N”, caption bảng bằng “Table N” (không dùng “Figure”, “Tab.”, chữ in hoa).",
      "llncs.cls \\figurename = Fig., \\tablename = Table", "warning")
def caption_label(ctx):
    caps = _caps(ctx)
    if not caps:
        return Outcome(na="Bài không có caption hình/bảng.")
    bad = [c for c in caps if c["label"] != LNCS_LABEL[c["kind"]]]
    if not bad:
        return Outcome(measured=f"{len(caps)} caption đúng nhãn")
    return Outcome([Finding(
        (f"Nhãn caption bị viết sai chính tả/ký tự đặc biệt: “{c['label']}” trong “{c['text'][:50]}”."
         if c.get("label_typo") else f"Caption “{c['text'][:50]}” dùng nhãn “{c['label']}”."),
        [ev(c)], expected=LNCS_LABEL[c["kind"]], actual=c["label"],
    ) for c in bad[:12]], f"{len(bad)}/{len(caps)} caption sai nhãn")


@rule("F-CAP-02", "captions", "Dấu sau số caption",
      "llncs.cls in “Fig. 1.” và “Table 1.” (dấu chấm sau số); dấu hai chấm là kiểu của template khác.",
      "llncs.cls caption format", "info")
def caption_separator(ctx):
    caps = _caps(ctx)
    if not caps:
        return Outcome(na="Bài không có caption hình/bảng.")
    allowed = ctx.p("F-CAP-02").get("allowed", ["."])
    bad = [c for c in caps if c["separator"] not in allowed]
    seps = sorted({c["separator"] or "không có" for c in caps})
    if not bad:
        return Outcome(measured="dấu: " + ", ".join(seps))
    expected = " hoặc ".join(f"“{a}”" for a in allowed)
    # "?", ";" or "!" after the number is no template's style: a slip, reported caption by caption. A colon or no
    # separator is another template's style, usually used throughout the paper: one grouped finding.
    odd = [c for c in bad if c["separator"] in ODD_SEPARATORS]
    style = [c for c in bad if c["separator"] not in ODD_SEPARATORS]
    out = [Finding(f"Caption “{c['text'][:40]}” dùng dấu “{c['separator']}” sau số.", [ev(c)],
                   expected=expected, actual=c["separator"]) for c in odd[:10]]
    if style:
        out.append(Finding(f"{len(style)} caption dùng dấu “{style[0]['separator'] or 'không có'}” sau số "
                           f"(ví dụ “{style[0]['text'][:40]}”).", [ev(c) for c in style[:5]],
                           expected=expected, actual=style[0]["separator"] or "không có"))
    return Outcome(out, "dấu: " + ", ".join(seps))


def _numbering(ctx, kind):
    # page by page; on one page by number, since two tables side by side have no top-to-bottom order
    caps = sorted(_caps(ctx, kind), key=lambda c: (c["page"], c["number"] if isinstance(c["number"], int) else 0))
    nums = [c for c in caps if isinstance(c["number"], int)]
    if not nums:
        return Outcome(na=f"Bài không có {KIND_VI[kind].lower()} đánh số.")
    return Outcome(check_sequence(nums, KIND_VI[kind], blind=unreadable_pages(ctx)), " ".join(str(c["number"]) for c in nums))


def _numbering_gaps(ctx):
    """(kind, number) skipped by the numbering (1, 2, 4 -> 3): already reported by F-CAP-03/04."""
    gaps = set()
    for kind in ("figure", "table"):
        nums = {c["number"] for c in _caps(ctx, kind) if isinstance(c["number"], int)}
        gaps |= {(kind, n) for n in range(1, max(nums, default=0)) if n not in nums}
    return gaps


@rule("F-CAP-03", "captions", "Hình đánh số liên tục", "Hình đánh số 1, 2, 3, … theo thứ tự từ trên xuống: sau Hình 2 là Hình 3, không nhảy số, không trùng.",
      "llncs.cls figure counter", "error")
def figure_numbering(ctx):
    return _numbering(ctx, "figure")


@rule("F-CAP-04", "captions", "Bảng đánh số liên tục", "Bảng đánh số 1, 2, 3, … theo thứ tự từ trên xuống: sau Bảng 2 là Bảng 3, không nhảy số, không trùng.",
      "llncs.cls table counter", "error")
def table_numbering(ctx):
    return _numbering(ctx, "table")


def _position(ctx, kind, want):
    caps = _caps(ctx, kind)
    if not caps:
        return Outcome(na=f"Bài không có caption {KIND_VI[kind].lower()}.")
    checked, out = 0, []
    margin = ctx.p("F-CAP-05" if kind == "table" else "F-CAP-06").get("ambiguity_ratio", 1.5)
    for c in caps:
        if c["object_side"] is None:
            continue
        checked += 1
        if c["object_side"] == want:
            continue
        # wrong side: only report when the other side has no object, or a clearly farther one
        if c["other_side_gap"] is not None and c["other_side_gap"] <= margin * max(c["object_gap"], 4):
            continue
        obj = next((o for o in ctx.ir["objects"] if o["id"] == c["object"]), None)
        # want = side the object should be on, seen from the caption; the caption is then on the opposite side
        should = "trên" if want == "below" else "dưới"
        where = "dưới" if want == "below" else "trên"
        out.append(Finding(f"Caption “{c['text'][:50]}” nằm {where} {KIND_VI[kind].lower()} "
                           f"(LNCS: caption {KIND_VI[kind].lower()} ở {should}).",
                           [ev(c)] + ([Evidence(obj["page"], obj["bbox"], None, obj["id"])] if obj else []),
                           expected=f"caption ở {should}", actual=f"caption ở {where}", confidence=0.85))
    if not checked:
        return Outcome(na=f"Không xác định được vị trí {KIND_VI[kind].lower()} so với caption.")
    return Outcome(out, f"đã đối chiếu {checked}/{len(caps)} caption")


@rule("F-CAP-05", "captions", "Caption bảng nằm trên bảng", "LNCS: caption của bảng đặt phía trên bảng.",
      "Springer LNCS Author Guidelines (table captions above tables)", "warning")
def table_caption_above(ctx):
    # object_side is where the object is relative to the caption: a caption above its table sees the table below
    return _position(ctx, "table", "below")


@rule("F-CAP-06", "captions", "Caption hình nằm dưới hình", "LNCS: caption của hình đặt phía dưới hình.",
      "Springer LNCS Author Guidelines (figure captions below figures)", "warning")
def figure_caption_below(ctx):
    return _position(ctx, "figure", "above")


@rule("F-CAP-07", "captions", "Caption cỡ chữ 9 pt", "Caption LNCS in cỡ \\small = 9 pt.", "llncs.cls caption \\small",
      "warning")
def caption_size(ctx):
    caps = _caps(ctx)
    if not caps:
        return Outcome(na="Bài không có caption.")
    p = ctx.p("F-CAP-07")
    target, tol = p.get("size_pt", 9), p.get("tolerance_pt", 0.5)
    bad = [c for c in caps if abs(c["font_size"] - target) > tol]
    if not bad:
        return Outcome(measured=f"{len(caps)} caption đúng {target} pt")
    return Outcome([Finding(f"Caption “{c['text'][:50]}” cỡ {c['font_size']:.1f} pt.", [ev(c)], expected=f"{target} pt",
                            actual=f"{c['font_size']:.1f} pt") for c in bad[:10]], f"{len(bad)}/{len(caps)} caption sai cỡ")


@rule("F-CAP-08", "captions", "Nhãn caption in đậm", "llncs.cls in đậm phần “Fig. 1.” / “Table 1.” của caption.",
      "llncs.cls caption label \\bfseries", "info")
def caption_bold(ctx):
    caps = [c for c in _caps(ctx) if c["style_known"]]
    if not caps:
        return Outcome(na="Không có caption, hoặc font caption là Type 3 nên không đọc được kiểu đậm.")
    bad = [c for c in caps if not c["label_bold"]]
    if not bad:
        return Outcome(measured="nhãn caption in đậm")
    return Outcome([Finding(f"{len(bad)} caption có nhãn không in đậm (ví dụ “{bad[0]['text'][:40]}”).",
                            [ev(c) for c in bad[:5]], expected="đậm", actual="thường", confidence=0.8)],
                   f"{len(bad)}/{len(caps)} nhãn không đậm")


@rule("F-CAP-09", "captions", "Mọi hình/bảng được nhắc tới trong bài",
      "Mỗi hình và bảng phải được tham chiếu trong thân bài (Fig. N / Table N).", "Springer LNCS Author Guidelines",
      "warning")
def all_referenced(ctx):
    caps = [c for c in _caps(ctx) if isinstance(c["number"], int)]
    if not caps:
        return Outcome(na="Bài không có hình/bảng đánh số.")
    mentioned = {(m["kind"], m["number"]) for m in ctx.ir["mentions"] if not m["in_caption"]}
    bad = [c for c in caps if (c["kind"], c["number"]) not in mentioned]
    if not bad:
        return Outcome(measured=f"{len(caps)}/{len(caps)} hình/bảng được nhắc tới")
    return Outcome([Finding(f"{KIND_VI[c['kind']]} {c['number']} không được nhắc tới trong thân bài.", [ev(c)],
                            expected=f"có “{LNCS_LABEL[c['kind']]} {c['number']}” trong văn bản", actual="không có",
                            confidence=0.9) for c in bad], f"{len(caps) - len(bad)}/{len(caps)} được nhắc tới")


@rule("F-CAP-10", "captions", "Không nhắc tới hình/bảng không tồn tại",
      "Mọi tham chiếu “Fig. N” / “Table N” phải trỏ tới một hình/bảng có thật (trừ khi trỏ sang bài khác hoặc phụ lục).",
      "Tính nhất quán tham chiếu chéo", "warning")
def dangling_mentions(ctx):
    have = {(c["kind"], c["number"]) for c in _caps(ctx)} | _numbering_gaps(ctx)
    kinds = {c["kind"] for c in _caps(ctx)}
    bad, seen = [], set()
    for m in ctx.ir["mentions"]:
        if m["kind"] not in ("figure", "table") or (m["kind"], m["number"]) in have or m.get("external"):
            continue
        top = max((n for k, n in have if k == m["kind"] and isinstance(n, int)), default=0)
        listed = [int(n) for n in re.findall(r"\d+", m["text"])]
        if m["number"] > top + 1 and len(listed) > 1 and listed[0] != m["number"]:
            continue                         # "Figures 2a and 2b , 95": the trailing 95 is a page or citation, not a figure
        if m["kind"] not in kinds and not ctx.p("F-CAP-10").get("report_when_none", True):
            continue
        key = (m["kind"], m["number"])
        if key not in seen:
            seen.add(key)
            bad.append(m)
    mentions = sum(1 for m in ctx.ir["mentions"] if m["kind"] in ("figure", "table"))
    if not bad:
        return Outcome(measured=f"{mentions} tham chiếu hợp lệ")
    return Outcome([Finding(f"Văn bản nhắc tới “{m['text']}” nhưng không có {KIND_VI[m['kind']].lower()} {m['number']}.",
                            [ev(m, m["text"])], expected="hình/bảng tồn tại", actual=f"{m['kind']} {m['number']}",
                            confidence=0.85) for m in bad[:12]], f"{len(bad)} tham chiếu treo")


@rule("F-CAP-11", "captions", "Hình/bảng đặt sau lần nhắc đầu tiên",
      "Hình/bảng nên xuất hiện cùng trang hoặc sau trang nhắc tới nó lần đầu.", "Quy tắc dàn trang LaTeX float", "info")
def placed_after_mention(ctx):
    caps = [c for c in _caps(ctx) if isinstance(c["number"], int)]
    first = {}
    for m in ctx.ir["mentions"]:
        if not m["in_caption"]:
            k = (m["kind"], m["number"])
            if k not in first or m["page"] < first[k]:
                first[k] = m["page"]
    checked = [c for c in caps if (c["kind"], c["number"]) in first]
    if not checked:
        return Outcome(na="Không có cặp hình/bảng – tham chiếu để so.")
    # template options. slack_pages: a float may sit that many pages before its first mention (LaTeX moves floats to
    # the top of a page). page1: a figure on page 1 cited later is often a deliberate teaser figure (9 of 80 published
    # ECCV/LNCS test papers): "hint" reports it as a suggestion, "error" as a required fix, "allow" not at all.
    p = ctx.p("F-CAP-11")
    slack, page1 = int(p.get("slack_pages", 1)), p.get("page1", "hint")
    out = []
    for c in checked:
        at = first[(c["kind"], c["number"])]
        if c["page"] == 1 and c["kind"] == "figure":        # page 1: no slack, the question is only how to report it
            if page1 != "allow" and at > 1:
                out.append(Finding(f"Hình {c['number']} ở trang 1 nhưng được nhắc lần đầu ở trang {at}." + (
                    " Nếu đây không phải hình minh hoạ đầu bài, nên đặt hình sau đoạn nhắc tới nó." if page1 == "hint"
                    else ""), [ev(c)], severity="info" if page1 == "hint" else None,
                    expected=f"trang ≥ {at}", actual="trang 1"))
        elif c["page"] < at - slack:
            out.append(Finding(f"{KIND_VI[c['kind']]} {c['number']} ở trang {c['page']} nhưng được nhắc lần đầu ở trang "
                               f"{at}.", [ev(c)], expected=f"trang ≥ {at - slack}", actual=f"trang {c['page']}"))
    if not out:
        return Outcome(measured=f"{len(checked)} hình/bảng đặt đúng chỗ")
    return Outcome(out[:10], f"{len(out)} hình/bảng đứng trước lần nhắc")


BOXED_RE = re.compile(r"^\W*(?:Algorithm|Procedure|Listing|Problem|Definition|Theorem|Lemma|Example|Input)\b|"
                      r"\bAlgorithm\s+\d", re.I)


# pseudocode read from the box itself: assignment arrows, or several control-flow keywords of an algorithm body
PSEUDO_ARROW_RE = re.compile(r"←|<-|:=")
PSEUDO_KW_RE = re.compile(r"\b(?:for(?:each)?\b[^.;]{0,80}?\bdo|while\b[^.;]{0,80}?\bdo|if\b[^.;]{0,80}?\bthen|"
                          r"end\s+(?:for|if|while)|Require:|Ensure:)(?=\W|$)")


def _text_inside(ctx, o, above=14):
    """Text of the blocks whose centre lies inside the object's box (or up to `above` pt over it), top to bottom."""
    x0, y0, x1, y1 = o["bbox"]
    inside = [b for b in ctx.ir["blocks"] if b.page == o["page"] and x0 - 2 <= (b.bbox[0] + b.bbox[2]) / 2 <= x1 + 2
              and y0 - above <= (b.bbox[1] + b.bbox[3]) / 2 <= y1 + 2]
    return " ".join(b.text for b in sorted(inside, key=lambda b: (b.bbox[1], b.bbox[0])))


def _is_boxed_text(ctx, o):
    """A framed algorithm, definition or problem statement. The detected box often holds only the body of an
    algorithm, with its "Algorithm 1" title and Input/Output lines just above it."""
    if BOXED_RE.search(_text_inside(ctx, o)):
        return True
    text = _text_inside(ctx, o, above=60)
    if re.search(r"\bAlgorithm\s+\d|(?:^|\s)(?:Input|Require):", text):
        return True
    kw = len(PSEUDO_KW_RE.findall(text))
    return kw >= 2 or kw >= 1 and bool(PSEUDO_ARROW_RE.search(text))


@rule("F-CAP-12", "captions", "Hình/bảng phải có caption",
      "Mỗi hình hoặc bảng phải có caption đánh số.", "Springer LNCS Author Guidelines", "warning")
def uncaptioned(ctx):
    p = ctx.p("F-CAP-12")
    min_area = p.get("min_area_frac", 0.03)
    objs = [o for o in ctx.ir["objects"] if o["area_frac"] >= min_area]
    if not objs:
        return Outcome(na="Không phát hiện vùng hình/bảng đủ lớn.")
    caption_pages = {}
    for c in ctx.ir["captions"]:
        caption_pages.setdefault(c["page"], []).append(c)
    bad = []
    for o in objs:
        if o["caption"]:
            continue
        # a sub-figure, a panel or an algorithm box shares the caption of its page; a table running on from the previous
        # page carries no caption of its own. Only an object on a page with no caption at all, and not continuing one
        # from the page before, is uncaptioned.
        # a caption of the other kind already tied to its own object (a chart's "Fig. 2" next to a bare table) is not it
        page_caps = [c for c in caption_pages.get(o["page"], []) if c["kind"] == o["kind"] or not c.get("object")]
        if page_caps or (o["kind"] == "table" and any(
                c["kind"] == "table" for c in caption_pages.get(o["page"] - 1, []))):
            continue
        if _is_boxed_text(ctx, o):
            continue                         # a framed algorithm, definition or problem statement is not a figure
        bad.append(o)
    if not bad:
        return Outcome(measured=f"{len(objs)} vùng hình/bảng đều có caption")
    return Outcome([Finding(f"Trang {o['page']}: vùng {('bảng' if o['kind'] == 'table' else 'hình')} chiếm "
                            f"{o['area_frac']:.0%} trang không có caption gần đó.",
                            [Evidence(o["page"], o["bbox"], None, o["id"])], confidence=0.6)
                    for o in bad[:10]], f"{len(bad)} vùng không có caption")


@rule("N-CAP-13", "captions", "Chú thích không quá dài",
      "Caption nên ngắn gọn (dưới ~80 từ); phần giải thích dài nên đưa vào thân bài.", "Springer LNCS Author Guidelines",
      "info")
def caption_length(ctx):
    caps = _caps(ctx)
    if not caps:
        return Outcome(na="Bài không có caption hình/bảng.")
    limit = ctx.p("N-CAP-13").get("max_words", 80)
    bad = [c for c in caps if len(c["text"].split()) > limit]
    if not bad:
        return Outcome(measured=f"caption dài nhất {max(len(c['text'].split()) for c in caps)} từ")
    return Outcome([Finding(f"Caption {KIND_VI[c['kind']].lower()} {c['number']} dài {len(c['text'].split())} từ.", [ev(c)],
                            expected=f"≤ {limit} từ", actual=f"{len(c['text'].split())} từ") for c in bad[:8]],
                   f"{len(bad)} caption quá dài")


FIG_AT_START_RE = re.compile(r"(?:^|[.!?]\s+)(Fig\.\s*\d+)")


@rule("N-CAP-14", "captions", "“Figure” ở đầu câu",
      "LNCS viết tắt “Fig. 1” giữa câu, nhưng câu mở đầu bằng hình thì viết đủ “Figure 1”.",
      "Springer LNCS Author Guidelines (abbreviation of Figure)", "info")
def figure_word(ctx):
    # "Figure 3" mid-sentence is common in published LNCS papers (21 of 80), so only the sentence start is checked
    start = [(b, m.group(1)) for b in ctx.blocks("body_text") for m in FIG_AT_START_RE.finditer(b.text)]
    if not start:
        return Outcome(measured="không có câu mở đầu bằng “Fig.”")
    return Outcome([Finding(f"{len(start)} câu mở đầu bằng “{start[0][1]}”; đầu câu viết đủ “Figure”.",
                            [ev(b, t) for b, t in start[:3]], expected="Figure 1 …", actual=start[0][1])],
                   f"{len(start)} câu mở đầu bằng Fig.")
