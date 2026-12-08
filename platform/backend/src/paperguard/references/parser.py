"""Rule-based parser for one bibliography entry -> authors, title, venue, year, pages, DOI, arXiv id, URL.

Handles the three layouts seen in CS papers:
  splncs04 (LNCS)  "Breunig, M.M., Kriegel, H.P.: LOF: identifying ... outliers. In: Proc. SIGMOD. pp. 93-104 (2000)"
  IEEE             'M. Breunig and H. Kriegel, "LOF: identifying ... outliers," in Proc. SIGMOD, 2000, pp. 93-104.'
  APA / author-year "Breunig, M. M., & Kriegel, H. P. (2000). LOF: identifying ... outliers. In Proc. SIGMOD."
Each result carries a confidence; a low one tells the checker to search with the raw string instead.
"""
from __future__ import annotations

import re
import unicodedata

DOI_RE = re.compile(r"\b(10\.\d{4,9}/[^\s\"<>]+)", re.I)
ARXIV_RE = re.compile(r"(?:arXiv[:\s]*|arxiv\.org/(?:abs|pdf)/)(\d{4}\.\d{4,5})(?:v\d+)?", re.I)
CORR_RE = re.compile(r"\bCoRR\b.*?abs/(\d{4}\.\d{4,5})", re.I)
URL_RE = re.compile(r"https?://\S+")
NUM_PREFIX_RE = re.compile(r"^\s*(?:\[(\d{1,4})\]|(\d{1,4})\.)\s*")
YEAR_RE = re.compile(r"(?<!\d)(1[6-9]\d\d|20[0-4]\d)[a-z]?(?!\d)")
PAGES_RE = re.compile(r"\b(?:pp?\.|pages)\s*(\d+)\s*[–\-]+\s*(\d+)|\b(\d+)\s*[–\-]\s*(\d+)\b(?=\s*[(.,]|\s*$)")
QUOTED_RE = re.compile(r"[“\"](.+?)[,.]?[”\"]")
INITIALS_RE = re.compile(r"^(?:[A-Z][a-z]?\.?\s?-?)+$")
VENUE_HINT_RE = re.compile(r"^(?:In:?|In\s+Proc|Proc\.|Proceedings|arXiv|CoRR|IEEE|ACM|Journal|Trans\.|Springer|Advances|"
                           r"International|Conference|Workshop|Lecture Notes|LNCS|Neural|Nature|Science|Pattern|"
                           r"Computer|The\s+\w+\s+Conference)", re.I)


def normalize(text: str) -> str:
    t = unicodedata.normalize("NFKC", text or "")
    t = re.sub(r"(?<=\d)[\ufffd\x15](?=\d)", "–", t)     # en dash lost by the PDF font ("93�104")
    t = re.sub(r"[\x00-\x1f]", " ", t)
    t = t.replace("\ufffd", "")
    t = re.sub(r"\s?[´`¨˜ˆ]\s?(?=\w)", "", t)              # detached accents: "G´omez" -> "Gomez"
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _split_authors_lncs(s: str) -> list[str]:
    """'Breunig, M.M., Kriegel, H.P., Ng, R.T.' or 'Breunig, M.M., Kriegel, H.P. and Ng, R.T.' -> surnames."""
    s = re.sub(r"\s*(?:,\s*)?(?:and|&)\s+", ", ", s)
    s = re.sub(r",?\s*et al\.?", "", s)
    toks = [t.strip() for t in s.split(",") if t.strip()]
    names, i = [], 0
    while i < len(toks):
        if i + 1 < len(toks) and INITIALS_RE.match(toks[i + 1]):
            names.append(f"{toks[i + 1]} {toks[i]}".strip())
            i += 2
        else:
            names.append(toks[i])
            i += 1
    return names


def _split_authors_ieee(s: str) -> list[str]:
    """'M. M. Breunig, H.-P. Kriegel, and R. T. Ng' -> full names."""
    s = re.sub(r",?\s*et al\.?", "", s)
    parts = re.split(r",\s*(?:and\s+)?|\s+and\s+", s)
    return [p.strip() for p in parts if p.strip()]


def surname(name: str) -> str:
    """Family name, folded: 'H.-P. Kriegel' -> 'kriegel', 'Kendall, Alex' -> 'kendall'."""
    if "," in name:
        name = name.split(",")[0]
    n = "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c))   # Müller -> Muller
    n = re.sub(r"[^\w\s'-]", " ", n)
    toks = [t for t in n.split() if len(t) > 1 or t.isdigit()]
    return toks[-1].lower() if toks else ""


def _title_end(s: str) -> int:
    """Index where a splncs04/APA title ends: first '. ' followed by a venue word, capital letter or '('."""
    for m in re.finditer(r"[.?!]\s+", s):
        rest = s[m.end():]
        if VENUE_HINT_RE.match(rest) or re.match(r"[A-Z(0-9]", rest):
            return m.start() + (1 if s[m.start()] in "?!" else 0)
    return len(s)


def parse_entry(raw: str) -> dict:
    text = normalize(raw)
    out = {"raw": text, "number": None, "authors": [], "title": None, "venue": None, "year": None,
           "pages": None, "doi": None, "arxiv": None, "url": None, "style": None, "confidence": 0.0}
    text = re.sub(r"\s*(?:\.\.\.|…)\s*,?\s*", " ", text)        # "Tao, Y., ... & Cui, B."
    text = re.sub(r"(\w) ,", r"\1,", text)                          # "Landol , F." (lost ligature before comma)
    m = NUM_PREFIX_RE.match(text)
    if m:
        out["number"] = int(m.group(1) or m.group(2))
        text = text[m.end():]
    if (d := DOI_RE.search(text)):
        doi = re.split(r"https?://", d.group(1))[0]               # "...1859912https://dl.acm.org/..." glued URL
        out["doi"] = doi.rstrip(".,;)").lower()
    if (a := ARXIV_RE.search(text) or CORR_RE.search(text)):
        out["arxiv"] = a.group(1)
    if (u := URL_RE.search(text)):
        out["url"] = u.group(0).rstrip(".,;)")
    # years: ignore page ranges ("pp. 1907-1913"), arXiv ids, DOIs and URLs, which are full of 4-digit numbers
    yr_text = re.sub(r"(?:pp?\.|pages)?\s*\d+\s*[–\-]+\s*\d+", " ", text)
    yr_text = re.sub(r"arXiv[:\s]*\S+|10\.\d{4,9}/\S+|https?://\S+", " ", yr_text, flags=re.I)
    years = YEAR_RE.findall(yr_text)
    if (paren := re.findall(r"\((1[6-9]\d\d|20[0-4]\d)[a-z]?(?:,[^)]{0,30})?\)", text)):
        out["year"] = int(paren[-1])
    elif years:
        out["year"] = int(years[-1])
    if (p := PAGES_RE.search(text)):
        a, b = (p.group(1), p.group(2)) if p.group(1) else (p.group(3), p.group(4))
        if a and b and (p.group(1) or not (YEAR_RE.fullmatch(a) and YEAR_RE.fullmatch(b))):   # "pp." is explicit
            out["pages"] = f"{a}–{b}"

    # IEEE titles end with ',"' or '."'; prefer that closing so inner quotes ('"Japan Live Dashboard" for ...') survive
    q = re.search(r"[“\"](.+?)[,.][”\"]", text) or QUOTED_RE.search(text)
    apa = re.match(r"^(.+?)\s*\((1[6-9]\d\d|20[0-4]\d)[a-z]?(?:,[^)]{0,30})?\)\.?\s*(.+)$", text)
    dot_year = re.match(r"^(.+?)\.\s+(1[6-9]\d\d|20[0-4]\d)[a-z]?\.\s+(.+)$", text)
    colon = re.match(r"^([^:]{2,400}?[A-Z]\.(?:-?[A-Z]\.)*|[^:]{2,400}?et al\.?):\s*(.+)$", text)
    # "Surname, I., Surname, I., & Surname, I. Title. Venue, year" (author list then title, no colon/parens)
    plain = re.match(r"^((?:(?:&\s*|and\s+)?[A-Z][\w'\-]+(?:\s[\w'\-]+){0,3},\s*(?:[A-Z]\.\s?-?)+,?\s*)+(?:et al\.,?)?)\s*(?=[A-Z0-9])(.+)$", text)
    if colon and q and colon.end(1) < q.start():
        q = None                                                          # quotes inside an LNCS title
    if apa and (len(apa.group(3).strip(" .")) <= 8 or len(apa.group(1)) >= 400):
        apa = None                                                        # trailing "(2020)." is not an APA header
    if dot_year and (len(dot_year.group(1)) >= 400 or len(dot_year.group(3).strip(" .")) <= 8
                     or VENUE_HINT_RE.match(dot_year.group(3).strip())):
        dot_year = None
    if apa and dot_year and dot_year.start(2) < apa.start(2):
        apa = None
    if apa and colon and apa.start(2) < colon.end(1):
        colon = None                                                      # "Author, A. (2020). Title: subtitle"
    if q and q.start() < 300:                                             # IEEE: title in quotes
        out["style"] = "ieee"
        out["authors"] = _split_authors_ieee(text[:q.start()].rstrip(" ,"))
        out["title"] = q.group(1).strip(" ,.")
        out["venue"] = re.sub(r"^\s*[,.]?\s*(?:in\s+)?", "", text[q.end():], flags=re.I).split(", 1")[0].split(", 2")[0].strip(" ,.") or None
        conf = 0.9
    elif colon:                                                           # splncs04: "Authors: Title. Venue (year)"
        out["style"] = "lncs"
        out["authors"] = _split_authors_lncs(colon.group(1))
        rest = colon.group(2)
        k = _title_end(rest)
        out["title"] = rest[:k].strip(" .")
        out["venue"] = re.sub(r"^In:?\s*", "", rest[k:].strip(" .")) or None
        conf = 0.9 if out["title"] and len(out["title"]) > 8 else 0.5
    elif apa:                                                             # APA: "Authors (year). Title. Venue"
        out["style"] = "apa"
        out["authors"] = _split_authors_lncs(apa.group(1).rstrip(" ,."))
        rest = apa.group(3)
        k = _title_end(rest)
        out["title"] = rest[:k].strip(" .")
        out["venue"] = re.sub(r"^In:?\s*", "", rest[k:].strip(" .")) or None
        conf = 0.8
    elif dot_year:                                                        # "Authors. 2019. Title. Venue"
        out["style"] = "author-year"
        out["authors"] = _split_authors_ieee(dot_year.group(1).rstrip(" ,."))
        rest = dot_year.group(3)
        k = _title_end(rest)
        out["title"] = rest[:k].strip(" .")
        out["venue"] = re.sub(r"^In:?\s*", "", rest[k:].strip(" .")) or None
        conf = 0.85 if out["title"] and len(out["title"]) > 8 else 0.5
    elif plain and plain.group(1).count(",") >= 1:
        out["style"] = "plain"
        out["authors"] = _split_authors_lncs(plain.group(1).rstrip(" ,"))
        rest = plain.group(2)
        k = _title_end(rest)
        out["title"] = rest[:k].strip(" .")
        out["venue"] = re.sub(r"^In:?\s*", "", rest[k:].strip(" .")) or None
        conf = 0.8
    else:                                                                 # unknown: authors. title. venue
        parts = [p.strip() for p in re.split(r"\.\s+", text) if p.strip()]
        if len(parts) >= 3 and YEAR_RE.fullmatch(parts[1]):
            out["authors"] = _split_authors_ieee(parts[0])
            out["title"] = parts[2]
            out["venue"] = ". ".join(parts[3:]) or None
        elif len(parts) >= 2:
            out["authors"] = _split_authors_ieee(parts[0])
            out["title"] = parts[1]
            out["venue"] = ". ".join(parts[2:]) or None
        out["style"] = "unknown"
        conf = 0.3
    if out["venue"]:
        v = re.sub(r"\s*\(?(1[6-9]\d\d|20[0-4]\d)\)?\.?$", "", out["venue"])
        v = re.sub(r"[.,]?\s*(?:pp?\.|pages)\s*\d+\s*[–\-]+\s*\d+.*$", "", v)          # "... Conference. pp. 283-284"
        v = re.sub(r"\s*(?:https?://|doi:|arXiv:)\S*.*$", "", v, flags=re.I)
        out["venue"] = v.strip(" ,.") or None
    if out["title"] and len(out["title"].split()) < 2:
        conf = min(conf, 0.4)
    if not out["year"]:
        conf = min(conf, 0.6)
    out["confidence"] = conf
    out["surnames"] = [s for s in (surname(a) for a in out["authors"]) if s]
    return out


def title_key(title: str | None) -> str:
    """Folded title for comparing and de-duplicating."""
    t = unicodedata.normalize("NFKD", (title or "").lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", t).strip()
