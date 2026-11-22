"""Class list export and batch upload helpers: titles, authors and error counts, never a score."""
import io
import zipfile

import pytest

from paperguard.services import export
from paperguard.ir.builder import Block, author_names


def _block(lines):
    b = Block()
    b.lines = [{"text": t, "bbox": [100, 100 + 12 * i, 400, 110 + 12 * i]} for i, t in enumerate(lines)]
    return b


def test_author_names_drop_indices_marks_and_affiliations():
    b = _block(["Xuan Ju 1 , 2 , Xian Liu 1 ⋆ , and Feng Zhao B", "1 ARC Lab, Tencent PCG"])
    assert author_names([b]) == ["Xuan Ju", "Xian Liu", "Feng Zhao"]
    b = _block(["Fran ̧cois Painblanc[0000 − 0002 − 6799 − 1043] and Chlo ́e Friguet", "Universit ́e de Rennes"])
    assert author_names([b]) == ["François Painblanc", "Chloé Friguet"]


def test_export_has_no_score_and_counts_errors():
    assert not any("điểm" in c.lower() for c in export.COLUMNS)
    job = {"id": "j", "file_name": "a.pdf", "status": "done", "created_at": "2026-11-01T10:00:00", "batch": "AI401",
           "summary": {"title": "T", "authors": ["A B", "C D"], "by_severity": {"error": 1, "warning": 0, "info": 2}}}
    fmt = {"rejected": None, "score": 88.0,
           "rules": [{"rule_id": "F-SEC-03", "status": "fail", "tier": "core", "title": "x", "guide": {"issue": "Đánh số mục bị nhảy"}},
                     {"rule_id": "F-SEC-08", "status": "fail", "tier": "advisory", "title": "y", "guide": None}],
           "findings": [{"rule_id": "F-SEC-03", "severity": "error"}, {"rule_id": "F-SEC-08", "severity": "info"}]}
    refs = {"entries": [{}] * 3, "citations": {"unresolved": []},
            "summary": {"counts": {"ok": 2, "problem": 1, "web": 0, "pending": 0, "uncited": 1}}}
    row = dict(zip(export.COLUMNS, export.row(1, job, {"format": fmt}, refs)))
    assert row["Tác giả"] == "A B, C D" and row["Lỗi bắt buộc"] == 1 and row["Gợi ý"] == 1
    assert row["Lỗi cần sửa (chi tiết)"] == "Đánh số mục bị nhảy" and row["Tài liệu không đạt"] == 1
    assert 88.0 not in row.values()
    assert export.to_xlsx([export.row(1, job, {"format": fmt}, refs)])[:2] == b"PK"
    assert export.to_csv([]).startswith("﻿".encode())


def test_zip_of_pdfs_is_read_safely():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("lop/sv1.pdf", b"%PDF-1.7 a")
        z.writestr("../../evil.pdf", b"%PDF-1.7 b")          # path is ignored: only the file name is kept
        z.writestr("ghi_chu.txt", b"x")
        z.writestr("__MACOSX/._sv1.pdf", b"junk")
        z.writestr("gia.pdf", b"not a pdf")
    files, skipped = export.pdfs_in_zip(buf.getvalue(), max_file=10_000)
    assert [n for n, _ in files] == ["sv1.pdf", "evil.pdf"]
    assert any("ghi_chu.txt" in s for s in skipped) and any("gia.pdf" in s for s in skipped)
    with pytest.raises(zipfile.BadZipFile):
        export.pdfs_in_zip(b"not a zip", max_file=10)
