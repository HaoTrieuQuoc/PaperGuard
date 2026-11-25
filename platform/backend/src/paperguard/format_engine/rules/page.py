"""Trang & bố cục: khổ trang, vùng chữ 12,2 × 19,3 cm, một cột, tràn lề, số trang."""
import re

import numpy as np

from ..core import Evidence, Finding, Outcome, ev, rule

PT_PER_MM = 72 / 25.4
CONTENT_LABELS = ("body_text", "section_heading", "caption", "equation", "figure", "table", "abstract_block",
                  "keywords_block", "references_block", "title", "author_block")


def _fmt_size(w, h):
    return f"{w:.0f} × {h:.0f} pt ({w / PT_PER_MM:.0f} × {h / PT_PER_MM:.0f} mm)"


@rule("F-PAGE-01", "page", "Khổ trang hợp lệ",
      "Trang phải là A4, Letter (bản nộp từ llncs.cls) hoặc khổ in Springer 155 × 235 mm (bản đã xuất bản).",
      "Springer LNCS Author Guidelines · llncs.cls", "warning")
def page_size(ctx):
    p = ctx.p("F-PAGE-01")
    sizes = p.get("allowed_sizes", {"A4": [595.28, 841.89], "Letter": [612, 792], "Springer 155×235": [439.37, 666.14]})
    tol = p.get("tolerance_pt", 3)
    bad, seen = [], {}
    for pg in ctx.ir["pages"]:
        w, h = pg["width"], pg["height"]
        if pg.get("rotation") in (90, 270):
            w, h = h, w
        name = next((n for n, (sw, sh) in sizes.items() if abs(w - sw) <= tol and abs(h - sh) <= tol), None)
        seen.setdefault(name or _fmt_size(w, h), []).append(pg["page"])
        if name is None:
            bad.append(pg)
    measured = "; ".join(f"{k}: {len(v)} trang" for k, v in seen.items())
    if not bad:
        return Outcome(measured=measured)
    return Outcome([Finding(f"Trang {pg['page']} có khổ {_fmt_size(pg['width'], pg['height'])}, không phải khổ LNCS.",
                            [Evidence(pg["page"])], expected=" / ".join(sizes), actual=_fmt_size(pg["width"], pg["height"]))
                    for pg in bad[:10]], measured)


@rule("F-PAGE-02", "page", "Khổ trang thống nhất",
      "Mọi trang trong bài phải cùng một khổ giấy.", "Springer LNCS Author Guidelines", "warning")
def page_size_consistent(ctx):
    pages = ctx.ir["pages"]
    sizes = {}
    for pg in pages:
        sizes.setdefault((round(pg["width"]), round(pg["height"])), []).append(pg["page"])
    if len(sizes) <= 1:
        (w, h), = sizes or {(0, 0): []}
        return Outcome(measured=f"1 khổ cho cả {len(pages)} trang: {w} × {h} pt")
    main = max(sizes, key=lambda k: len(sizes[k]))
    out = []
    for k, pgs in sizes.items():
        if k != main:
            out.append(Finding(f"Trang {', '.join(map(str, pgs[:8]))} có khổ {k[0]} × {k[1]} pt, khác khổ chính "
                               f"{main[0]} × {main[1]} pt.", [Evidence(n) for n in pgs[:5]],
                               expected=f"{main[0]} × {main[1]} pt", actual=f"{k[0]} × {k[1]} pt"))
    return Outcome(out, f"{len(sizes)} khổ trang khác nhau")


@rule("F-PAGE-03", "page", "Bố cục một cột",
      "LNCS dàn trang một cột; hai khối thân bài nằm cạnh nhau theo chiều ngang là dấu hiệu bố cục hai cột.",
      "llncs.cls (onecolumn)", "error")
def one_column(ctx):
    # A column is "narrow" against the page, not against this paper's own text width: in a two-column paper the
    # measured text width is one column, so a relative test never fires. LNCS body text spans ~58% of an A4 page
    # (~79% of the 155 x 235 mm print page); an IEEE/ACM column spans ~41%.
    widths = {pg["page"]: pg["width"] for pg in ctx.ir["pages"]}
    pages = {}
    for b in ctx.blocks("body_text"):
        pages.setdefault(b.page, []).append(b)
    hits = []
    for page, bs in pages.items():
        limit = 0.48 * widths.get(page, 595.0)
        narrow = [b for b in bs if 100 <= b.bbox[2] - b.bbox[0] <= limit and len(b.word_ids) >= 15]
        pairs = 0
        for i, a in enumerate(narrow):
            for c in narrow[i + 1:]:
                vo = min(a.bbox[3], c.bbox[3]) - max(a.bbox[1], c.bbox[1])
                hgap = max(a.bbox[0], c.bbox[0]) - min(a.bbox[2], c.bbox[2])
                if vo > 0.5 * min(a.bbox[3] - a.bbox[1], c.bbox[3] - c.bbox[1]) and hgap > 5:
                    pairs += 1
                    ex = (a, c)
        if pairs >= 2:
            hits.append((page, ex))
    if len(hits) < max(1, ctx.p("F-PAGE-03").get("min_pages", 2)):
        return Outcome(measured=f"{len(hits)} trang có dấu hiệu hai cột")
    return Outcome([Finding(f"Bài dàn trang {len(hits)}/{ctx.ir['n_pages']} trang thành hai cột (kiểu IEEE/ACM), "
                            f"không phải mẫu Springer LNCS một cột.", [ev(a), ev(c)], expected="1 cột", actual="2 cột")
                    for page, (a, c) in hits[:1]], f"{len(hits)} trang có bố cục nhiều cột")


@rule("F-PAGE-04", "page", "Chiều rộng vùng chữ 12,2 cm",
      "Dòng thân bài đầy đủ phải rộng 122 mm (≈ 345,8 pt); lệch nhiều là dấu hiệu sửa lề hoặc không dùng llncs.cls.",
      "Springer LNCS: text area 12.2 × 19.3 cm", "error")
def text_width(ctx):
    p = ctx.p("F-PAGE-04")
    target = p.get("width_mm", 122) * PT_PER_MM
    tol = p.get("tolerance_frac", 0.02)
    tw = ctx.ir["body"].get("text_width")
    if not tw:
        return Outcome(na="Không đủ khối thân bài để đo vùng chữ.")
    measured = f"{tw:.1f} pt = {tw / PT_PER_MM:.1f} mm (chuẩn {target:.1f} pt = {target / PT_PER_MM:.0f} mm)"
    if abs(tw - target) <= tol * target:
        return Outcome(measured=measured)
    body = ctx.blocks("body_text")
    widest = max(body, key=lambda b: b.bbox[2] - b.bbox[0])
    return Outcome([Finding(f"Vùng chữ rộng {tw / PT_PER_MM:.1f} mm, lệch {abs(tw - target) / target:.1%} so với "
                            f"chuẩn LNCS 122 mm.", [ev(widest)], expected=f"{target:.1f} pt (122 mm) ± {tol:.0%}",
                            actual=f"{tw:.1f} pt", suggestion="Dùng llncs.cls gốc, không sửa \\textwidth hay geometry.")],
                   measured)


@rule("F-PAGE-05", "page", "Chiều cao vùng chữ 19,3 cm",
      "Nội dung mỗi trang (không tính header chạy và số trang) không được cao quá 193 mm (≈ 547 pt).",
      "Springer LNCS: text area 12.2 × 19.3 cm", "warning")
def text_height(ctx):
    p = ctx.p("F-PAGE-05")
    limit = p.get("height_mm", 193) * PT_PER_MM + p.get("tolerance_pt", 12)
    out, worst = [], 0.0
    for pg in ctx.ir["pages"]:
        bs = [b for b in ctx.ir["blocks"] if b.page == pg["page"] and b.label in CONTENT_LABELS]
        if len(bs) < 2:
            continue
        top, bottom = min(b.bbox[1] for b in bs), max(b.bbox[3] for b in bs)
        worst = max(worst, bottom - top)
        if bottom - top > limit:
            low = max(bs, key=lambda b: b.bbox[3])
            out.append(Finding(f"Trang {pg['page']}: nội dung cao {(bottom - top) / PT_PER_MM:.0f} mm, vượt vùng chữ "
                               f"LNCS 193 mm.", [ev(low)], expected="≤ 193 mm",
                               actual=f"{(bottom - top) / PT_PER_MM:.0f} mm",
                               suggestion="Kiểm tra \\enlargethispage, \\vspace âm hoặc lề đã bị sửa."))
    return Outcome(out[:10], f"cao nhất {worst / PT_PER_MM:.0f} mm (giới hạn 193 mm)")


@rule("F-PAGE-06", "page", "Không tràn lề ngang",
      "Dòng chữ, công thức, caption, hình và bảng không được vượt ra ngoài vùng chữ (overfull hbox, hình quá rộng).",
      "Springer LNCS: text area 12.2 cm", "warning")
def overflow(ctx):
    body = ctx.ir["body"]
    if not body.get("text_left"):
        return Outcome(na="Không xác định được vùng chữ.")
    tol = ctx.p("F-PAGE-06").get("tolerance_pt", 4)
    bounds = body.get("text_bounds", {})
    lr = lambda page: bounds.get(str(page), [body["text_left"], body["text_right"]])
    out = []
    for b in ctx.blocks("body_text", "caption", "equation", "references_block", "section_heading"):
        left, right = lr(b.page)
        over = max(left - b.bbox[0], b.bbox[2] - right)
        if over > tol:
            side = "trái" if left - b.bbox[0] > b.bbox[2] - right else "phải"
            major = over > ctx.p("F-PAGE-06").get("major_pt", 10)
            out.append(Finding(f"Trang {b.page}: khối {b.label} tràn lề {side} {over:.1f} pt"
                               + ("." if major else " (dòng tràn nhẹ, overfull hbox)."), [ev(b)],
                               expected=f"trong [{left:.0f}, {right:.0f}] pt", actual=f"[{b.bbox[0]:.0f}, {b.bbox[2]:.0f}] pt",
                               severity=None if major else "info",
                               confidence=0.8 if b.label in ("figure", "table") else 0.9))
    # figures and tables (was N-PAGE-14): the detected box is looser than a text line (34 of 80 published papers
    # had one past the margin), so they are shown as hints and never cost points
    otol = ctx.p("F-PAGE-06").get("object_tolerance_pt", 8)
    for o in (o for o in ctx.ir["objects"] if o["area_frac"] > 0.01):
        left, right = lr(o["page"])
        over = max(left - o["bbox"][0], o["bbox"][2] - right)
        if over > otol:
            out.append(Finding(f"Trang {o['page']}: {('bảng' if o['kind'] == 'table' else 'hình')} rộng quá vùng chữ "
                               f"{over:.0f} pt.", [Evidence(o["page"], o["bbox"])],
                               expected=f"trong [{left:.0f}, {right:.0f}] pt", actual=f"[{o['bbox'][0]:.0f}, {o['bbox'][2]:.0f}] pt",
                               severity="info", confidence=0.75))
    return Outcome(out[:15], f"{len(out)} khối vượt lề (dung sai {tol} pt, vùng chữ đo theo từng trang)")


@rule("F-PAGE-07", "page", "Số trang trong giới hạn",
      "Số trang (không tính tài liệu tham khảo nếu cấu hình) không vượt giới hạn của hội nghị.",
      "Call for papers của từng hội nghị LNCS", "warning")
def page_limit(ctx):
    p = ctx.p("F-PAGE-07")
    limit = p.get("max_pages")
    if not limit:
        return Outcome(na="Template không đặt giới hạn số trang.")
    n = ctx.ir["n_pages"]
    counted = n
    if p.get("exclude_references", True):
        ref = next((s for s in ctx.ir["sections"] if s["canonical"] == "references"), None)
        if ref:
            counted = ref["page"] - (0 if ref["bbox"][1] > 120 else 1)
    measured = f"{counted} trang tính giới hạn ({n} trang tổng), giới hạn {limit}"
    if counted <= limit:
        return Outcome(measured=measured)
    return Outcome([Finding(f"Bài dài {counted} trang (không tính References), vượt giới hạn {limit} trang.",
                            [Evidence(limit + 1)], expected=f"≤ {limit}", actual=str(counted))], measured)


@rule("F-PAGE-08", "page", "Mọi trang có lớp chữ",
      "Trang không có lớp chữ (ảnh scan) không thể kiểm tra và không đạt yêu cầu PDF của Springer.",
      "Springer: PDF must contain text, fonts embedded", "error")
def has_text(ctx):
    # a page with neither words nor images is blank: reported by N-PAGE-10
    empty = [pg for pg in ctx.ir["pages"] if pg["n_words"] < 5 and (pg.get("image_cover", 0) >= 0.5 or any(
        r["kind"] == "raster" for r in pg["regions"]))]
    if not empty:
        return Outcome(measured=f"{ctx.ir['n_pages']}/{ctx.ir['n_pages']} trang có lớp chữ")
    return Outcome([Finding(f"Trang {pg['page']} chỉ có ảnh, không có lớp chữ (ảnh scan hoặc trang chụp).",
                            [Evidence(pg["page"])], actual=f"{pg['n_words']} từ") for pg in empty[:10]],
                   f"{len(empty)} trang không có chữ")


DRAFT_RE = re.compile(r"\b(draft(?:\s+version)?|under\s+review|confidential|do\s+not\s+(?:distribute|cite|circulate)|"
                      r"not\s+for\s+distribution|for\s+review\s+only|preprint|watermark)\b", re.I)
ARXIV_STAMP_RE = re.compile(r"arXiv:\s?\d{4}\.\d{4,5}(?:v\d+)?\s*\[[\w.\-]+\]")


@rule("N-PAGE-09", "page", "Có dòng đầu trang (running head)",
      "Từ trang 2, mỗi trang có dòng đầu trang của llncs.cls: số trang kèm tên tác giả (trang chẵn) hoặc tên bài (trang lẻ).",
      "llncs.cls pagestyle headings · \\authorrunning, \\titlerunning", "info")
def running_head(ctx):
    from .front import running_heads
    pages = [pg["page"] for pg in ctx.ir["pages"] if pg["page"] > 1 and pg["n_words"] >= 20]
    if len(pages) < 2:
        return Outcome(na="Bài quá ngắn để kiểm tra dòng đầu trang.")
    heads = running_heads(ctx)
    missing = [n for n in pages if n not in heads]
    measured = f"{len(pages) - len(missing)}/{len(pages)} trang có dòng đầu trang"
    if len(missing) <= len(pages) // 2:
        return Outcome(measured=measured)
    return Outcome([Finding(f"{len(missing)}/{len(pages)} trang không có dòng đầu trang.", [Evidence(n) for n in missing[:3]],
                            expected="số trang + tên tác giả/tên bài", actual="không có", confidence=0.75,
                            suggestion="Dùng llncs.cls gốc, không đặt \\pagestyle{empty} hay \\pagestyle{plain}.")], measured)


@rule("N-PAGE-10", "page", "Không có trang trống",
      "Không có trang trắng (không có nội dung chữ hay hình/bảng) giữa hoặc cuối bài.", "Springer LNCS Author Guidelines", "warning")
def blank_pages(ctx):
    content_pages = {b.page for b in ctx.ir["blocks"] if b.label in CONTENT_LABELS and b.text.strip()}
    object_pages = {o["page"] for o in ctx.ir["objects"] if o.get("area_frac", 0) >= 0.01}
    blank = []
    for pg in ctx.ir["pages"]:
        is_scanned = pg.get("image_cover", 0) >= 0.5 or any(r["kind"] == "raster" for r in pg["regions"])
        if is_scanned:
            continue                                       # scanned image pages are reported by F-PAGE-08
        has_content = pg["page"] in content_pages or pg["page"] in object_pages
        if not has_content or (pg["n_words"] < 5 and pg["page"] not in object_pages):
            blank.append(pg)
    if not blank:
        return Outcome(measured="không có trang trống")
    return Outcome([Finding(f"Trang {pg['page']} là trang trống (không có nội dung).", [Evidence(pg["page"])],
                            expected="có nội dung", actual=f"{pg['n_words']} từ, không hình/bảng")
                    for pg in blank[:10]], f"{len(blank)} trang trống")


@rule("N-PAGE-11", "page", "Không còn dấu nháp, watermark",
      "Bản nộp không được còn chữ đóng dấu như DRAFT, Confidential, Under review, Preprint hay dấu arXiv ở lề trang.",
      "Springer LNCS Author Guidelines (final, clean PDF)", "error")
def draft_marks(ctx):
    out, seen = [], set()
    for b in ctx.ir["blocks"]:
        if b.label == "references_block":
            continue                     # "arXiv preprint" inside a reference is not a stamp
        m = ARXIV_STAMP_RE.search(b.text)
        if not m and len(b.word_ids) <= 12 and b.label not in ("section_heading", "title"):
            m = DRAFT_RE.search(b.text)  # only a short, stand-alone line: "draft" inside a sentence is just a word
        if not m or m.group(0).lower() in seen:
            continue
        seen.add(m.group(0).lower())
        what = "dấu arXiv" if m.re is ARXIV_STAMP_RE else "dấu bản nháp"
        out.append(Finding(f"Trang {b.page}: còn {what} “{m.group(0)}”.", [ev(b, m.group(0))], expected="không có",
                           actual=m.group(0), confidence=0.85,
                           suggestion="Bỏ gói draftwatermark, tuỳ chọn draft hoặc dấu arXiv trước khi nộp."))
    return Outcome(out[:8], f"{len(out)} dấu nháp/watermark")


@rule("N-PAGE-14", "page", "Hình/bảng không vượt lề",
      "Hình và bảng phải nằm gọn trong vùng chữ 12,2 cm (thu nhỏ hoặc xoay ngang nếu quá rộng).",
      "Springer LNCS: text area 12.2 cm", "info")
def objects_in_margins(ctx):
    body = ctx.ir["body"]
    if not body.get("text_left"):
        return Outcome(na="Không xác định được vùng chữ.")
    objs = [o for o in ctx.ir["objects"] if o["area_frac"] > 0.01]
    if not objs:
        return Outcome(na="Bài không có hình/bảng.")
    tol = ctx.p("N-PAGE-14").get("tolerance_pt", 8)
    bounds = body.get("text_bounds", {})
    out = []
    for o in objs:
        left, right = bounds.get(str(o["page"]), [body["text_left"], body["text_right"]])
        over = max(left - o["bbox"][0], o["bbox"][2] - right)
        if over > tol:
            out.append(Finding(f"Trang {o['page']}: {('bảng' if o['kind'] == 'table' else 'hình')} rộng quá vùng chữ "
                               f"{over:.0f} pt.", [Evidence(o["page"], o["bbox"])], expected=f"trong [{left:.0f}, {right:.0f}] pt",
                               actual=f"[{o['bbox'][0]:.0f}, {o['bbox'][2]:.0f}] pt", confidence=0.75))
    return Outcome(out[:10], f"{len(out)}/{len(objs)} hình/bảng vượt lề")


@rule("N-PAGE-15", "page", "PDF không bị khoá",
      "File PDF không có mật khẩu và không chặn in, sao chép chữ: Springer cần mở và xử lý được file.",
      "Springer: PDF without security settings", "error")
def unlocked(ctx):
    sec = ctx.ir.get("security") or {}
    if not sec:
        return Outcome(na="Không đọc được thông tin bảo mật của PDF.")
    if not sec.get("encrypted"):
        return Outcome(measured="không mã hoá, không giới hạn")
    if sec.get("needs_pass"):
        return Outcome([Finding("PDF cần mật khẩu để mở.", [Evidence(1)], expected="không mật khẩu", actual="có mật khẩu")])
    blocked = [name for key, name in (("can_print", "in"), ("can_copy", "sao chép chữ"), ("can_modify", "chỉnh sửa"))
               if not sec.get(key)]
    if blocked:
        return Outcome([Finding(f"PDF bị khoá: không cho {', '.join(blocked)}.", [Evidence(1)], expected="không giới hạn",
                                actual="chặn " + ", ".join(blocked),
                                suggestion="Xuất lại PDF không đặt bảo mật (Security: None).")])
    return Outcome([Finding("PDF được mã hoá (dù không chặn quyền nào).", [Evidence(1)], severity="info",
                            suggestion="Xuất lại PDF không đặt bảo mật.")], "mã hoá, đủ quyền")
