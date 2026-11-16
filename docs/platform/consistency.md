# Module ② Consistency (Model 3 + bộ trích xuất theo luật)

Kiểm tra số liệu có khớp nhau giữa Abstract, thân bài, Conclusion và bảng. Code: `platform/backend/src/paperguard/consistency/`.

## Luồng
PDF → PaperIR (LayoutNet) → `consistency/`:
1. `document.py` – gắn nhãn LayoutNet cho từng từ, cắt câu, biết câu thuộc mục nào (Abstract/Introduction/…/Conclusion).
2. `tables.py` – dựng lại bảng đơn giản từ toạ độ từ: header (kể cả header gộp cột), cột nhãn, nhãn nhóm (multirow, theo đường kẻ booktabs).
3. Nguồn fact:
   - **FactTagger** (`facttagger.py`): nếu có `data/jobs/<id>/facttagger/output/*_fact.json` → dùng fact câu của FactTagger.
   - **Theo luật** (`extract.py`): khi chưa có FactTagger. Số + metric + mô hình + dataset + split trong câu; bỏ số tương đối (“improves by 2%”), số của bài được trích dẫn, mục Related work, danh sách đánh số.
   - Ô bảng luôn đọc bằng `tables.py` (có hàng/cột/caption, FactTagger không có).
4. `checker.py` (Model 3): quy đổi tỉ lệ ↔ %, so khoảng làm tròn, cận (over/at least), xấp xỉ, mean±std.
   - Số trong câu được tìm trong bảng (cùng metric + mô hình, dataset/split tương thích, ưu tiên bảng đoạn văn nhắc tới). Có ô khớp → “Đã khớp”.
   - Không khớp: so với ô duy nhất tương ứng, hoặc ô “gần giống” (lệch ≤3 đơn vị chữ số cuối / đảo 2 chữ số) → cần xem lại.
   - Câu ↔ câu cùng khoá; tham số huấn luyện (epochs, lr, batch size…) ghi 2 giá trị.
   - Tier A (`contradiction`, C-NUM-01): hai bên tường minh, tin cậy ≥ 0.6. Còn lại `needs_review` (C-NUM-02, C-SET-01). Mức: high nếu một bên ở Abstract/Intro/Conclusion và một bên ở kết quả/bảng.
5. Output `data/jobs/<id>/consistency.json` (schema `pg-model3-consistency-1.0`), tab **Consistency** trên web; đánh giá Đúng lỗi/Báo nhầm/Chưa chắc lưu vào Memory theo `fingerprint`.

Job cũ (trước khi có module) được tính khi mở tab, không chạy lại LayoutNet.

## API
`GET /api/jobs/{id}/consistency` · `POST /api/jobs/{id}/consistency/rerun` · `POST /api/jobs/{id}/consistency/facttagger` (multipart `fact`, `ner`) · `GET /api/jobs/{id}/facttagger/input.csv`

## FactTagger cần đầu vào gì
Theo ghi chú project (code PG_M2_LUKE 2.2.0): **word table** mỗi bài (`*_words.csv` / `*_ner.csv`), hoặc PDF + `predictions.json` của Model 1 (best effort).
PaperGuard tự xuất word table ở `data/jobs/<id>/facttagger/input/<paper>_words.csv`, cột:

`paper_id, page, order, text, x0, y0, x1, y1 (0–1000), pdf_x0, pdf_y0, pdf_x1, pdf_y1, page_width, page_height, source_block, source_line, layout_label, region`

Khoá từ = (page, order), giống `word_orders` của FactTagger. `layout_label` = nhãn LayoutNet (abstract_block, body_text, table, caption…).
**Cần đối chiếu tên cột với `MODEL2_CONTRACT.md`** khi tải gói về; sửa `WORD_TABLE_COLUMNS` trong `consistency/facttagger.py` nếu khác.
Đầu ra FactTagger được đọc: `<pid>_fact.json` (facts: status, role, slots MODEL/DATASET/METRIC/SPLIT kèm bbox, conf, needs_review, evidence), tuỳ chọn `<pid>_ner.json` (bbox_pdf theo entity_id). Tên trường đọc mềm; trường thiếu thành `warnings`.

Chạy FactTagger tự động: đặt `consistency.facttagger_command` trong `configs/platform.yaml` (placeholder `{words_csv} {pdf} {out_dir} {paper_id}`). Hoặc chạy trên Kaggle rồi nạp `*_fact.json` ở tab Consistency → “Chi tiết kỹ thuật & FactTagger”.

## Kiểm tra
`python -m pytest tests/test_consistency.py`: khoảng làm tròn, fraction↔%, typo, bài giả lập khớp (0 phát hiện) và bài chèn lỗi Abstract 94.1% vs bảng 92.30 (mâu thuẫn, mức high).
Trên 17 bài thật trong `data/jobs`: 0 mâu thuẫn báo nhầm; bài Min-PR: 84/105 số trong câu khớp với bảng, 1 cờ “cần xem lại” (0.3334 vs 0.3336).
Hạn chế: bảng phức tạp (header nhiều tầng lẫn lộn, bảng là ảnh) bị bỏ qua; số trong câu không nêu dataset mà bài có nhiều dataset thì không so (đếm trong `unresolved`).

## Cập nhật 14/11/2026: Claim Matcher và FactTagger

### Claim Matcher (`checker.py`)
- **Ghép theo thứ tự** (`_align_lists`): câu liệt kê N số cho cùng mô hình + metric ("… 0.6402, 0.8197 and 0.7659 on the three datasets") được ghép với hàng bảng của mô hình đó có đúng N ô (mỗi ô một dataset, theo thứ tự trong bảng; dataset có thể là cột hoặc nhóm hàng). Hàng chỉ được chọn khi ít nhất N−1 số khớp đúng hoặc chỉ lệch kiểu gõ nhầm (và ≥ 1 số khớp đúng). Câu nối nhiều metric liên tiếp được chia thành từng đoạn N số. Số còn lại không khớp thành cặp so sánh rõ ràng (C-NUM-01). `summary.n_list_aligned` đếm số đã ghép.
- **Chặn ngữ cảnh** (`_context_guard`): không so với hàng gốc khi số là vế sau của “from X to Y”, khi giữa tên mô hình và số có điều kiện biến thể (with, using, +…), hoặc khi ngay trước số là nhãn “Dataset:” khác với dataset đã gán. Số khớp đúng một ô vẫn tính là “Đã khớp”.
- **Gộp slot FactTagger** (`__init__.py`): claim theo luật thiếu dataset/mô hình/split lấy slot của fact FactTagger cùng vị trí (độ tin cậy giới hạn 0.7).
- Sửa lỗi `TypeError` khi cặp setting (không có mô hình) đã khớp.

Bộ test: `.claude/consistency-tests/` (bài Min-PR gốc + 4 bản cài lỗi, `dap_an.json`): phát hiện 6/6 lỗi cài, 0 báo nhầm mới. Trên 203 bài trong `data/jobs`: mâu thuẫn 3 → 3, cần xem lại 18 → 14 (bỏ các báo nhầm), số đã khớp 308 → 322, bài lỗi 9 → 0.

### FactTagger (trước đây gọi là Model 2)
- Code `research/facttagger/`, trọng số `research/facttagger/outputs/kaggle_runs/v2.2_luke-large/` (không vào git). Config `consistency.facttagger`, biến môi trường `PAPERGUARD_FACTTAGGER_DIR`.
- `fp16: true`: nạp LUKE-large ×2 ở fp16 (1,7 GB VRAM thay vì 3,3 GB), chạy chung GPU 4 GB với LayoutNet.
- Bỏ RE cho VALUE nằm trong bảng (Consistency đọc bảng bằng `tables.py`), sắp ví dụ theo độ dài, batch 16: 29,5 s → khoảng 10–14 s/bài, fact của số trong câu giữ nguyên 69/69.
- `background: true`: bài chấm xong ngay sau LayoutNet + luật (khoảng 2,5–5 s/bài); FactTagger chạy nền một bài một lúc, `consistency.json` có `facttagger.status` (queued/running/done/failed), giao diện tự cập nhật. Mô hình được nạp sẵn khi server khởi động.
