"""Index the 640 LNCS train papers from research/layoutnet/outputs/data_v2/train.jsonl.gz into Paper Memory.

Usage:
    python platform/backend/scripts/build_memory_index.py
    python platform/backend/scripts/build_memory_index.py --device cpu --limit 50
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]              # platform/backend/
REPO = ROOT.parents[1]                                  # PaperGuard/
sys.path.insert(0, str(ROOT / "src"))

import openpyxl
import torch

from paperguard.memory.reranker import DEFAULT_RERANKER
from transformers import AutoTokenizer
from paperguard.config import load_settings
from paperguard.memory import DEFAULT_MODEL, Embedder, MemoryStore, chunk_v2_pages


def _load_excel_meta(xlsx_path: Path) -> dict[str, dict]:
    if not xlsx_path.exists():
        return {}
    wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    ws = wb.active
    rows = ws.iter_rows(values_only=True)
    header = [str(c).strip() if c is not None else "" for c in next(rows)]
    idx = {name: i for i, name in enumerate(header)}
    out: dict[str, dict] = {}
    for row in rows:
        doi = str(row[idx["DOI"]] or "").strip() if "DOI" in idx else ""
        if not doi:
            continue
        paper_key = doi.split("/", 1)[-1]               # 10.1007/978-3-031-... -> 978-3-031-...
        title = str(row[idx.get("Tên gốc từ Crossref", -1)] or row[idx.get("Name", -1)] or "").strip()
        year = row[idx["Year"]] if "Year" in idx else None
        out[paper_key] = {
            "title": title,
            "doi": doi,
            "year": int(year) if isinstance(year, (int, float)) else None,
            "field": str(row[idx["Fields"]] or "").strip() if "Fields" in idx else "",
            "source_url": str(row[idx["Nguồn"]] or "").strip() if "Nguồn" in idx else "",
        }
    wb.close()
    return out


def main():
    ap = argparse.ArgumentParser(description="Build Paper Memory index from 640 LNCS train papers.")
    ap.add_argument("--train-jsonl", default=str(REPO / "research/layoutnet/outputs/data_v2/train.jsonl.gz"))
    ap.add_argument("--metadata-xlsx", default=str(REPO / "research/data_pipeline/metadata/Dataset_Metadata_Reduce_Final_800.xlsx"))
    ap.add_argument("--out-dir", default=None, help="Defaults to <data_dir>/memory from platform.yaml")
    ap.add_argument("--model", default=None, help=f"Embedding model (default: {DEFAULT_MODEL})")
    ap.add_argument("--device", default="auto", choices=["auto", "cuda", "cpu"])
    ap.add_argument("--batch-size", type=int, default=64)
    ap.add_argument("--limit", type=int, default=0, help="Index only first N papers (0 = all)")
    ap.add_argument("--batch", default="AI01_K15", help="Class/batch label stored for the train corpus")
    ap.add_argument("--force", action="store_true", help="Re-embed papers already in MemoryStore")
    args = ap.parse_args()

    cfg = load_settings()
    mem_cfg = cfg.get("memory") or {}
    out_dir = Path(args.out_dir or mem_cfg.get("dir") or (Path(cfg["data_dir"]) / "memory"))
    model_name = args.model or mem_cfg.get("model", DEFAULT_MODEL)
    device = ("cuda" if torch.cuda.is_available() else "cpu") if args.device == "auto" else args.device

    t0 = time.perf_counter()
    print(f"[1/4] Loading metadata from {args.metadata_xlsx} ...")
    excel_meta = _load_excel_meta(Path(args.metadata_xlsx))
    print(f"      {len(excel_meta)} metadata rows loaded.")

    print(f"[2/4] Reading train pages from {args.train_jsonl} ...")
    by_paper: dict[str, list[dict]] = defaultdict(list)
    with gzip.open(args.train_jsonl, "rt", encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            by_paper[row["paper"]].append(row)
    paper_ids = sorted(by_paper)
    if args.limit > 0:
        paper_ids = paper_ids[:args.limit]
    print(f"      Found {len(paper_ids)} train papers.")

    print(f"[3/4] Loading embedding model {model_name} on {device} ...")
    embedder = Embedder(model_name, device=device)
    verifier_tokenizer = AutoTokenizer.from_pretrained(mem_cfg.get("reranker_model", DEFAULT_RERANKER))
    store = MemoryStore(out_dir, dim=embedder.dim, backend="local", embedding_model=model_name)

    print(f"[4/4] Chunking, embedding & indexing into {out_dir} ...")
    indexed = skipped = empty = total_chunks = 0
    for k, pid in enumerate(paper_ids, 1):
        if not args.force and store.has_paper(paper_id=pid):
            skipped += 1
            continue
        front, chunks = chunk_v2_pages(by_paper[pid], tokenizer=(embedder.tokenizer, verifier_tokenizer))
        if not chunks:
            empty += 1
            continue
        xm = excel_meta.get(pid) or {}
        meta = {
            "paper_id": pid,
            "sha256": None,                             # train corpus is never excluded by sha256 on upload
            "title": xm.get("title") or front.get("title") or pid,
            "authors": front.get("authors") or "",
            "year": xm.get("year"),
            "field": xm.get("field") or "",
            "doi": xm.get("doi") or f"10.1007/{pid}",
            "source_url": xm.get("source_url") or f"https://doi.org/{xm.get('doi') or '10.1007/' + pid}",
            "source": "train_corpus",
            "batch": args.batch,
            "job_id": None,
            "n_pages": front.get("n_pages") or len(by_paper[pid]),
        }
        vecs = embedder.encode([c["text"] for c in chunks], batch_size=args.batch_size)
        store.upsert_paper(meta, chunks, vecs)
        indexed += 1
        total_chunks += len(chunks)
        if k % 50 == 0 or k == len(paper_ids):
            elapsed = time.perf_counter() - t0
            print(f"      [{k}/{len(paper_ids)}] indexed={indexed} skipped={skipped} chunks={total_chunks} ({elapsed:.1f}s)")

    stats = store.stats()
    store.close()
    print(f"Done in {time.perf_counter() - t0:.1f}s. Store stats: {stats} (empty={empty})")


if __name__ == "__main__":
    main()
