# PaperGuard – Consistency (module ②): Model 2 + Model 3

Module Consistency dùng **2 model** (Model 1 là PGLayoutNet cho Format):
- **Model 2 – AI Field Tagger (`FieldTagger`):** nhận diện 8 loại trường trong từng câu.
- **Model 3 – Field Compatibility Checker (`FieldCompat`):** kiểm tra 4 loại cặp trường trong cùng câu có hợp nhau không.

Mỗi phát hiện có câu, trang và vùng khoanh trên PDF. Module **không kết luận "sai"**, giảng viên là người quyết định.

| API | Việc |
|---|---|
| `GET /api/jobs/{id}/consistency` | báo cáo (tự tính nếu chưa có hoặc là bản cũ) |
| `POST /api/jobs/{id}/consistency/rerun` | chạy lại |
| `GET /api/jobs/{id}/fields` | giống `/consistency` (giữ cho client cũ) |

Web: tab **Consistency** (đầy đủ 4 nhãn `INCOMPATIBLE` / `UNUSUAL` / `COMPATIBLE` / `UNKNOWN` trên tất cả các cặp trường + thẻ trường + vùng khoanh trên PDF), cột **Nhất quán** trong sổ theo dõi, thẻ ③ ở tab Tổng quan.

## Chi tiết

Kết quả là `consistency.json` (schema `pg-consistency-2.2`), API `GET /api/jobs/{jid}/consistency`.

1. **Model 1 – AI Field Tagger** (SciBERT, gán nhãn từng token): DATASET, MODEL, METRIC, STAGE, OPTIMIZER,
   HPARAM_NAME, HPARAM_VALUE, VALUE. STAGE và HPARAM_VALUE lấy từ regex (`fields/rules.py`, cấu hình `hybrid_config.json`).
2. **Ghép cặp** trong cùng câu: METRIC–VALUE, HPARAM (tên–giá trị), OPTIMIZER–HPARAM, DATASET–METRIC.
3. **Model 2 – Field Compatibility Checker**: COMPATIBLE / UNUSUAL / INCOMPATIBLE / UNKNOWN.
   Luật (`fields/knowledge.py`) cho HPARAM và OPTIMIZER; SciBERT phân loại cặp cho METRIC–VALUE; DATASET–METRIC dựa
   vào loại bài toán của dataset (dataset đã gặp + các metric mà chính bài báo dùng với dataset đó ở câu khác;
   dataset lạ không có bằng chứng → UNKNOWN, không đoán).

Đầu ra: `card` (mỗi trường: danh sách tên hoặc `NOT_MENTIONED`) và `findings` (UNUSUAL/INCOMPATIBLE, kèm câu, trang,
vùng khoanh `boxes`). Kết quả được cache trong `<job>/fields.json`.

Model (không đưa vào git, copy từ `research/consistency_v2`):
```
platform/backend/models/field_tagger/   model1/runs/v1/fieldtagger/model/* + model1/runs/v1/hybrid_config.json
platform/backend/models/field_compat/   model2/runs/v2/fieldcompat/model/{config.json, model.safetensors, fieldcompat_config.json}
                                        + tokenizer lưu lại bằng transformers 4.51 + seen_datasets.json (từ pairs_dev)
```
Hoặc đặt `PAPERGUARD_FIELD_TAGGER_DIR` / `PAPERGUARD_FIELD_COMPAT_DIR`. Thiếu model → `fields.available = false`,
job vẫn chạy bình thường. Tắt bằng `consistency.enabled: false` trong `configs/platform.yaml`.

Kết quả test một lần (40 bài): Model 1 exact F1 0.751; Model 2 macro F1 0.945 (cặp); pipeline 0.28 cảnh báo nhầm/bài,
bắt lỗi chèn vào: HPARAM 0.83, METRIC–VALUE 0.63, DATASET–METRIC 0.45. Test: `tests/test_fields.py`.
