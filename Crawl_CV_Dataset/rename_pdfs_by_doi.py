from __future__ import annotations

import difflib
import json
import re
from collections import Counter
from pathlib import Path

import openpyxl


ROOT = Path(__file__).resolve().parents[1]
WORKBOOK_PATH = ROOT / "Danh sách Bài và DOI.xlsx"
PDF_DIR = ROOT / "Crawl_CV_Dataset" / "output" / "pdfs"
MANIFEST_PATH = ROOT / "Crawl_CV_Dataset" / "output" / "doi_rename_manifest.json"


def normalize(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def title_from_file(path: Path) -> str:
    return re.sub(r"^\d{4}_", "", path.stem).replace("_", " ")


def safe_doi_suffix(doi: str) -> str:
    suffix = doi.split("/", 1)[1] if "/" in doi else doi
    suffix = re.sub(r'[\\/:*?"<>|]+', "_", suffix).strip()
    if not suffix:
        raise ValueError(f"Invalid DOI: {doi}")
    return suffix


def load_excel_rows() -> list[tuple[str, str]]:
    workbook = openpyxl.load_workbook(WORKBOOK_PATH, data_only=True)
    worksheet = workbook[workbook.sheetnames[0]]
    rows: list[tuple[str, str]] = []

    for row in worksheet.iter_rows(min_row=2, values_only=True):
        title, doi = row[0], row[1]
        if title and doi:
            rows.append((str(title), str(doi).strip()))

    return rows


def main() -> None:
    root = ROOT.resolve()
    pdf_dir = PDF_DIR.resolve()
    if root not in pdf_dir.parents:
        raise RuntimeError(f"Unsafe PDF directory outside workspace: {pdf_dir}")

    rows = load_excel_rows()
    plans = []

    for pdf_path in sorted(pdf_dir.glob("*.pdf")):
        title_key = normalize(title_from_file(pdf_path))
        best_title, best_doi = max(
            rows,
            key=lambda item: difflib.SequenceMatcher(None, title_key, normalize(item[0])).ratio(),
        )
        score = difflib.SequenceMatcher(None, title_key, normalize(best_title)).ratio()
        if score < 0.86:
            raise RuntimeError(f"Low title match for {pdf_path.name}: {score:.3f} -> {best_title}")
        plans.append(
            {
                "source": pdf_path,
                "doi_base": safe_doi_suffix(best_doi),
                "matched_title": best_title,
                "score": score,
            }
        )

    seen: dict[str, int] = {}
    final_plans = []
    for plan in plans:
        doi_base = plan["doi_base"]
        seen[doi_base] = seen.get(doi_base, 0) + 1
        duplicate_suffix = "" if seen[doi_base] == 1 else f"__dup{seen[doi_base]}"
        target = pdf_dir / f"{doi_base}{duplicate_suffix}.pdf"
        final_plans.append((plan["source"], target, plan["matched_title"], plan["score"]))

    target_names = [target.name.lower() for _, target, _, _ in final_plans]
    if len(target_names) != len(set(target_names)):
        raise RuntimeError("Duplicate target names remain after duplicate suffix handling.")

    existing_names = {path.name.lower() for path in pdf_dir.glob("*")}
    source_names = {source.name.lower() for source, _, _, _ in final_plans}
    for _, target, _, _ in final_plans:
        if target.name.lower() in existing_names and target.name.lower() not in source_names:
            raise RuntimeError(f"Target already exists and is not part of this rename set: {target}")

    staged_plans = []
    for index, (source, target, title, score) in enumerate(final_plans, start=1):
        temporary = pdf_dir / f"__tmp_rename_{index:04d}.pdf"
        source.rename(temporary)
        staged_plans.append((temporary, target, title, score))

    manifest = []
    for temporary, target, title, score in staged_plans:
        temporary.rename(target)
        manifest.append(
            {
                "file": target.name,
                "matched_title": title,
                "match_score": round(score, 3),
            }
        )

    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    duplicate_groups = sum(1 for count in Counter(item["file"].split("__dup", 1)[0] for item in manifest).values() if count > 1)
    print(f"Renamed {len(manifest)} PDFs")
    print(f"Duplicate DOI groups kept with __dupN suffix: {duplicate_groups}")
    print(f"Manifest: {MANIFEST_PATH}")


if __name__ == "__main__":
    main()
