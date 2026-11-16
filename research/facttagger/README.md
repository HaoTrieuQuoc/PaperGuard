# PaperGuard – Model 2 (LUKE-large): NER + RE + FACT trên Kaggle

Gói code để huấn luyện Model 2 bằng `studio-ousia/luke-large` trên Kaggle với GPU T4×2 (chạy được với 1 GPU, chậm hơn).
Đầu ra là thư mục `model/` gồm 2 mô hình (`ner/model.safetensors`, `re/model.safetensors`) cùng mọi file
cần thiết để chạy, kèm metric, log và mẫu output. Thư mục này được nén thành `PG_MODEL2_LUKE.zip`.

## 1. Luồng chạy

```
*_ner.csv (word table, đã có layout của Model 1) + *_ner.json + *_re.json + *_fact.json + DIC
        │ prepare: parse, chia train/val/test theo paper_id (80/10/10, cố định theo hash)
        ├─ GPU0  train_ner : LUKE-large  (A) BIO proposer  + (B) LUKE entity-span classifier
        └─ GPU1  train_re  : LUKE-large  VALUE-centric: 1 VALUE + ≤20 ứng viên/loại làm LUKE entity
                             → slot RE (quan hệ trực tiếp) + slot FACT (kể cả kế thừa bảng/section) + value role
        │ chọn ngưỡng trên val (NER theo loại, slot theo loại, complete_min_conf để precision ≥ 0.95)
        │ evaluate_all: đo test MỘT lần (NER, RE, FACT; kèm CI bootstrap theo paper)
        └ package: model/ + zip
Inference: word table CSV (hoặc PDF + predictions.json của Model 1) → ner.json, re.json, fact.json cho Model 3
```

* **Output Model 1:** khi train không cần riêng, vì `*_ner.csv` đã có `layout_label`/`region` lấy từ Model 1.
  Layout được đưa vào LUKE dưới dạng token type. Khi chạy trên bài mới, input nên là word table cùng định dạng.
  Có thể dùng PDF kèm `predictions.json` của Model 1, nhưng adapter PDF chỉ chạy ở mức best-effort.
* **DIC:** chỉ dùng để sinh ứng viên, làm đặc trưng mềm (token type, span feature) và chuẩn hóa tên (`canonical`).
  DIC không được dùng làm nhãn, đúng `matching_policy` của chính DIC.

## 2. Đưa lên Kaggle (dùng notebook có sẵn)

1. Upload `PG_M2_LUKE_code.zip` thành **Dataset** (Kaggle tự giải nén) hoặc thêm vào dataset hiện có.
2. Trên Kaggle: **File → Import Notebook** → chọn `PG_M2_LUKE/PG_Model2_LUKE_Kaggle.ipynb`
   (lấy file này từ zip trên máy bạn).
3. *Add Input*: dataset code + dữ liệu NER/RE/FACT/DIC. *Settings*: **GPU T4 x2**, **Internet On**.
4. Sửa đường dẫn ở **mục 1** của notebook. Lần đầu nên đặt `SMOKE = True` và Run All (~20–30 phút).
5. Chạy thật: `SMOKE = False` → **Save Version → Save & Run All (Commit)** (chạy nền, tối đa 12 giờ).

Notebook gồm: cấu hình → kiểm tra môi trường/dữ liệu → train/đánh giá/đóng gói (gọi `run_all.py`) →
bảng dữ liệu → đường cong train → **bảng metric** (tổng hợp, theo loại, kèm CI 95%) → **biểu đồ**
(F1 theo task/loại, confusion value role, precision–coverage của fact, phân bố theo paper) →
**demo** (bảng FACT/entity/nhóm mâu thuẫn + ảnh trang với khung entity và đường VALUE→slot) →
chạy Model 2 trên bài mới → danh sách file kết quả.

Chạy không dùng notebook (một lệnh):

```bash
!python <CODE_DIR>/run_all.py --config <CODE_DIR>/configs/kaggle.yaml \
  --set 'paths.ner_dirs=["<NER>"]' 'paths.re_dirs=["<RE>"]' 'paths.fact_dirs=["<FACT>"]' 'paths.dic_dir=<DIC>'
```

Nếu ner/re/fact nằm chung một thư mục gốc có thể trỏ cả 3 về đó (file được tìm đệ quy theo đuôi
`_ner.json`, `_ner.csv`, `_re.json`, `_fact.json`). Có bộ gold duyệt tay: thêm `'paths.gold_dirs=["<GOLD>"]'`
(bị loại khỏi train, đo riêng thành `gold_test`). Phiên bị ngắt: chạy lại là train tiếp từ epoch đã lưu;
chỉ chạy bước sau: `--steps eval,report,package`.

## 3. Kết quả (`/kaggle/working/`)

```
PG_MODEL2_LUKE.zip
model/
  ner/  model.safetensors  config.json  head_config.json (ngưỡng)  tokenizer files
  re/   model.safetensors  config.json  head_config.json (ngưỡng)  tokenizer files
  dic/  metrics/ (METRICS.md, REPORT.md, figures/*.png, test_metrics.json, *_tuning.json, manifest.json)
  samples/ (output ner/re/fact của vài paper test)  logs/  code/  pipeline_config.json
  MODEL2_CONTRACT.md (schema ner/re/fact cho Model 3)  README.md
```

Chạy Model 2 cho bài mới (sau khi upload `model/` thành dataset):

```bash
!PYTHONPATH=/kaggle/input/<model-ds>/model/code python -m pg_m2.infer \
   --model_dir /kaggle/input/<model-ds>/model --inputs /kaggle/input/<word-tables-hoac-pdf> \
   --out /kaggle/working/model2_outputs [--model1_dir /kaggle/input/<output-model1>]
```

## 4. Thời gian (ước tính, chưa đo trên T4)

Từ lần chạy thử 24 paper trên T4: RE ≈ 0,22 s/VALUE khi train. Với 800 paper (640 train) và giới hạn
48 VALUE/paper/epoch (`re.max_values_per_paper`, bốc lại mỗi epoch) một epoch RE ≈ 1,5–2 giờ; NER ≈ 1–1,5 giờ/epoch,
chạy song song trên 2 GPU.
`time_budget_hours: 11` sẽ tự cắt số epoch (và co lịch learning rate) nếu không đủ giờ, đồng thời chừa thời gian cho
bước đo test và zip.

## 5. Lưu ý về metric

Nhãn NER/RE/FACT hiện có do pipeline tự gán nhãn sinh ra (DIC + rules + GLiNER + Qwen), không phải nhãn người duyệt.
Vì vậy metric trên `test` đo **mức đồng thuận với pipeline đó**. Muốn có số liệu thật thì cần `gold_dirs`.
Ngưỡng chỉ được chọn trên `val`, còn `test` chỉ đo một lần.

## 6. Tham số hay chỉnh (`configs/kaggle.yaml` hoặc `--set`)

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `ner.epochs` / `re.epochs` | 4 / 4 | số epoch tối đa (có thể bị cắt theo time budget) |
| `ner.max_seq_len` / `re.max_seq_len` | 320 / 448 | độ dài cửa sổ token |
| `re.max_values_per_paper` | 48 | số VALUE lấy mẫu mỗi paper mỗi epoch (0 = tất cả, chậm hơn nhiều) |
| `re.max_cands_per_type` | 20 | số ứng viên head mỗi loại cho một VALUE |
| `re.page_window` | 1 | lấy ứng viên từ trang ±1 |
| `ner.base_model` | "" | ví dụ `studio-ousia/luke-large-finetuned-conll-2003` (khởi tạo từ LUKE đã fine-tune NER) |
| `fact.target_precision_complete` | 0.95 | precision mục tiêu cho fact `complete` không cần duyệt |
| `save_dtype` | fp16 | lưu `model.safetensors` dạng fp16 (khoảng 0,9 GB mỗi model) |
