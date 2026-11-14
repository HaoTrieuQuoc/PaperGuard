# Module ② Consistency (Model 3 + bộ trích xuất theo luật)

Kiểm tra số liệu có khớp nhau giữa Abstract, thân bài, Conclusion và bảng. Code: `platform/backend/src/paperguard/consistency/`.

## Luồng
PDF → PaperIR (LayoutNet) → `consistency/`:
1. `document.py` – gắn nhãn LayoutNet cho từng từ, cắt câu, biết câu thuộc mục nào (Abstract/Introduction/…/Conclusion).
2. `tables.py` – dựng lại bảng đơn giản từ toạ độ từ: header (kể cả header gộp cột), cột nhãn, nhãn nhóm (multirow, theo đường kẻ booktabs).
3. Nguồn fact:
   - **Model 2** (`model2.py`): nếu có `data/jobs/<id>/model2/output/*_fact.json` → dùng fact câu của Model 2.
   - **Theo luật** (`extract.py`): khi chưa có Model 2. Số + metric + mô hình + dataset + split trong câu; bỏ số tương đối (“improves by 2%”), số của bài được trích dẫn, mục Related work, danh sách đánh số.
   - Ô bảng luôn đọc bằng `tables.py` (có hàng/cột/caption, Model 2 không có).
4. `checker.py` (Model 3): quy đổi tỉ lệ ↔ %, so khoảng làm tròn, cận (over/at least), xấp xỉ, mean±std.
   - Số trong câu được tìm trong bảng (cùng metric + mô hình, dataset/split tương thích, ưu tiên bảng đoạn văn nhắc tới). Có ô khớp → “Đã khớp”.
   - Không khớp: so với ô duy nhất tương ứng, hoặc ô “gần giống” (lệch ≤3 đơn vị chữ số cuối / đảo 2 chữ số) → cần xem lại.
   - Câu ↔ câu cùng khoá; tham số huấn luyện (epochs, lr, batch size…) ghi 2 giá trị.
   - Tier A (`contradiction`, C-NUM-01): hai bên tường minh, tin cậy ≥ 0.6. Còn lại `needs_review` (C-NUM-02, C-SET-01). Mức: high nếu một bên ở Abstract/Intro/Conclusion và một bên ở kết quả/bảng.
5. Output `data/jobs/<id>/consistency.json` (schema `pg-model3-consistency-1.0`), tab **Consistency** trên web; đánh giá Đúng lỗi/Báo nhầm/Chưa chắc lưu vào Memory theo `fingerprint`.

Job cũ (trước khi có module) được tính khi mở tab, không chạy lại LayoutNet.

## API
`GET /api/jobs/{id}/consistency` · `POST /api/jobs/{id}/consistency/rerun` · `POST /api/jobs/{id}/consistency/model2` (multipart `fact`, `ner`) · `GET /api/jobs/{id}/model2/input.csv`

## Model 2 cần đầu vào gì
Theo ghi chú project (code PG_M2_LUKE 2.2.0): **word table** mỗi bài (`*_words.csv` / `*_ner.csv`), hoặc PDF + `predictions.json` của Model 1 (best effort).
PaperGuard tự xuất word table ở `data/jobs/<id>/model2/input/<paper>_words.csv`, cột:

`paper_id, page, order, text, x0, y0, x1, y1 (0–1000), pdf_x0, pdf_y0, pdf_x1, pdf_y1, page_width, page_height, source_block, source_line, layout_label, region`

Khoá từ = (page, order), giống `word_orders` của Model 2. `layout_label` = nhãn LayoutNet (abstract_block, body_text, table, caption…).
**Cần đối chiếu tên cột với `MODEL2_CONTRACT.md`** khi tải gói về; sửa `WORD_TABLE_COLUMNS` trong `consistency/model2.py` nếu khác.
Đầu ra Model 2 được đọc: `<pid>_fact.json` (facts: status, role, slots MODEL/DATASET/METRIC/SPLIT kèm bbox, conf, needs_review, evidence), tuỳ chọn `<pid>_ner.json` (bbox_pdf theo entity_id). Tên trường đọc mềm; trường thiếu thành `warnings`.

Chạy Model 2 tự động: đặt `consistency.model2_command` trong `configs/platform.yaml` (placeholder `{words_csv} {pdf} {out_dir} {paper_id}`). Hoặc chạy trên Kaggle rồi nạp `*_fact.json` ở tab Consistency → “Chi tiết kỹ thuật & Model 2”.

## Kiểm tra
`python -m pytest tests/test_consistency.py`: khoảng làm tròn, fraction↔%, typo, bài giả lập khớp (0 phát hiện) và bài chèn lỗi Abstract 94.1% vs bảng 92.30 (mâu thuẫn, mức high).
Trên 17 bài thật trong `data/jobs`: 0 mâu thuẫn báo nhầm; bài Min-PR: 84/105 số trong câu khớp với bảng, 1 cờ “cần xem lại” (0.3334 vs 0.3336).
Hạn chế: bảng phức tạp (header nhiều tầng lẫn lộn, bảng là ảnh) bị bỏ qua; số trong câu không nêu dataset mà bài có nhiều dataset thì không so (đếm trong `unresolved`).
