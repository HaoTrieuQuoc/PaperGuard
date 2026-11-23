"""Kiểu chữ & font: cỡ thân bài 10 pt, font thống nhất có chân, font nhúng, không Type 3, chữ trong hình."""
from ...layout.features import MATH_RE, MONO_RE, SANS_RE
from ...ir.builder import font_family
from ..core import Evidence, Finding, Outcome, ev, rule

import re

# pseudo-code listings are set smaller on purpose and are not body paragraphs
# llncs sets the credits/acknowledgment block in \small on purpose
SMALL_OK_RE = re.compile(r"^(Acknowledg|Funding|Disclosure|Data [Aa]vailability|Ethic|Competing)")
ALGO_RE = re.compile(r"^(Algorithm|Input:|Output:|Require:|Ensure:|Procedure|Function)|▷|(^|\s)\d{1,2}:\s", re.M)


@rule("F-TYPO-01", "typography", "Thân bài cỡ chữ 10 pt", "Thân bài LNCS là 10 pt (llncs.cls chỉ hỗ trợ 10 pt).",
      "llncs.cls 10pt", "error")
def body_size(ctx):
    s = ctx.ir["body"].get("font_size")
    if not s:
        return Outcome(na="Không có thân bài.")
    p = ctx.p("F-TYPO-01")
    target, tol = p.get("size_pt", 10), p.get("tolerance_pt", 0.4)
    if abs(s - target) <= tol:
        return Outcome(measured=f"{s:.2f} pt")
    b = next(iter(ctx.blocks("body_text")))
    return Outcome([Finding(f"Thân bài cỡ {s:.1f} pt, chuẩn LNCS là {target} pt.", [ev(b)], expected=f"{target} pt",
                            actual=f"{s:.1f} pt")], f"{s:.2f} pt")


@rule("F-TYPO-02", "typography", "Không thu nhỏ chữ thân bài cục bộ",
      "Mọi đoạn thân bài phải cùng cỡ chữ; đoạn nhỏ hơn (\\small, \\footnotesize) thường là để ép trang.",
      "llncs.cls 10pt · Springer guidelines (do not alter font sizes)", "warning")
def body_size_uniform(ctx):
    s = ctx.ir["body"].get("font_size")
    if not s:
        return Outcome(na="Không có thân bài.")
    tol = ctx.p("F-TYPO-02").get("tolerance_pt", 0.6)
    bad = [b for b in ctx.blocks("body_text") if len(b.word_ids) >= 25 and abs(b.size - s) > tol
           and not ALGO_RE.search(b.text) and not SMALL_OK_RE.match(b.text)]
    if not bad:
        return Outcome(measured=f"mọi đoạn thân bài ≈ {s:.1f} pt")
    return Outcome([Finding(f"Trang {b.page}: đoạn thân bài cỡ {b.size:.1f} pt (thân bài chung {s:.1f} pt).", [ev(b)],
                            expected=f"{s:.1f} pt", actual=f"{b.size:.1f} pt") for b in bad[:10]],
                   f"{len(bad)} đoạn khác cỡ")


# TeX names one typeface by shape and encoding: CMR10 / CMBX10 / CMTI10 (OT1), SFRM1000 / SFBX1000 (cm-super, T1),
# ECRM (EC), LMRoman (Latin Modern) are all Computer Modern roman; NimbusRomNo9L / Times are Times.
TYPEFACES = [("Computer Modern", re.compile(r"^(CM(R|BX|TI|SL|CSC|B|U)|SF(RM|BX|TI|SL|CC|BI|SI|XC)|EC(RM|BX|TI|SL|CC|BI)|"
                                            r"LMRoman|LMRomanSlant|LMRomanCaps|LMRomanDemi)", re.I)),
             ("Times", re.compile(r"^(Times|NimbusRom|TeXGyreTermes|STIX|TimesNewRoman)", re.I))]


def _typeface(f):
    n = f.split("+", 1)[-1]
    return next((name for name, rx in TYPEFACES if rx.search(n)), font_family(f))


@rule("F-TYPO-03", "typography", "Font thân bài thống nhất, có chân",
      "Thân bài dùng một họ font có chân (Times / Computer Modern) như llncs.cls; không dùng font không chân.",
      "llncs.cls · Springer LNCS Author Guidelines", "warning")
def body_font(ctx):
    fonts = ctx.ir["body"].get("fonts") or {}
    text = {f: c for f, c in fonts.items() if not MATH_RE.search(f) and not MONO_RE.search(f)}
    total = sum(text.values())
    if not total:
        return Outcome(na="Không có thân bài.")
    fam = {}
    for f, c in text.items():
        fam[_typeface(f)] = fam.get(_typeface(f), 0) + c
    main, n = max(fam.items(), key=lambda t: t[1])
    sans = sum(c for f, c in text.items() if SANS_RE.search(f)) / total
    measured = f"{main}: {n / total:.0%} chữ thân bài; không chân {sans:.0%}"
    out = []
    p = ctx.p("F-TYPO-03")
    if n / total < p.get("min_main_share", 0.85):
        out.append(Finding(f"Thân bài dùng nhiều họ font: {', '.join(list(fam)[:5])}.", [Evidence(1)],
                           expected="1 họ font", actual=f"{len(fam)} họ font"))
    if sans > p.get("max_sans_share", 0.1):
        out.append(Finding(f"{sans:.0%} chữ thân bài là font không chân.", [Evidence(1)], expected="font có chân",
                           actual="font không chân"))
    return Outcome(out, measured)


@rule("F-TYPO-04", "typography", "Mọi font được nhúng",
      "Springer yêu cầu PDF nhúng toàn bộ font; font không nhúng sẽ hiển thị/in sai.", "Springer: embed all fonts",
      "error")
def embedded(ctx):
    fonts = ctx.ir["fonts"]
    if not fonts:
        return Outcome(na="PDF không có font.")
    bad = [f for f in fonts if not f["embedded"]]
    if not bad:
        return Outcome(measured=f"{len(fonts)}/{len(fonts)} font đã nhúng")
    return Outcome([Finding(f"Font “{f['name']}” ({f['type']}) không được nhúng.", [Evidence(f["pages"][0])],
                            expected="nhúng", actual="không nhúng") for f in bad[:15]],
                   f"{len(bad)}/{len(fonts)} font chưa nhúng")


@rule("F-TYPO-05", "typography", "Không dùng font Type 3",
      "Font Type 3 (bitmap) hiển thị mờ và bị Springer khuyến cáo; nên dùng Type 1 hoặc TrueType.",
      "Springer: avoid Type 3 fonts", "info")
def type3(ctx):
    fonts = ctx.ir["fonts"]
    if not fonts:
        return Outcome(na="PDF không có font.")
    bad = [f for f in fonts if f["type"].lower().startswith("type3")]
    if not bad:
        return Outcome(measured="không có font Type 3")
    return Outcome([Finding(f"{len(bad)} font Type 3 (trang {', '.join(str(p) for f in bad[:3] for p in f['pages'][:2])}"
                            f"), thường do hình chèn từ matplotlib/PS cũ.", [Evidence(bad[0]["pages"][0])],
                            actual=", ".join(f["name"] for f in bad[:5]),
                            suggestion="Xuất hình ở dạng PDF với font Type 42 (matplotlib: pdf.fonttype = 42).")],
                   f"{len(bad)} font Type 3")


@rule("F-TYPO-06", "typography", "Chữ trong hình/bảng không quá nhỏ",
      "Chữ trong hình và bảng phải đọc được khi in; Springer khuyến nghị cỡ chữ hình ≥ 6–8 pt.",
      "Springer artwork guidelines (lettering)", "info")
def small_text(ctx):
    min_pt = ctx.p("F-TYPO-06").get("min_pt", 6)
    blocks = ctx.blocks("figure", "table")
    if not blocks:
        return Outcome(na="Không có chữ trong hình/bảng.")
    bad = [b for b in blocks if b.size < min_pt and len(b.word_ids) >= 2]
    if not bad:
        return Outcome(measured=f"chữ nhỏ nhất ≥ {min_pt} pt")
    pages = sorted({b.page for b in bad})
    return Outcome([Finding(f"Trang {pg}: chữ trong hình/bảng nhỏ hơn {min_pt} pt "
                            f"(nhỏ nhất {min(b.size for b in bad if b.page == pg):.1f} pt).",
                            [ev(b) for b in bad if b.page == pg][:4]) for pg in pages[:8]],
                   f"{len(bad)} khối chữ < {min_pt} pt")


STRAIGHT_RE = re.compile(r'"[^"\n]{1,80}"')
CLOSING_AS_OPENING_RE = re.compile(r"(?:^|[\s(\[])”[A-Za-z][^”“]{0,80}”")      # LaTeX "word" gives ”word”


@rule("N-TYPO-07", "typography", "Dùng dấu nháy cong",
      "Trích dẫn trong ngoặc kép dùng dấu nháy cong “…”, không dùng dấu nháy thẳng \"…\" hay ”…” (gõ \"…\" trong LaTeX).",
      "Springer LNCS Author Guidelines (typography) · LaTeX ``…''", "info")
def curly_quotes(ctx):
    bad = []
    for b in ctx.blocks("body_text", "abstract_block", "caption"):
        if b.fonts and all(MONO_RE.search(f or "") for f in b.fonts):
            continue                                     # code listings keep straight quotes
        for rx, why in ((STRAIGHT_RE, "dấu nháy thẳng"), (CLOSING_AS_OPENING_RE, "dấu nháy đóng ở cả hai đầu")):
            m = rx.search(b.text)
            if m:
                bad.append((b, m.group(0).strip(), why))
                break
    if not bad:
        return Outcome(measured="không thấy dấu nháy sai")
    return Outcome([Finding(f"Trích dẫn {t[:40]} dùng {why}.", [ev(b, t[:60])], expected="“…”", actual=t[:40],
                            suggestion="Trong LaTeX gõ ``…'' (hai dấu huyền mở, hai dấu nháy đơn đóng).")
                    for b, t, why in bad[:8]], f"{len(bad)} chỗ dùng dấu nháy sai")


@rule("F-TYPO-08", "typography", "Chữ phụ cỡ 9 pt (Abstract, caption, tài liệu)",
      "Abstract, caption hình/bảng và danh mục tài liệu LNCS in cỡ \\small = 9 pt (gộp F-FRONT-07, F-CAP-07, F-REF-07).",
      "llncs.cls \\small cho abstract, caption, thebibliography", "warning")
def small_parts(ctx):
    from .captions import caption_size
    from .front import abstract_size
    from .references import refs_size
    parts = [("Abstract", abstract_size(ctx)), ("caption", caption_size(ctx)), ("tài liệu", refs_size(ctx))]
    done = [(n, o) for n, o in parts if not o.na]
    if not done:
        return Outcome(na="Không có Abstract, caption hay danh mục tài liệu.")
    findings = [f for _, o in done for f in o.findings]
    return Outcome(findings[:12], "; ".join(f"{n}: {o.measured}" for n, o in done if o.measured))
