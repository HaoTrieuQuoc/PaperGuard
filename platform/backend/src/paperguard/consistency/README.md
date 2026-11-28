# PaperGuard – Consistency (module ②): Model 2 + Model 3

Module Consistency dùng **2 model** (Model 1 là PGLayoutNet cho Format), cả hai đều trên SciBERT
(`allenai/scibert_scivocab_cased`, tokenizer `do_lower_case: true`):
- **Model 2 – AI Field Tagger (`FieldTagger` v2):** nhận diện 8 loại trường trong từng câu.
- **Model 3 – Field Compatibility Checker (`FieldCompat`, lớp `CompatChecker`):** kiểm tra 4 loại cặp trường trong
  cùng câu có hợp nhau không.

Mỗi phát hiện có câu, trang và vùng khoanh trên PDF. Module **không kết luận "sai"**, giảng viên là người quyết định.

| API | Việc |
|---|---|
| `GET /api/jobs/{id}/consistency` | báo cáo (tự tính nếu chưa có hoặc là bản cũ) |
| `POST /api/jobs/{id}/consistency/rerun` | chạy lại |
| `GET /api/jobs/{id}/fields` | giống `/consistency` (giữ cho client cũ) |

Web: tab **Consistency** (đầy đủ 4 nhãn `INCOMPATIBLE` / `UNUSUAL` / `COMPATIBLE` / `UNKNOWN` trên tất cả các cặp trường + thẻ trường + vùng khoanh trên PDF), cột **Nhất quán** trong sổ theo dõi, thẻ ③ ở tab Tổng quan.

## Chi tiết

Kết quả là `consistency.json` (schema `pg-consistency-2.3`, phần trường bên trong `pg-fieldcheck-1.3`),
API `GET /api/jobs/{jid}/consistency`.

0. **Dựng câu** (`document.py`): block PaperIR + từ và toạ độ trong PDF → câu, giữ offset ký tự, trang và section.
   Bỏ References, phần cuối (acknowledgments…) và câu ngắn hơn 15 ký tự trước khi gán nhãn.
1. **Model 2 – AI Field Tagger** (gán nhãn từng token, 17 nhãn BIO, tối đa 320 token): WordPiece đầu tiên quyết định
   nhãn của cả từ. Model trả 7 trường MODEL, DATASET, METRIC, OPTIMIZER, HPARAM_NAME, HPARAM_VALUE, VALUE;
   **STAGE lấy từ regex** (`fields/rules.py`, `hybrid_config.json` = `{"STAGE": "rule"}`). Mỗi trường là
   `{s, e, label}` theo ký tự của câu gốc.
2. **Ghép cặp (PA1, `links()`)** trong cùng câu, sau khi làm sạch số và bỏ số trích dẫn (`clean_spans()`):
   - METRIC–VALUE và HPARAM: theo vị trí và thứ tự danh sách ("A và B lần lượt là x và y").
   - DATASET–METRIC: mọi cặp dataset × metric trong câu.
   - OPTIMIZER–HPARAM: chỉ những cặp có luật áp dụng được (tham số không thuộc optimizer thì không tạo cặp).
3. **Model 3 – Field Compatibility Checker** → COMPATIBLE / UNUSUAL / INCOMPATIBLE / UNKNOWN, kèm `by`:
   - METRIC–VALUE (`by = model`): SciBERT đọc `type : a | b` + cửa sổ ~600 ký tự của câu có `<a> </a> <b> </b>`
     (tối đa 160 token, chỉ cắt đoạn 2). Nếu model báo UNUSUAL/INCOMPATIBLE, luật số kiểm khoảng của metric:
     ngoài khoảng thì giữ, còn lại thành COMPATIBLE hoặc UNKNOWN.
   - HPARAM (`by = rule`, `fields/knowledge.py`): tên → họ (lr, batch, epochs, momentum…). Đếm không nguyên hoặc ≤ 0,
     giá trị ngoài miền → INCOMPATIBLE; ngoài khoảng thường gặp → UNUSUAL; họ lạ → UNKNOWN.
   - OPTIMIZER–HPARAM (`by = rule`): beta/epsilon cần họ Adam, Nesterov cần SGD; optimizer ngoài Adam/SGD → UNKNOWN.
   - DATASET–METRIC (`by = rule` / `paper`): metric chi phí → COMPATIBLE; metric không rõ họ → UNKNOWN; còn lại dựa
     vào nhóm bài toán của dataset (`seen_datasets.json` + các metric chính bài báo dùng với dataset đó ở câu khác).
     Không có bằng chứng → UNKNOWN, không đoán.

Đầu ra: `card` (mỗi trường: danh sách tên hoặc `NOT_MENTIONED`), `locations`, `pairs` (mọi cặp kèm nhãn, câu, trang,
vùng khoanh `boxes`) và `findings` (chỉ UNUSUAL/INCOMPATIBLE, thêm lời giải thích). UNKNOWN nghĩa là chưa đủ bằng
chứng, không phải lỗi. Phần trường được cache trong `<job>/fields.json`. Thiếu model hoặc `check_fields` lỗi →
`available = false` và `findings` rỗng, job vẫn chạy bình thường.

Model (không đưa vào git, copy từ `research/consistency_v2`; thư mục `model1/` = Model 2, `model2/` = Model 3):
```
platform/backend/models/field_tagger/   model1/runs/v2/fieldtagger_v2/model/* + hybrid_config.json (chỉ STAGE: rule)
platform/backend/models/field_compat/   model2/runs/v2/fieldcompat/model/{config.json, model.safetensors, fieldcompat_config.json}
                                        + tokenizer lưu lại bằng transformers 4.51 + seen_datasets.json (từ pairs_dev)
```
Hoặc đặt `PAPERGUARD_FIELD_TAGGER_DIR` / `PAPERGUARD_FIELD_COMPAT_DIR`. Tắt bằng `consistency.enabled: false` trong
`configs/platform.yaml`.

Train:
- Model 2: Kaggle `quchotriu/fieldtagger-train-v2`, 139 bài dev (27.435 câu), chọn checkpoint epoch 6 trên 20 bài val
  theo trung bình exact micro-F1 và macro-F1.
- Model 3: Kaggle `quchotriu/fieldcompat-train-v1`, train trên cả 4 loại cặp, epoch 4; bản triển khai chỉ dùng cho
  METRIC–VALUE.

Kết quả test một lần (40 bài, `research/consistency_v2/runs/benchmark_full_test_20261126.json`):
Model 2 exact micro-F1 0.7866, macro 0.7986, overlap 0.8304 (6.673 trường); ghép cặp exact F1 0.6956, overlap 0.7735;
Model 3 macro F1 0.8702 trên 1.606 cặp; 0.05 cảnh báo/bài trên 40 bài sạch. Test: `tests/test_fields.py`,
`tests/test_consistency.py`.
