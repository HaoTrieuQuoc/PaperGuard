"""Class list export: one row per paper with its title, authors and error counts. No score, on purpose:
PaperGuard shows lecturers what is wrong in a paper, it does not grade it."""
from __future__ import annotations

import csv
import io
import zipfile
from pathlib import PurePosixPath

COLUMNS = ["STT", "Lớp / đợt", "Tên bài", "Tác giả", "File", "Định dạng", "Lỗi bắt buộc", "Lỗi nên sửa", "Gợi ý",
           "Lỗi cần sửa (chi tiết)", "Lỗi nhất quán", "Tài liệu tham khảo", "Tài liệu đạt", "Tài liệu không đạt",
           "Tài liệu không được trích dẫn", "Trích dẫn không có trong danh mục", "Paper Memory", "Lớp trùng (Memory)",
           "Ngày kiểm tra"]


def _issues(fmt: dict, severity: str) -> list[str]:
    """Problem titles of the failing scored rules, worst finding first (the same list as the "Cần sửa" tab)."""
    out = []
    for r in fmt.get("rules", []):
        if r["status"] != "fail" or r.get("tier") == "advisory":
            continue
        sevs = {f["severity"] for f in fmt["findings"] if f["rule_id"] == r["rule_id"]}
        if (severity == "error") == ("error" in sevs):
            out.append((r.get("guide") or {}).get("issue") or r["title"])
    return out


def row(n: int, job: dict, result: dict | None, refs: dict | None) -> list:
    s = job.get("summary") or {}
    base = [n, job.get("batch") or "", s.get("title") or "", ", ".join(s.get("authors") or []), job["file_name"]]
    if job["status"] != "done" or not result:
        state = {"failed": "Lỗi xử lý", "queued": "Đang chờ", "running": "Đang xử lý"}.get(job["status"], job["status"])
        return base + [state] + [""] * (len(COLUMNS) - len(base) - 2) + [job["created_at"].replace("T", " ")]
    fmt = result["format"]
    rejected = fmt.get("rejected")
    sev = s.get("by_severity") or {}
    errors, warnings = _issues(fmt, "error"), _issues(fmt, "warning")
    detail = "; ".join(errors + warnings)
    if rejected:
        label = rejected.get("label") or "Sai mẫu"
        state, detail = f"{label} (bị từ chối)", rejected["message"]
    else:
        state = "Đúng mẫu" if not errors and not warnings else "Có lỗi"
    tips = sum(1 for r in fmt.get("rules", []) if r["status"] == "fail" and r.get("tier") == "advisory")
    cons = job.get("consistency") or {}
    if rejected:
        cons_col = "Không kiểm tra"
    elif cons.get("available"):
        cons_col = cons.get("findings", 0)
    else:
        cons_col = ""
    if refs and refs.get("entries"):
        c = (refs.get("summary") or {}).get("counts") or {}
        ref_cols = [len(refs["entries"]), c.get("ok", ""), c.get("problem", ""), c.get("uncited", ""),
                    len(refs["citations"]["unresolved"])]
    else:
        ref_cols = ["Không kiểm tra" if rejected else "", "", "", "", ""]
    mem = job.get("memory") or {}
    if rejected:
        mem_cols = ["Không kiểm tra", ""]
    elif mem.get("available"):
        if mem.get("matches", 0) > 0:
            mem_cols = [f"Văn bản khớp {mem.get('top_similarity', 0):.1f}%", mem.get("top_batch") or ""]
        elif mem.get("local_alerts", 0) > 0:
            mem_cols = [f"Tương đồng cục bộ (AI {mem.get('top_semantic', 0):.0f}/100)", mem.get("top_batch") or ""]
        else:
            mem_cols = ["Chưa tìm thấy tương đồng vượt ngưỡng" if mem.get("corpus_papers") and mem.get("query_chunks") else "Chưa đủ dữ liệu đối chiếu", ""]
    else:
        mem_cols = ["", ""]
    return base + [state, sev.get("error", len(errors)), sev.get("warning", len(warnings)), tips, detail, cons_col] + ref_cols \
        + mem_cols + [job["created_at"].replace("T", " ")]


def to_csv(rows: list[list]) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(COLUMNS)
    w.writerows(rows)
    return ("﻿" + buf.getvalue()).encode("utf-8")          # BOM: Excel opens Vietnamese text correctly


def to_xlsx(rows: list[list], sheet: str = "PaperGuard") -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = sheet[:31]
    ws.append(COLUMNS)
    for r in rows:
        ws.append(r)
    head = PatternFill("solid", fgColor="EEF2FF")
    for c in ws[1]:
        c.font, c.fill = Font(bold=True), head
        c.alignment = Alignment(wrap_text=True, vertical="center")
    widths = {"STT": 5, "Lớp / đợt": 14, "Tên bài": 48, "Tác giả": 36, "File": 26, "Định dạng": 18,
              "Lỗi cần sửa (chi tiết)": 60, "Ngày kiểm tra": 18}
    for i, name in enumerate(COLUMNS, 1):
        ws.column_dimensions[get_column_letter(i)].width = widths.get(name, 13)
    for row_cells in ws.iter_rows(min_row=2):
        for c in row_cells:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = ws.dimensions
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ---------------------------------------------------------------------------- zip of PDFs (batch upload)
MAX_ZIP_FILES = 300
MAX_ZIP_TOTAL = 800 * 1024 * 1024


def pdfs_in_zip(data: bytes, max_file: int) -> tuple[list[tuple[str, bytes]], list[str]]:
    """PDFs inside an uploaded zip, without extracting anything to disk. Returns (files, skipped reasons)."""
    files, skipped, total = [], [], 0
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        infos = [i for i in z.infolist() if not i.is_dir()]
        if len(infos) > MAX_ZIP_FILES:
            raise ValueError(f"Zip có {len(infos)} file, tối đa {MAX_ZIP_FILES}.")
        for i in infos:
            name = PurePosixPath(i.filename.replace("\\", "/")).name
            if i.filename.startswith("__MACOSX/") or name.startswith("."):
                continue
            if not name.lower().endswith(".pdf"):
                skipped.append(f"{name}: không phải PDF")
                continue
            if i.file_size > max_file:
                skipped.append(f"{name}: quá lớn")
                continue
            total += i.file_size
            if total > MAX_ZIP_TOTAL:
                raise ValueError("Zip quá lớn sau khi giải nén.")
            blob = z.read(i)
            if not blob.startswith(b"%PDF"):
                skipped.append(f"{name}: không phải PDF hợp lệ")
                continue
            files.append((name, blob))
    return files, skipped
