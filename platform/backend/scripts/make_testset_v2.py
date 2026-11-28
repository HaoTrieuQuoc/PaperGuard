"""Build the v2 test cases (TC081+) from clean published LNCS PDFs: harder Format errors, Consistency errors, and
clean controls.

    python platform/backend/scripts/make_testset_v2.py      # -> research/datasets/Test_Dataset/<base>_TCxxx.pdf
                                                          #    + research/datasets/Test_Dataset/ground_truth_v2.json

Base papers: the LayoutNet test split (never trained on) minus every paper of Dataset_200_Latex (Model 2 / Model 3
data), so none of the three models has seen them. Errors are found by plain regexes over the PDF text, never by a
PaperGuard model, and written into the PDF by replacing the characters in place (Times New Roman, same size; a longer
replacement is set slightly smaller so it never overlaps the next word).

Consistency errors are the kind a student makes by a typo or a wrong copy: a percentage above 100, a score that must
lie in [0, 1] written above 1, a hyper-parameter value that cannot be right (batch size 0.5, momentum 1.9), and a
metric that does not belong to the dataset of the sentence (BLEU on ImageNet). Ground truth is the edit itself.
"""
import gzip
import json
import os
import random
import re
import sys
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
SRC = REPO / "research/datasets/LNCS_Springer"
OUT = REPO / "research/datasets/Test_Dataset"
FONT = "C:/Windows/Fonts/times.ttf" if os.name == "nt" else "/usr/share/fonts/truetype/msttcorefonts/Times_New_Roman.ttf"
TNR = fitz.Font(fontfile=FONT)
FIRST_ID = 81


# ------------------------------------------------------------------ text access and in-place editing
_CACHE = {}


def lines(page):
    """[(text, chars)] for every text line of the page; chars carry bbox, origin and size (cached until an edit)."""
    key = (id(page.parent), page.number)
    if key in _CACHE:
        return _CACHE[key]
    raw = []
    for b in page.get_text("rawdict")["blocks"]:
        for ln in b.get("lines", []):
            chars = [dict(c, size=s["size"], font=s["font"]) for s in ln["spans"] for c in s["chars"]]
            if chars:
                raw.append(chars)
    # a heading number and its title (or a caption label and its text) are often two PDF lines on one baseline
    raw.sort(key=lambda cs: (round(cs[0]["origin"][1]), cs[0]["origin"][0]))
    rows = []
    for cs in raw:
        last = rows[-1] if rows else None
        if last and abs(last[-1]["origin"][1] - cs[0]["origin"][1]) < 1.0 and 0 <= cs[0]["bbox"][0] - last[-1]["bbox"][2] < 40:
            gap = dict(last[-1], c=" ", bbox=(last[-1]["bbox"][2],) * 2 + (last[-1]["bbox"][2],) * 2)
            last += [gap] + cs
        else:
            rows.append(list(cs))
    out = [("".join(c["c"] for c in cs), cs) for cs in rows]
    _CACHE[key] = out
    return out


def body_size(doc):
    sizes = [round(c["size"], 1) for p in doc for _, cs in lines(p) for c in cs]
    return max(set(sizes), key=sizes.count)


FONTS = {"r": FONT, "b": FONT.replace("times.ttf", "timesbd.ttf"), "i": FONT.replace("times.ttf", "timesi.ttf")}


def _style(span):
    if span["flags"] & 16 or re.search(r"Bold|BX|Black|Semibold|\.B$", span["font"]):
        return "b"
    if span["flags"] & 2 or re.search(r"Italic|Oblique|CMTI|CMMI", span["font"]):
        return "i"
    return "r"


def replace(page, chars, new):
    """Replace these characters (one run on one line) by `new`.

    The whole paragraph (PDF text block) that holds them is rewritten, every word at its original position, so the
    edited text stays inside its paragraph for any reader. Writing only the new word would append it at the end of
    the page's text stream, cut off from its sentence (PDF readers that follow the stream order, like PaperGuard's,
    would then see "batch size as ." and a stray "0.5" elsewhere) - an artifact no compiled PDF has.
    """
    edit = {tuple(round(v, 2) for v in c["origin"]) for c in chars}
    first = tuple(round(v, 2) for v in chars[0]["origin"])
    block = next(b for b in page.get_text("rawdict")["blocks"] if b["type"] == 0 and any(
        tuple(round(v, 2) for v in c["origin"]) == first for ln in b["lines"] for s in ln["spans"] for c in s["chars"]))
    key = lambda c: tuple(round(v, 2) for v in c["origin"])
    span_w = max(c["bbox"][2] for c in chars) - min(c["bbox"][0] for c in chars)
    words, placed = [], False                      # (text, origin, size, style)
    for ln in block["lines"]:
        for si, s in enumerate(ln["spans"]):
            cur = []
            for c in s["chars"] + [None]:
                if c is not None and not c["c"].isspace():
                    cur.append(c)
                    continue
                if cur:
                    size, text = s["size"], ""
                    for x in cur:                  # edited characters go, `new` takes the place of the first one
                        if key(x) not in edit:
                            text += x["c"]
                        elif not placed:
                            text += new
                            placed = True
                            need = fitz.Font(fontfile=FONTS[_style(s)]).text_length(new, fontsize=size)
                            if need > span_w + 1.5:
                                size = max(size * (span_w + 1.5) / need, size * 0.75)
                    # a separator only where the PDF had one (a space, or the end of the line): "F" + "1" in two
                    # fonts is one word "F1" (MuPDF writes the space as U+00A0, still a space for every reader)
                    sep = " " if c is not None or si == len(ln["spans"]) - 1 else ""
                    if text:
                        words.append((text + sep, cur[0]["origin"], size, _style(s)))
                    cur = []
    for ln in block["lines"]:
        r = fitz.Rect(ln["bbox"])
        page.add_redact_annot(fitz.Rect(r.x0 + 0.2, r.y0 + 0.6, r.x1 - 0.2, r.y1 - 0.6))
    page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE, graphics=fitz.PDF_REDACT_LINE_ART_NONE)
    for text, origin, size, st in words:
        page.insert_text(origin, text, fontsize=size, fontname=f"TNR{st}", fontfile=FONTS[st])
    _CACHE.pop((id(page.parent), page.number), None)


def find(doc, rx, pages=None, body=None, group=1, where=None):
    """Every match of rx on single lines: (page_no, line_text, match, chars of `group`). `body`: only lines whose
    first character has the body size (so captions, tables and references are skipped)."""
    hits = []
    for pno in pages if pages is not None else range(len(doc)):
        for text, chars in lines(doc[pno]):
            if body and abs(chars[0]["size"] - body) > 0.3:
                continue
            if where and not where(text, chars):
                continue
            for m in rx.finditer(text):
                hits.append((pno, text, m, chars[m.start(group):m.end(group)]))
    return hits


def refs_start(doc):
    for pno in range(len(doc) - 1, -1, -1):
        if any(re.fullmatch(r"\s*References\s*", t) for t, _ in lines(doc[pno])):
            return pno
    return len(doc)


# ------------------------------------------------------------------ Consistency edits
# the value must follow the name through connector words only ("of", "is", "set to", "="), so "batch size of, 10
# optimization epochs" or "learning rate multiplier of 0.01" are never picked
LINK = r"(?:\s*(?:of|is|was|were|as|at|to|be|set\s+to|equal\s+to|=|:|\())*\s*"
METRIC_PCT = re.compile(r"\b(?:accuracy|Acc\.|precision|recall|F1(?:-score)?|mAP|mIoU|AUC|top-1|Top-1)" + LINK +
                        r"(?<![+\-±])(\d{2}\.\d{1,2})\s?%")
METRIC_UNIT = re.compile(r"\b(?:SSIM|IoU|F1(?:-score)?|AUC|Dice)" + LINK + r"(0\.\d{2,4})\b")
HP = [
    ("learning rate", re.compile(r"\b(?:initial\s+)?learning rate" + LINK + r"(0\.0+\d+|\d(?:\.\d)?e-\d+)\b"),
     lambda v: "10"),
    ("batch size", re.compile(r"\bbatch size" + LINK + r"(\d{1,4})\b(?![.,]\d)"), lambda v: "0.5"),
    ("momentum", re.compile(r"\bmomentum(?:\s+(?:value|factor|coefficient))?" + LINK + r"(0\.\d+)\b"), lambda v: "1" + v[1:]),
    ("dropout", re.compile(r"\bdropout(?:\s+(?:rate|ratio|probability))?" + LINK + r"(0\.\d+)\b"), lambda v: "1" + v[1:]),
    ("weight decay", re.compile(r"\bweight decay" + LINK + r"(0\.0+\d+|\de-\d)\b"), lambda v: "5"),
]
DATASETS = r"(?:ImageNet(?:-1[kK])?|CIFAR-?10{1,2}|COCO|MS[- ]COCO|Cityscapes|ADE20[kK]|PASCAL VOC|Pascal VOC|MNIST|KITTI)"
DS_METRIC = re.compile(rf"{DATASETS}[^.;]{{0,60}}?\b(accuracy|mAP|mIoU|AP)\b|\b(accuracy|mAP|mIoU)\b[^.;]{{0,60}}?{DATASETS}")


def consistency_edits(doc, rng, want=2):
    body = body_size(doc)
    stop = refs_start(doc)
    pages = range(0, stop)
    cands = []
    for pno, text, m, chars in find(doc, METRIC_PCT, pages, body):
        v = m.group(1)
        cands.append(("METRIC-VALUE", pno, text, chars, v, f"1{v}" if float(v) < 90 else f"1{v[:-2]}" + v[-2:],
                      "phần trăm lớn hơn 100"))
    for pno, text, m, chars in find(doc, METRIC_UNIT, pages, body):
        v = m.group(1)
        cands.append(("METRIC-VALUE", pno, text, chars, v, "1" + v[1:], "điểm thuộc [0, 1] lại lớn hơn 1"))
    for name, rx, bad in HP:
        for pno, text, m, chars in find(doc, rx, pages, body):
            v = m.group(1)
            cands.append(("HPARAM", pno, text, chars, v, bad(v), f"{name} = {bad(v)} không hợp lý"))
    for pno, text, m, chars in find(doc, DS_METRIC, pages, body, group=0):
        g = 1 if m.group(1) else 2
        sub = chars[m.start(g) - m.start(0):m.end(g) - m.start(0)]
        cands.append(("DATASET-METRIC", pno, text, sub, m.group(g), "BLEU", f"BLEU (dịch máy) không dùng cho dataset này"))
    rng.shuffle(cands)
    picked, used_lines = [], set()
    by_type = {}
    for c in cands:                                  # one per type first, then fill up; never two on one line
        by_type.setdefault(c[0], []).append(c)
    order = [lst[0] for lst in by_type.values()] + [c for lst in by_type.values() for c in lst[1:]]
    for typ, pno, text, chars, old, new, why in order:
        key = (pno, text)
        if key in used_lines or len(picked) >= want:
            continue
        used_lines.add(key)
        picked.append({"module": "Consistency", "type": typ, "page": pno + 1, "old": old, "new": new,
                       "line": text, "why": why, "_chars": chars})
    for e in picked:
        replace(doc[e["page"] - 1], e.pop("_chars"), e["new"])
        e["line_after"] = e["line"].replace(e["old"], e["new"], 1)
    return picked


# ------------------------------------------------------------------ Format edits (harder than v1)
def F(rule, page, area, why):
    return {"module": "Format", "rule": rule, "page": page, "area": area, "why": why}


def scale_doc(doc, s):
    out = fitz.open()
    for pno, p in enumerate(doc):
        r = p.rect
        np_ = out.new_page(width=r.width, height=r.height)
        w, h = r.width * s, r.height * s
        np_.show_pdf_page(fitz.Rect((r.width - w) / 2, (r.height - h) / 2, (r.width + w) / 2, (r.height + h) / 2), doc, pno)
    return out


def f_scale(s):
    def run(doc, rng):
        exp = [F("F-PAGE-04", None, "Cần sửa", f"toàn bài thu/phóng {s:.2f}: vùng chữ {122 * s:.0f} mm")]
        if abs(9.96 * s - 10) > 0.4:
            exp.append(F("F-TYPO-01", None, "Cần sửa", f"thân bài {9.96 * s:.1f} pt"))
        return scale_doc(doc, s), exp
    return run


def f_shrink_one_page(doc, rng):
    body = body_size(doc)
    pno = next(p for p in range(2, len(doc)) if sum(len(t) for t, cs in lines(doc[p]) if abs(cs[0]["size"] - body) < 0.3) > 2500)
    out = fitz.open()
    for i, p in enumerate(doc):
        r = p.rect
        np_ = out.new_page(width=r.width, height=r.height)
        s = 0.9 if i == pno else 1.0
        w, h = r.width * s, r.height * s
        np_.show_pdf_page(fitz.Rect((r.width - w) / 2, 0, (r.width + w) / 2, h), doc, i)
    return out, [F("F-TYPO-02", pno + 1, "Gợi ý thêm", "chỉ trang này bị thu 0.9 để ép chữ")]


def f_decimal_comma(doc, rng):
    body = body_size(doc)
    hits = find(doc, re.compile(r"(?<![\d.,])(0\.\d{2,3})(?![\d.,])"), range(refs_start(doc)))
    hits = [h for h in hits if abs(h[3][0]["size"] - body) < 1.2]
    if len(hits) < 3:
        return None
    pick = rng.sample(hits, 3)
    seen = set()
    pick = [h for h in pick if not ((h[0], h[1]) in seen or seen.add((h[0], h[1])))]
    for pno, text, m, chars in pick:
        replace(doc[pno], chars, m.group(1).replace(".", ","))
    return doc, [F("N-WRITE-01", min(p[0] for p in pick) + 1, "Cần sửa",
                   "số thập phân viết bằng dấu phẩy: " + ", ".join(p[2].group(1).replace(".", ",") for p in pick))]


VI_CAPTION = "Kết quả so sánh độ chính xác của các phương pháp trên tập kiểm thử."


def f_vietnamese_caption(doc, rng):
    hits = find(doc, re.compile(r"^((?:Fig\.|Table)\s*\d+[.:])\s*(.{40,})$"), group=0)
    if not hits:
        return None
    pno, text, m, chars = rng.choice(hits)
    replace(doc[pno], chars[m.start(2):m.end(2)], VI_CAPTION)
    return doc, [F("N-WRITE-02", pno + 1, "Cần sửa", f"caption “{m.group(1)}” viết bằng tiếng Việt")]


def headings(doc, level):
    body = body_size(doc)
    rx = re.compile(r"^(\d+)\s+[A-Z]") if level == 1 else re.compile(r"^(\d+)\.(\d+)\s+[A-Z]")
    out = []
    for pno in range(len(doc)):
        for text, chars in lines(doc[pno]):
            if (m := rx.match(text)) and (chars[0]["size"] > body + 0.8 or "Bold" in chars[0]["font"] or "BX" in chars[0]["font"]):
                out.append((pno, text, m, chars))
    return out


def f_dup_subsection(doc, rng):
    hs = headings(doc, 2)
    pairs = [(a, b) for a, b in zip(hs, hs[1:]) if a[2].group(1) == b[2].group(1)
             and int(b[2].group(2)) == int(a[2].group(2)) + 1]
    if not pairs:
        return None
    a, b = rng.choice(pairs)
    pno, text, m, chars = b
    replace(doc[pno], chars[m.start(2):m.end(2)], a[2].group(2))
    return doc, [F("F-SEC-04", pno + 1, "Cần sửa", f"mục con {m.group(1)}.{m.group(2)} đổi thành "
                                                     f"{m.group(1)}.{a[2].group(2)} (trùng số)")]


def f_dup_section(doc, rng):
    hs = [h for h in headings(doc, 1) if not re.search(r"Introduction", h[1])]
    pairs = [(a, b) for a, b in zip(hs, hs[1:]) if int(b[2].group(1)) == int(a[2].group(1)) + 1]
    if not pairs:
        return None
    a, b = rng.choice(pairs)
    pno, text, m, chars = b
    replace(doc[pno], chars[m.start(1):m.end(1)], a[2].group(1))
    return doc, [F("F-SEC-03", pno + 1, "Cần sửa", f"mục {m.group(1)} đổi thành {a[2].group(1)} (trùng số)")]


FIG_MENTION = re.compile(r"\b(Fig(?:ure|\.)\s*)(\d+)")


def _fig_info(doc):
    body = body_size(doc)
    caps = {int(m.group(1)): pno for pno, t, m, _ in find(doc, re.compile(r"^Fig\.\s*(\d+)[.:]"))}
    ments = [h for h in find(doc, FIG_MENTION, range(refs_start(doc)), body, group=2) if not h[1].startswith("Fig")]
    return caps, ments


def f_fig_unmentioned(doc, rng):
    caps, ments = _fig_info(doc)
    count = {}
    for h in ments:
        count.setdefault(int(h[2].group(2)), []).append(h)
    single = [n for n, hs in count.items() if len(hs) == 1 and n in caps and len(caps) >= 2]
    if not single:
        return None
    n = rng.choice(single)
    other = next(k for k in sorted(caps) if k != n)
    pno, text, m, chars = count[n][0]
    replace(doc[pno], chars, str(other))
    return doc, [F("F-CAP-09", caps[n] + 1, "Cần sửa", f"lần nhắc duy nhất của Fig. {n} đổi thành Fig. {other}")]


def f_fig_nonexistent(doc, rng):
    caps, ments = _fig_info(doc)
    count = {}
    for h in ments:
        count.setdefault(int(h[2].group(2)), []).append(h)
    multi = [n for n, hs in count.items() if len(hs) >= 2 and n in caps]
    if not multi or not caps:
        return None
    n = rng.choice(multi)
    pno, text, m, chars = rng.choice(count[n])
    new = str(max(caps) + 1)
    replace(doc[pno], chars, new)
    return doc, [F("F-CAP-10", pno + 1, "Cần sửa", f"Fig. {n} đổi thành Fig. {new} (bài chỉ có {max(caps)} hình)")]


def f_eq_nonexistent(doc, rng):
    body = body_size(doc)
    eqs = [int(m.group(1)) for _, _, m, _ in find(doc, re.compile(r"\((\d{1,2})\)\s*$"))]
    hits = find(doc, re.compile(r"\b(?:Eq(?:uation|s)?\.?)\s*\(?(\d{1,2})\)?"), range(refs_start(doc)), body)
    if not eqs or not hits:
        return None
    pno, text, m, chars = rng.choice(hits)
    new = str(max(eqs) + 7)
    replace(doc[pno], chars, new)
    return doc, [F("F-EQ-02", pno + 1, "Cần sửa", f"Eq. {m.group(1)} đổi thành Eq. {new} (không tồn tại)")]


def f_table_dup(doc, rng):
    caps = find(doc, re.compile(r"^Table\s*(\d+)\."))
    nums = sorted({int(c[2].group(1)) for c in caps})
    cands = [c for c in caps if int(c[2].group(1)) >= 2 and int(c[2].group(1)) - 1 in nums]
    if not cands:
        return None
    pno, text, m, chars = rng.choice(cands)
    replace(doc[pno], chars, str(int(m.group(1)) - 1))
    return doc, [F("F-CAP-04", pno + 1, "Cần sửa", f"Table {m.group(1)} đổi thành Table {int(m.group(1)) - 1} (trùng)")]


def f_ref_dup(doc, rng):
    start = refs_start(doc)
    hits = find(doc, re.compile(r"^(\d{1,3})\.\s"), range(start, len(doc)))
    cands = [h for h in hits if int(h[2].group(1)) >= 5]
    if start >= len(doc) or not cands:
        return None
    pno, text, m, chars = rng.choice(cands[: len(cands) // 2 + 1])
    replace(doc[pno], chars, str(int(m.group(1)) - 1))
    return doc, [F("F-REF-02", pno + 1, "Cần sửa", f"tài liệu {m.group(1)} đánh số thành {int(m.group(1)) - 1} (trùng)")]


def f_no_conclusion(doc, rng):
    hs = [h for h in headings(doc, 1) if re.search(r"Conclusions?\b", h[1])]
    if len(hs) != 1:
        return None
    pno, text, m, chars = hs[0]
    k = text.index("Conclusion")
    end = k + len("Conclusions" if "Conclusions" in text else "Conclusion")
    replace(doc[pno], chars[k:end], "Further Analysis")
    return doc, [F("N-SEC-12", pno + 1, "Cần sửa", "đề mục Conclusion đổi thành Further Analysis (bài không còn mục kết luận)")]


def f_small_watermark(doc, rng):
    pno = rng.randrange(2, len(doc) - 1)
    p = doc[pno]
    p.insert_text((p.rect.width / 2 - 60, p.rect.height - 18), "Preprint - under review", fontsize=7,
                  fontname="TNR", fontfile=FONT, color=(0.55, 0.55, 0.55))
    return doc, [F("N-PAGE-11", pno + 1, "Cần sửa", "dòng chữ xám nhỏ “Preprint - under review” ở chân trang")]


def f_no_keywords(doc, rng):
    p = doc[0]
    for b in p.get_text("dict")["blocks"]:
        txt = " ".join(s["text"] for ln in b.get("lines", []) for s in ln["spans"])
        if re.match(r"\s*Key\s?words\b", txt):
            p.add_redact_annot(fitz.Rect(b["bbox"]))
            p.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE, graphics=fitz.PDF_REDACT_LINE_ART_NONE)
            return doc, [F("F-FRONT-08", 1, "Cần sửa", "xoá cả khối Keywords")]
    return None


SINGLE = [("scale_0.94", f_scale(0.94)), ("scale_0.97", f_scale(0.97)), ("scale_1.05", f_scale(1.05)),
          ("shrink_one_page", f_shrink_one_page), ("decimal_comma", f_decimal_comma),
          ("vietnamese_caption", f_vietnamese_caption), ("dup_subsection", f_dup_subsection),
          ("dup_section", f_dup_section), ("fig_unmentioned", f_fig_unmentioned),
          ("fig_nonexistent", f_fig_nonexistent), ("eq_nonexistent", f_eq_nonexistent),
          ("table_dup", f_table_dup), ("ref_dup", f_ref_dup), ("no_conclusion", f_no_conclusion),
          ("small_watermark", f_small_watermark), ("no_keywords", f_no_keywords)]
MULTI = [("decimal_comma", "dup_subsection", "fig_nonexistent"), ("vietnamese_caption", "ref_dup", "eq_nonexistent"),
         ("table_dup", "small_watermark", "dup_section"), ("decimal_comma", "fig_unmentioned", "no_keywords"),
         ("dup_subsection", "vietnamese_caption", "table_dup")]


# ------------------------------------------------------------------ main
def bases():
    test = {json.loads(l)["paper"] for l in gzip.open(REPO / "research/layoutnet/outputs/data_v2/test.jsonl.gz", "rt",
                                                     encoding="utf-8")}
    d200 = {f[:-4] for f in os.listdir(REPO / "research/datasets/Dataset_200_Latex")}
    two_column = {"978-3-031-26422-1_28"}           # rejected as a whole (F-PAGE-03): nothing else would run
    return sorted(test - d200 - two_column)


def main():
    rng = random.Random(2026)
    pool = bases()
    rng.shuffle(pool)
    fns = dict(SINGLE)
    plan = [("format", (k,)) for k, _ in SINGLE] + [("format", m) for m in MULTI] + \
           [("consistency", None)] * 30 + [("clean", None)] * 10
    cases, used, nid = [], set(), FIRST_ID
    for kind, what in plan:
        for base in pool:
            if base in used:
                continue
            _CACHE.clear()
            doc = fitz.open(SRC / f"{base}.pdf")
            try:
                if kind == "clean":
                    exp = []
                elif kind == "consistency":
                    exp = consistency_edits(doc, rng)
                    if len(exp) < 1:
                        continue
                else:
                    exp = []
                    for k in what:
                        r = fns[k](doc, rng)
                        if r is None:
                            raise LookupError(k)
                        doc, e = r
                        exp += e
            except (LookupError, StopIteration, ValueError, IndexError):
                continue
            used.add(base)
            cid = f"TC{nid:03d}"
            name = f"{base}_{cid}.pdf"
            doc.save(OUT / name, garbage=3, deflate=True)
            cases.append({"id": cid, "file": name, "base": base, "kind": kind,
                          "recipe": list(what) if what else None, "expect": exp})
            print(cid, kind, what or "", base, [e.get("rule") or e.get("type") for e in exp], flush=True)
            nid += 1
            break
        else:
            print("!! no base paper for", kind, what, file=sys.stderr)
    (OUT / "ground_truth_v2.json").write_text(json.dumps(cases, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(cases), "cases ->", OUT / "ground_truth_v2.json")


if __name__ == "__main__":
    main()
