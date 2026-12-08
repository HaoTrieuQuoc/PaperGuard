"""Cách viết: dấu thập phân, tiếng Việt sót lại trong bài tiếng Anh, chữ viết tắt chưa định nghĩa."""
import re
from collections import Counter

from ...preflight import VI_ONLY, VI_WORD_RE
from ..core import Finding, Outcome, ev, rule
from .typography import SMALL_OK_RE

TEXT_LABELS = ("body_text", "abstract_block", "caption", "table", "section_heading", "title", "keywords_block")

# "0,85" or "12,5 %": a decimal comma. "1,000" (thousands) and "[1,2]" / "(1,2)" (citations, pairs) are not.
# "{0,1}", "[0,1]", "(0,1)" are sets, intervals and pairs, not decimals
DEC_ZERO_RE = re.compile(r"(?<![\w\[({,.\-])0,\d{1,4}(?![\d,}\])])")
DEC_UNIT_RE = re.compile(r"(?<![\w\[({,.\-])[1-9]\d{0,2},\d{1,2}(?=\s?(?:%|dB|ms|GB|MB|pt|cm|mm)\b|\s?%)")


def _in_brackets(text, m):
    """"{ 0,1 }": spans of a formula in different fonts are joined with spaces, so the brace is not next to the digit."""
    before, after = text[:m.start()].rstrip(), text[m.end():].lstrip()
    return before[-1:] in ("{", "[", "(") or after[:1] in ("}", "]", ")")


@rule("N-WRITE-01", "writing", "Dấu thập phân là dấu chấm",
      "Bài tiếng Anh viết số thập phân bằng dấu chấm (0.85), không dùng dấu phẩy kiểu tiếng Việt (0,85).",
      "Springer LNCS Author Guidelines (English) · SI/ISO 80000 trong văn bản tiếng Anh", "warning")
def decimal_separator(ctx):
    hits = []
    for b in ctx.blocks("body_text", "abstract_block", "caption", "table"):
        for rx in (DEC_ZERO_RE, DEC_UNIT_RE):
            hits += [(b, m.group(0)) for m in rx.finditer(b.text) if not _in_brackets(b.text, m)]
    if not hits:
        return Outcome(measured="không thấy số thập phân viết bằng dấu phẩy")
    by_block = {}
    for b, t in hits:
        by_block.setdefault(b.id, (b, []))[1].append(t)
    return Outcome([Finding(f"Trang {b.page}: số thập phân viết bằng dấu phẩy ({', '.join(ts[:4])}).", [ev(b, ts[0])],
                            expected=ts[0].replace(",", "."), actual=ts[0],
                            suggestion="Đổi dấu phẩy thập phân thành dấu chấm trong bảng, hình và thân bài.")
                    for b, ts in list(by_block.values())[:10]], f"{len(hits)} số dùng dấu phẩy thập phân")


def _vi_words(text):
    return [w for w in VI_WORD_RE.findall(text) if VI_ONLY & set(w.lower())]


@rule("N-WRITE-02", "writing", "Không lẫn tiếng Việt trong bài",
      "Bài LNCS viết bằng tiếng Anh: câu, caption, đề mục, bảng không còn sót tiếng Việt (tên riêng thì được).",
      "Springer LNCS Author Guidelines (papers in English)", "warning")
def vietnamese_text(ctx):
    bad = []
    for b in ctx.blocks(*TEXT_LABELS):
        if SMALL_OK_RE.match(b.text):
            continue                                  # thanking "Nguyễn Văn A" is a name, not Vietnamese prose
        words = _vi_words(b.text)
        lower = [w for w in words if w[0].islower()]  # names are capitalised; Vietnamese sentences are not
        if len(lower) >= 3 or (b.label in ("section_heading", "title") and len(words) >= 2 and lower):
            bad.append((b, words))
    if not bad:
        return Outcome(measured="không thấy tiếng Việt trong bài")
    label_vi = {"body_text": "đoạn văn", "abstract_block": "Abstract", "caption": "caption", "table": "bảng",
                "section_heading": "đề mục", "title": "tên bài", "keywords_block": "Keywords"}
    return Outcome([Finding(f"Trang {b.page}: {label_vi.get(b.label, b.label)} còn tiếng Việt "
                            f"(“{' '.join(ws[:5])}…”).", [ev(b)], expected="tiếng Anh", actual=" ".join(ws[:6]),
                            suggestion="Dịch phần này sang tiếng Anh, kể cả nhãn trong bảng và caption.")
                    for b, ws in bad[:10]], f"{len(bad)} khối có tiếng Việt")


ACR_RE = re.compile(r"\b([A-Z][A-Z0-9]{1,6})s?\b")
DEFINED_RE = re.compile(r"\(\s*([A-Z][A-Za-z0-9\-]{1,7}?)s?\s*\)")
COMMON_ACRONYMS = {
    "AI", "ML", "PDF", "GPU", "GPUS", "CPU", "TPU", "RAM", "URL", "HTTP", "HTTPS", "API", "SQL", "XML", "JSON", "HTML",
    "RGB", "USA", "UK", "EU", "UN", "IEEE", "ACM", "LNCS", "ID", "OK", "PHD", "II", "III", "IV", "VI", "VII", "VIII",
    "IX", "XI", "XII", "AND", "OR", "NOT", "XOR", "GB", "MB", "KB", "TB", "NP", "PC", "OS", "DNA", "RNA", "COVID",
    "CV", "NLP", "TV", "GPS", "USB", "CSV", "PNG", "JPEG", "ASCII", "UTF", "ISO", "MIT", "NASA", "FPS", "QR", "IT",
    "CEO", "PCA", "ROC", "AUC", "SGD", "ReLU", "MSE", "MAE", "RMSE", "FLOPS", "FLOP", "ACC", "LTD", "INC", "ETC",
}


@rule("N-WRITE-03", "writing", "Chữ viết tắt được định nghĩa ở lần dùng đầu",
      "Chữ viết tắt (CNN, LSTM…) phải được viết đầy đủ ở lần dùng đầu tiên, ví dụ “Convolutional Neural Network (CNN)”.",
      "Springer LNCS Author Guidelines (abbreviations) · văn phong khoa học", "info")
def acronyms_defined(ctx):
    blocks = ctx.blocks("abstract_block", "body_text")
    if not blocks:
        return Outcome(na="Không có thân bài.")
    text = " ".join(b.text for b in blocks)
    defined = {m.upper() for m in DEFINED_RE.findall(text)}
    cited = " ".join(e["text"] for e in ctx.ir["references"]["entries"])     # model/dataset names from cited titles
    uses = Counter(m for b in blocks for m in ACR_RE.findall(b.text))
    first = {}
    for b in blocks:
        for m in ACR_RE.findall(b.text):
            first.setdefault(m, b)
    bad = [a for a, n in uses.most_common() if n >= 3 and a.upper() not in defined and a.upper() not in COMMON_ACRONYMS
           and not re.fullmatch(r"[IVXLC]+", a) and not re.search(rf"\b{re.escape(a)}\b", cited)
           and sum(c.isalpha() for c in a) >= 2]
    if not bad:
        return Outcome(measured=f"{len(uses)} chữ viết tắt, {len(defined)} đã định nghĩa")
    return Outcome([Finding(f"“{a}” dùng {uses[a]} lần nhưng chưa thấy viết đầy đủ “… ({a})”.", [ev(first[a], a)],
                            expected=f"tên đầy đủ ({a})", actual=a, confidence=0.7)
                    for a in bad[:8]], f"{len(bad)} chữ viết tắt chưa định nghĩa")
