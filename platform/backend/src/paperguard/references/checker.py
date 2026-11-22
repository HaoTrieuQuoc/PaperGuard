"""Check References: offline checks (citations <-> bibliography, list quality) and online verification.

offline_check() runs inside the pipeline, right after PaperIR (milliseconds, no network).
verify_online() runs afterwards in the background and fills in, per entry, the status
VERIFIED / PARTIAL / MISMATCH / NOT_FOUND plus flags (retracted, published version of a preprint,
DOI missing or wrong). Both write into the same report dict, which the API serves as it fills.
"""
from __future__ import annotations

import re
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed

from .citations import find_citations, link_citations
from .ligatures import repair, split_glued
from .matcher import T_SAME, compare, doi_key, rank, title_sim, verdict
from .parser import parse_entry, surname, title_key
from .sources import SourceError

STATUSES = ["VERIFIED", "PARTIAL", "MISMATCH", "NOT_FOUND"]
# web pages, code, models and datasets: not in scholarly indexes, so "not found" there is expected, not suspicious
WEB_RE = re.compile(r"github\.com|github\.io|gitlab\.|wikipedia\.org|civitai\.com|huggingface\.co|kaggle\.com|archive\.ics\.uci\.edu|"
                    r"europa\.eu|\.gov\b|youtube\.com|medium\.com|openai\.com|pytorch\.org|tensorflow\.org|"
                    r"UCI Machine Learning Repository|\bdataset\b|\bsoftware\b|\bonline\b|accessed|retrieved", re.I)


def is_web_resource(text: str, parsed: dict) -> bool:
    if parsed.get("arxiv") or (parsed.get("doi") and not parsed["doi"].startswith("10.24432/")):  # UCI DOIs are DataCite
        return False
    t = re.sub(r"\s+", "", text)                                   # "https : / / civitai . com" spaced URLs
    return bool(WEB_RE.search(text) or WEB_RE.search(t)) or bool(parsed.get("url") and not parsed.get("title"))


AFFIL_WORDS = re.compile(r"universit|institut|school|college|department|laborator|centre|center|academy|"
                         r"inc\.|ltd|gmbh|corporation|research|@|\bdept\b", re.I)


def _paper_authors(front: dict) -> list[str]:
    """Surnames of the paper's own authors, from the author block text (names come before affiliations)."""
    text = (front.get("authors") or {}).get("text") or ""
    names = []
    for part in re.split(r",|\band\b|·|\n", text):
        part = re.sub(r"[\d*†‡§⋆()]+", " ", part).strip()
        if AFFIL_WORDS.search(part):
            break
        words = part.split()
        if 1 < len(words) <= 4 and all(w[:1].isupper() for w in words):
            names.append(surname(part))
    return names


def _paper_year(metadata: dict, entries: list[dict]) -> int:
    m = re.search(r"D:(\d{4})", (metadata or {}).get("creationDate") or "")
    if m:
        return int(m.group(1))
    years = [e["year"] for e in entries if e.get("year")]
    return max(years) if years else time.localtime().tm_year


PARSED_KEYS = ("authors", "title", "venue", "year", "pages", "doi", "arxiv", "url", "style", "confidence")


def reparse(text: str) -> dict:
    """Parsed fields of one entry as stored in the report (title with ligatures repaired)."""
    p = parse_entry(text)
    p["title"] = repair(p["title"])
    return {k: p[k] for k in PARSED_KEYS}


# "pp. –" or "pp." with nothing after; not the initials in "Vert, J.p.,"
EMPTY_PAGES_RE = re.compile(r"(?:^|[\s,(])pp?\.\s*[–\-—]+(?!\s*\d)|(?:^|[\s,(])pp\.\s*(?=[,;(]|$)")
# a model or tool name with a version written all in lower case: "yolov8", "qwen2.5-vl", "gpt-4", "3d"
LOWER_NAME_RE = re.compile(r"(?<![\w\-])(?:[a-z]{2,}v?\d+(?:\.\d+)*(?:-[a-z]+)?|\d+d)(?![\w])")


def entry_flags(text: str, parsed: dict) -> list[dict]:
    """What the entry itself shows is wrong, before any lookup: malformed DOI, empty page range, no venue,
    a versioned model name that lost its capitals (BibTeX without {braces})."""
    out = []
    m = DOI_LABEL_RE.search(text)                      # "DOI: abc.123/x": written as a DOI but not one
    if m and not parsed.get("doi") and "10." not in m.group(1) and not m.group(1).lower().startswith("http"):
        out.append({"kind": "doi_format", "level": "warning",
                    "message": f"DOI “{m.group(1).rstrip('.,;')}” sai cú pháp: DOI luôn có dạng 10.xxxx/…"})
    if EMPTY_PAGES_RE.search(text):
        out.append({"kind": "empty_pages", "level": "warning", "message": "Số trang để trống (“pp. –”): điền trang đầu–cuối."})
    if not parsed.get("venue") and not parsed.get("arxiv") and not parsed.get("doi") and parsed.get("title") \
            and not is_web_resource(text, parsed):
        out.append({"kind": "incomplete", "level": "info",
                    "message": "Không thấy nơi đăng (hội nghị, tạp chí, sách) hay nhà xuất bản: kiểm tra tài liệu có đủ thông tin."})
    low = LOWER_NAME_RE.findall(re.sub(r"\S*(?:https?://|www\.|github)\S*", " ", parsed.get("title") or ""))
    if low:
        out.append({"kind": "lowercase_name", "level": "info",
                    "message": f"Tên riêng bị viết thường trong tên bài: {', '.join(low[:3])}. Trong BibTeX, bọc bằng {{…}} "
                               "để giữ chữ hoa (ví dụ {YOLOv8})."})
    return out


# "DOI: x", "doi x" or "https://doi.org/x"; not the "doi" of a bare "https://doi.org/" whose id went to the next line
DOI_LABEL_RE = re.compile(r"(?:\bdoi(?:\s*:\s*|\s+)|https?://(?:dx\.)?doi\.org/\s*)(\S+)", re.I)


def offline_check(ir: dict) -> dict:
    refs = ir.get("references") or {}
    raw_entries = refs.get("entries") or []
    entries = []
    for i, e in enumerate(raw_entries):
        p = parse_entry(e["text"])
        p["title"] = repair(p["title"])                   # "tra c ow" -> "traffic flow"
        num = e.get("number") or p["number"] or i + 1
        entries.append({"number": num, "text": p["raw"], "page": e["page"], "bbox": e["bbox"],
                        "parsed": {k: p[k] for k in ("authors", "title", "venue", "year", "pages", "doi", "arxiv",
                                                     "url", "style", "confidence")},
                        "surnames": p["surnames"], "year": p["year"],
                        "status": "PENDING", "confidence": None, "match": None, "diffs": [], "flags": []})
    numeric = (refs.get("style") in ("n.", "[n]")) or sum(bool(e.get("number")) for e in raw_entries) > len(raw_entries) / 2
    if numeric:                        # list order = numbering, whatever order the page layout gave us
        entries.sort(key=lambda e: e["number"])
    cites = find_citations(ir["blocks"], entries, numeric)
    link = link_citations(cites, entries)
    for e in entries:
        e["cited_at"] = link["cited_at"].get(e["number"], [])
        e.pop("surnames", None)
        e.pop("year", None)

    # ---- list quality
    for e in entries:
        e["flags"] += entry_flags(e["text"], e["parsed"])
    dup_groups = {}
    for e in entries:
        k = e["parsed"]["doi"] or title_key(e["parsed"]["title"])
        if k and len(k) > 12:
            dup_groups.setdefault(k, []).append(e["number"])
    duplicates = [g for g in dup_groups.values() if len(g) > 1]
    for g in duplicates:
        for n in g:
            e = next(x for x in entries if x["number"] == n)
            e["flags"].append({"kind": "duplicate", "level": "warning",
                               "message": f"Trùng với tài liệu số {', '.join(str(x) for x in g if x != n)}."})
    year = _paper_year(ir.get("metadata"), [{"year": e["parsed"]["year"]} for e in entries])
    years = [e["parsed"]["year"] for e in entries if e["parsed"]["year"]]
    recent = sum(1 for y in years if year - y <= 5)
    own = set(_paper_authors(ir.get("front") or {}))
    self_cites = [e["number"] for e in entries if own & {surname(a) for a in e["parsed"]["authors"]}]
    for n in self_cites:
        next(x for x in entries if x["number"] == n)["flags"].append(
            {"kind": "self_citation", "level": "info", "message": "Tài liệu có tác giả trùng với tác giả của bài."})

    return {
        "style": "numeric" if numeric else "author-year",
        "entries": entries,
        "citations": {"total": len(cites), "unresolved": link["unresolved"], "uncited": link["uncited"]},
        "quality": {"n_entries": len(entries), "duplicates": duplicates, "paper_year": year,
                    "recent_share": round(recent / len(years), 2) if years else None, "recent_window": 5,
                    "self_citations": self_cites, "own_authors": sorted(own)},
        "online": {"status": "pending" if entries else "skipped", "done": 0, "total": len(entries),
                   "started_at": None, "finished_at": None, "error": None, "calls": None},
        "summary": summarize(entries),
    }


def needs_attention(e: dict) -> bool:
    """Same rule as the References tab's "Cần xem lại": everything except entries that fully pass (found,
    correct and cited). Web pages and failed lookups are listed too, so the lecturer can check them by hand.
    Mirrored by needsAttention() in web/src/components/ReferencesTab.tsx: change both together."""
    if e["status"] == "PENDING" and e.get("cited_at") and not any(f["level"] != "info" for f in e["flags"]):
        return False                                 # still being looked up, nothing found offline
    return outcome(e) != "ok" or not e.get("cited_at")


def outcome(e: dict) -> str:
    """One bucket per entry, so the counts always add up to the number of entries:
    ok (found and correct), problem (wrong, not found, or a warning such as retracted/duplicate),
    web (a web page or dataset: nothing to verify), pending (lookup not done or failed)."""
    web = any(f["kind"] == "web_resource" for f in e["flags"])
    if any(f["level"] != "info" for f in e["flags"]):
        return "problem"                             # duplicate, malformed DOI…: wrong whatever the lookup says
    if e["status"] in ("PENDING", "ERROR"):
        return "pending"
    if e["status"] == "VERIFIED":
        return "ok"
    return "web" if e["status"] == "NOT_FOUND" and web else "problem"


def summarize(entries: list[dict]) -> dict:
    c = Counter(e["status"] for e in entries)
    flags = Counter(f["kind"] for e in entries for f in e["flags"])
    counts = Counter(outcome(e) for e in entries)
    # "uncited" is about the citations, not about the entry itself: counted apart, never inside ok/problem
    return {"by_status": {s: c.get(s, 0) for s in STATUSES + ["PENDING", "ERROR"]}, "flags": dict(flags),
            "counts": {k: counts.get(k, 0) for k in ("ok", "problem", "web", "pending")} |
                      {"uncited": sum(1 for e in entries if not e.get("cited_at"))},
            "attention": sum(needs_attention(e) for e in entries)}


# ---------------------------------------------------------------------------- online
def _safe(fn, *args, **kw):
    """One source failing (quota, network) must not fail the entry: the other source still runs."""
    try:
        return fn(*args, **kw)
    except SourceError:
        return []


def _prepare(entry: dict) -> dict:
    p = {**entry["parsed"], "raw": repair(entry["text"]), "surnames": [surname(a) for a in entry["parsed"]["authors"]]}
    p["surnames"] = [s for s in p["surnames"] if s]
    return p


def _clean(p: dict, c: dict | None) -> bool:
    """A match good enough to stop searching: same title and, when we know them, the same first author.
    Stopping on title alone picks namesakes ("VBPR" for "BPR", another "Denoising diffusion ..." record)."""
    return bool(c and c["title"] >= T_SAME and (c["first_author"] or not p.get("surnames")))


def lost_capitals(cited: str, original: str) -> list[str]:
    """Words the original title writes with inner capitals (YOLOv8, SAM, VideoHallu, 3D) that the reference list
    prints in lower case ("yolov8", "sam", "videohallu")."""
    have = {w for w in re.findall(r"[\w.\-]+", cited)}
    out = []
    for w in re.findall(r"[\w.\-]+", original):
        if len(w) < 2 or not any(c.isupper() for c in w[1:]) or w in have:
            continue
        cited_form = next((h for h in have if h.lower() == w.lower()), None)
        if cited_form and not any(c.isupper() for c in cited_form[1:]):
            out.append(w)
    return list(dict.fromkeys(out))


def _verify_one(entry: dict, client, by_doi: dict) -> dict:
    """Find the best record for one entry. Order: its own DOI -> Crossref (whole string) -> OpenAlex (title)."""
    p = _prepare(entry)
    flags, cands = [], []
    doi = p["doi"] or (f"10.48550/arxiv.{p['arxiv']}" if p["arxiv"] else None)
    if doi and doi in by_doi:
        cands.append(by_doi[doi])
    elif p["doi"]:
        try:
            rec = client.crossref_doi(p["doi"])
        except SourceError:
            rec = False
        if rec:
            cands.append(rec)
        elif rec is None:
            flags.append({"kind": "doi_invalid", "level": "warning", "message": f"DOI {p['doi']} không tồn tại."})
    best, c = rank(p, cands)
    if p["doi"] and best and c["title"] < 0.75:          # the DOI resolves to some other paper
        flags.append({"kind": "doi_mismatch", "level": "warning",
                      "message": f"DOI trỏ tới bài khác: “{best['title']}”."})
        cands = []
        best, c = None, None
    if not _clean(p, c):
        cands += _safe(client.crossref_search, p["raw"])     # Crossref parses the whole reference string itself
        best, c = rank(p, cands)
    if not _clean(p, c) and p.get("title") and p.get("confidence", 0) >= 0.6:
        cands += _safe(client.openalex_title, p["title"])    # keyword match on the title field
        best, c = rank(p, cands)
        unglued = split_glued(p["title"])
        if not _clean(p, c) and unglued != p["title"]:
            cands += _safe(client.openalex_title, unglued)   # "naive bayeswhich naive bayes" lost its dash
            best, c = rank(p, cands)
    if not _clean(p, c) and p.get("title") and getattr(client, "s2_enabled", False):
        cands += _safe(client.s2_match, p["title"])          # optional: ML venues without DOIs
        best, c = rank(p, cands)
    if not cands and not client.available("crossref") and not client.available("openalex"):
        raise SourceError("; ".join(client.disabled.values()))
    if best and p.get("doi") and doi_key(best.get("doi")) == doi_key(p["doi"]):
        flags = [f for f in flags if f["kind"] != "doi_invalid"]   # only its hyphens were lost in the PDF text
    status, conf, diffs = verdict(p, best, c)
    if any(f["kind"] == "doi_mismatch" for f in flags) and status == "NOT_FOUND":
        status = "MISMATCH"
    if status == "NOT_FOUND" and is_web_resource(entry["text"], p):
        flags.append({"kind": "web_resource", "level": "info",
                      "message": "Trang web, mã nguồn hoặc bộ dữ liệu: không có trong nguồn học thuật. Hãy kiểm tra link còn mở được."})
    if best and status in ("VERIFIED", "PARTIAL") and not p.get("doi") and best.get("doi") \
            and not best["doi"].startswith("10.48550/") and status == "VERIFIED":
        flags.append({"kind": "missing_doi", "level": "info", "message": f"Có thể thêm DOI: {best['doi']}.",
                      "link": f"https://doi.org/{best['doi']}"})
    if best and status in ("VERIFIED", "PARTIAL") and not any(f["kind"] == "lowercase_name" for f in entry["flags"]):
        lost = lost_capitals(p.get("title") or "", best.get("title") or "")
        if lost:
            flags.append({"kind": "lowercase_name", "level": "info",
                          "message": f"Tên riêng mất chữ hoa so với bản gốc: {', '.join(lost[:4])}. Trong BibTeX, bọc bằng "
                                     "{…} để giữ chữ hoa."})
    match = None
    if best and status != "NOT_FOUND":
        match = {k: best.get(k) for k in ("source", "title", "authors", "year", "venue", "doi", "url", "type",
                                          "is_retracted", "is_preprint")}
        match["title_similarity"] = round(c["title"], 2)
    return {"status": status, "confidence": conf, "match": match, "diffs": diffs, "flags": flags}


def _enrich(entries: list[dict], client, by_doi: dict):
    """After matching: retraction flags (OpenAlex, by DOI in batches) and published versions of preprints."""
    found = sorted({e["match"]["doi"] for e in entries if e.get("match") and e["match"].get("doi")} - set(by_doi))
    if found:
        try:
            by_doi.update(client.openalex_by_dois(found))
        except SourceError:
            pass
    for e in entries:
        m = e.get("match")
        if not m or e["status"] not in ("VERIFIED", "PARTIAL"):
            continue
        oa = by_doi.get(m.get("doi") or "")
        if (oa and oa.get("is_retracted")) or m.get("is_retracted"):
            e["flags"].append({"kind": "retracted", "level": "error", "message": "Bài này đã bị rút (retracted)."})
        venue = (e["parsed"].get("venue") or "").lower()
        preprint = e["parsed"].get("arxiv") or "arxiv" in venue or "corr" in venue or m.get("is_preprint") \
            or (oa or {}).get("is_preprint")
        if preprint:
            p = _prepare(e)
            pub, pc = rank(p, [r for r in _safe(client.crossref_published, m["title"]) if not r.get("is_preprint")])
            if pub and pc and pc["title"] >= 0.95 and pc["first_author"]:
                e["flags"].append({"kind": "published_version", "level": "info",
                                   "message": f"Đã có bản chính thức: {pub['venue'] or 'đã xuất bản'} ({pub['year']}).",
                                   "link": pub.get("url"), "record": pub})


def verify_online(report: dict, client, workers: int = 6, on_progress=None) -> dict:
    entries = report["entries"]
    on = report["online"]
    on.update(status="running", done=0, started_at=time.strftime("%Y-%m-%dT%H:%M:%S"), error=None)

    def tick():
        report["summary"] = summarize(entries)
        if on_progress:
            on_progress(report)

    tick()
    dois = sorted({e["parsed"]["doi"] for e in entries if e["parsed"]["doi"]} |
                  {f"10.48550/arxiv.{e['parsed']['arxiv']}" for e in entries if e["parsed"]["arxiv"]})
    try:
        by_doi = client.openalex_by_dois(dois) if dois else {}
    except SourceError:
        by_doi = {}
    failures = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(_verify_one, e, client, by_doi): e for e in entries}
        for f in as_completed(futs):
            e = futs[f]
            try:
                res = f.result()
                e["flags"] = [x for x in e["flags"] if x["kind"] in ("duplicate", "self_citation")] + res.pop("flags")
                e.update(res)
            except Exception as ex_:                      # every source unavailable for this entry
                failures += 1
                e.update(status="ERROR", confidence=None)
                e["error"] = str(ex_)
            on["done"] += 1
            tick()
    _enrich(entries, client, by_doi)
    on.update(status="done" if failures < len(entries) else "offline",
              finished_at=time.strftime("%Y-%m-%dT%H:%M:%S"), calls=dict(client.calls),
              notes=list(client.disabled.values()))
    if failures == len(entries):
        on["error"] = "; ".join(client.disabled.values()) or "Không kết nối được nguồn học thuật."
    tick()
    return report


__all__ = ["offline_check", "verify_online", "summarize", "compare", "title_sim", "STATUSES"]
