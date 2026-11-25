"""Phần đầu bài: tên bài, tác giả, Abstract, Keywords và thứ tự của chúng ở trang 1."""
import re

from ..core import Evidence, Finding, Outcome, ev, rule

SMALL_WORDS = {"a", "an", "the", "and", "but", "or", "nor", "for", "so", "yet", "as", "at", "by", "in", "of", "off",
               "on", "per", "to", "up", "via", "vs", "vs.", "with", "from", "into", "onto", "over", "than", "upon",
               # Chicago style: prepositions stay lower case whatever their length
               "about", "above", "across", "after", "against", "along", "among", "around", "before", "behind", "below",
               "beneath", "beside", "between", "beyond", "during", "except", "inside", "like", "near", "outside",
               "past", "since", "through", "throughout", "toward", "towards", "under", "underneath", "until", "versus",
               "within", "without"}


def is_name_like(w):
    """k-means, t-SNE, iPhone, mRNA, word2vec: written that way on purpose, not a capitalisation slip."""
    return any(c.isupper() for c in w[1:]) or any(c.isdigit() for c in w) or bool(re.match(r"^[a-z]-", w))


def _first_ev(ctx, item):
    b = next((x for x in ctx.ir["blocks"] if x.id == item["blocks"][0]), None)
    return ev(b) if b else Evidence(item["page"], item.get("bbox"))


def _close(v, target, tol):
    return v is not None and abs(v - target) <= tol


@rule("F-FRONT-01", "front", "Có tên bài ở trang 1", "Trang đầu phải có tên bài (\\title).", "llncs.cls \\title",
      "error")
def has_title(ctx):
    t = ctx.ir["front"]["title"]
    if t:
        return Outcome(measured=f"“{t['text'][:90]}”")
    return Outcome([Finding("Không tìm thấy tên bài ở trang 1.", [Evidence(1)])])


@rule("F-FRONT-02", "front", "Tên bài cỡ 14 pt, in đậm", "Tên bài LNCS là 14 pt đậm (\\LARGE\\bfseries của llncs.cls).",
      "llncs.cls: title 14 pt bold", "warning")
def title_style(ctx):
    t = ctx.ir["front"]["title"]
    if not t:
        return Outcome(na="Không có tên bài.")
    p = ctx.p("F-FRONT-02")
    target, tol = p.get("size_pt", 14), p.get("tolerance_pt", 0.6)
    out = []
    if not _close(t["font_size"], target, tol):
        out.append(Finding(f"Tên bài cỡ {t['font_size']:.1f} pt, chuẩn LNCS là {target} pt.", [_first_ev(ctx, t)],
                           expected=f"{target} pt", actual=f"{t['font_size']:.1f} pt"))
    if t["style_known"] and t["bold"] < 0.6:
        out.append(Finding("Tên bài không in đậm.", [_first_ev(ctx, t)], expected="đậm", actual="thường"))
    bold = f"đậm {t['bold']:.0%}" if t["style_known"] else "không đọc được kiểu đậm (font Type 3)"
    return Outcome(out, f"{t['font_size']:.2f} pt, {bold}")


@rule("F-FRONT-03", "front", "Tên bài viết hoa kiểu Title Case",
      "LNCS: viết hoa chữ cái đầu mọi từ trong tên bài, trừ mạo từ, giới từ, liên từ ngắn.",
      "Springer LNCS Author Guidelines (capitalization)", "info")
def title_case(ctx):
    t = ctx.ir["front"]["title"]
    if not t:
        return Outcome(na="Không có tên bài.")
    words = re.findall(r"[A-Za-z][A-Za-z0-9'’-]*", t["text"])
    bad = [w for i, w in enumerate(words) if i > 0 and w[0].islower() and w.lower() not in SMALL_WORDS and len(w) > 3
           and not is_name_like(w)]
    if not bad or len(bad) <= max(0, ctx.p("F-FRONT-03").get("allow", 0)):
        return Outcome(measured="đúng Title Case")
    return Outcome([Finding(f"Tên bài có {len(bad)} từ chưa viết hoa chữ cái đầu: {', '.join(bad[:6])}.",
                            [_first_ev(ctx, t)], expected="Title Case", actual=", ".join(bad[:6]))],
                   f"{len(bad)} từ không viết hoa")


@rule("F-FRONT-04", "front", "Có khối tác giả và đơn vị",
      "Ngay dưới tên bài phải có tên tác giả và đơn vị (\\author, \\institute).", "llncs.cls \\author \\institute",
      "error")
def has_authors(ctx):
    f = ctx.ir["front"]
    a = f["authors"]
    if not a:
        return Outcome([Finding("Không tìm thấy khối tác giả/đơn vị ở trang 1.", [Evidence(1)],
                                suggestion="Bản nộp ẩn danh (double-blind) có thể không có tác giả: tắt rule này trong template.")])
    if f["title"] and a["bbox"][1] < f["title"]["bbox"][1]:
        return Outcome([Finding("Khối tác giả nằm phía trên tên bài.", [Evidence(1, a["bbox"])])])
    return Outcome(measured=a["text"][:90])


@rule("F-FRONT-05", "front", "Có Abstract, mở đầu bằng “Abstract.”",
      "Tóm tắt bắt buộc, mở đầu bằng chữ “Abstract.” in đậm (môi trường abstract của llncs.cls).",
      "llncs.cls abstract environment", "error")
def has_abstract(ctx):
    a = ctx.ir["front"]["abstract"]
    if not a:
        return Outcome([Finding("Không tìm thấy phần Abstract ở trang 1–2.", [Evidence(1)])])
    out = []
    if not a["lead_in"]:
        out.append(Finding("Abstract không mở đầu bằng “Abstract.”.", [_first_ev(ctx, a)], severity="warning",
                           expected="Abstract.", actual=a["text"][:30]))
    elif a.get("lead_typo"):
        out.append(Finding(f"Nhãn mở đầu Abstract bị viết sai chính tả/ký tự đặc biệt: “{a['lead_in']}” (chuẩn LNCS: “Abstract.”).",
                           [_first_ev(ctx, a)], severity="warning", expected="Abstract.", actual=a["lead_in"]))
    elif a["lead_in"] != "Abstract.":
        out.append(Finding(f"Abstract mở đầu bằng “{a['lead_in']}”, LNCS dùng “Abstract.” (chữ A hoa, dấu chấm).",
                           [_first_ev(ctx, a)], severity="info", expected="Abstract.", actual=a["lead_in"]))
    if a["lead_in"] and a["style_known"] and not a["lead_bold"]:
        out.append(Finding("Chữ “Abstract.” không in đậm.", [_first_ev(ctx, a)], severity="info"))
    return Outcome(out, f"trang {a['page']}, mở đầu “{a['lead_in'] or a['text'][:12]}”")


@rule("F-FRONT-06", "front", "Abstract dài 150–250 từ", "LNCS: tóm tắt nên dài 150–250 từ.",
      "Springer LNCS Author Guidelines (abstract 150–250 words)", "warning")
def abstract_length(ctx):
    a = ctx.ir["front"]["abstract"]
    if not a:
        return Outcome(na="Không có Abstract.")
    p = ctx.p("F-FRONT-06")
    lo, hi = p.get("min_words", 150), p.get("max_words", 250)
    n = a["n_words"]
    if lo <= n <= hi:
        return Outcome(measured=f"{n} từ")
    return Outcome([Finding(f"Abstract có {n} từ, ngoài khoảng {lo}–{hi} từ của LNCS.", [_first_ev(ctx, a)],
                            expected=f"{lo}–{hi} từ", actual=f"{n} từ",
                            severity="warning" if n < lo * 0.6 or n > hi * 1.2 else "info")], f"{n} từ")


@rule("F-FRONT-07", "front", "Abstract cỡ chữ 9 pt", "Tóm tắt LNCS in cỡ \\small = 9 pt.", "llncs.cls abstract \\small",
      "warning")
def abstract_size(ctx):
    a = ctx.ir["front"]["abstract"]
    if not a:
        return Outcome(na="Không có Abstract.")
    target, tol = ctx.p("F-FRONT-07").get("size_pt", 9), ctx.p("F-FRONT-07").get("tolerance_pt", 0.5)
    if _close(a["font_size"], target, tol):
        return Outcome(measured=f"{a['font_size']:.2f} pt")
    return Outcome([Finding(f"Abstract cỡ {a['font_size']:.1f} pt, chuẩn LNCS là {target} pt.", [_first_ev(ctx, a)],
                            expected=f"{target} pt", actual=f"{a['font_size']:.1f} pt")], f"{a['font_size']:.2f} pt")


@rule("F-FRONT-08", "front", "Có Keywords, mở đầu bằng “Keywords:”",
      "Sau Abstract là danh sách từ khoá (\\keywords) mở đầu bằng “Keywords:”.", "llncs.cls \\keywords", "warning")
def has_keywords(ctx):
    k = ctx.ir["front"]["keywords"]
    if not k:
        return Outcome([Finding("Không tìm thấy danh sách Keywords sau Abstract.", [Evidence(1)])])
    out = []
    if not k["lead_in"]:
        out.append(Finding("Danh sách từ khoá không mở đầu bằng “Keywords:”.", [_first_ev(ctx, k)]))
    elif k.get("lead_typo"):
        out.append(Finding(f"Nhãn mở đầu Keywords bị viết sai chính tả/ký tự đặc biệt: “{k['lead_in']}” (chuẩn LNCS: “Keywords:”).",
                           [_first_ev(ctx, k)], severity="warning", expected="Keywords:", actual=k["lead_in"]))
    elif k["lead_in"] not in ("Keywords:",):
        out.append(Finding(f"Mở đầu “{k['lead_in']}”, LNCS dùng “Keywords:”.", [_first_ev(ctx, k)], severity="info",
                           expected="Keywords:", actual=k["lead_in"]))
    return Outcome(out, f"{len(k['items'])} từ khoá")


@rule("F-FRONT-09", "front", "Số từ khoá và dấu phân cách",
      "LNCS: 3–5 từ khoá (khuyến nghị), phân cách bằng dấu “·” (\\and trong \\keywords).",
      "llncs.cls \\keywords · Springer guidelines", "info")
def keywords_format(ctx):
    k = ctx.ir["front"]["keywords"]
    if not k:
        return Outcome(na="Không có Keywords.")
    p = ctx.p("F-FRONT-09")
    lo, hi = p.get("min_keywords", 3), p.get("max_keywords", 6)
    out, n = [], len(k["items"])
    if not lo <= n <= hi:
        out.append(Finding(f"Có {n} từ khoá, khuyến nghị {lo}–{hi}.", [_first_ev(ctx, k)], expected=f"{lo}–{hi}",
                           actual=str(n)))
    if k["separator"] and k["separator"] != "·":
        out.append(Finding(f"Từ khoá phân cách bằng “{k['separator']}”, LNCS dùng “·”.", [_first_ev(ctx, k)],
                           expected="·", actual=k["separator"]))
    if len(k["separators"]) > 1:
        out.append(Finding(f"Dùng lẫn nhiều dấu phân cách: {' '.join(k['separators'])}.", [_first_ev(ctx, k)]))
    return Outcome(out, f"{n} từ khoá, phân cách “{k['separator'] or '—'}”")


@rule("F-FRONT-10", "front", "Thứ tự phần đầu bài",
      "Thứ tự đúng: Tên bài → Tác giả → Abstract → Keywords → mục 1.", "llncs.cls front matter", "warning")
def front_order(ctx):
    f = ctx.ir["front"]
    seq = []
    for key, name in (("title", "Tên bài"), ("authors", "Tác giả"), ("abstract", "Abstract"), ("keywords", "Keywords")):
        if f[key]:
            seq.append((f[key]["page"], f[key]["bbox"][1], name, f[key]))
    first_sec = next((s for s in ctx.ir["sections"] if s["numbered"]), None)
    if first_sec:
        seq.append((first_sec["page"], first_sec["bbox"][1], "Mục 1", first_sec))
    if len(seq) < 2:
        return Outcome(na="Thiếu các phần đầu bài để so thứ tự.")
    expected = [s[2] for s in seq]
    actual = [s[2] for s in sorted(seq, key=lambda s: (s[0], s[1]))]
    if expected == actual:
        return Outcome(measured=" → ".join(actual))
    return Outcome([Finding(f"Thứ tự phần đầu bài là {' → '.join(actual)}.", [Evidence(1)],
                            expected=" → ".join(expected), actual=" → ".join(actual))], " → ".join(actual))


ORCID_RE = re.compile(r"\b\d{4}-\d{4}-\d{4}-\d{3}[\dX]\b")
MATH_CHARS = set("=∑∫≤≥±×∈∉∀∃∂∇√∞≈≠⊂⊆∪∩αβγδεθλμσπφψωΣΠΩ")


def _title_text(ctx):
    t = ctx.ir["front"]["title"]
    return re.sub(r"\s*[\*⋆†‡]+\s*$", "", t["text"]).strip() if t else None


def running_heads(ctx, parity=None):
    """Header line of each page after the first: short text above the text area (page number + author or title)."""
    out = {}
    for b in ctx.ir["blocks"]:
        pg = ctx.ir["pages"][b.page - 1]
        if b.page == 1 or (parity is not None and b.page % 2 != parity) or b.bbox[3] > 0.14 * pg["height"]:
            continue
        if b.label in ("ignore", "body_text", "author_block", "title") and len(b.word_ids) <= 30:
            text = re.sub(r"^\d+\s+|\s+\d+$", "", b.text).strip()
            if text:
                out.setdefault(b.page, []).append((b, text))
    return out


@rule("N-FRONT-11", "front", "Tên bài không quá dài",
      "Tên bài nên ngắn gọn, không quá ~20 từ, để dễ đọc, dễ trích dẫn và vừa dòng đầu trang.",
      "Springer LNCS Author Guidelines (concise title)", "info")
def title_length(ctx):
    t = _title_text(ctx)
    if not t:
        return Outcome(na="Không có tên bài.")
    n, limit = len(t.split()), ctx.p("N-FRONT-11").get("max_words", 20)
    if n <= limit:
        return Outcome(measured=f"{n} từ")
    return Outcome([Finding(f"Tên bài dài {n} từ.", [_first_ev(ctx, ctx.ir["front"]["title"])], expected=f"≤ {limit} từ",
                            actual=f"{n} từ")], f"{n} từ")


@rule("N-FRONT-13", "front", "Có ORCID tác giả",
      "Springer khuyến khích ghi ORCID của tác giả (\orcidID{…}), hiện thành biểu tượng hoặc mã 0000-0000-0000-0000.",
      "Springer LNCS Author Guidelines (ORCID)", "info")
def orcid(ctx):
    a = ctx.ir["front"]["authors"]
    if not a:
        return Outcome(na="Không có khối tác giả (bản ẩn danh?).")
    links = [ln for ln in ctx.ir.get("links", []) if "orcid.org" in ln["uri"].lower()]
    ids = ORCID_RE.findall(a["text"])
    if links or ids:
        return Outcome(measured=f"{max(len(links), len(ids))} ORCID")
    return Outcome([Finding("Không thấy ORCID của tác giả nào.", [_first_ev(ctx, a)], expected="có ORCID",
                            actual="không có", confidence=0.8, suggestion="Thêm \orcidID{0000-…} sau tên tác giả.")])


@rule("N-FRONT-15", "front", "Abstract không có công thức, hình",
      "Abstract là đoạn văn thuần: không có công thức hiển thị, hình hay bảng, hạn chế ký hiệu toán.",
      "Springer LNCS Author Guidelines (abstract)", "info")
def abstract_plain(ctx):
    a = ctx.ir["front"]["abstract"]
    if not a:
        return Outcome(na="Không có Abstract.")
    ab = [b for b in ctx.ir["blocks"] if b.id in a["blocks"]]
    top, bottom = min(b.bbox[1] for b in ab), max(b.bbox[3] for b in ab)
    inside = [b for b in ctx.ir["blocks"] if b.page == a["page"] and b.label in ("equation", "figure", "table")
              and b.bbox[1] >= top - 2 and b.bbox[3] <= bottom + 2]
    math = sum(1 for ch in a["text"] if ch in MATH_CHARS)
    out = [Finding(f"Abstract chứa {('công thức' if b.label == 'equation' else 'hình' if b.label == 'figure' else 'bảng')}.",
                   [ev(b)]) for b in inside[:3]]
    if math > 6:
        out.append(Finding(f"Abstract dùng nhiều ký hiệu toán ({math} ký hiệu).", [_first_ev(ctx, a)], confidence=0.7))
    return Outcome(out, f"{math} ký hiệu toán")


@rule("N-FRONT-16", "front", "Có tên bài rút gọn khi tên dài",
      "Tên bài dài phải có bản rút gọn (\titlerunning) cho dòng đầu trang lẻ, nếu không dòng đầu trang sẽ tràn.",
      "llncs.cls \titlerunning", "info")
def title_running(ctx):
    t = _title_text(ctx)
    if not t:
        return Outcome(na="Không có tên bài.")
    limit = ctx.p("N-FRONT-16").get("max_chars", 75)
    if len(t) <= limit:
        return Outcome(measured=f"tên bài {len(t)} ký tự, vừa dòng đầu trang")
    heads = [(b, text) for items in running_heads(ctx, parity=1).values() for b, text in items]
    if not heads:
        return Outcome(na="Không thấy dòng đầu trang ở trang lẻ.")
    key = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())
    tw = ctx.ir["body"].get("text_width") or 346
    bad = [(b, text) for b, text in heads if len(key(text)) >= 0.9 * len(key(t)) or b.bbox[2] - b.bbox[0] > tw + 4]
    if not bad:
        return Outcome(measured=f"dòng đầu trang dùng tên rút gọn “{heads[0][1][:60]}”")
    b, text = bad[0]
    return Outcome([Finding(f"Tên bài dài {len(t)} ký tự nhưng dòng đầu trang lẻ in nguyên tên.", [ev(b)],
                            expected="tên rút gọn (\titlerunning)", actual=text[:80])])


def _author_lines(ctx):
    """Lines of the author block (names, affiliations, e-mails) as (block, text)."""
    a = ctx.ir["front"]["authors"]
    if not a:
        return []
    ids = set(a["blocks"])
    return [(b, ln["text"]) for b in ctx.ir["blocks"] if b.id in ids for ln in (b.lines or [{"text": b.text}])]


ORDINAL_RE = re.compile(r"(?:^|\s)(\d{1,2}(?:st|nd|rd|th))\s+(?:Given\s+Name|[A-Z][a-zà-ỹ'’\-]+)")


@rule("N-FRONT-20", "front", "Tên tác giả không có tiền tố thứ tự",
      "Tên tác giả không mang tiền tố “1st”, “2nd”, “3rd”… (dấu vết của mẫu IEEE). Thứ tự tác giả là thứ tự ghi tên.",
      "llncs.cls \author", "warning")
def author_ordinals(ctx):
    lines = _author_lines(ctx)
    if not lines:
        return Outcome(na="Không có khối tác giả (bản ẩn danh?).")
    bad = [(b, m.group(1), t) for b, t in lines for m in [ORDINAL_RE.search(t)] if m]
    if not bad:
        return Outcome(measured=f"{len(lines)} dòng tác giả/đơn vị")
    b, tag, text = bad[0]
    return Outcome([Finding(f"Tên tác giả có tiền tố thứ tự “{tag}” (ví dụ “{text[:50]}”).", [ev(b, text[:80])],
                            expected="Tên Họ", actual=text[:60],
                            suggestion="Bài đang dùng phần tác giả của mẫu IEEE: chuyển sang \author{…\and…} của llncs.")],
                   f"{len(bad)} dòng có tiền tố")


# "{first.last}@kuleuven.be" reaches us as two words: "{first.last} @kuleuven.be"
EMAIL_RE = re.compile(r"[\w.+\-}]*\s?@[\w\-]+(?:\.[\w\-]+)+")


@rule("N-FRONT-21", "front", "Có email liên hệ",
      "Khối tác giả có email của ít nhất tác giả liên hệ (\email trong \institute).",
      "llncs.cls \email · Springer LNCS Author Guidelines", "info")
def has_email(ctx):
    a = ctx.ir["front"]["authors"]
    if not a:
        return Outcome(na="Không có khối tác giả (bản ẩn danh?).")
    page1 = " ".join(b.text for b in ctx.ir["blocks"] if b.page == 1)       # some put it in a footnote
    mails = EMAIL_RE.findall(a["text"]) or EMAIL_RE.findall(page1) or \
        [ln["uri"] for ln in ctx.ir.get("links", []) if ln["uri"].lower().startswith("mailto:")]
    if mails:
        return Outcome(measured=f"{len(mails)} email")
    return Outcome([Finding("Không thấy email liên hệ của tác giả nào ở trang 1.", [_first_ev(ctx, a)],
                            expected="ít nhất một email", actual="không có",
                            suggestion="Thêm \email{…} trong \institute cho tác giả liên hệ.")])


ORG_WORDS_RE = re.compile(r"univ|institut|college|school|academ|department|faculty|lab|cent(er|re)|hospital|company|"
                          r"corporation|inc\b|ltd|gmbh|research|foundation|ministry|agency|council|polytechn", re.I)
ACRONYM_LINE_RE = re.compile(r"^\W*\d*\W*([A-Z][A-Z0-9&]{1,7})\W*(?:,\s*[A-Z][\w\s]+)?\W*$")
KNOWN_ACRONYMS = {"MIT", "CMU", "ETH", "EPFL", "KAIST", "POSTECH", "UCLA", "UCL", "UCSD", "UIUC", "NTU", "NUS", "KTH",
                  "INRIA", "CNRS", "CSIRO", "IIT", "IISC", "HKUST", "TUM", "DFKI", "KAUST", "NVIDIA", "IBM", "FPT",
                  "VNU", "HUST", "RIKEN", "NII", "AIST", "CERN", "NASA", "SAP", "ByteDance".upper()}


@rule("N-FRONT-22", "front", "Đơn vị không chỉ là chữ viết tắt",
      "Tên đơn vị (\institute) phải viết đầy đủ; chữ viết tắt như “AVR3” không cho biết đơn vị là gì.",
      "llncs.cls \institute · Springer LNCS Author Guidelines", "info")
def affiliation_spelled_out(ctx):
    lines = _author_lines(ctx)
    if not lines:
        return Outcome(na="Không có khối tác giả (bản ẩn danh?).")
    bad = []
    for b, t in lines:
        m = ACRONYM_LINE_RE.match(t.strip())
        if m and len(m.group(1)) >= 3 and m.group(1).upper() not in KNOWN_ACRONYMS and not ORG_WORDS_RE.search(t) \
                and "@" not in t:                      # two letters is usually a state code ("MI", "CA")
            bad.append((b, m.group(1)))
    if not bad:
        return Outcome(measured=f"{len(lines)} dòng tác giả/đơn vị")
    return Outcome([Finding(f"Đơn vị chỉ ghi chữ viết tắt “{acr}”.", [ev(b, acr)], expected="tên đơn vị đầy đủ",
                            actual=acr, confidence=0.7) for b, acr in bad[:5]])


@rule("N-FRONT-23", "front", "Abstract không có trích dẫn",
      "Abstract đứng độc lập (được đăng riêng trên các trang chỉ mục), nên không trích dẫn [n] hay (Tác giả, năm).",
      "Springer LNCS Author Guidelines (abstract)", "info")
def abstract_no_citations(ctx):
    from .references import AUTHOR_YEAR_RE, NUMERIC_CITE_RE
    a = ctx.ir["front"]["abstract"]
    if not a:
        return Outcome(na="Không có Abstract.")
    hits = NUMERIC_CITE_RE.findall(a["text"]) + [m.group(0) for m in AUTHOR_YEAR_RE.finditer(a["text"])]
    if not hits:
        return Outcome(measured="không có trích dẫn")
    return Outcome([Finding(f"Abstract có trích dẫn {', '.join(hits[:3])}.", [_first_ev(ctx, a)], expected="không trích dẫn",
                            actual=hits[0], suggestion="Bỏ trích dẫn khỏi Abstract; nêu tên phương pháp nếu cần.")],
                   f"{len(hits)} trích dẫn")


SELF_CITE_RE = re.compile(r"\b(?:our|my)\s+(?:previous|prior|earlier|recent|preliminary)\s+(?:work|paper|study|studies|"
                          r"publication|version|results?)s?\b|\bin\s+our\s+(?:previous|prior|earlier)\b|"
                          r"\bwe\s+(?:have\s+)?previously\s+(?:proposed|presented|introduced|showed|shown)\b", re.I)


@rule("N-FRONT-24", "front", "Bài ẩn danh không lộ tác giả",
      "Bản nộp bình duyệt ẩn danh (double-blind) không có tên tác giả, đơn vị, email, và không tự trích kiểu "
      "“our previous work [3]”. Chỉ chạy khi chọn “Ẩn danh” lúc tải bài.",
      "Springer LNCS: anonymised submissions (theo call for papers)", "error")
def anonymous(ctx):
    if not ctx.p("N-FRONT-24").get("force"):
        return Outcome(na="Chỉ kiểm tra khi chọn “Ẩn danh” lúc tải bài.")
    out = []
    a = ctx.ir["front"]["authors"]
    if a:
        out.append(Finding("Bài ẩn danh nhưng còn khối tác giả/đơn vị ở trang 1.", [_first_ev(ctx, a)],
                           expected="không có tác giả", actual=a["text"][:60],
                           suggestion="Thay bằng \\author{Anonymous} \\institute{Anonymous} khi nộp bản bình duyệt."))
    page1 = [b for b in ctx.ir["blocks"] if b.page == 1]
    mail = next(((b, m.group(0)) for b in page1 for m in [EMAIL_RE.search(b.text)] if m), None)
    if mail:
        out.append(Finding(f"Trang 1 còn email “{mail[1].strip()}”.", [ev(mail[0], mail[1])], expected="không có email",
                           actual=mail[1].strip()))
    for b in ctx.blocks("body_text", "abstract_block"):
        m = SELF_CITE_RE.search(b.text)
        if m:
            out.append(Finding(f"Trang {b.page}: câu tự trích “{m.group(0)}” làm lộ tác giả.", [ev(b, m.group(0))],
                               severity="warning", expected="trích ở ngôi thứ ba", actual=m.group(0),
                               suggestion="Viết “Smith et al. [3] showed…” thay vì “our previous work [3]”."))
    return Outcome(out[:10], "đã ẩn danh" if not out else f"{len(out)} chỗ lộ tác giả")
