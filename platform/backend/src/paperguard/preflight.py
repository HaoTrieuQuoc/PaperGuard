"""Pre-flight Gatekeeper: fast checks on ParsedDocument right after PDF parsing, before LayoutNet.

Blocks three submission errors early:
  1. UNSCORABLE_LOCKED / UNSCORABLE_SCANNED: password-locked, copy-restricted, or scanned image PDFs.
  2. WRONG_LANGUAGE: papers written in Vietnamese (English is required for Springer LNCS).
  3. NOT_A_PAPER: slides, single-page flyers, empty/too-short documents, or non-academic texts.
"""
from __future__ import annotations

import re

from .format_engine.core import CATEGORIES, SEVERITY_WEIGHT

# letters that only Vietnamese uses (â, ê, ô, ã… also appear in French or Portuguese names)
VI_ONLY = set("ăắằẳẵặđơớờởỡợưứừửữựạảẹẻẽịỉọỏụủỵỷỹỳấầẩẫậếềểễệốồổỗộ")
VI_WORD_RE = re.compile(r"[^\W\d_]+")

VI_HEADING_RES = (
    re.compile(r"\btóm\s+tắt\b", re.I),
    re.compile(r"\bmở\s+đầu\b", re.I),
    re.compile(r"\bgiới\s+thiệu\b", re.I),
    re.compile(r"\btài\s+liệu\s+tham\s+khảo\b", re.I),
    re.compile(r"\blời\s+cảm\s+ơn\b", re.I),
    re.compile(r"\bkết\s+luận\b", re.I),
    re.compile(r"\bchương\s+\d+\b", re.I),
    re.compile(r"\bphương\s+pháp\s+nghiên\s+cứu\b", re.I),
    re.compile(r"\bcơ\s+sở\s+lý\s+thuyết\b", re.I),
)

CIT_RE = re.compile(
    r"\[\s*\d+(?:\s*[-–,]\s*\d+)*\s*\]"
    r"|\([A-Z][A-Za-z\-]+(?:\s+et\s+al\.?)?,?\s*(?:19|20)\d{2}[a-z]?\)"
)


def _reject(code: str, rule_id: str, label: str, title: str, message: str) -> dict:
    return {
        "code": code,
        "rule_id": rule_id,
        "stage": "preflight",
        "label": label,
        "title": title,
        "message": message,
    }


def check_preflight(doc) -> dict | None:
    """Return a rejection dict if the document cannot/should not be graded, else None."""
    sec = getattr(doc, "security", None) or {}
    if sec.get("needs_pass"):
        return _reject(
            "UNSCORABLE_LOCKED",
            "PREFLIGHT-LOCKED",
            "Không thể chấm",
            "Không thể chấm (PDF bị khoá)",
            "File PDF được đặt mật khẩu mở nên hệ thống không thể đọc nội dung.",
        )
    if sec.get("encrypted") and not sec.get("can_copy"):
        return _reject(
            "UNSCORABLE_LOCKED",
            "PREFLIGHT-LOCKED",
            "Không thể chấm",
            "Không thể chấm (PDF bị khoá)",
            "File PDF bị khoá quyền sao chép/trích xuất chữ nên hệ thống không thể kiểm tra.",
        )

    n_pages = doc.n_pages
    pages = doc.pages or []
    scanned_pages = [
        pg.get("page")
        for pg in pages
        if len(pg.get("words") or []) < 20 and pg.get("image_cover", 0) >= 0.5
    ]
    total_words = sum(len(pg.get("words") or []) for pg in pages)

    if n_pages == 0 or total_words == 0:
        return _reject(
            "UNSCORABLE_SCANNED",
            "PREFLIGHT-SCANNED",
            "Không thể chấm",
            "Không thể chấm (PDF ảnh scan)",
            "File PDF không có lớp chữ (chỉ là ảnh scan hoặc trang trắng) nên không thể chấm.",
        )
    if (len(scanned_pages) / max(n_pages, 1) >= 0.5) or (total_words < 150 and len(scanned_pages) >= 1):
        return _reject(
            "UNSCORABLE_SCANNED",
            "PREFLIGHT-SCANNED",
            "Không thể chấm",
            "Không thể chấm (PDF ảnh scan)",
            f"Phát hiện {len(scanned_pages)}/{n_pages} trang chỉ là ảnh scan không có lớp chữ "
            f"(tổng cộng {total_words} từ trích xuất được).",
        )

    full_text = " ".join(w for pg in pages for w in (pg.get("words") or []))
    alpha_words = [w for w in VI_WORD_RE.findall(full_text) if len(w) >= 2]
    vi_lower = [w for w in alpha_words if w[0].islower() and (VI_ONLY & set(w.lower()))]
    vi_ratio = len(vi_lower) / max(len(alpha_words), 1)
    vi_heading_hits = sum(1 for rx in VI_HEADING_RES if rx.search(full_text))

    # PyMuPDF can split words at span boundaries around accented glyphs (e.g. "m ộ t"),
    # turning them into 1-char tokens. Also check lowercase VI_ONLY character density directly.
    alpha_chars = [ch for ch in full_text if ch.isalpha()]
    vi_chars = sum(1 for ch in alpha_chars if ch.islower() and ch in VI_ONLY)
    vi_char_ratio = vi_chars / max(len(alpha_chars), 1)

    if (
        (vi_ratio >= 0.08 and len(vi_lower) >= 20)
        or (vi_heading_hits >= 2 and vi_ratio >= 0.03 and len(vi_lower) >= 10)
        or (vi_char_ratio >= 0.025 and vi_chars >= 25)
    ):
        pct = max(vi_ratio, vi_char_ratio)
        return _reject(
            "WRONG_LANGUAGE",
            "PREFLIGHT-LANG",
            "Sai ngôn ngữ",
            "Sai ngôn ngữ (Bài viết bằng tiếng Việt)",
            f"Phát hiện tài liệu được viết bằng tiếng Việt ({max(len(vi_lower), vi_chars)} "
            f"từ/ký tự mang dấu đặc trưng tiếng Việt, tỉ lệ {pct:.1%}). Chuẩn Springer LNCS yêu cầu bài viết bằng tiếng Anh.",
        )

    if n_pages < 2:
        return _reject(
            "NOT_A_PAPER",
            "PREFLIGHT-NOT-PAPER",
            "Không phải bài báo",
            "Không phải bài báo khoa học",
            "Tài liệu chỉ có 1 trang, quá ngắn để là bài báo khoa học.",
        )
    if total_words < 300:
        return _reject(
            "NOT_A_PAPER",
            "PREFLIGHT-NOT-PAPER",
            "Không phải bài báo",
            "Không phải bài báo khoa học",
            f"Tài liệu chỉ có {total_words} từ, quá ít nội dung để là bài báo khoa học.",
        )

    landscape_count = 0
    for pg in pages:
        ps = pg.get("page_size") or [0, 0]
        w, h = ps[0], ps[1]
        if pg.get("rotation") in (90, 270):
            w, h = h, w
        if w > h:
            landscape_count += 1
    if landscape_count / max(n_pages, 1) > 0.5:
        return _reject(
            "NOT_A_PAPER",
            "PREFLIGHT-NOT-PAPER",
            "Không phải bài báo",
            "Không phải bài báo khoa học",
            f"Đa số trang ({landscape_count}/{n_pages}) có khổ ngang (kiểu slide trình chiếu hoặc poster), "
            "không phải bài báo khoa học.",
        )

    has_abstract = bool(re.search(r"\babstract\b", full_text, re.I))
    has_intro = bool(re.search(r"\bintroduction\b", full_text, re.I))
    has_refs = bool(re.search(r"\b(references|bibliography)\b", full_text, re.I))
    has_citations = bool(CIT_RE.search(full_text))
    if not (has_abstract or has_intro or has_refs or has_citations):
        return _reject(
            "NOT_A_PAPER",
            "PREFLIGHT-NOT-PAPER",
            "Không phải bài báo",
            "Không phải bài báo khoa học",
            "Không tìm thấy các thành phần cơ bản của bài báo khoa học "
            "(Abstract, Introduction, References hoặc trích dẫn tài liệu).",
        )

    return None


def build_preflight_rejection(doc, file_name: str, template: dict, rejected: dict) -> tuple[dict, dict]:
    """Build empty PaperIR JSON and FormatReport shaped identically to normal pipeline output."""
    pages_out = []
    for pg in doc.pages or []:
        w, h = pg["page_size"]
        pages_out.append({
            "page": pg["page"],
            "width": w,
            "height": h,
            "rotation": pg.get("rotation", 0),
            "n_words": len(pg.get("words") or []),
            "image_cover": pg.get("image_cover", 0),
            "regions": [],
            "label_counts": {},
        })

    paper_json = {
        "file_name": file_name,
        "n_pages": doc.n_pages,
        "metadata": doc.metadata,
        "fonts": doc.fonts,
        "security": getattr(doc, "security", {}),
        "links": getattr(doc, "links", []),
        "pages": pages_out,
        "blocks": [],
        "body": {},
        "front": {"title": None, "authors": None, "abstract": None, "keywords": None},
        "sections": [],
        "captions": [],
        "objects": [],
        "equations": [],
        "mentions": [],
        "references": {"entries": [], "style": None, "font_size": None, "heading": None},
    }

    strict = template.get("mode") == "strict"
    by_sev = {s: 0 for s in SEVERITY_WEIGHT}
    by_cat = {
        c: {"name": name, "rules": 0, "pass": 0, "fail": 0, "not_applicable": 0, "findings": 0}
        for c, name in CATEGORIES.items()
    }
    format_report = {
        "template": {k: template.get(k) for k in ("template_id", "name", "version", "description")},
        "mode": "strict" if strict else "standard",
        "rejected": rejected,
        "warnings": [],
        "score": None,
        "summary": {
            "rules": 0,
            "pass": 0,
            "fail": 0,
            "not_applicable": 0,
            "disabled": 0,
            "error": 0,
            "findings": 0,
            "by_severity": dict(by_sev),
            "issues_by_severity": dict(by_sev),
            "core": {"rules": 0, "applicable": 0, "pass": 0, "fail": 0},
        },
        "categories": by_cat,
        "rules": [],
        "findings": [],
        "elapsed_ms": 0.0,
    }
    return paper_json, format_report
