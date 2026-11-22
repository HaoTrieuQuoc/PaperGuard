"""Tài liệu tham khảo: đề mục, đánh số, kiểu số, năm, kiểu tác giả LNCS, trùng lặp, cỡ chữ, DOI."""
import re
from difflib import SequenceMatcher

from ..core import Finding, Outcome, ev, rule
from ._numbering import check_sequence, unreadable_pages

YEAR_RE = re.compile(r"\b(1[6-9]\d\d|20[0-4]\d)[a-z]?\b")
SPLNCS_AUTHOR_RE = re.compile(r"^(?:[\w'’\-]+(?:\s[\w'’\-]+){0,3}),\s(?:[A-Z]\.|[A-Z][a-z]?\.-?[A-Z]?\.?)")
DOI_RE = re.compile(r"\b10\.\d{4,9}/\S+")


def _entries(ctx):
    return ctx.ir["references"]["entries"]


def _strip_num(t):
    return re.sub(r"^\[?\d{1,3}[\].]\s*", "", t)


def _title_key(t):
    """splncs04 entry = "Authors: Title. Venue (year)" -> normalised title (falls back to the whole entry)."""
    t = _strip_num(t)
    title = t.split(":", 1)[1] if ":" in t[:300] else t
    title = re.split(r"\.\s+(?:In:|In |arXiv|Proceedings|Journal|IEEE|ACM|Springer|pp\.)", title)[0]
    return re.sub(r"[^a-z0-9 ]", "", title.lower()).strip()[:150]


@rule("F-REF-01", "references", "Có mục “References” không đánh số",
      "Danh mục tài liệu đặt dưới đề mục “References”, không đánh số (\\bibliography với splncs04).",
      "llncs.cls thebibliography · splncs04", "warning")
def refs_heading(ctx):
    h = next((s for s in ctx.ir["sections"] if s["canonical"] == "references"), None)
    if not h:
        if _entries(ctx):
            return Outcome([Finding("Không tìm thấy đề mục References.", [])])
        # no heading and no list at all: the paper has no bibliography (F-SEC-01 names the missing section too)
        from .sections import where_missing
        return Outcome([Finding("Bài không có mục References và danh mục tài liệu tham khảo.",
                                [where_missing(ctx, "references")], expected="References", actual="không có")])
    out = []
    if h["numbered"]:
        out.append(Finding(f"Đề mục “{h['text']}” được đánh số.", [ev(h)], expected="References", actual=h["text"]))
    if h["title"].rstrip(":") != "References":
        out.append(Finding(f"Đề mục là “{h['title']}”, LNCS dùng “References”.", [ev(h)], severity="info",
                           expected="References", actual=h["title"]))
    return Outcome(out, f"“{h['text']}” trang {h['page']}")


@rule("F-REF-02", "references", "Tài liệu đánh số liên tục từ 1",
      "Các mục trong danh mục đánh số 1, 2, 3, … liên tục (kiểu số của splncs04).", "splncs04.bst", "error")
def refs_numbering(ctx):
    es = _entries(ctx)
    if not es:
        return Outcome(na="Không có danh mục tài liệu.")
    nums = [e for e in es if e["number"] is not None]
    if not nums:
        return Outcome(na="Danh mục không đánh số (kiểu tác giả–năm).")
    out = check_sequence(nums, "Tài liệu", confidence=0.85, blind=unreadable_pages(ctx))
    return Outcome(out[:10], f"{len(nums)} tài liệu, số {nums[0]['number']}–{nums[-1]['number']}")


@rule("F-REF-03", "references", "Kiểu đánh số thống nhất",
      "Mọi mục dùng cùng một kiểu số; splncs04 in “1.”, một số template dùng “[1]”.", "splncs04.bst", "warning")
def refs_style(ctx):
    r = ctx.ir["references"]
    if not r["entries"]:
        return Outcome(na="Không có danh mục tài liệu.")
    styles = r.get("styles") or {}
    measured = ", ".join(f"“{k}” × {v}" for k, v in styles.items()) or "không đánh số"
    out = []
    if len(styles) > 1:
        minority = min(styles, key=styles.get)
        bad = [e for e in r["entries"] if e["style"] == minority]
        out.append(Finding(f"Danh mục dùng lẫn kiểu số {' và '.join(styles)}.", [ev(e) for e in bad[:4]]))
    expected = ctx.p("F-REF-03").get("expected_style")
    if expected and styles and max(styles, key=styles.get) != expected:
        out.append(Finding(f"Danh mục đánh số kiểu “{max(styles, key=styles.get)}”, template yêu cầu “{expected}”.",
                           [ev(r["entries"][0])], severity="info", expected=expected))
    return Outcome(out, measured)


@rule("F-REF-04", "references", "Mỗi tài liệu có năm xuất bản", "Mỗi mục phải có năm xuất bản.",
      "splncs04.bst (year)", "warning")
def refs_year(ctx):
    es = _entries(ctx)
    if not es:
        return Outcome(na="Không có danh mục tài liệu.")
    bad = [e for e in es if not YEAR_RE.search(e["text"])]
    if not bad:
        return Outcome(measured=f"{len(es)}/{len(es)} mục có năm")
    return Outcome([Finding(f"Tài liệu “{_strip_num(e['text'])[:70]}” không có năm xuất bản.", [ev(e)], confidence=0.85)
                    for e in bad[:10]], f"{len(es) - len(bad)}/{len(es)} mục có năm")


@rule("F-REF-05", "references", "Tác giả theo kiểu LNCS “Họ, T.”",
      "splncs04 ghi tác giả dạng “Họ, Tên viết tắt.” (ví dụ “Smith, J., Doe, A.:”).", "splncs04.bst author format",
      "info")
def refs_author_style(ctx):
    es = [e for e in _entries(ctx) if len(e["text"]) > 30]
    if not es:
        return Outcome(na="Không có danh mục tài liệu.")
    bad = [e for e in es if not SPLNCS_AUTHOR_RE.match(_strip_num(e["text"]))]
    share = 1 - len(bad) / len(es)
    measured = f"{share:.0%} mục đúng kiểu “Họ, T.”"
    if share >= ctx.p("F-REF-05").get("min_share", 0.9) or len(bad) <= 1:
        return Outcome(measured=measured)
    return Outcome([Finding(f"{len(bad)} mục không theo kiểu tác giả “Họ, T.” (ví dụ “{_strip_num(bad[0]['text'])[:60]}”).",
                            [ev(e) for e in bad[:5]], confidence=0.7,
                            suggestion="Dùng \\bibliographystyle{splncs04}.")], measured)


@rule("F-REF-06", "references", "Không trùng lặp tài liệu", "Một tài liệu không được liệt kê hai lần.",
      "Tính nhất quán danh mục", "warning")
def refs_duplicates(ctx):
    es = _entries(ctx)
    if len(es) < 2:
        return Outcome(na="Danh mục quá ngắn.")
    norm = [_title_key(e["text"]) for e in es]
    out, seen = [], set()
    for i in range(len(es)):
        for j in range(i + 1, len(es)):
            if j in seen or len(norm[i]) < 25 or len(norm[j]) < 25:
                continue
            if SequenceMatcher(None, norm[i], norm[j]).quick_ratio() > 0.9 and \
                    SequenceMatcher(None, norm[i], norm[j]).ratio() > 0.9:
                seen.add(j)
                out.append(Finding(f"Tài liệu {es[i]['number'] or i + 1} và {es[j]['number'] or j + 1} có vẻ trùng nhau.",
                                   [ev(es[i]), ev(es[j])], confidence=0.8))
    return Outcome(out[:10], f"{len(out)} cặp trùng")


@rule("F-REF-07", "references", "Danh mục cỡ chữ 9 pt", "Danh mục tài liệu LNCS in cỡ \\small = 9 pt.",
      "llncs.cls thebibliography \\small", "warning")
def refs_size(ctx):
    r = ctx.ir["references"]
    if not r["entries"]:
        return Outcome(na="Không có danh mục tài liệu.")
    p = ctx.p("F-REF-07")
    target, tol = p.get("size_pt", 9), p.get("tolerance_pt", 0.5)
    if abs(r["font_size"] - target) <= tol:
        return Outcome(measured=f"{r['font_size']:.2f} pt")
    return Outcome([Finding(f"Danh mục tài liệu cỡ {r['font_size']:.1f} pt.", [ev(r["entries"][0])],
                            expected=f"{target} pt", actual=f"{r['font_size']:.1f} pt")], f"{r['font_size']:.2f} pt")


@rule("F-REF-08", "references", "DOI đúng định dạng",
      "DOI (nếu có) phải có dạng 10.xxxx/…, không bị ngắt dòng hay dính ký tự lạ.", "Springer reference guidelines",
      "info")
def refs_doi(ctx):
    es = _entries(ctx)
    with_doi = [e for e in es if "doi" in e["text"].lower()]
    if not with_doi:
        return Outcome(na="Không có DOI trong danh mục.")
    bad = [e for e in with_doi if not DOI_RE.search(e["text"].replace(" ", ""))]
    if not bad:
        return Outcome(measured=f"{len(with_doi)} DOI hợp lệ")
    return Outcome([Finding(f"Mục “{_strip_num(e['text'])[:60]}” có chữ DOI nhưng không đọc được DOI hợp lệ.", [ev(e)],
                            confidence=0.7) for e in bad[:8]], f"{len(bad)}/{len(with_doi)} DOI lỗi")


AUTHOR_YEAR_RE = re.compile(r"\(\s*(?:see\s+)?[A-Z][\w'’\-]+(?:\s+et\s+al\.?|\s+(?:and|&)\s+[A-Z][\w'’\-]+)?,?\s+"
                            r"(?:19|20)\d\d[a-z]?\s*[;)]")
NUMERIC_CITE_RE = re.compile(r"\[\s*\d{1,3}(?:\s*[,–\-]\s*\d{1,3})*\s*\]")


@rule("N-REF-11", "references", "Trích dẫn dạng số",
      "LNCS (splncs04) trích dẫn bằng số trong ngoặc vuông [1], [2–4], không dùng kiểu (Tác giả, năm).",
      "splncs04.bst · Springer LNCS Author Guidelines", "info")
def numeric_citations(ctx):
    num = ay = 0
    first = None
    for b in ctx.blocks("body_text"):
        num += len(NUMERIC_CITE_RE.findall(b.text))
        hits = AUTHOR_YEAR_RE.findall(b.text)
        if hits and first is None:
            first = (b, AUTHOR_YEAR_RE.search(b.text).group(0))
        ay += len(hits)
    if num + ay == 0:
        return Outcome(na="Không thấy trích dẫn trong thân bài.")
    measured = f"{num} trích dẫn dạng số, {ay} dạng tác giả–năm"
    if ay <= max(3, num):
        return Outcome(measured=measured)
    return Outcome([Finding(f"Bài trích dẫn kiểu tác giả–năm (ví dụ “{first[1]}”) thay vì số [n].", [ev(first[0], first[1])],
                            expected="[1], [2–4]", actual="(Tác giả, năm)",
                            suggestion="Dùng \\bibliographystyle{splncs04} và \\cite{…} để có trích dẫn dạng số.")], measured)


NARRATIVE_AY_RE = re.compile(r"\b[A-Z][\w'’\-]+(?:\s+et\s+al\.?|\s+(?:and|&)\s+[A-Z][\w'’\-]+)\s+\((?:19|20)\d\d[a-z]?\)")


@rule("N-REF-12", "references", "Không trộn kiểu trích dẫn",
      "Trích dẫn bằng số [n]; không có trích dẫn kiểu tác giả–năm “(Smith et al., 2020)” lẫn vào "
      "(bài chỉ dùng tác giả–năm được nhắc như gợi ý).",
      "splncs04.bst · Springer LNCS Author Guidelines", "warning")
def mixed_citations(ctx):
    num, hits = 0, []
    for b in ctx.blocks("body_text"):
        num += len(NUMERIC_CITE_RE.findall(b.text))
        # a person's name with "et al.", "and" or a comma: "(SV-COMP 2023)" names a competition, not a citation
        hits += [(b, m.group(0)) for rx in (AUTHOR_YEAR_RE, NARRATIVE_AY_RE) for m in rx.finditer(b.text)
                 if re.search(r"et\s+al|\sand\s|&|,", m.group(0))]
    measured = f"{num} trích dẫn dạng số, {len(hits)} dạng tác giả–năm"
    if len(hits) > num:                             # mostly author-year (was N-REF-11): a style hint, not scored
        if len(hits) <= 3:
            return Outcome(measured=measured) if num else Outcome(na="Không thấy trích dẫn trong thân bài.")
        b, t = hits[0]
        return Outcome([Finding(f"Bài trích dẫn kiểu tác giả–năm (ví dụ “{t.strip()}”) thay vì số [n].", [ev(b, t.strip())],
                                expected="[1], [2–4]", actual="(Tác giả, năm)", severity="info",
                                suggestion="Dùng \\bibliographystyle{splncs04} và \\cite{…} để có trích dẫn dạng số.")],
                       measured)
    if num == 0:
        return Outcome(na="Không thấy trích dẫn trong thân bài.")
    if not hits:
        return Outcome(measured=measured)
    return Outcome([Finding(f"Trích dẫn kiểu tác giả–năm “{t.strip()}” lẫn trong bài trích dẫn bằng số.", [ev(b, t.strip())],
                            expected="[n]", actual=t.strip(), suggestion="Thay bằng \cite{…} để ra số [n].")
                    for b, t in hits[:8]], measured)


NO_SPACE_CITE_RE = re.compile(r"[A-Za-z]{3,}\[\s*\d{1,3}(?:\s*[,–\-]\s*\d{1,3})*\s*\]")


@rule("N-REF-13", "references", "Có khoảng trắng trước trích dẫn",
      "Trích dẫn cách chữ đứng trước một khoảng trắng (không ngắt dòng): “method [3]”, không viết dính “method[3]”.",
      "Springer LNCS Author Guidelines · LaTeX: method~\\cite{…}", "info")
def cite_spacing(ctx):
    hits = [(b, m.group(0)) for b in ctx.blocks("body_text", "caption") for m in NO_SPACE_CITE_RE.finditer(b.text)]
    if not hits:
        return Outcome(measured="trích dẫn đều có khoảng trắng phía trước")
    return Outcome([Finding(f"{len(hits)} trích dẫn viết dính vào chữ trước (ví dụ “{hits[0][1]}”).",
                            [ev(b, t) for b, t in hits[:4]], expected="chữ [n]", actual=hits[0][1],
                            suggestion="Trong LaTeX gõ method~\\cite{key} (dấu ~ là khoảng trắng không ngắt dòng).")],
                   f"{len(hits)} trích dẫn dính chữ")


URL_RE = re.compile(r"\b(?:https?://|www\.)\S+", re.I)


@rule("N-REF-14", "references", "Không có URL trần trong thân bài",
      "Đường dẫn web đặt ở chú thích cuối trang (footnote) hoặc danh mục tài liệu, không dán thẳng vào câu.",
      "Springer LNCS Author Guidelines (URLs in footnotes or references)", "info")
def bare_urls(ctx):
    size = ctx.ir["body"].get("font_size") or 10
    hits = [(b, m.group(0)) for b in ctx.blocks("body_text") if b.size >= size - 0.8     # footnotes are smaller
            for m in URL_RE.finditer(b.text)]
    if not hits:
        return Outcome(measured="không có URL trong câu")
    return Outcome([Finding(f"Trang {b.page}: URL “{u[:50]}” nằm trong câu.", [ev(b, u)], expected="footnote hoặc tài liệu",
                            actual=u[:60], suggestion="Chuyển URL vào \\footnote{\\url{…}} hoặc thành một mục tài liệu.")
                    for b, u in hits[:8]], f"{len(hits)} URL trong thân bài")


@rule("N-REF-15", "references", "Danh mục đủ số tài liệu tối thiểu",
      "Bài nghiên cứu cần đủ tài liệu tham khảo để đặt kết quả vào bối cảnh (mặc định ít nhất 10, chỉnh trong template).",
      "Thông lệ bình duyệt hội nghị LNCS", "info")
def refs_count(ctx):
    n = len(_entries(ctx))
    if not n:
        return Outcome(na="Không có danh mục tài liệu.")
    lo = ctx.p("N-REF-15").get("min_refs", 10)
    if n >= lo:
        return Outcome(measured=f"{n} tài liệu")
    return Outcome([Finding(f"Danh mục chỉ có {n} tài liệu (tối thiểu {lo}).", [ev(_entries(ctx)[0])],
                            expected=f"≥ {lo}", actual=str(n))], f"{n} tài liệu")
