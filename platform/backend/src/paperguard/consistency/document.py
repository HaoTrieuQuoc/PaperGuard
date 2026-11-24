"""The paper as the consistency checker reads it: words with boxes, grouped into the PaperIR blocks, cut into
sentences, each sentence knowing its section.

Input is the PaperIR JSON (result.json["paper"]) plus the word list of every page. The words come from the parsed
document during a run, or are read again from the PDF with the same parser for jobs checked before this module
existed (`words_from_pdf`), so LayoutNet never has to run twice.
"""
from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field

SECTION_KIND = {"introduction": "introduction", "related_work": "related_work", "method": "method",
                "experiments": "experiments", "discussion": "discussion", "conclusion": "conclusion",
                "acknowledgments": "back", "disclosure": "back", "references": "references", "appendix": "appendix"}
SECTION_VI = {"abstract": "Abstract", "introduction": "Introduction", "related_work": "Related work",
              "method": "Method", "experiments": "Experiments", "discussion": "Discussion", "conclusion": "Conclusion",
              "appendix": "Appendix", "front": "Phần đầu", "other": "Thân bài", "back": "Phần cuối",
              "references": "References"}
SUMMARY_KINDS = ("abstract", "introduction", "conclusion")
RESULT_KINDS = ("experiments", "discussion", "table", "other", "method")

ABBREV = re.compile(r"(?:\b(?:e\.g|i\.e|et al|etc|vs|Fig|Figs|Tab|Eq|Eqs|Sec|Sect|No|Ref|Refs|Alg|approx|resp|cf|"
                    r"Dr|Mr|Ms|Prof|St|Jr|Inc|Ltd|Co|Corp|vol|pp|ed|eds|Eqn|Thm|Def|Prop|Lem|Ch|App|w\.r\.t|a\.k\.a)|"
                    r"\b[A-Z])\.$")


@dataclass
class Word:
    text: str
    bbox: list
    page: int
    block: int                     # PDF block index on the page (same numbering as the parser)
    line: int
    order: int                     # index on the page (FactTagger word key = (page, order))
    label: str = "body_text"       # LayoutNet label of the PaperIR block holding the word
    ir_block: str | None = None


@dataclass
class Sentence:
    text: str
    page: int
    block: str
    label: str
    section_kind: str
    section_title: str
    spans: list = field(default_factory=list)      # [(start, end, Word)] char span of every word in `text`
    index: int = 0                                 # position in its block

    def boxes(self, start: int, end: int) -> list[tuple[int, list]]:
        """[(page, bbox)] of the words covering text[start:end], merged per page and line."""
        out: dict[tuple, list] = {}
        for s, e, w in self.spans:
            if s < end and e > start:
                k = (w.page, w.block, w.line)
                b = out.get(k)
                out[k] = list(w.bbox) if b is None else [min(b[0], w.bbox[0]), min(b[1], w.bbox[1]),
                                                         max(b[2], w.bbox[2]), max(b[3], w.bbox[3])]
        return [(k[0], [round(v, 2) for v in b]) for k, b in out.items()]


def words_from_pages(pages: list[dict]) -> dict[int, list[Word]]:
    """ParsedDocument.pages (the run's own parse) -> words per page."""
    out = {}
    for p in pages:
        out[p["page"]] = [Word(_clean_word(t), list(b), p["page"], int(bl), int(ln), i)
                          for i, (t, b, bl, ln) in enumerate(zip(p["words"], p["bboxes"], p["block_ids"], p["line_ids"]))]
    return out


def words_from_pdf(pdf_path: str) -> dict[int, list[Word]]:
    import fitz

    from ..parsing.pdf_parser import extract_words

    out = {}
    with fitz.open(pdf_path) as doc:
        for pno in range(doc.page_count):
            ws = extract_words(doc[pno])
            out[pno + 1] = [Word(_clean_word(w["text"]), [round(v, 2) for v in w["bbox"]], pno + 1,
                                 w["block"], w["line"], i) for i, w in enumerate(ws)]
    return out


def _center_in(b, box, pad=1.5):
    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    return box[0] - pad <= cx <= box[2] + pad and box[1] - pad <= cy <= box[3] + pad


def attach_labels(paper: dict, words: dict[int, list[Word]]) -> dict[str, list[Word]]:
    """Give every word the LayoutNet label of its PaperIR block. Returns block id -> its words (reading order)."""
    by_block: dict[str, list[Word]] = defaultdict(list)
    blocks_by_page = defaultdict(list)
    for b in paper["blocks"]:
        blocks_by_page[b["page"]].append(b)
    for page, ws in words.items():
        blocks = blocks_by_page.get(page, [])
        by_pdf = {b["pdf_block"]: b for b in blocks if "pdf_block" in b}
        for w in ws:
            blk = by_pdf.get(w.block) if by_pdf else None
            if blk is None:
                cands = [b for b in blocks if _center_in(w.bbox, b["bbox"])]
                if len(cands) > 1:                       # overlapping boxes: the smallest one is the tightest fit
                    cands.sort(key=lambda b: (b["bbox"][2] - b["bbox"][0]) * (b["bbox"][3] - b["bbox"][1]))
                blk = cands[0] if cands else None
            if blk is not None:
                w.label, w.ir_block = blk["label"], blk["id"]
                by_block[blk["id"]].append(w)
            else:
                w.label = "ignore"
    return by_block


def _clean_word(t: str) -> str:
    """NFKC, and the soft hyphen some PDFs use for a real hyphen ("micro­F1") becomes "-"."""
    return unicodedata.normalize("NFKC", t).replace("­", "-")


def section_of_blocks(paper: dict) -> dict[str, tuple[str, str]]:
    """block id -> (section kind, section title) following the level-1 headings in reading order."""
    heads = {}
    for s in paper.get("sections", []):
        if s.get("level") == 1:
            heads[s["block"]] = s
    kind, title = "front", ""
    out = {}
    for b in paper["blocks"]:
        s = heads.get(b["id"])
        if s:
            kind = SECTION_KIND.get(s.get("canonical") or "", "other")
            num = f"{s['number']} " if s.get("number") else ""
            title = f"{num}{s.get('title') or ''}".strip()
        if b["label"] == "abstract_block":
            out[b["id"]] = ("abstract", "Abstract")
        else:
            out[b["id"]] = (kind, title)
    return out


def _join(words: list[Word]):
    """Words of one block -> text with char spans, joining words hyphenated across lines ("ad-" + "versarial")."""
    parts, spans, pos = [], [], 0
    i = 0
    while i < len(words):
        w = words[i]
        t = w.text
        group = [w]
        while t.endswith(("-", "‐")) and i + 1 < len(words) and words[i + 1].line != group[-1].line \
                and words[i + 1].text[:1].islower():
            i += 1
            t = t[:-1] + words[i].text
            group.append(words[i])
        if parts:
            parts.append(" ")
            pos += 1
        start = pos
        parts.append(t)
        pos += len(t)
        # the merged word maps back to all of its pieces (the value can sit on either line)
        for gw in group:
            spans.append((start, pos, gw))
        i += 1
    return "".join(parts), spans


SEG_FIX = False    # Phase 4: "vs ." / "e.g ." (space before the period, a PDF artifact). Off: on Test_Matcher v2
                   # the joined sentences add a false alarm (TM2-011) and +1 clean synthetic finding (48 -> 49)
SEG_PAREN = False  # Phase 4: no split inside an open "( ... )". Off: the joined sentences expose wrong anchor pins on
                   # clean papers (+2 findings on the synthetic clean set), see IMPLEMENTATION_LOG.md


def split_sentences(text: str) -> list[tuple[int, int]]:
    out, start = [], 0
    for m in re.finditer(r"[.!?](?=\s+[\"“(\[]?[A-Z0-9])", text):
        end = m.end()
        head = text[start:end]
        if ABBREV.search(head) or re.search(r"\d\s*\.$", head) and re.match(r"\s+\d", text[end:]):
            continue
        if SEG_FIX:
            # "(63.19% vs . 44.75% of ...)": the PDF text puts a space before the period of an abbreviation
            if ABBREV.search(re.sub(r"\s+\.$", ".", head)):
                continue
            # a period inside an open parenthesis ("(MAE 88.5 vs. our 1p-frac w/ Aug. 89.0)") ends no sentence
            if SEG_PAREN and head.count("(") > head.count(")") and re.search(r"\)", text[end:end + 200]):
                continue
        out.append((start, end))
        start = end
        while start < len(text) and text[start] == " ":
            start += 1
    if start < len(text):
        out.append((start, len(text)))
    return out


TEXT_LABELS = ("abstract_block", "body_text")
# LayoutNet sometimes labels a stand-alone result sentence (e.g. a highlight line between Keywords and the
# Introduction) as ignore/keywords/author; such a block is still read when it is a full sentence with a number.
LOOSE_LABELS = ("ignore", "keywords_block", "author_block")
_SENTENCE_LIKE = re.compile(r"^[A-Z(\[].{25,}\d.*[.!]\s*$", re.S)


def _sentence_like(b: dict) -> bool:
    t = (b.get("text") or "").strip()
    return len(t.split()) >= 6 and bool(_SENTENCE_LIKE.match(t)) and not re.search(r"https?://|@\w+\.|^\d+\s", t)


def _inside(a, b, tol=3.0) -> bool:
    return a[0] >= b[0] - tol and a[1] >= b[1] - tol and a[2] <= b[2] + tol and a[3] <= b[3] + tol


def absorb_stray_tables(paper: dict, by_block: dict[str, list[Word]]) -> int:
    """A "table" block of one or two lines with no caption, lying inside a text paragraph, is a number of that
    paragraph that the layout model boxed on its own (a different font, a bold value). Its words go back to the
    paragraph at their place on the page. Returns the number of blocks absorbed."""
    captioned = [o for o in paper.get("objects", []) if o.get("caption")]
    texts = [b for b in paper["blocks"] if b["label"] in TEXT_LABELS and b["id"] in by_block]
    n = 0
    for b in paper["blocks"]:
        if b["label"] != "table" or b["id"] not in by_block:
            continue
        if any(o["page"] == b["page"] and _inside(b["bbox"], o["bbox"]) for o in captioned):
            continue                                   # part of a real (captioned) table
        ws = by_block[b["id"]]
        if not ws or b["bbox"][3] - b["bbox"][1] > 26 or len(ws) > 12:
            continue
        host = next((t for t in texts if t["page"] == b["page"] and _inside(b["bbox"], t["bbox"])), None)
        if host is None:
            continue
        merged = by_block[host["id"]] + ws
        lines: list[list[Word]] = []
        for w in sorted(merged, key=lambda w: (w.bbox[1] + w.bbox[3]) / 2):
            cy = (w.bbox[1] + w.bbox[3]) / 2
            if lines and abs(cy - (lines[-1][0].bbox[1] + lines[-1][0].bbox[3]) / 2) <= 3.5:
                lines[-1].append(w)
            else:
                lines.append([w])
        for w in ws:
            w.label, w.ir_block = host["label"], host["id"]
        by_block[host["id"]] = [w for ln in lines for w in sorted(ln, key=lambda w: w.bbox[0])]
        del by_block[b["id"]]
        n += 1
    return n


def sentences(paper: dict, by_block: dict[str, list[Word]]) -> list[Sentence]:
    secs = section_of_blocks(paper)
    absorb_stray_tables(paper, by_block)
    # a paragraph cut by a page or column break is two blocks: glue them when the first stops mid-sentence
    groups: list[list[dict]] = []
    for b in paper["blocks"]:
        if b["id"] not in by_block or not (b["label"] in TEXT_LABELS or b["label"] in LOOSE_LABELS and _sentence_like(b)):
            continue
        if secs.get(b["id"], ("other", ""))[0] in ("references", "back"):
            continue
        prev = groups[-1][-1] if groups else None
        if prev is not None and prev["label"] == b["label"] == "body_text" \
                and not re.search(r"[.!?:]\W*$", prev["text"].strip()) and b["text"][:1].islower():
            groups[-1].append(b)
        else:
            groups.append([b])
    out = []
    for g in groups:
        first = g[0]
        kind, title = secs.get(first["id"], ("other", ""))
        text, spans = _join([w for b in g for w in by_block[b["id"]]])
        for k, (s, e) in enumerate(split_sentences(text)):
            sub = [(max(a, s) - s, min(z, e) - s, w) for a, z, w in spans if a < e and z > s]
            page = sub[0][2].page if sub else first["page"]
            blk = sub[0][2].ir_block if sub else first["id"]
            out.append(Sentence(text[s:e], page, blk, first["label"], kind, title, sub, k))
    return out
