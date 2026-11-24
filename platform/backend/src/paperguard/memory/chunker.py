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

MIN_CHUNK_WORDS = 25

CHUNK_VERSION = "block-token-v2"
MAX_TOKENS = 220  # two passages + pair special tokens fit the 512-token verifier context


def clean_text(text: str) -> str:
    text = _HYPHEN_RE.sub(r"\1\2", text or "")
    return _SPACE_RE.sub(" ", text).strip()


def _split_long(heading, canonical, page, bbox, text, tokenizer=None):
    """Non-overlapping windows: coverage cannot double-count overlapping words.

    Work at block/page granularity so every displayed box belongs to its passage.
    Tokenize once with offsets; never silently drop a short remainder of a long block.
    """
    words = list(re.finditer(r"\S+", text))
    if len(words) < MIN_CHUNK_WORDS:
        return []
    from bisect import bisect_right
    tokenizers = tokenizer if isinstance(tokenizer, (tuple, list)) else [tokenizer]
    token_ends = []
    for tok in tokenizers:
        if tok is not None:
            offsets = tok(text, add_special_tokens=False, return_offsets_mapping=True)["offset_mapping"]
            token_ends.append(sorted(end for start, end in offsets if end > start))
    ranges = []
    start = 0
    while start < len(words):
        end = start
        while end < len(words):
            if token_ends:
                fits = all(bisect_right(ends, words[end].end()) - bisect_right(ends, words[start].start()) <= MAX_TOKENS
                           for ends in token_ends)
            else:
                fits = end - start < 120
            if not fits:
                break
            end += 1
        if end == start:
            raise ValueError("A single word exceeds the Memory token budget; inspect extracted PDF text.")
        ranges.append((words[start].start(), words[end - 1].end()))
        start = end
    if len(ranges) > 1:
        # Rebalance a short tail when possible, rather than generating a weak one-word alert.
        starts = [w.start() for w in words]
        from bisect import bisect_left
        tail = bisect_left(starts, ranges[-1][0])
        previous = bisect_left(starts, ranges[-2][0])
        new_tail = len(words) - MIN_CHUNK_WORDS
        if len(words) - tail < MIN_CHUNK_WORDS and new_tail - previous >= MIN_CHUNK_WORDS:
            fits = (all(bisect_right(ends, words[-1].end()) - bisect_right(ends, words[new_tail].start()) <= MAX_TOKENS
                        for ends in token_ends) if token_ends else len(words) - new_tail <= 120)
            if fits:
                ranges[-2] = (ranges[-2][0], words[new_tail - 1].end())
                ranges[-1] = (words[new_tail].start(), ranges[-1][1])
    out = []
    for i, (start, end) in enumerate(ranges):
        piece = text[start:end].strip()
        out.append({"heading": heading if i == 0 else f"{heading} (p.{i + 1})",
                    "canonical": canonical, "page": page, "bbox": bbox, "text": piece,
                    "n_words": len(piece.split()), "char_start": start, "char_end": end})
    return out


def _finalize(chunks):
    for i, c in enumerate(chunks):
        c["chunk_idx"] = i
    return chunks


def chunk_paper_ir(paper: dict, tokenizer=None) -> list[dict]:
    sections = {(s.get("block") or s.get("id")): s for s in paper.get("sections") or []}
    blocks = paper.get("blocks") or []
    chunks = []
    heading, canonical, skip = "Body", "body", False
    abstract = (paper.get("front") or {}).get("abstract") or {}
    # Prefer actual abstract blocks to preserve per-page coordinates.
    has_abstract_blocks = any(b.get("label") == "abstract_block" and b.get("text") for b in blocks)
    if abstract.get("text") and not has_abstract_blocks:
        chunks.extend(_split_long("Abstract", "abstract", int(abstract.get("page") or 1), None,
                                  clean_text(abstract["text"]), tokenizer))
    for b in blocks:
        label, text = b.get("label"), clean_text(b.get("text") or "")
        if not text:
            continue
        if label == "section_heading":
            sec = sections.get(b.get("id")) or {}
            heading = clean_text(sec.get("title") or text)
            canonical = (sec.get("canonical") or "body").lower()
            skip = canonical in _SKIP_CANONICAL or bool(_SKIP_HEADING_RE.match(text))
        elif label == "references_block":
            skip = True
        elif label == "abstract_block" or (label == "body_text" and not skip):
            is_abs = label == "abstract_block"
            chunks.extend(_split_long("Abstract" if is_abs else heading, "abstract" if is_abs else canonical,
                                      int(b.get("page") or 1), b.get("bbox"), text, tokenizer))
    return _finalize(chunks)


def chunk_v2_pages(pages: list[dict], tokenizer=None) -> tuple[dict, list[dict]]:
    pages = sorted(pages, key=lambda r: int(r.get("page") or 0))
    blocks, title, authors = [], [], []
    for row in pages:
        page = int(row.get("page") or 1)
        words = row.get("words") or []
        for b in row.get("blocks") or []:
            idx = b.get("label")
            label = _V2_LABELS[idx] if isinstance(idx, int) and 0 <= idx < len(_V2_LABELS) else str(idx)
            text = clean_text(" ".join(words[i] for i in b.get("word_ids") or [] if 0 <= i < len(words)))
            if label == "title" and page == 1:
                title.append(text)
            if label == "author_block" and page == 1:
                authors.append(text)
            blocks.append({"id": f"b{len(blocks)}", "label": label, "page": page, "text": text, "bbox": None})
    meta = {"title": " ".join(title), "authors": " ".join(authors)[:200], "n_pages": len(pages)}
    return meta, chunk_paper_ir({"blocks": blocks}, tokenizer=tokenizer)
