"""PaperIR: one structured view of the paper that every checker reads instead of the PDF.

Built from the parser output (words, fonts, drawings) and the LayoutNet labels. Everything keeps its
page + bbox (PDF points) so each finding can point at evidence.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from difflib import SequenceMatcher

import numpy as np

from ..references.ligatures import repair
from ..layout.features import CLASS_NAMES, SANS_RE, THIN_RULES_FRAC, UNKNOWN_RE, font_group, style_flags

CAPTION_RE = re.compile(r"^(?P<label>Fig(?:ure)?s?\.?|FIGURE|Tab(?:le)?\.?|TABLE|Algorithm|ALGORITHM|Listing)"
                        r"\s*(?P<num>[A-Z]?\d+(?:\.\d+)?)(?:\s?(?P<sep>[.:|?;!]))?", re.I)
FUZZY_CAPTION_RE = re.compile(r"^(?P<label>[A-Za-z][A-Za-z0-9@!$_.]{1,14}?\.?)"
                              r"\s+(?P<num>[A-Z]?\d+(?:\.\d+)?)(?:\s?(?P<sep>[.:|?;!]))?(?=\s|$)")
_LEET_MAP = str.maketrans({"@": "a", "4": "a", "1": "i", "!": "i", "0": "o", "3": "e", "5": "s", "$": "s", "7": "t"})


def _norm_leet(s: str) -> str:
    return re.sub(r"[^a-z]", "", s.lower().translate(_LEET_MAP))


def _fuzzy_lead_in(text: str, targets: tuple[str, ...], min_ratio: float = 0.65):
    """Detect a misspelled / special-char lead-in word (e.g. 'Abtr@ct.', 'abtracct', 'Keyw0rds:') at start of block."""
    m = re.match(r"^\s*([A-Za-z][A-Za-z0-9@!$_-]{2,16})([.:—–-])?\s*", text)
    if not m:
        return None
    norm = _norm_leet(m.group(1))
    if not norm:
        return None
    best = max(SequenceMatcher(None, norm, t).ratio() for t in targets)
    return m if best >= min_ratio else None


def _infer_fuzzy_caption_kind(label: str) -> str:
    norm = _norm_leet(label)
    if not norm:
        return "unknown"
    if norm in ("tbl", "tb") or norm.startswith("tab"):
        return "table"
    if norm in ("fix", "fgr", "pic", "img", "image") or norm.startswith("fig"):
        return "figure"
    fig_s = max(SequenceMatcher(None, norm, t).ratio() for t in ("fig", "figure"))
    tab_s = max(SequenceMatcher(None, norm, t).ratio() for t in ("tab", "table", "tbl"))
    if max(fig_s, tab_s) < 0.5:
        return "unknown"
    return "table" if tab_s > fig_s else "figure"
HEADING_RE = re.compile(r"^(?P<num>(?:\d+|[A-Z])(?:\.\d+)*)(?P<dot>\.)?\s+(?P<title>\S.*)$")
REF_NUM_RE = re.compile(r"^(?P<open>\[)?(?P<num>\d{1,3})(?(open)\]|\.)\s*")
EQ_NUM_RE = re.compile(r"^\((\d{1,3})\)$")
EXTERNAL_RE = re.compile(r"^\s*(?:\)?\s*)(?:of|in|from)\s+(?:\[|ref|the\s+(?:supplement|appendix|original|paper)|"
                         r"supplement|appendix|\w+\s+et\s+al)|^\s*\[\d", re.I)
MENTION_RE = re.compile(
    r"\b(?P<kind>Figs?\.|Figures?|Tabs?\.|Tables?|Eqs?\.|Equations?)\s*~?\(?(?P<nums>\d+[a-z]?\)?"
    r"(?:\s*(?:,|and|&|–|-|to)\s*\(?\d+[a-z]?\)?)*)", re.I)


def _union(boxes):
    b = np.asarray(boxes, dtype=float).reshape(-1, 4)
    return [round(float(b[:, 0].min()), 2), round(float(b[:, 1].min()), 2),
            round(float(b[:, 2].max()), 2), round(float(b[:, 3].max()), 2)]


def _hoverlap(a, b):
    ov = min(a[2], b[2]) - max(a[0], b[0])
    return max(0.0, ov) / max(1e-6, min(a[2] - a[0], b[2] - b[0]))


def font_family(name: str) -> str:
    n = name.split("+", 1)[-1]
    n = re.sub(r"[-,](Bold|Italic|Regular|Roman|Medi|Regu|ReguItal|MediItal|BoldItalic|Oblique|It|Bd).*$", "", n,
               flags=re.I)
    return re.sub(r"\d+$", "", n) or name


class Block:
    __slots__ = ("id", "page", "pdf_block", "word_ids", "bbox", "label", "confidence", "text", "words", "size",
                 "bold", "italic", "fonts", "lines", "order", "opaque")

    def to_dict(self, with_lines=False):
        d = {"id": self.id, "page": self.page, "pdf_block": self.pdf_block, "bbox": self.bbox, "label": self.label,
             "confidence": round(self.confidence, 4), "text": self.text, "n_words": len(self.word_ids),
             "font_size": round(self.size, 2), "bold": round(self.bold, 2), "italic": round(self.italic, 2),
             "style_known": not self.opaque}
        if with_lines:
            d["lines"] = self.lines
        return d


def _parse_numbers(s):
    out = []
    parts = re.split(r"\s*(?:,|and|&)\s*", s)
    for p in parts:
        m = re.match(r"\(?(\d+)[a-z]?\)?\s*(?:–|-|to)\s*\(?(\d+)", p)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            if 0 < b - a <= 30:
                out += list(range(a, b + 1))
                continue
        m = re.match(r"\(?(\d+)", p)
        if m:
            out.append(int(m.group(1)))
    return out


def build_paper_ir(doc, layout: dict, file_name: str = "") -> dict:
    """doc: ParsedDocument; layout: LayoutEngine.predict output."""
    pages_out, blocks = [], []
    all_body_sizes, body_fonts = [], Counter()
    for pi, (p, lp) in enumerate(zip(doc.pages, layout["pages"])):
        n_words = len(p["words"])
        w, h = p["page_size"]
        bold, italic = style_flags(p) if n_words else (np.zeros(0, bool), np.zeros(0, bool))
        labels = np.asarray(lp["labels"], dtype=np.int64)
        probs = lp["label_probs"]
        bids = np.asarray(p["block_ids"])
        lines = np.asarray(p["line_ids"])
        sizes = np.asarray(p["font_size"], dtype=float)
        fids = np.asarray(p["font_id"])
        boxes = np.asarray(p["bboxes"], dtype=float).reshape(-1, 4)
        page_blocks = []
        for b in dict.fromkeys(p["block_ids"]):           # PDF order, unique
            ids = np.nonzero(bids == b)[0]
            blk = Block()
            blk.page = pi + 1
            blk.pdf_block = int(b)
            blk.word_ids = ids.tolist()
            blk.bbox = _union(boxes[ids])
            lab = int(labels[ids[0]])
            blk.label = CLASS_NAMES[lab]
            blk.confidence = float(probs[ids, lab].mean())
            blk.words = [unicodedata.normalize("NFKC", p["words"][i]) for i in ids]   # ligatures: ﬁ -> fi
            blk.text = " ".join(blk.words)
            blk.size = float(np.median(sizes[ids]))
            blk.bold = float(bold[ids].mean())
            blk.italic = float(italic[ids].mean())
            blk.fonts = Counter(p["fonts"][fids[i]] for i in ids)
            # Type 3 fonts named F12, T3…: bold/italic cannot be read from the font, so style checks must skip them
            blk.opaque = sum(c for f, c in blk.fonts.items() if UNKNOWN_RE.match(f)) / max(1, len(ids)) > 0.5
            blk.lines = []
            for ln in dict.fromkeys(lines[ids].tolist()):
                li = ids[lines[ids] == ln]
                blk.lines.append({"text": unicodedata.normalize("NFKC", " ".join(p["words"][i] for i in li)), "bbox": _union(boxes[li]),
                                  "size": round(float(np.median(sizes[li])), 2), "bold_first": bool(bold[li[0]]),
                                  "bold": [bool(bold[i]) for i in li], "word_ids": li.tolist()})
            page_blocks.append(blk)
            if blk.label == "body_text":
                all_body_sizes += sizes[ids].tolist()
                for i in ids:
                    body_fonts[p["fonts"][fids[i]]] += 1
        # reading order: single-column LNCS -> top-to-bottom, then left-to-right
        page_blocks.sort(key=lambda b: (round(b.bbox[1] / 3), b.bbox[0]))
        for k, blk in enumerate(page_blocks):
            blk.id = f"p{pi + 1}-b{k}"
        blocks += page_blocks
        regions = []
        for rg in p["regions"]:
            kind = "raster" if rg["n_img"] > 0 else (
                "rules" if rg["n_path"] > 0 and rg["n_thin"] / rg["n_path"] >= THIN_RULES_FRAC else "vector")
            regions.append({"bbox": rg["bbox"], "kind": kind, "area_frac": round(
                (rg["bbox"][2] - rg["bbox"][0]) * (rg["bbox"][3] - rg["bbox"][1]) / (w * h), 4)})
        pages_out.append({"page": pi + 1, "width": w, "height": h, "rotation": p.get("rotation", 0),
                          "n_words": n_words, "regions": regions, "image_cover": p.get("image_cover", 0.0),
                          "label_counts": dict(Counter(b.label for b in page_blocks))})
    for k, b in enumerate(blocks):
        b.order = k

    ir = {
        "file_name": file_name,
        "n_pages": doc.n_pages,
        "metadata": doc.metadata,
        "fonts": doc.fonts,
        "security": getattr(doc, "security", {}),
        "links": getattr(doc, "links", []),
        "pages": pages_out,
        "blocks": blocks,                       # Block objects (serialised by paper_ir_to_json)
        "body": _body_stats(blocks, all_body_sizes, body_fonts, pages_out),
    }
    ir["front"] = _front_matter(blocks)
    ir["sections"] = _sections(blocks)
    ir["captions"] = _captions(blocks, ir["body"])
    ir["objects"] = _objects(blocks, pages_out)
    _link_captions(ir)
    ir["equations"] = _equations(blocks, ir["body"])
    ir["mentions"] = _mentions(blocks)
    ir["references"] = _references(blocks, ir["sections"])
    return ir


# ---------------------------------------------------------------------------- body statistics
def _body_stats(blocks, sizes, fonts, pages):
    body = [b for b in blocks if b.label == "body_text" and len(b.word_ids) >= 8]
    stats = {"font_size": round(float(np.median(sizes)), 2) if sizes else None,
             "n_body_blocks": len(body), "fonts": dict(fonts.most_common())}
    total = sum(fonts.values())
    if total:
        fam = Counter()
        for f, c in fonts.items():
            fam[font_family(f)] += c
        stats["main_family"], n = fam.most_common(1)[0]
        stats["main_family_share"] = round(n / total, 4)
        stats["sans_share"] = round(sum(c for f, c in fonts.items() if SANS_RE.search(f)) / total, 4)
    if body:
        widths = np.array([b.bbox[2] - b.bbox[0] for b in body])
        full = [b for b, wd in zip(body, widths) if wd >= 0.9 * widths.max()]
        stats["text_width"] = round(float(np.median([b.bbox[2] - b.bbox[0] for b in full])), 2)
        # book pages shift the text area left/right on recto/verso pages: keep bounds per page, falling back to
        # the median of pages with the same parity
        per_page = defaultdict(list)
        for b in full:
            per_page[b.page].append(b)
        bounds = {pg: [float(np.median([b.bbox[0] for b in bs])), float(np.median([b.bbox[2] for b in bs]))]
                  for pg, bs in per_page.items()}
        # a page whose wide blocks are mostly an indented list has a median left edge inside the text area: the
        # area of a page is never narrower than that of the pages with the same parity
        parity_fb = {}
        for parity in (0, 1):
            same = [v for pg, v in bounds.items() if pg % 2 == parity] or list(bounds.values())
            parity_fb[parity] = [float(np.median([v[0] for v in same])), float(np.median([v[1] for v in same]))]
        for pg, v in bounds.items():
            fb = parity_fb[pg % 2]
            bounds[pg] = [min(v[0], fb[0]), max(v[1], fb[1])]
        for parity, fb in parity_fb.items():
            for pg in pages:
                if pg["page"] % 2 == parity and pg["page"] not in bounds:
                    bounds[pg["page"]] = fb
        stats["text_bounds"] = {str(k): [round(v[0], 2), round(v[1], 2)] for k, v in sorted(bounds.items())}
        stats["text_left"] = round(float(np.median([v[0] for v in bounds.values()])), 2)
        stats["text_right"] = round(float(np.median([v[1] for v in bounds.values()])), 2)
    return stats


# ---------------------------------------------------------------------------- front matter
AFFIL_RE = re.compile(r"(univ|institut|laborator|\blabs?\b|research|department|\bdept\b|school|college|academy|"
                      r"\bcent(er|re)\b|\binc\b|\bltd\b|corporation|hospital|faculty|\bgroup\b|\bTU\b|@|https?://|"
                      r"\bemail\b)", re.I)


def author_names(blocks) -> list[str]:
    """Names from the author block: the lines before the first affiliation line, without the affiliation indices,
    ORCID ids, footnote stars and the corresponding-author mark."""
    lines = sorted((ln for b in blocks for ln in b.lines), key=lambda ln: (round(ln["bbox"][1]), ln["bbox"][0]))
    names = []
    for ln in lines:
        t = ln["text"]
        if AFFIL_RE.search(t) or re.match(r"^\s*\d+\s+[A-Z]", t):
            break
        names.append(t)
    text = " ".join(names)
    # PDF text often puts an accent before its letter as a separate mark: "Fran ̧cois", "Chlo ́e"
    text = unicodedata.normalize("NFC", re.sub(r"\s?([\u0300-\u036f])(\w)", r"\2\1", text))
    text = re.sub(r"\[[^\]]*\]", " ", text)                       # [0000-0002-…] ORCID
    text = re.sub(r"\(\s*(?:B|\x00|)\s*\)|[\x00⋆∗†‡*§¶✉]", " ", text)
    text = re.sub(r"\d+", " ", text)
    out = []
    for part in re.split(r",|\band\b|&", text):
        part = re.sub(r"\s+B$", "", re.sub(r"\s+", " ", part).strip(" .;"))     # "Feng Zhao B": the (B) envelope mark
        if AFFIL_RE.search(part):
            break                                                  # an affiliation on the same line as the last name
        if re.search(r"[^\W\d_]{2}", part) and len(part.split()) <= 6:
            out.append(part)
    return out


def _recover_front(blocks, title, authors, abstract):
    """LayoutNet labels the title and the author block partly from their neighbours, so when one of them is missing
    the other can get a wrong label (a lone title read as a figure, authors without a title read as page furniture).
    Recover them from position: on page 1, above the Abstract; the title is the large print at the top, the authors
    are the normal-size lines between the title and the Abstract."""
    recovered = set()
    if title and authors:
        return title, authors, recovered
    page1 = sorted((b for b in blocks if b.page == 1), key=lambda b: b.bbox[1])
    stops = [b.bbox[1] for b in page1 if b.label in ("abstract_block", "keywords_block", "section_heading")]
    limit = min(stops) if stops else None
    if limit is None or abstract and abstract[0].page != 1:
        return title, authors, recovered
    body = [b.size for b in blocks if b.label == "body_text" and b.size]
    body_size = float(np.median(body)) if body else 10.0
    top = [b for b in page1 if b.bbox[1] >= 55 and b.bbox[3] <= limit + 2 and b.text.strip()
           and b.label not in ("abstract_block", "keywords_block", "section_heading")]
    if not title:
        big = [b for b in top if b.size >= body_size * 1.2 and len(b.text.split()) >= 2]
        if big:
            first = big[0]
            title = [b for b in big if b.size >= first.size - 0.5 and b.bbox[1] - first.bbox[3] < 30]
            recovered.add("title")
    if not authors:
        below = max((b.bbox[3] for b in title), default=0)
        authors = [b for b in top if b.bbox[1] >= below - 1 and b not in title and b.size < body_size * 1.2]
        if authors:
            recovered.add("authors")
    return title, authors, recovered


def _front_matter(blocks):
    first = [b for b in blocks if b.page <= 2]
    pick = lambda lab, pages=(1,): [b for b in first if b.label == lab and b.page in pages]
    title = pick("title")
    authors = pick("author_block")
    abstract = pick("abstract_block", (1, 2))
    title, authors, recovered = _recover_front(blocks, title, authors, abstract)
    keywords = pick("keywords_block", (1, 2))
    out = {"title": None, "authors": None, "abstract": None, "keywords": None}
    if title:
        out["title"] = {"text": repair(" ".join(b.text for b in title)), "blocks": [b.id for b in title],
                        "page": 1, "bbox": _union([b.bbox for b in title]),
                        "font_size": round(max(b.size for b in title), 2),
                        "bold": round(float(np.mean([b.bold for b in title])), 2),
                        "style_known": not all(b.opaque for b in title), "recovered": "title" in recovered}
    if authors:
        out["authors"] = {"text": " ".join(b.text for b in authors), "blocks": [b.id for b in authors],
                          "page": 1, "bbox": _union([b.bbox for b in authors]), "names": author_names(authors),
                          "recovered": "authors" in recovered}
    if abstract:
        text = " ".join(b.text for b in abstract)
        lead = re.match(r"^\s*(Abstract)\s*([.:—–-])?\s*", text, re.I)
        lead_typo = False
        if not lead:
            lead = _fuzzy_lead_in(text, ("abstract",), min_ratio=0.65)
            lead_typo = lead is not None
        words = text[lead.end():].split() if lead else text.split()
        out["abstract"] = {"text": text, "blocks": [b.id for b in abstract], "page": abstract[0].page,
                           "bbox": abstract[0].bbox, "lead_in": text[:lead.end()].strip() if lead else None,
                           "lead_typo": lead_typo,
                           "lead_bold": abstract[0].lines[0]["bold_first"] if abstract[0].lines else False,
                           "style_known": not abstract[0].opaque,
                           "n_words": len(words), "font_size": round(float(np.median([b.size for b in abstract])), 2)}
    if keywords:
        text = " ".join(b.text for b in keywords)
        lead = re.match(r"^\s*(Key\s*words|Keywords|Index Terms)\s*([.:—–-])?\s*", text, re.I)
        lead_typo = False
        if not lead:
            lead = _fuzzy_lead_in(text, ("keywords", "keyword"), min_ratio=0.70)
            lead_typo = lead is not None
        body = text[lead.end():] if lead else text
        seps = Counter(s for s in re.findall(r"\s([·;,•])\s", " " + body + " "))
        sep = seps.most_common(1)[0][0] if seps else None
        items = [k.strip(" .") for k in re.split(r"\s*[·;,•]\s*", body) if k.strip(" .")]
        out["keywords"] = {"text": text, "blocks": [b.id for b in keywords], "page": keywords[0].page,
                           "bbox": keywords[0].bbox, "lead_in": text[:lead.end()].strip() if lead else None,
                           "lead_typo": lead_typo,
                           "separator": sep, "separators": dict(seps), "items": items,
                           "font_size": round(float(np.median([b.size for b in keywords])), 2)}
    return out


# ---------------------------------------------------------------------------- sections
CANONICAL = {
    "introduction": ["introduction", "motivation"],
    "related_work": ["related work", "related works", "background", "literature review", "prior work",
                     "preliminaries", "related literature"],
    "method": ["method", "methods", "methodology", "approach", "proposed method", "proposed approach", "model",
               "framework", "problem formulation", "problem statement", "our approach", "system design"],
    "experiments": ["experiments", "experiment", "experimental", "evaluation", "experimental results",
                    "experimental evaluation", "experimental setup", "results", "empirical"],
    "discussion": ["discussion", "limitations", "analysis"],
    "conclusion": ["conclusion", "conclusions", "concluding remarks", "conclusion and future work",
                   "conclusions and future work", "future work"],
    "acknowledgments": ["acknowledgment", "acknowledgments", "acknowledgement", "acknowledgements",
                        "funding"],
    "disclosure": ["disclosure", "ethical statement", "ethics statement", "ethical considerations",
                   "competing interests", "declaration", "data availability"],
    "references": ["references", "reference", "bibliography", "literature"],
    "appendix": ["appendix", "appendices", "supplementary"],
}


def canonical_section(title: str) -> str | None:
    t = re.sub(r"[^a-z ]", " ", title.lower())
    t = re.sub(r"\s+", " ", t).strip()
    for canon, keys in CANONICAL.items():
        for k in keys:
            if t == k or t.startswith(k + " ") or (canon in ("conclusion", "references") and k in t.split()):
                return canon
    return None


NUM_ONLY_RE = re.compile(r"^(?:\d+|[A-Z])(?:\.\d+)*\.?$")


def _heading_number_prefix(blocks):
    """PDFs sometimes put the heading number in its own text block ("1" | "Introduction"): map heading block id ->
    number text taken from a number-only block on the same line just left of it."""
    by_page = defaultdict(list)
    for b in blocks:
        by_page[b.page].append(b)
    prefix, used = {}, set()
    for b in blocks:
        if b.label != "section_heading" or HEADING_RE.match(b.text.strip()):
            continue
        for c in by_page[b.page]:
            if c is b or c.id in used or not NUM_ONLY_RE.match(c.text.strip()):
                continue
            same_line = abs((c.bbox[1] + c.bbox[3]) / 2 - (b.bbox[1] + b.bbox[3]) / 2) < 3
            if same_line and 0 <= b.bbox[0] - c.bbox[2] < 30:
                prefix[b.id] = (c.text.strip(), c)
                used.add(c.id)
                break
    return prefix, used


def _merged_headings(blocks):
    """LayoutNet sometimes labels a heading together with the paragraph under it as one body_text block
    ("2 Related Work Image inpainting is…"). Recover the heading when the block's first line is a numbered line of its
    own, bold or larger than the body text, with a short capitalised title."""
    sizes = [b.size for b in blocks if b.label == "body_text" and len(b.word_ids) >= 8]
    body = float(np.median(sizes)) if sizes else 10.0
    out = []
    for b in blocks:
        if b.label != "body_text" or len(b.lines) < 2:
            continue
        ln = b.lines[0]
        nxt = b.lines[1]
        same_row = abs((ln["bbox"][1] + ln["bbox"][3]) / 2 - (nxt["bbox"][1] + nxt["bbox"][3]) / 2) < 3
        if NUM_ONLY_RE.match(ln["text"].strip()) and len(b.lines) >= 3 and same_row:
            # number and title are two text lines on the same baseline: "2" | "Related Work"
            ln = {"text": ln["text"].strip().rstrip(".") + " " + nxt["text"], "bbox": _union([ln["bbox"], nxt["bbox"]]),
                  "size": nxt["size"], "bold": ln["bold"] + nxt["bold"]}
        m = HEADING_RE.match(ln["text"].strip())
        if not m or not re.fullmatch(r"\d{1,2}(\.\d{1,2})?", m.group("num")):
            continue
        title = m.group("title").strip()
        if not (1 <= len(title.split()) <= 12) or not title[0].isupper() or title[-1] in ".,;:" or CAPTION_RE.match(title):
            continue
        bold = sum(ln["bold"]) / max(1, len(ln["bold"]))
        if bold >= 0.8 and not b.opaque or ln["size"] >= body + 1.0:
            out.append((b, ln, m))
    return out


def _sections(blocks):
    secs = []
    prefix, used = _heading_number_prefix(blocks)
    for b in blocks:
        if b.label != "section_heading" or b.id in used:
            continue
        text = b.text.strip()
        if b.id in prefix:
            text = prefix[b.id][0] + " " + text
        if CAPTION_RE.match(text) or len(text) > 160:
            continue
        m = HEADING_RE.match(text)
        if m and re.search(r"[A-Za-z]", m.group("title")):            # "2 3" is a stray table row, not a heading
            num, title, dot = m.group("num"), m.group("title"), bool(m.group("dot"))
            level = num.count(".") + 1
        else:
            num, title, dot, level = None, text.rstrip(":."), False, None
        first_line = b.lines[0] if b.lines else {"size": b.size}
        bbox = _union([b.bbox, prefix[b.id][1].bbox]) if b.id in prefix else b.bbox
        secs.append({"id": b.id, "block": b.id, "page": b.page, "bbox": bbox, "text": text, "number": num,
                     "number_dot": dot, "level": level, "title": title.strip(), "canonical": canonical_section(title),
                     "font_size": first_line["size"], "bold": round(b.bold, 2), "style_known": not b.opaque,
                     "order": b.order})
    for b, ln, m in _merged_headings(blocks):
        title = m.group("title").strip()
        secs.append({"id": f"{b.id}-h", "block": b.id, "page": b.page, "bbox": ln["bbox"], "text": ln["text"].strip(),
                     "number": m.group("num"), "number_dot": bool(m.group("dot")), "level": m.group("num").count(".") + 1,
                     "title": title, "canonical": canonical_section(title), "font_size": ln["size"],
                     "bold": round(sum(ln["bold"]) / max(1, len(ln["bold"])), 2), "style_known": not b.opaque,
                     "order": b.order - 0.5, "recovered": True})
    secs.sort(key=lambda s: s["order"])
    for s in secs:                                    # "Classi cation" -> "Classification" (lost fi ligature)
        s["title"], s["text"] = repair(s["title"]), repair(s["text"])
    # unnumbered headings: level from font size relative to the numbered ones
    l1 = [s["font_size"] for s in secs if s["level"] == 1]
    ref_size = float(np.median(l1)) if l1 else 12.0
    for s in secs:
        if s["level"] and s["level"] >= 2 and s["canonical"] not in ("references", "appendix"):
            s["canonical"] = None                     # "1.2 Summary of contributions" is not the Conclusion
        if s["level"] is None:
            s["level"] = 1 if s["font_size"] >= ref_size - 0.6 or s["canonical"] in (
                "references", "acknowledgments", "disclosure", "appendix") else 2
            s["numbered"] = False
        else:
            s["numbered"] = True
    return secs


# ---------------------------------------------------------------------------- captions, objects
def _caption_kind(label):
    l = label.lower()
    if l.startswith("fig"):
        return "figure"
    if l.startswith("tab"):
        return "table"
    return "algorithm"


def _captions(blocks, body):
    caps = []
    body_size = body.get("font_size") or 10.0
    for b in blocks:
        m = CAPTION_RE.match(b.text)
        label_typo = False
        if not m:
            if b.label == "caption":
                m = FUZZY_CAPTION_RE.match(b.text.strip())
                label_typo = m is not None
            if not m:
                continue
        is_cap = b.label == "caption" or (b.label in ("body_text", "table", "figure") and b.size <= body_size - 0.5
                                          and b.lines and b.lines[0]["bold_first"])
        if not is_cap:
            continue
        label = m.group("label")
        kind = _infer_fuzzy_caption_kind(label) if label_typo else _caption_kind(label)
        num = m.group("num")
        nlab = len(label.split()) + 1
        caps.append({"id": b.id, "block": b.id, "page": b.page, "bbox": b.bbox, "kind": kind,
                     "label": label, "label_typo": label_typo,
                     "number": int(num) if num.isdigit() else num, "separator": m.group("sep"),
                     "text": b.text, "font_size": round(b.size, 2),
                     "label_bold": all(b.lines[0]["bold"][:nlab]) if b.lines else False,
                     "inferred": b.label != "caption", "style_known": not b.opaque, "order": b.order})
    have = {(c["kind"], c["number"]) for c in caps}
    for c in _merged_captions(blocks, body_size, {c["block"] for c in caps}):
        if (c["kind"], c["number"]) not in have:
            have.add((c["kind"], c["number"]))
            caps.append(c)
    return caps


def _merged_captions(blocks, body_size, done):
    """Captions LayoutNet merged into another block: "Table 1: …" as the first line of a table block, a figure caption
    inside the figure block, two captions in one caption block, or a caption glued on top of a paragraph."""
    out = []
    for b in blocks:
        if b.label not in ("table", "figure", "caption", "body_text"):
            continue
        for k, ln in enumerate(b.lines):
            if k == 0 and b.id in done:
                continue
            m = CAPTION_RE.match(ln["text"])
            if not m or not m.group("sep") or not m.group("num").isdigit():
                continue
            small = ln["size"] <= body_size - 0.5
            if b.label == "body_text" and not (k == 0 and small and ln["bold_first"]):
                continue                           # "Tab. 7. From the table, we…" in a paragraph is a sentence
            edge = k == 0 or k >= len(b.lines) - 3      # above the table, or below it (caption wrapped on ≤ 3 lines)
            if b.label != "body_text" and not (edge or small or ln["bold_first"]):
                continue
            label = m.group("label")
            nlab = len(label.split()) + 1
            out.append({"id": f"{b.id}-c{k}", "block": b.id, "page": b.page, "bbox": ln["bbox"], "kind": _caption_kind(label),
                        "label": label, "number": int(m.group("num")), "separator": m.group("sep"), "text": ln["text"],
                        "font_size": ln["size"], "label_bold": all(ln["bold"][:nlab]), "inferred": True,
                        "style_known": not b.opaque, "order": b.order + k / 1000})
    return out


def _objects(blocks, pages):
    """Figures/tables as page areas: drawing regions + text LayoutNet labels as figure/table, merged."""
    objs = []
    by_page = defaultdict(list)
    for b in blocks:
        if b.label in ("figure", "table"):
            by_page[b.page].append((b.bbox, b.label))
    for pg in pages:
        for rg in pg["regions"]:
            x0, y0, x1, y1 = rg["bbox"]
            if (x1 - x0) >= 40 and (y1 - y0) >= 15 and rg["area_frac"] >= 0.004:
                by_page[pg["page"]].append((rg["bbox"], {"raster": "figure", "vector": "figure",
                                                         "rules": "table"}[rg["kind"]] + ":" + rg["kind"]))
    for page, items in by_page.items():
        rects = [list(r) for r, _ in items]
        kinds = [k for _, k in items]
        groups = list(range(len(rects)))

        def find(i):
            while groups[i] != i:
                groups[i] = groups[groups[i]]
                i = groups[i]
            return i

        for i in range(len(rects)):
            for j in range(i + 1, len(rects)):
                a, c = rects[i], rects[j]
                # rows of a booktabs table are separate text blocks about one line apart: join them vertically
                gap = 14 if kinds[i] == kinds[j] == "table" else 6
                if a[0] - 6 <= c[2] and c[0] - 6 <= a[2] and a[1] - gap <= c[3] and c[1] - gap <= a[3]:
                    groups[find(i)] = find(j)
        merged = defaultdict(list)
        for i in range(len(rects)):
            merged[find(i)].append(i)
        for ids in merged.values():
            votes = Counter()
            for i in ids:
                k = kinds[i]
                votes[k.split(":")[0]] += 2 if ":" not in k else 1   # LayoutNet text label outweighs drawing kind
            box = _union([rects[i] for i in ids])
            pg = pages[page - 1]
            area = (box[2] - box[0]) * (box[3] - box[1]) / (pg["width"] * pg["height"])
            objs.append({"id": f"p{page}-o{len(objs)}", "page": page, "bbox": box, "kind": votes.most_common(1)[0][0],
                         "area_frac": round(area, 4), "n_parts": len(ids),
                         "has_text": any(":" not in kinds[i] for i in ids), "caption": None})
    return objs


def _link_captions(ir, max_gap=40.0, preferred_max_gap=60.0):
    """Attach each caption to its figure/table via 2-pass 1-to-1 matching:
    Pass 1 prefers the LNCS-expected side (figure -> object above, table -> object below) without crossing text;
    Pass 2 falls back to the opposite side only for captions still unmatched, using only unclaimed objects."""
    preferred_side = {"figure": "above", "table": "below"}
    blocks_by_page = defaultdict(list)
    for b in ir["blocks"]:
        if b.label in TEXT_LABELS:
            blocks_by_page[b.page].append(b)

    def _blocked(page, y_top, y_bot, cap_bbox, cap_block):
        if y_bot <= y_top + 1:
            return False
        for b in blocks_by_page[page]:
            if b.id == cap_block or _hoverlap(b.bbox, cap_bbox) < 0.3:
                continue
            cy = (b.bbox[1] + b.bbox[3]) / 2
            if y_top + 1 < cy < y_bot - 1:
                return True
        return False

    def _pick(cap, side, limit, claimed):
        hits = []
        cb = cap["bbox"]
        for o in ir["objects"]:
            if o["page"] != cap["page"] or o["id"] in claimed or _hoverlap(o["bbox"], cb) < 0.3:
                continue
            ob = o["bbox"]
            if side == "above":
                if ob[3] > cb[1] + 3:
                    continue
                gap, y_top, y_bot = cb[1] - ob[3], ob[3], cb[1]
            else:
                if ob[1] < cb[3] - 3:
                    continue
                gap, y_top, y_bot = ob[1] - cb[3], cb[3], ob[1]
            if gap <= limit and not _blocked(cap["page"], y_top, y_bot, cb, cap["block"]):
                hits.append((0 if o["kind"] == cap["kind"] else 1, gap, o))
        if not hits:
            return None
        _, gap, obj = min(hits, key=lambda t: (t[0], t[1]))
        return gap, obj

    for cap in ir["captions"]:
        cap["object"], cap["object_side"], cap["object_gap"], cap["other_side_gap"] = None, None, None, None

    ordered_caps = sorted(ir["captions"], key=lambda c: (c["page"], c["bbox"][1]))
    claimed = set()

    # Pass 1: match all captions that have a valid unclaimed object on their preferred side.
    for cap in ordered_caps:
        pref = preferred_side.get(cap["kind"])
        if not pref:
            continue
        hit = _pick(cap, pref, preferred_max_gap, claimed)
        if hit is not None:
            gap, obj = hit
            cap["object"], cap["object_side"], cap["object_gap"] = obj["id"], pref, round(max(gap, 0), 1)
            obj["caption"] = cap["id"]
            claimed.add(obj["id"])

    # Pass 2: only unmatched captions look on the opposite side among unclaimed objects.
    for cap in ordered_caps:
        if cap["object"] is not None:
            continue
        pref = preferred_side.get(cap["kind"])
        if pref:
            opp = "below" if pref == "above" else "above"
            hit = _pick(cap, opp, max_gap, claimed)
            if hit is not None:
                gap, obj = hit
                cap["object"], cap["object_side"], cap["object_gap"] = obj["id"], opp, round(max(gap, 0), 1)
                cap["other_side_gap"] = None
                obj["caption"] = cap["id"]
                claimed.add(obj["id"])
        else:
            opts = []
            for side in ("above", "below"):
                hit = _pick(cap, side, max_gap, claimed)
                if hit is not None:
                    opts.append((hit[0], hit[1], side))
            if opts:
                gap, obj, side = min(opts, key=lambda t: t[0])
                other = [t for t in opts if t[2] != side]
                cap["object"], cap["object_side"], cap["object_gap"] = obj["id"], side, round(max(gap, 0), 1)
                cap["other_side_gap"] = round(max(other[0][0], 0), 1) if other else None
                if cap["kind"] == "unknown" and obj["kind"] in ("figure", "table"):
                    cap["kind"] = obj["kind"]
                obj["caption"] = cap["id"]
                claimed.add(obj["id"])

    _claim_parts(ir)


TEXT_LABELS = ("body_text", "section_heading", "caption", "equation", "abstract_block", "references_block",
               "keywords_block", "title", "author_block")


def _claim_parts(ir):
    """Sub-figures / multi-part tables: every figure/table area between a caption and the nearest ordinary text
    block on the caption's object side belongs to that caption."""
    blocks_by_page = defaultdict(list)
    for b in ir["blocks"]:
        if b.label in TEXT_LABELS:
            blocks_by_page[b.page].append(b)
    for cap in ir["captions"]:
        if cap["object_side"] is None:
            continue
        cb = cap["bbox"]
        texts = [b for b in blocks_by_page[cap["page"]] if b.id != cap["block"] and _hoverlap(b.bbox, cb) >= 0.3]
        if cap["object_side"] == "above":
            lim = max((b.bbox[3] for b in texts if b.bbox[3] <= cb[1] + 1), default=0.0)
            inside = lambda o: o["bbox"][1] >= lim - 3 and o["bbox"][3] <= cb[1] + 3
        else:
            lim = min((b.bbox[1] for b in texts if b.bbox[1] >= cb[3] - 1), default=1e9)
            inside = lambda o: o["bbox"][1] >= cb[3] - 3 and o["bbox"][3] <= lim + 3
        for o in ir["objects"]:
            if o["page"] == cap["page"] and o["caption"] is None and inside(o):
                o["caption"] = cap["id"]


def _equations(blocks, body):
    eqs = []
    right = body.get("text_right")
    bounds = body.get("text_bounds", {})
    for b in blocks:
        if b.label not in ("equation", "body_text"):
            continue
        lr = bounds.get(str(b.page), [body.get("text_left"), right])
        for ln in b.lines:
            toks = ln["text"].split()
            m = EQ_NUM_RE.match(toks[-1]) if toks else None
            if not m or lr[1] is None:
                continue
            # an equation number sits flush right; in a text block the line must also be indented (display math)
            flush = ln["bbox"][2] >= lr[1] - 6
            display = b.label == "equation" or (lr[0] is not None and ln["bbox"][0] > lr[0] + 15 and len(toks) <= 25)
            if flush and display:
                eqs.append({"number": int(m.group(1)), "page": b.page, "bbox": ln["bbox"], "block": b.id,
                            "order": b.order, "y": ln["bbox"][1]})
    eqs.sort(key=lambda e: (e["page"], e["y"]))
    dedup, seen = [], set()
    for e in eqs:
        key = (e["page"], round(e["y"]), e["number"])
        if key not in seen:
            seen.add(key)
            dedup.append(e)
    return dedup


def _mentions(blocks):
    out = []
    for b in blocks:
        if b.label not in ("body_text", "caption", "figure", "table", "equation", "abstract_block"):
            continue
        for m in MENTION_RE.finditer(b.text):
            k = m.group("kind").lower()
            kind = "figure" if k.startswith("fig") else ("table" if k.startswith("tab") else "equation")
            if b.label == "caption" and m.start() == 0:
                continue                                  # the caption's own label
            nums = _parse_numbers(m.group("nums"))
            after = b.text[m.end():m.end() + 40]
            external = bool(EXTERNAL_RE.match(after))     # "Fig. 3 of [12]", "Table 2 in the supplementary"
            for n in nums:
                out.append({"kind": kind, "number": n, "page": b.page, "block": b.id, "bbox": b.bbox,
                            "text": m.group(0), "order": b.order, "in_caption": b.label == "caption",
                            "external": external})
    return out


# ---------------------------------------------------------------------------- references
def _references(blocks, sections):
    start = None
    for s in sections:
        if s["canonical"] == "references":
            start = s["order"]
    ref_blocks = [b for b in blocks if b.label == "references_block" and (start is None or b.order > start)]
    lines = []
    for b in ref_blocks:
        for ln in b.lines:
            lines.append((b, ln))
    if not lines:
        return {"entries": [], "style": None, "font_size": None, "heading": None}
    left = min(ln["bbox"][0] for _, ln in lines)
    entries, cur = [], None
    numbered = sum(bool(REF_NUM_RE.match(ln["text"])) for _, ln in lines) >= max(2, 0.2 * len(lines) / 3)
    for b, ln in lines:
        m = REF_NUM_RE.match(ln["text"])
        starts = bool(m) if numbered else ln["bbox"][0] <= left + 2
        if numbered and m and cur is not None and int(m.group("num")) != (cur["number"] or 0) + 1 \
                and ln["bbox"][0] > left + 8:
            starts = False                                    # a wrapped line that happens to begin with a number
        if starts or cur is None:
            cur = {"number": int(m.group("num")) if m else None,
                   "style": ("[n]" if m and m.group("open") else "n.") if m else None,
                   "text": ln["text"], "page": b.page, "bbox": list(ln["bbox"]), "block": b.id}
            entries.append(cur)
        else:
            cur["text"] += " " + ln["text"]
            if b.page == cur["page"]:
                cur["bbox"] = _union([cur["bbox"], ln["bbox"]])
    for e in entries:
        e["text"] = re.sub(r"(\w)- (\w)", r"\1\2", e["text"])
    styles = Counter(e["style"] for e in entries if e["style"])
    heading = next((s for s in sections if s["canonical"] == "references"), None)
    return {"entries": entries, "style": styles.most_common(1)[0][0] if styles else "unnumbered",
            "styles": dict(styles), "font_size": round(float(np.median([b.size for b in ref_blocks])), 2),
            "heading": heading["id"] if heading else None}


# ---------------------------------------------------------------------------- export
def paper_ir_to_json(ir: dict, with_lines: bool = False) -> dict:
    out = {k: v for k, v in ir.items() if k != "blocks"}
    out["blocks"] = [b.to_dict(with_lines) for b in ir["blocks"]]
    return out
