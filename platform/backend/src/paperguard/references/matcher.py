"""Compare a parsed bibliography entry with a scholarly record and decide its status.

VERIFIED   same work: title matches and authors/year agree
PARTIAL    same work, but some field differs (authors missing, wrong year, title only partly matches)
MISMATCH   the entry points at a different work (DOI resolves to another paper, or title found but
           with completely different authors - a typical sign of a fabricated reference)
NOT_FOUND  no source knows a work with this title
"""
from __future__ import annotations

import re

from rapidfuzz import fuzz

from .parser import surname, title_key

T_SAME, T_CLOSE = 0.90, 0.75


def title_sim(a: str | None, b: str | None) -> float:
    ka, kb = title_key(a), title_key(b)
    if not ka or not kb:
        return 0.0
    # token order + a space-free ratio, which survives ligatures lost in PDF text ("tra c ow" = "traffic flow")
    r = max(fuzz.token_sort_ratio(ka, kb), fuzz.ratio(ka.replace(" ", ""), kb.replace(" ", "")))
    # the record dropped the cited title's subtitle: only a true prefix counts ("Active learning for CNNs: a coreset
    # approach" must not match "Convolutional Neural Networks", nor "X" match "A Cross-Attention X for Y")
    if len(kb) >= 25 and len(kb) < len(ka) and ka.startswith(kb[: max(10, len(kb) - 3)]):
        r = max(r, fuzz.partial_ratio(ka, kb) - 5)
    return r / 100


def doi_key(doi: str | None) -> str:
    """DOIs compared without hyphens: joining wrapped lines drops real ones ('08867-9' -> '088679')."""
    return re.sub(r"[-\s]", "", (doi or "").lower())


def _same_name(a: str, b: str) -> bool:
    return a == b or (len(a) > 3 and len(b) > 3 and fuzz.ratio(a, b) >= 85)


def _name_tokens(names: list[str]) -> list[set[str]]:
    """Every word of each record author, so 'Sycara Katia' and 'Katia Sycara' both match 'sycara'."""
    return [{surname(w) for w in re.split(r"[\s,]+", n) if len(w) > 1} for n in names]


def compare(parsed: dict, rec: dict) -> dict:
    ref_names = parsed.get("surnames") or []
    rec_tokens = _name_tokens(rec.get("authors") or [])
    found = [n for n in ref_names if any(any(_same_name(n, t) for t in toks) for toks in rec_tokens)]
    first_ok = bool(ref_names and rec_tokens and any(_same_name(ref_names[0], t) for t in rec_tokens[0]))
    year_diff = None if not (parsed.get("year") and rec.get("year")) else parsed["year"] - rec["year"]
    venue_sim = None
    if parsed.get("venue") and rec.get("venue"):
        venue_sim = fuzz.token_set_ratio(title_key(parsed["venue"]), title_key(rec["venue"])) / 100
    t = title_sim(parsed.get("title") or parsed.get("raw"), rec.get("title"))
    main = (parsed.get("title") or "").split(":")[0]
    if (t < T_SAME and ":" in (parsed.get("title") or "") and first_ok and year_diff in (0, 1, -1)
            and title_sim(main, rec.get("title")) >= 0.95):
        t = T_SAME                                     # record keeps only the main title ("LOF")
    return {
        "title": t,
        "first_author": first_ok,
        "author_share": len(found) / len(ref_names) if ref_names else None,
        "missing_authors": [n for n in ref_names if n not in found],
        "year_diff": year_diff, "venue_sim": venue_sim,
        "doi_same": bool(parsed.get("doi") and rec.get("doi") and doi_key(parsed["doi"]) == doi_key(rec["doi"])),
    }


def rank(parsed: dict, cands: list[dict]) -> tuple[dict | None, dict | None]:
    best, best_c, best_s = None, None, -1.0
    for rec in cands:
        c = compare(parsed, rec)
        s = c["title"] + 0.15 * bool(c["first_author"]) + 0.05 * bool(c["doi_same"]) - 0.05 * bool(rec.get("is_preprint"))
        if s > best_s:
            best, best_c, best_s = rec, c, s
    return best, best_c


def verdict(parsed: dict, rec: dict | None, c: dict | None) -> tuple[str, float, list[dict]]:
    """status, confidence, diffs [{field, yours, found}]"""
    if rec is None or c is None or c["title"] < T_CLOSE or (c["title"] < T_SAME and not c["first_author"]):
        # a loosely similar title by other authors is a different work, not this reference
        return "NOT_FOUND", 0.6 if parsed.get("confidence", 0) < 0.6 else 0.8, []
    diffs = []
    if c["title"] < T_SAME:
        diffs.append({"field": "Tên bài", "yours": parsed.get("title"), "found": rec.get("title")})
    no_author_overlap = c["author_share"] == 0 and len(parsed.get("surnames") or []) >= 2 and rec.get("authors")
    if c["title"] >= T_SAME and no_author_overlap:
        if len(title_key(parsed.get("title")).split()) < 4:
            # "Cognitive psychology": many books share a short title, so other authors prove nothing
            return "NOT_FOUND", 0.6, []
        return "MISMATCH", 0.85, [{"field": "Tác giả", "yours": ", ".join(parsed.get("authors") or []),
                                  "found": ", ".join(rec.get("authors")[:6] or [])}]
    if c["author_share"] is not None and (c["author_share"] < 0.67 or not c["first_author"]):
        diffs.append({"field": "Tác giả", "yours": ", ".join(parsed.get("authors") or []),
                      "found": ", ".join((rec.get("authors") or [])[:8]) + (" …" if len(rec.get("authors") or []) > 8 else "")})
    later_publication = rec.get("is_preprint") and (c["year_diff"] or 0) > 0   # cited the published version
    # journals: online-first and print issue are often 1-3 years apart; same title and authors is the same work
    same_work = c["title"] >= 0.97 and c["first_author"] and (c["author_share"] or 0) >= 0.67
    tolerance = 3 if same_work else 1
    if c["year_diff"] is not None and abs(c["year_diff"]) > tolerance and not later_publication:
        diffs.append({"field": "Năm", "yours": parsed.get("year"), "found": rec.get("year")})
    arxiv_version = any((d or "").startswith("10.48550/") for d in (parsed.get("doi"), rec.get("doi")))
    if parsed.get("doi") and rec.get("doi") and not c["doi_same"] and not arxiv_version:
        diffs.append({"field": "DOI", "yours": parsed.get("doi"), "found": rec.get("doi")})
    status = "VERIFIED" if not diffs else "PARTIAL"
    conf = round(min(1.0, 0.5 + 0.5 * c["title"]) if status == "VERIFIED" else 0.5 + 0.4 * c["title"], 2)
    return status, conf, diffs
