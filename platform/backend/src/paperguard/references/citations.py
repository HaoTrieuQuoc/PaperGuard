"""In-text citations: find them in the body and link each to a bibliography entry.

Numeric:     [3]  [3, 7]  [3-5]  [3–5, 9]
Author-year: (Kipf & Welling, 2016)  (Hamilton et al., 2017; Xu et al., 2018)  Kipf and Welling (2016)
Citations are located per line, so every one carries page + line bbox for the viewer.
"""
from __future__ import annotations

import re

from .parser import surname

NUM_CITE_RE = re.compile(r"\[(\s*\d{1,4}(?:\s*[,;–\-]\s*\d{1,4})*\s*)\]")
AY_PAREN_RE = re.compile(r"\(([^()]{3,200}?\b(?:1[6-9]\d\d|20[0-4]\d)[a-z]?)\)")
AY_ONE_RE = re.compile(r"([A-Z][\w'\-]+)(?:\s+(?:et al\.?|(?:and|&)\s+[A-Z][\w'\-]+))?,?\s*((?:1[6-9]\d\d|20[0-4]\d))[a-z]?")
AY_NARR_RE = re.compile(r"\b([A-Z][\w'\-]+)(?:\s+(?:et al\.?|(?:and|&)\s+[A-Z][\w'\-]+))?\s+\(((?:1[6-9]\d\d|20[0-4]\d))[a-z]?\)")
DASH_RE = re.compile("(?<=[0-9])[\x15�‐‑‒–—](?=[0-9])")
BODY_LABELS = {"body_text", "caption", "abstract_block", "table", "figure"}


def _expand(spec: str) -> list[int]:
    nums = []
    for part in re.split(r"\s*[,;]\s*", spec.strip()):
        m = re.match(r"(\d+)\s*[–\-]\s*(\d+)$", part)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            nums.extend(range(a, b + 1) if 0 < b - a <= 50 else [a, b])
        elif part.isdigit():
            nums.append(int(part))
    return nums


def find_citations(blocks, entries: list[dict], numeric: bool) -> list[dict]:
    """Every citation in reading order: {targets: [entry numbers], label, page, bbox, text, resolved}."""
    by_key = {}
    if not numeric:                                   # author-year: index entries by (first surname, year)
        for e in entries:
            if e.get("surnames") and e.get("year"):
                by_key.setdefault((e["surnames"][0], e["year"]), []).append(e["number"])
    out = []
    for b in sorted(blocks, key=lambda b: b.order):
        if b.label not in BODY_LABELS:
            continue
        for ln in b.lines:
            text = DASH_RE.sub("–", ln["text"])          # "[11\x1514]": the PDF font stored the en dash as a control char
            if numeric:
                for m in NUM_CITE_RE.finditer(text):
                    nums = _expand(m.group(1))
                    if nums and min(nums) >= 1 and max(nums) < 2000:   # not "[0, 1]" or a year
                        out.append({"targets": nums, "label": m.group(0), "page": b.page, "bbox": ln["bbox"],
                                    "text": text, "block": b.id})
            else:
                found = []
                for m in AY_PAREN_RE.finditer(text):
                    for part in re.split(r";", m.group(1)):
                        for mm in AY_ONE_RE.finditer(part):
                            found.append((mm.group(1), int(mm.group(2)), m.group(0)))
                for mm in AY_NARR_RE.finditer(text):
                    found.append((mm.group(1), int(mm.group(2)), mm.group(0)))
                for name, year, label in found:
                    key = (surname(name), year)
                    targets = by_key.get(key) or by_key.get((key[0], year - 1)) or by_key.get((key[0], year + 1)) or []
                    out.append({"targets": targets[:1], "label": label, "page": b.page, "bbox": ln["bbox"],
                                "text": text, "block": b.id, "unresolved_key": None if targets else f"{name} {year}"})
    return out


def link_citations(citations: list[dict], entries: list[dict]) -> dict:
    """Which entries are cited where; which citations point at nothing."""
    numbers = {e["number"] for e in entries if e.get("number") is not None}
    cited_at = {n: [] for n in numbers}
    unresolved = []
    for c in citations:
        missing = [n for n in c["targets"] if n not in numbers]
        for n in c["targets"]:
            if n in numbers:
                cited_at[n].append({"page": c["page"], "bbox": c["bbox"], "label": c["label"]})
        if missing or (not c["targets"] and c.get("unresolved_key")):
            unresolved.append({**{k: c[k] for k in ("label", "page", "bbox", "text")},
                               "missing": missing or [c.get("unresolved_key")]})
    uncited = sorted(n for n, at in cited_at.items() if not at)
    return {"cited_at": cited_at, "unresolved": unresolved, "uncited": uncited}
