"""Section chunker for Paper Memory: reads either PaperIR (live jobs) or data_v2 rows (train corpus)."""
from __future__ import annotations

import re

# LayoutNet label indices in research/layoutnet/outputs/data_v2/labels.json
_V2_LABELS = (
    "abstract_block", "author_block", "body_text", "caption", "equation", "figure",
    "ignore", "keywords_block", "references_block", "section_heading", "table", "title",
)
_SKIP_CANONICAL = {"references", "acknowledgments", "disclosure"}
_SKIP_HEADING_RE = re.compile(r"^\s*(?:\d+\.?\s*)?(?:references|bibliography|acknowledg(?:e)?ments?|funding|disclosure)\b", re.I)
_HYPHEN_RE = re.compile(r"(\w)-\s+(\w)")
_SPACE_RE = re.compile(r"\s+")

MAX_CHUNK_WORDS = 300
STRIDE_WORDS = 250
MIN_CHUNK_WORDS = 25


def clean_text(text: str) -> str:
    text = _HYPHEN_RE.sub(r"\1\2", text or "")
    return _SPACE_RE.sub(" ", text).strip()


def _split_long(heading: str, canonical: str, page: int, bbox: list[float] | None, text: str) -> list[dict]:
    words = text.split()
    if len(words) < MIN_CHUNK_WORDS:
        return []
    if len(words) <= MAX_CHUNK_WORDS:
        return [{"heading": heading, "canonical": canonical, "page": page, "bbox": bbox,
                 "text": text, "n_words": len(words)}]
    out = []
    start = 0
    part = 1
    while start < len(words):
        piece = words[start:start + MAX_CHUNK_WORDS]
        if len(piece) < MIN_CHUNK_WORDS and out:
            break
        label = heading if part == 1 else f"{heading} (p.{part})"
        out.append({"heading": label, "canonical": canonical, "page": page, "bbox": bbox,
                    "text": " ".join(piece), "n_words": len(piece)})
        if start + MAX_CHUNK_WORDS >= len(words):
            break
        start += STRIDE_WORDS
        part += 1
    return out


def _finalize(chunks: list[dict]) -> list[dict]:
    for i, c in enumerate(chunks):
        c["chunk_idx"] = i
    return chunks


def chunk_paper_ir(paper: dict) -> list[dict]:
    """Extract clean section chunks from PaperIR (skips References, headers/footers, equations, tables)."""
    sections = paper.get("sections") or []
    blocks = paper.get("blocks") or []
    sec_by_id = {(s.get("block") or s.get("id")): s for s in sections}

    chunks: list[dict] = []
    abs_info = (paper.get("front") or {}).get("abstract")
    if abs_info and abs_info.get("text"):
        abs_blk = next((b for b in blocks if b.get("label") == "abstract_block"), None)
        chunks.extend(_split_long(
            "Abstract", "abstract",
            int(abs_info.get("page") or (abs_blk or {}).get("page") or 1),
            (abs_blk or {}).get("bbox"),
            clean_text(abs_info["text"]),
        ))

    cur_heading = "Body"
    cur_canon = "body"
    cur_page = 1
    cur_bbox: list[float] | None = None
    cur_parts: list[str] = []
    skip = False

    def flush():
        nonlocal cur_parts, cur_bbox
        if cur_parts and not skip:
            chunks.extend(_split_long(cur_heading, cur_canon, cur_page, cur_bbox, clean_text(" ".join(cur_parts))))
        cur_parts = []
        cur_bbox = None

    for b in blocks:
        label = b.get("label")
        text = clean_text(b.get("text") or "")
        if not text:
            continue
        if label == "section_heading":
            flush()
            sec = sec_by_id.get(b.get("id")) or {}
            cur_heading = clean_text(sec.get("title") or text)
            cur_canon = (sec.get("canonical") or "body").lower()
            cur_page = int(b.get("page") or 1)
            cur_bbox = b.get("bbox")
            skip = cur_canon in _SKIP_CANONICAL or bool(_SKIP_HEADING_RE.match(text))
        elif label == "references_block":
            flush()
            skip = True
        elif label == "body_text" and not skip:
            if not cur_parts:
                cur_page = int(b.get("page") or cur_page)
                cur_bbox = b.get("bbox")
            cur_parts.append(text)
    flush()
    return _finalize(chunks)


def chunk_v2_pages(pages: list[dict]) -> tuple[dict, list[dict]]:
    """Extract (front_meta, chunks) from sorted data_v2 jsonl page records of one paper."""
    pages = sorted(pages, key=lambda r: int(r.get("page") or 0))
    title_parts: list[str] = []
    author_parts: list[str] = []
    abs_parts: list[str] = []
    abs_page = 1

    chunks: list[dict] = []
    cur_heading = "Body"
    cur_page = 1
    cur_parts: list[str] = []
    skip = False

    def flush():
        nonlocal cur_parts
        if cur_parts and not skip:
            chunks.extend(_split_long(cur_heading, "body", cur_page, None, clean_text(" ".join(cur_parts))))
        cur_parts = []

    for row in pages:
        page_no = int(row.get("page") or 1)
        words = row.get("words") or []
        for blk in row.get("blocks") or []:
            idx = blk.get("label")
            label = _V2_LABELS[idx] if isinstance(idx, int) and 0 <= idx < len(_V2_LABELS) else str(idx)
            wids = blk.get("word_ids") or []
            text = clean_text(" ".join(words[i] for i in wids if 0 <= i < len(words)))
            if not text:
                continue
            if label == "title" and page_no == 1:
                title_parts.append(text)
            elif label == "author_block" and page_no == 1:
                author_parts.append(text)
            elif label == "abstract_block":
                if not abs_parts:
                    abs_page = page_no
                abs_parts.append(text)
            elif label == "section_heading":
                flush()
                cur_heading = text
                cur_page = page_no
                skip = bool(_SKIP_HEADING_RE.match(text))
            elif label == "references_block":
                flush()
                skip = True
            elif label == "body_text" and not skip:
                if not cur_parts:
                    cur_page = page_no
                cur_parts.append(text)
    flush()

    if abs_parts:
        abs_chunks = _split_long("Abstract", "abstract", abs_page, None, clean_text(" ".join(abs_parts)))
        chunks = abs_chunks + chunks

    meta = {
        "title": clean_text(" ".join(title_parts)),
        "authors": clean_text(" ".join(author_parts))[:200],
        "n_pages": len(pages),
    }
    return meta, _finalize(chunks)
