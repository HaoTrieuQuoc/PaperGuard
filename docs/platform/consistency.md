# Module ② Consistency (FieldTagger + FieldCompat)

Kiểm tra tính nhất quán của các trường thực nghiệm trong từng câu của bài báo (mô hình, bộ dữ liệu, chỉ số, hyperparameter, optimizer). Code: `platform/backend/src/paperguard/consistency/`.

## Luồng xử lý

PDF → PaperIR (**Model 1 – PGLayoutNet**) → `consistency/`:
1. `document.py` – gắn nhãn LayoutNet cho từng từ, cắt câu, xác định câu thuộc mục nào (bỏ qua `references`, `back`).
2. **Model 2 – FieldTagger** (`fields/__init__.py`, SciBERT + regex hybrid `fields/rules.py`) – gắn nhãn 8 loại trường:
   `MODEL`, `DATASET`, `METRIC`, `OPTIMIZER`, `STAGE`, `HPARAM_NAME`, `HPARAM_VALUE`, `VALUE`.
3. **Ghép cặp trong câu** (`fields.links`) – tạo 4 loại cặp trường:
   - `METRIC-VALUE`
   - `HPARAM` (`HPARAM_NAME` – `HPARAM_VALUE`)
   - `OPTIMIZER-HPARAM` (`OPTIMIZER` – `HPARAM_NAME`)
   - `DATASET-METRIC` (`DATASET` – `METRIC`)
4. **Model 3 – FieldCompat** (`fields.CompatChecker`, SciBERT + `fields/knowledge.py`) – phân loại từng cặp vào 4 nhãn:
   - `COMPATIBLE` – hợp lệ
   - `UNUSUAL` – bất thường (cảnh báo)
   - `INCOMPATIBLE` – không hợp lệ (cảnh báo)
   - `UNKNOWN` – chưa đủ thông tin để kết luận
5. Output `data/jobs/<id>/consistency.json` (schema `pg-consistency-2.2`, `fields_schema`: `pg-fieldcheck-1.2`), gồm `card`, `locations`, toàn bộ danh sách `pairs` (đủ 4 nhãn), `findings` (`INCOMPATIBLE`/`UNUSUAL` kèm giải thích tiếng Việt từ `fields/explain.py`), `labels`, `by_type`.

## API

- `GET /api/jobs/{id}/consistency` – lấy báo cáo Consistency (tự tính nếu chưa có hoặc schema cũ).
- `POST /api/jobs/{id}/consistency/rerun` – chạy lại Consistency.
- `GET /api/jobs/{id}/fields` – alias cho `/consistency`.

## Kiểm tra

`python -m pytest tests/test_fields.py tests/test_consistency.py`
