from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from html.parser import HTMLParser
from pathlib import Path

from pypdf import PdfReader


PAPERS_URL = "https://eccv.ecva.net/virtual/2024/papers.html"
SOURCE_VALUE = PAPERS_URL
USER_AGENT = "Mozilla/5.0 (compatible; PaperGuardECCVMetadata/1.0)"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


@dataclass
class PaperRecord:
    index: int
    name: str
    doi: str | None
    year: int | None
    fields: str
    type_paper: str
    number_page: int | None
    note: str | None
    source: str
    poster_url: str
    pdf_url: str | None
    pdf_path: str | None
    metadata_source: str | None
    page_range: str | None


class LinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "a":
            return
        href = dict(attrs).get("href")
        if href:
            self._href = href
            self._text = []

    def handle_data(self, data: str) -> None:
        if self._href:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._href:
            text = " ".join("".join(self._text).split())
            self.links.append((self._href, text))
            self._href = None
            self._text = []


def request(url: str, *, as_json: bool = False, timeout: int = 60):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        data = response.read()
    if as_json:
        return json.loads(data.decode("utf-8", errors="replace"))
    return data


def fetch_text(url: str) -> str:
    return request(url).decode("utf-8", errors="replace")


def parse_links(html: str) -> list[tuple[str, str]]:
    parser = LinkParser()
    parser.feed(html)
    return parser.links


def normalize_title(value: str) -> str:
    value = value.lower()
    value = value.replace("’", "'").replace("“", '"').replace("”", '"')
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())


def title_score(expected: str, candidate: str) -> float:
    left = normalize_title(expected)
    right = normalize_title(candidate)
    if not left or not right:
        return 0.0
    if left == right:
        return 1.0
    return difflib.SequenceMatcher(None, left, right).ratio()


def page_count_from_range(page_range: str | None) -> int | None:
    if not page_range:
        return None
    match = re.search(r"(\d+)\s*[-–]\s*(\d+)", page_range)
    if not match:
        return None
    start, end = int(match.group(1)), int(match.group(2))
    if end >= start:
        return end - start + 1
    return None


def safe_filename(title: str, fallback: str) -> str:
    name = re.sub(r"[^A-Za-z0-9._ -]+", "", title).strip()
    name = re.sub(r"\s+", "_", name)
    return (name[:120].strip("._ ") or fallback) + ".pdf"


def first_poster_links(limit: int | None) -> list[tuple[str, str]]:
    html = fetch_text(PAPERS_URL)
    seen: set[str] = set()
    posters: list[tuple[str, str]] = []

    for href, title in parse_links(html):
        absolute_url = urllib.parse.urljoin(PAPERS_URL, href)
        parsed = urllib.parse.urlparse(absolute_url)
        if not parsed.path.startswith("/virtual/2024/poster/"):
            continue
        if absolute_url in seen:
            continue
        seen.add(absolute_url)
        posters.append((absolute_url, title))
        if limit and len(posters) >= limit:
            break

    return posters


def find_pdf_url(poster_url: str) -> str | None:
    html = fetch_text(poster_url)
    for href, text in parse_links(html):
        if text.lower() == "paper pdf":
            return urllib.parse.urljoin(poster_url, href)
    return None


def download_pdf(pdf_url: str, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.exists() and output_path.stat().st_size > 1000:
        return
    data = request(pdf_url, timeout=120)
    if not data.startswith(b"%PDF"):
        raise RuntimeError(f"Downloaded response does not look like a PDF: {pdf_url}")
    output_path.write_bytes(data)


def count_pdf_pages(pdf_path: Path) -> int | None:
    try:
        return len(PdfReader(str(pdf_path)).pages)
    except Exception:
        return None


def crossref_metadata(title: str) -> tuple[str | None, int | None, str | None, float]:
    params = urllib.parse.urlencode(
        {
            "query.title": title,
            "filter": "type:book-chapter,from-pub-date:2024-01-01,until-pub-date:2026-12-31",
            "rows": "5",
            "select": "DOI,title,published-print,published-online,issued,page,publisher,type",
        }
    )
    url = f"https://api.crossref.org/works?{params}"
    data = request(url, as_json=True, timeout=60)
    items = data.get("message", {}).get("items", [])

    best_item = None
    best_score = 0.0
    for item in items:
        candidate_title = " ".join(item.get("title") or [])
        score = title_score(title, candidate_title)
        if score > best_score:
            best_item = item
            best_score = score

    if not best_item or best_score < 0.90:
        return None, None, None, best_score

    year = None
    for key in ("published-print", "published-online", "issued"):
        date_parts = best_item.get(key, {}).get("date-parts")
        if date_parts and date_parts[0]:
            year = int(date_parts[0][0])
            break

    return best_item.get("DOI"), year, best_item.get("page"), best_score


def dblp_metadata(title: str) -> tuple[str | None, int | None, str | None, float]:
    params = urllib.parse.urlencode({"q": title, "format": "json", "h": "5"})
    url = f"https://dblp.org/search/publ/api?{params}"
    data = request(url, as_json=True, timeout=60)
    hits = data.get("result", {}).get("hits", {}).get("hit", [])

    best_info = None
    best_score = 0.0
    for hit in hits:
        info = hit.get("info", {})
        score = title_score(title, info.get("title", ""))
        if score > best_score:
            best_info = info
            best_score = score

    if not best_info or best_score < 0.90:
        return None, None, None, best_score

    year_raw = best_info.get("year")
    year = int(year_raw) if str(year_raw).isdigit() else None
    return best_info.get("doi"), year, best_info.get("pages"), best_score


def lookup_metadata(title: str) -> tuple[str | None, int | None, str | None, str | None, str | None]:
    notes: list[str] = []
    try:
        doi, year, page_range, score = crossref_metadata(title)
        if doi:
            return doi, year, page_range, "Crossref", None
        notes.append(f"Crossref no confident match ({score:.2f})")
    except Exception as exc:
        notes.append(f"Crossref error: {exc}")

    time.sleep(0.3)

    try:
        doi, year, page_range, score = dblp_metadata(title)
        if doi:
            return doi, year, page_range, "DBLP", "; ".join(notes) if notes else None
        notes.append(f"DBLP no confident match ({score:.2f})")
    except Exception as exc:
        notes.append(f"DBLP error: {exc}")

    return None, None, None, None, "; ".join(notes)


def crawl(limit: int | None, download_dir: Path, delay: float, output_json: Path | None = None) -> list[dict]:
    records: list[dict] = []
    completed_count = 0
    if output_json and output_json.exists():
        try:
            records = json.loads(output_json.read_text(encoding="utf-8"))
            completed_count = len(records)
            if completed_count:
                print(f"Resuming from existing metadata: {completed_count} records already saved.", flush=True)
        except Exception as exc:
            print(f"Could not load existing metadata for resume: {exc}", flush=True)
            records = []
            completed_count = 0

    posters = first_poster_links(limit)

    for index, (poster_url, title) in enumerate(posters, start=1):
        if index <= completed_count:
            continue
        print(f"[{index}/{len(posters)}] {title}", flush=True)
        note_parts: list[str] = []
        pdf_url = find_pdf_url(poster_url)
        pdf_path: Path | None = None
        pdf_page_count: int | None = None

        if pdf_url:
            pdf_path = download_dir / f"{index:04d}_{safe_filename(title, f'eccv2024_{index}')}"
            try:
                download_pdf(pdf_url, pdf_path)
                pdf_page_count = count_pdf_pages(pdf_path)
            except Exception as exc:
                note_parts.append(f"PDF error: {exc}")
        else:
            note_parts.append("Paper PDF link not found")

        doi, year, page_range, metadata_source, metadata_note = lookup_metadata(title)
        if metadata_note:
            note_parts.append(metadata_note)

        number_page = page_count_from_range(page_range) or pdf_page_count
        record = asdict(
            PaperRecord(
                    index=index,
                    name=title,
                    doi=doi,
                    year=year,
                    fields="Computer Vision",
                    type_paper="Conference",
                    number_page=number_page,
                    note="; ".join(note_parts) if note_parts else None,
                    source=SOURCE_VALUE,
                    poster_url=poster_url,
                    pdf_url=pdf_url,
                    pdf_path=str(pdf_path) if pdf_path else None,
                    metadata_source=metadata_source,
                    page_range=page_range,
                )
        )
        records.append(record)
        if output_json:
            output_json.write_text(
                json.dumps(records, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        time.sleep(delay)

    return records


def main() -> None:
    parser = argparse.ArgumentParser(description="Download ECCV 2024 PDFs and collect Springer LNCS metadata.")
    parser.add_argument("--limit", type=int, default=3, help="Number of papers to process. Use 0 for all papers.")
    parser.add_argument("--download-dir", default="output/pdfs", help="Directory for downloaded PDFs.")
    parser.add_argument("--output-json", default="output/eccv2024_metadata.json", help="Metadata JSON output path.")
    parser.add_argument("--delay", type=float, default=1.0, help="Delay between papers in seconds.")
    args = parser.parse_args()

    limit = None if args.limit == 0 else args.limit
    output_json = Path(args.output_json)
    output_json.parent.mkdir(parents=True, exist_ok=True)

    records = crawl(limit=limit, download_dir=Path(args.download_dir), delay=args.delay, output_json=output_json)
    output_json.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved {len(records)} records to {output_json}")


if __name__ == "__main__":
    main()
