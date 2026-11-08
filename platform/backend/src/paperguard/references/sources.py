"""Scholarly sources: OpenAlex (primary) and Crossref (fallback), with rate limiting and a disk cache.

Both are free and keyless. Crossref's public pool allows ~1 request/s; setting a contact e-mail
(references.contact_email in platform.yaml) moves requests to its faster "polite" pool. Every work is
returned as one common record:
    {source, id, title, authors: [names], surnames, year, venue, doi, url, type, is_retracted}
"""
from __future__ import annotations

import hashlib
import re
import json
import threading
import time
from pathlib import Path
from urllib.parse import quote

import httpx

from .parser import surname

OA_SELECT = "id,doi,display_name,publication_year,authorships,primary_location,type,is_retracted"
CR_SELECT = "DOI,title,subtitle,author,issued,container-title,type,URL,update-to,relation"


class RateLimiter:
    def __init__(self, per_second: float):
        self.interval = 1.0 / per_second
        self.lock = threading.Lock()
        self.next = 0.0

    def wait(self):
        with self.lock:
            now = time.monotonic()
            delay = self.next - now
            self.next = max(now, self.next) + self.interval
        if delay > 0:
            time.sleep(delay)


class SourceError(Exception):
    pass


class Client:
    def __init__(self, cache_dir: Path, contact_email: str | None = None, timeout: float = 12.0,
                 openalex_api_key: str | None = None, semantic_scholar: bool = False, s2_api_key: str | None = None):
        self.cache = Path(cache_dir)
        self.cache.mkdir(parents=True, exist_ok=True)
        ua = "PaperGuard/0.1 (academic paper checker" + (f"; mailto:{contact_email}" if contact_email else "") + ")"
        self.http = httpx.Client(timeout=timeout, headers={"User-Agent": ua}, follow_redirects=True)
        self.mailto = contact_email
        self.oa_key = openalex_api_key
        # Crossref public pool: 1 request/s and 1 at a time; the polite pool (contact e-mail) allows more
        self.s2_enabled, self.s2_key = semantic_scholar, s2_api_key
        self.limit = {"openalex": RateLimiter(8), "crossref": RateLimiter(8 if contact_email else 1),
                      "s2": RateLimiter(1 if s2_api_key else 0.3)}     # keyless S2: ~100 requests / 5 min, shared
        self.slots = {"openalex": threading.Semaphore(4), "crossref": threading.Semaphore(3 if contact_email else 1),
                      "s2": threading.Semaphore(1)}
        self.calls = {"openalex": 0, "crossref": 0, "s2": 0, "cache": 0}
        self.disabled: dict[str, str] = {}        # source -> why it is skipped for the rest of this run

    def available(self, source: str) -> bool:
        return source not in self.disabled

    def get(self, source: str, url: str, ttl_days: int = 30):
        key = hashlib.sha1(url.encode()).hexdigest()
        f = self.cache / source / f"{key}.json"
        if f.exists() and time.time() - f.stat().st_mtime < ttl_days * 86400:
            self.calls["cache"] += 1
            return json.loads(f.read_text(encoding="utf-8"))
        if source in self.disabled:
            raise SourceError(self.disabled[source])
        for attempt in range(3):
            self.limit[source].wait()
            try:
                with self.slots[source]:
                    r = self.http.get(url, headers={"x-api-key": self.s2_key} if source == "s2" and self.s2_key else None)
            except httpx.HTTPError as e:
                if attempt == 2:
                    raise SourceError(f"{source}: {type(e).__name__}") from e
                time.sleep(1.5 * (attempt + 1))
                continue
            self.calls[source] += 1
            if r.status_code == 404:
                data = None
                break
            if r.status_code == 429 or r.status_code >= 500:
                wait = float(r.headers.get("retry-after") or 2 * (attempt + 1))
                if wait > 10:                     # daily budget used up: stop calling this source, never block
                    self.disabled[source] = (f"{source}: hết lượt tra miễn phí, mở lại sau khoảng "
                                             f"{max(1, round(wait / 3600))} giờ")
                    raise SourceError(self.disabled[source])
                time.sleep(wait)
                continue
            if r.status_code >= 400:
                raise SourceError(f"{source}: HTTP {r.status_code}")
            data = r.json()
            break
        else:
            raise SourceError(f"{source}: rate limited")
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(data), encoding="utf-8")
        return data

    # ------------------------------------------------------------------ OpenAlex
    def _oa(self, path: str) -> str:
        sep = "&" if "?" in path else "?"
        return (f"https://api.openalex.org/{path}{sep}select={OA_SELECT}" + (f"&mailto={self.mailto}" if self.mailto else "")
                + (f"&api_key={self.oa_key}" if self.oa_key else ""))

    def openalex_by_dois(self, dois: list[str]) -> dict[str, dict]:
        out = {}
        for i in range(0, len(dois), 40):
            chunk = dois[i:i + 40]
            flt = "|".join(f"https://doi.org/{quote(d, safe='/.:-_()')}" for d in chunk)
            data = self.get("openalex", self._oa(f"works?filter=doi:{flt}&per-page=50"))
            for w in (data or {}).get("results", []):
                rec = openalex_record(w)
                if rec["doi"]:
                    out[rec["doi"]] = rec
        return out

    def openalex_title(self, title: str, n: int = 5, exclude_preprints: bool = False) -> list[dict]:
        """Keyword match on the title field: precise for exact titles (the relevance search is not)."""
        words = re.sub(r"[^\w\s-]", " ", title).split()
        if not words:
            return []
        flt = f"title.search:{quote(' '.join(words)[:300])}" + (",type:!preprint" if exclude_preprints else "")
        data = self.get("openalex", self._oa(f"works?filter={flt}&per-page={n}"))
        return [openalex_record(w) for w in (data or {}).get("results", [])]

    def openalex_search(self, query: str, n: int = 5, exclude_preprints: bool = False) -> list[dict]:
        q = quote(query[:300])
        flt = "&filter=type:!preprint" if exclude_preprints else ""
        data = self.get("openalex", self._oa(f"works?search={q}&per-page={n}{flt}"))
        return [openalex_record(w) for w in (data or {}).get("results", [])]

    # ------------------------------------------------------------------ Crossref
    def _cr(self, path: str) -> str:
        sep = "&" if "?" in path else "?"
        return f"https://api.crossref.org/{path}" + (f"{sep}mailto={self.mailto}" if self.mailto else "")

    def crossref_doi(self, doi: str) -> dict | None:
        data = self.get("crossref", self._cr(f"works/{quote(doi, safe='/.:-_()')}"))
        return crossref_record(data["message"]) if data and data.get("message") else None

    def crossref_search(self, raw: str, n: int = 3) -> list[dict]:
        data = self.get("crossref", self._cr(f"works?query.bibliographic={quote(raw[:400])}&rows={n}&select={CR_SELECT}"))
        return [crossref_record(w) for w in ((data or {}).get("message") or {}).get("items", [])]


    def crossref_published(self, title: str, n: int = 5) -> list[dict]:
        """Journal / proceedings versions only: is there a published version of a preprint?"""
        flt = "type:journal-article,type:proceedings-article,type:book-chapter"
        data = self.get("crossref", self._cr(f"works?query.bibliographic={quote(title[:300])}&filter={flt}"
                                             f"&rows={n}&select={CR_SELECT}"))
        return [crossref_record(w) for w in ((data or {}).get("message") or {}).get("items", [])]


    # ------------------------------------------------------------------ Semantic Scholar (optional)
    def s2_match(self, title: str) -> list[dict]:
        """Best title match. Covers ML venues without DOIs (NeurIPS, ICML, ICLR) that Crossref does not."""
        if not self.s2_enabled:
            return []
        url = (f"https://api.semanticscholar.org/graph/v1/paper/search/match?query={quote(title[:300])}"
               "&fields=title,year,authors,venue,externalIds,publicationTypes")
        data = self.get("s2", url)
        return [s2_record(w) for w in (data or {}).get("data", [])]


def s2_record(w: dict) -> dict:
    authors = [a.get("name") or "" for a in w.get("authors") or []]
    ids = w.get("externalIds") or {}
    doi = (ids.get("DOI") or "").lower() or None
    venue = w.get("venue") or None
    return {"source": "Semantic Scholar", "id": w.get("paperId"), "title": w.get("title"), "authors": authors,
            "surnames": [surname(a) for a in authors if a], "year": w.get("year"), "venue": venue, "doi": doi,
            "url": f"https://doi.org/{doi}" if doi else f"https://www.semanticscholar.org/paper/{w.get('paperId')}",
            "type": ",".join(w.get("publicationTypes") or []) or None, "is_retracted": False,
            "is_preprint": bool(venue and "arxiv" in venue.lower())}


def openalex_record(w: dict) -> dict:
    loc = w.get("primary_location") or {}
    src = loc.get("source") or {}
    authors = [(a.get("author") or {}).get("display_name") or "" for a in w.get("authorships") or []]
    doi = (w.get("doi") or "").replace("https://doi.org/", "").lower() or None
    return {"source": "OpenAlex", "id": w.get("id"), "title": w.get("display_name"), "authors": authors,
            "surnames": [surname(a) for a in authors if a], "year": w.get("publication_year"),
            "venue": src.get("display_name"), "doi": doi,
            "url": f"https://doi.org/{doi}" if doi else loc.get("landing_page_url") or w.get("id"),
            "type": w.get("type"), "is_retracted": bool(w.get("is_retracted")),
            "is_preprint": w.get("type") == "preprint" or "arxiv" in (src.get("display_name") or "").lower()}


def crossref_record(m: dict) -> dict:
    authors = [" ".join(x for x in (a.get("given"), a.get("family")) if x) or a.get("name", "") for a in m.get("author") or []]
    parts = ((m.get("issued") or {}).get("date-parts") or [[None]])[0]
    doi = (m.get("DOI") or "").lower() or None
    retracted = any((u.get("type") or "").lower() == "retraction" for u in m.get("update-to") or [])
    title = (m.get("title") or [None])[0]
    sub_title = (m.get("subtitle") or [None])[0]
    if title and sub_title and len(title.split()) <= 4:     # "LOF" + "identifying density-based local outliers"
        title = f"{title}: {sub_title}"
    return {"source": "Crossref", "id": doi, "title": title, "authors": authors,
            "surnames": [surname(a) for a in authors if a], "year": parts[0] if parts else None,
            "venue": (m.get("container-title") or [None])[0], "doi": doi, "url": m.get("URL") or (f"https://doi.org/{doi}" if doi else None),
            "type": m.get("type"), "is_retracted": retracted, "is_preprint": m.get("type") == "posted-content"}
