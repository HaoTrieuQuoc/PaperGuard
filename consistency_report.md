# Báo cáo Kỹ thuật Toàn diện: Module Consistency — Từ Dataset, FieldTagger v2 đến Tích hợp Ứng dụng Web (PaperGuard)

> **Cập nhật:** 24/11/2026 · **Nhánh:** `main` · **Schema hiện hành:** `pg-consistency-2.3` (`pg-fieldcheck-1.3`)  
> **Mục đích tài liệu:** Tài liệu báo cáo kỹ thuật chi tiết từng giai đoạn của Module ② **Consistency** trong hệ thống **PaperGuard**, đi xuyên suốt từ bước thu thập dataset, tạo nhãn silver/tay, huấn luyện và nâng cấp Production **Model 2 (`FieldTagger v2`)** & **Model 3 (`FieldCompat`)**, cải tiến bộ ghép cặp PA1 & chuẩn hoá số thập phân, đánh giá benchmark đầy đủ trên tập test, cho đến tích hợp Backend FastAPI và Frontend React v3.

---

## 1. Giới thiệu bài toán & Thống nhất kiến trúc mô hình

**PaperGuard** kiểm tra bài báo khoa học định dạng PDF theo mẫu **Springer LNCS** với 4 module: **Format**, **Consistency**, **References**, và **Paper Memory**. Toàn bộ 3 mô hình cốt lõi của Format và Consistency chạy hoàn toàn cục bộ và **không gọi LLM khi suy luận (inference)**.

### Thống nhất đánh số 3 mô hình lõi trong hệ thống
| Mã model | Tên model | Kiến trúc nền | Module | Vai trò |
|---|---|---|---|---|
| **Model 1** | `PGLayoutNet` (P2) | LayoutLMv3 + Font/Size + Block Context Head | Format | Phân loại 12 lớp khối bố cục trên từng trang PDF |
| **Model 2** | `FieldTagger v2` *(Production)* | SciBERT (`allenai/scibert_scivocab_cased`) Whole-Word Token Classification | Consistency | Nhận diện **8 loại trường thực nghiệm** trong từng câu |
| **Model 3** | `FieldCompat` | SciBERT Sequence Classification + Tri thức miền | Consistency | Phân loại **4 loại cặp trường** vào **4 nhãn tương thích** |

*(Ngoài 3 mô hình trên, Module ④ Paper Memory sử dụng thêm `BAAI/bge-small-en-v1.5` và `cross-encoder/stsb-roberta-base`.)*

### Mục tiêu và nguyên tắc của Module Consistency
- **Phát hiện bất hợp lý thực nghiệm ngay trong văn bản:** ví dụ `accuracy = 183.6%`, `batch size = 0.5`, `learning rate = 10`, `SGD` đi kèm `β2`, hoặc dùng `BLEU` cho `ImageNet` / `COCO`.
- **Không chấm điểm, không kết luận "sai":** mọi kết quả đều gắn với câu gốc, số trang, khung khoanh trên PDF và giải thích bằng tiếng Việt để giảng viên/tác giả tự xác nhận.
- **Minh bạch toàn bộ quá trình ghép cặp:** hiển thị đủ cả **4 nhãn** (`INCOMPATIBLE`, `UNUSUAL`, `COMPATIBLE`, `UNKNOWN`) trên đủ **4 loại cặp** (`METRIC-VALUE`, `HPARAM`, `OPTIMIZER-HPARAM`, `DATASET-METRIC`) ngay trên giao diện web.

---

## 2. Lịch sử phát triển: Từ Consistency v1 đến Consistency v2 (Production)

### 2.1. Giai đoạn Consistency v1 (13/11 → 21/11) — Vì sao dừng và loại bỏ
Phiên bản đầu tiên đi theo hướng **đối chiếu số liệu giữa câu văn và ô bảng** (`Abstract / thân bài / Conclusion ↔ Table`):
- **Thành phần cũ:** `tables.py` (dựng bảng từ toạ độ PyMuPDF), `extract.py` (trích claim theo luật), `FactTagger` (2 bản `LUKE-large` cho NER + RE), `ClaimMatcher` / `checker.py` (so khoảng làm tròn, tỉ lệ ↔ %, lỗi gõ nhầm), `NumFrame` (ghép 200 cặp PDF–LaTeX), SciBERT cross-encoder.
- **Lý do dừng:**
  1. Đọc cấu trúc bảng từ PDF nhiều lỗi (header gộp tầng, multirow, bảng dạng ảnh);
  2. Bộ ghép claim câu ↔ ô bảng (`ClaimMatcher`) đạt độ chính xác thấp khi câu có nhiều biến thể/model;
  3. Hai bản `LUKE-large` nặng VRAM (~1,7–3,3 GB) và chậm (~10–30 giây/bài).
- **Đã dọn sạch hoàn toàn (23/11):** xoá 10 file v1 trong `platform/backend/src/paperguard/consistency/`, 7 file test cũ và CSS cũ.

### 2.2. Giai đoạn Consistency v2 (21/11 → 24/11) — Hoàn thiện & Nâng cấp Production v2
Tái thiết kế từ đầu thành luồng 2 mô hình SciBERT gọn nhẹ, kiểm tra trực tiếp tính tương thích của các cặp trường trong từng câu; ngày 24/11 đã nâng cấp chính thức lên **`FieldTagger v2`** (PA2) + luật ghép **PA1** + chuẩn hoá số thập phân PDF (`pg-consistency-2.3`):

```mermaid
flowchart LR
    RAW["Dataset 199 bài LNCS\n(PDF + LaTeX)"] --> SILVER["build_silver.py\n(5 tầng nhãn tự động)"]
    SILVER --> HAND["Rà soát tay theo\nLABEL_GUIDE.md\n(139 dev / 20 val / 40 test)"]
    HAND --> M2T["Train Model 2\nFieldTagger v2 (Kaggle GPU)\nWhole-Word BIO + Entity-Swap"]
    HAND --> PAIRS["build_pairs.py\n(cặp thật + cặp hỏng tổng hợp)"]
    PAIRS --> M3T["Train Model 3\nFieldCompat (Kaggle GPU)"]
    M2T --> APP["Backend FastAPI (pg-consistency-2.3)\nWhole-Word + clean_spans + links PA1\n+ Hybrid CompatChecker + explain.py"]
    M3T --> APP
    APP --> WEB["Web React v3\n(ConsistencyTab + PageViewer\n+ Submission Ledger + Excel/CSV)"]
```

---

## 3. Bước 1 — Dataset & Quy trình Gán nhãn (Model 2: `FieldTagger`)

### 3.1. Nguồn dữ liệu và phân chia tập (Zero Data Leak)
- **Nguồn gốc:** 200 bài báo Springer LNCS có kèm mã nguồn LaTeX (`research/datasets/Dataset_200_Latex` và `Latex`), lọc sạch còn **199 bài** hợp lệ.
- **Chia theo bài báo (nghiêm cấm trùng bài giữa các tập):**
  - **`hand_dev.jsonl` (Train):** 139 bài — 27.435 câu — 19.389 span.
  - **`hand_val.jsonl` (Validation / Select):** 20 bài — 4.020 câu — 3.192 span (chỉ dùng chọn epoch, chọn cấu hình hybrid, phân tích lỗi).
  - **`hand_test.jsonl` (Test):** 40 bài — 8.595 câu — 6.673 span (đóng băng hoàn toàn, không đưa vào train, không đưa vào từ điển hay chỉnh ngưỡng).
- **Kiểm tra data leak:** 0 bài trùng giữa `dev / val / test`; chỉ có 23 câu ngắn mang tính tiêu đề/mẫu chung (như `"Ablation Study."`) trùng nội dung chữ giữa train và test; từ điển `dict/test.json` tách biệt hoàn toàn với `dict/train.json`.

### 3.2. Quy trình tạo nhãn Silver tự động (`research/consistency_v2/model1/build_silver.py`)
Để không phải gán tay từ con số 0 trên 40.050 câu, nhóm viết `build_silver.py` trích xuất câu thân bài từ JSON LaTeX (bỏ mục `references` và `back`) và gán nhãn sơ khởi theo **5 tầng ưu tiên** (mỗi ký tự chỉ thuộc tối đa 1 span, tầng trên thắng tầng dưới):
1. **`gold`:** tên model/dataset/metric và giá trị lấy từ các bộ ba fact đã duyệt trước đó (`facts_v4/gold_*.jsonl`).
2. **`regex` (`rules.py`):** nhận diện `OPTIMIZER`, `HPARAM_NAME`, `HPARAM_VALUE`, `STAGE` bằng biểu thức chính quy chuẩn hoá.
3. **`table`:** trích tên `MODEL`, `DATASET`, `METRIC` từ chính các bảng LaTeX trong cùng bài báo rồi dò khớp nguyên từ (`whole-word, case-insensitive`, tránh khớp `"IoU"` bên trong `"mIoU"`).
4. **`dev_lexicon`:** từ điển các tên `MODEL / DATASET / METRIC` xuất hiện trong bảng của **≥ 2 bài thuộc tập `dev`** (tuyệt đối không lấy tên từ `val` hay `test`).
5. **`value`:** các con số kết quả (`sentence_values`) nằm cạnh span `METRIC`.

### 3.3. Quy ước gán nhãn (`LABEL_GUIDE.md`) và rà soát nhãn silver
Sau khi sinh `silver_{dev,val,test}.jsonl`, từng câu được rà soát lại bằng công cụ `review.py` theo cú pháp `[đoạn chữ|NHÃN]` và 4 quy tắc cứng:
1. Gán đúng chữ trong câu, không suy diễn từ câu khác (`"our method"` không gán `MODEL`).
2. Chọn span ngắn nhất mà đủ nghĩa: bỏ `"the"`, `"dataset"`, `"benchmark"` đi kèm (`"the [COCO|DATASET] dataset"`), giữ phiên bản thuộc tên (`"[ResNet-50|MODEL]"`, `"[ViT-L/14|MODEL]"`).
3. Không gán nhãn trong trích dẫn `[CITE]`, công thức, số hiệu mục/bảng/hình (`"Table 3"`, `"Sec. 4.2"`).
4. Không gán `STAGE` cho cụm chỉ tập dữ liệu (`"training set"`, `"test set"`).

**8 nhãn của Model 2 (`FieldTagger`):**
`MODEL`, `DATASET`, `METRIC`, `VALUE`, `HPARAM_NAME`, `HPARAM_VALUE`, `OPTIMIZER`, `STAGE` *(nhãn `SPLIT` đã bỏ từ ngày 21/11)*.

### 3.4. Thống kê phân bố & Phân tích mất cân bằng tập Train (`hand_dev.jsonl`)
Trong 27.435 câu train có **17.444 câu (63,6%)** không chứa bất kỳ span nào (toàn nhãn `O`), và 19.389 span phân bố rất lệch:

| Nhãn | Train (`dev`) | Tỉ lệ % | Số tên duy nhất (`unique`) | `val` (20 bài) | `test` (40 bài) |
|---|---:|---:|---:|---:|---:|
| **`MODEL`** | **8.861** | **45,7%** | 1.823 | 1.631 (51,1%) | 2.459 (36,8%) |
| `DATASET` | 3.096 | 16,0% | 682 | 310 (9,7%) | 1.042 (15,6%) |
| `STAGE` | 3.041 | 15,7% | 33 | 452 (14,2%) | 1.069 (16,0%) |
| **`METRIC`** | **2.019** | **10,4%** | **493** | 324 (10,2%) | 616 (9,2%) |
| **`VALUE`** | **1.019** | **5,3%** | **715** | 185 (5,8%) | 566 (8,5%) |
| `HPARAM_NAME` | 657 | 3,4% | 165 | 170 (5,3%) | 467 (7,0%) |
| `HPARAM_VALUE` | 634 | 3,3% | 199 | 112 (3,5%) | 425 (6,4%) |
| `OPTIMIZER` | 62 | **0,3%** | 5 | 8 (0,3%) | 29 (0,4%) |

**Kết luận từ phân tích mất cân bằng:**
- `MODEL` áp đảo gần nửa tập train (**45,7%**), gấp **4,4 lần `METRIC`** và **8,7 lần `VALUE`**.
- `STAGE` (33 tên) và `OPTIMIZER` (5 tên) là tập từ vựng đóng nên đạt F1 rất cao.
- Ngược lại, **`METRIC` vừa ít (10,4%) vừa phân tán cao (493 tên)** và **`VALUE` chỉ chiếm 5,3% (715 giá trị)** — đây là nút thắt lớn nhất thúc đẩy nhóm huấn luyện bản **FieldTagger v2**.

---

## 4. Bước 2 — Huấn luyện & Nâng cấp Model 2 (`FieldTagger` v1 → v2 Production)

### 4.1. Bản v1 (Mốc Baseline — `quchotriu/fieldtagger-train-v1`)
- **Kiến trúc:** `AutoModelForTokenClassification` trên nền **`allenai/scibert_scivocab_cased`**, 17 nhãn BIO (`O`, `B-*`, `I-*` cho 8 loại trường).
- **Siêu tham số (Kaggle GPU Tesla T4):** `EPOCHS = 8`, `LR = 3e-5`, `BS = 16`, `MAX_LEN = 320`, `SEED = 7`, `AdamW (weight_decay = 0.01)` + linear warmup 10%, gradient clipping `1.0`.
- **Hạn chế của v1:** decode từng subword WordPiece làm cắt giữa từ (`IoU` → `"U"`, `SGD` → `"S"`, `0.06K` → `"K"`, `10-4` → `"10"`), tạo ra **110 span bị cắt** trên `val`; ngoài ra phải dùng rule đè `HPARAM_VALUE` dẫn đến giảm F1 trên tập test (`0,733` vs model `0,798`).

### 4.2. Cơ chế Whole-Word Alignment (`_WORD_RE` + `_decode_whole_words`)
1. Tách câu thành các **từ/đơn vị nguyên vẹn** bằng `_WORD_RE` (giữ liền số có hậu tố khoa học/đơn vị `0.06K`, `10-4`, `1e-5`, `84.3%` và từ ghép `IoU`, `SGD`, `mAP@0.5`, `ResNet-50`, `CIFAR-10`).
2. Gom subword WordPiece vào đúng từ chứa nó; nhãn BIO của **subword đầu tiên** quyết định nhãn của **toàn bộ từ nguyên vẹn** (`word_first`, tốt nhất khi so với `raw`, `word_mean`, `word_maxprob`).
3. Chỉ riêng bước decode này (chưa train lại) đã giảm `chopped_spans` trên `val` từ **110 → 2** và tăng Exact F1 `+1,87%`.

### 4.3. Bản v2 Production (`quchotriu/fieldtagger-train-v2` — ĐÃ TRIỂN KHAI CHÍNH THỨC)
Để giải quyết tận gốc lỗi cắt subword và mất cân bằng lớp ngay trong lúc huấn luyện ([fieldtagger-train-v2.py](file:///C:/Capstone_PaperGuard/PaperGuard/research/consistency_v2/model1/kaggle/kernel_v2/fieldtagger-train-v2.py)):
1. **Whole-word BIO ngay lúc train:** chỉ gán nhãn BIO ở subword đầu của từ nguyên vẹn, các subword sau gán `-100` (bỏ qua trong loss).
2. **In-domain Entity-Swap Augmentation (0% leak):** xây kho thực thể (`METRIC`, `DATASET`, `MODEL`, `OPTIMIZER`, tần suất ≥ 2) **chỉ từ 139 bài `train.jsonl`**. Mỗi epoch sinh thêm bản tăng cường cho các câu chứa trường hiếm bằng cách hoán đổi thực thể (`p = 0,65`) và tính lại chính xác toạ độ ký tự `(s, e)` → ép SciBERT học ngữ cảnh câu thay vì học vẹt tên quen.
3. **Cân bằng mẫu & Class-weighted Loss:** giữ toàn bộ câu có span (`9.991`), cộng thêm ~`7.500` câu tăng cường và giảm câu toàn `O` từ `17.444` (63,6%) xuống `5.000` (~24%); dùng `CrossEntropyLoss` có trọng số nhẹ (`O = 0,6`, nhãn hiếm tối đa `2,5`, công thức `(max_ent / freq) ** 0.30`).
4. **Tối ưu huấn luyện:** mixed precision `fp16` (`torch.amp.autocast`), Cosine LR schedule (`EPOCHS = 8`, `LR = 3e-5`, `BS = 16`), chọn checkpoint theo `0.5 * exact_f1 + 0.5 * macro_exact_f1` trên `val`.
5. **Cấu hình Hybrid Production mới (`hybrid_config.json`):** chỉ giữ `STAGE: "rule"` (`F1 = 0,9676` trên test); **toàn bộ 7 trường còn lại dùng SciBERT v2** (bỏ rule ghi đè `HPARAM_VALUE` vì SciBERT v2 đạt `0,8329`). Đánh dấu `"whole_word": true` trong `fieldtagger_config.json`.

**Tiến trình huấn luyện 8 epochs của `FieldTagger v2` trên Kaggle GPU (`log.json`):**

| Epoch | Số câu/epoch | Loss | Val Exact F1 | Val Precision | Val Recall | Val Macro F1 | `DATASET` | `MODEL` | `METRIC` | `VALUE` |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 17.478 | 376,18 | 0,7736 | 0,7395 | 0,8111 | 0,7370 | 0,7740 | 0,8097 | 0,5827 | 0,8496 |
| 1 | 17.492 | 60,55 | 0,7920 | 0,7397 | 0,8521 | 0,7872 | **0,8130** | 0,8024 | 0,6271 | 0,8439 |
| 2 | 17.470 | 30,25 | 0,7941 | 0,7833 | 0,8051 | 0,7853 | 0,7937 | 0,8166 | 0,5710 | 0,8020 |
| 3 | 17.469 | 17,37 | 0,8120 | 0,7781 | 0,8490 | 0,7946 | 0,7541 | **0,8293** | 0,6750 | 0,8579 |
| 4 | 17.492 | 10,80 | 0,8104 | 0,7890 | 0,8330 | 0,7981 | 0,7699 | 0,8243 | 0,6538 | 0,8501 |
| 5 | 17.477 | 6,54 | 0,8071 | 0,8113 | 0,8029 | 0,7985 | 0,7765 | 0,8029 | 0,6862 | **0,8665** |
| **6 (Best)** | **17.460** | **4,27** | **0,8142** | **0,8136** | **0,8148** | **0,8032** | **0,7881** | **0,8186** | **0,6921** | **0,8515** |
| 7 | 17.503 | 3,29 | 0,8129 | 0,8153 | 0,8105 | 0,8045 | 0,7834 | 0,8161 | 0,6758 | 0,8628 |

Trọng số epoch 6 đã được nạp chính thức vào `platform/backend/models/field_tagger/` (và đồng bộ lên AWS S3 / EC2).

---

## 5. Bước 3 — Tiền xử lý Span, Ghép cặp PA1 (`links`) & Sinh dữ liệu cho Model 3

### 5.1. Tiền xử lý span (`clean_spans` — cập nhật 24/11) và Luật ghép 4 loại cặp (`fields.links`)
Từ danh sách span của Model 2 trong một câu:
1. **`clean_spans(text, spans)`:**
   - Loại bỏ các số nằm trong ngoặc trích dẫn `[10]`, `[1, 2]` (không phải `VALUE`/`HPARAM_VALUE`).
   - **Phục hồi số thập phân & phần trăm bị cắt cụt (`TOKEN_TAIL`, `DEC_TAIL`, `PCT_TAIL` — mới cập nhật 24/11):** tự nối phần đuôi số bị tagger dừng sớm hoặc bị PDF tách khoảng trắng (`"0"` trước `".9"` → `"0.9"`, `"0 . 9"`, `"84 . 3 %"`), cắt bỏ dấu câu thừa cuối span (`,.;:)]}`), và mở rộng regex `NUM` trong `rules.py` hỗ trợ dấu phẩy hàng nghìn, khoảng trắng quanh dấu chấm, ký hiệu nhân `×/x/·` và số mũ `E/e`.
   - Tự nối số mũ bị PDF tách bởi khoảng trắng (ví dụ `"10 −6"` → `10⁻⁶`).
   - Loại bỏ span `METRIC` không chứa chữ cái (tránh `"10"` trong `"CIFAR-10"` hoặc `"worst 10%"`).
2. **`links(text, spans)` — tạo 4 loại cặp:**
   - **`METRIC-VALUE`:** ưu tiên `METRIC` đứng ngay sau `VALUE` (`"+13.5 mIoU"`, `"3.7 in mIoU"`); nếu không thì lấy `METRIC` gần nhất bên trái trong vòng 80 ký tự.
     - **Chặn xuyên mệnh đề (PA1):** không ghép qua `;`, `while`, `whereas`, `although`, `though`, `however` và chặn giá trị không phải metric (`"72% of the data"`, `"4.5× faster"`) với metric không thuộc nhóm `cost`.
     - **Bù giá trị trong danh sách dùng chung metric phía sau (mới 24/11):** khi có dạng `"45% and 50% mAP"` hoặc `"40%, 45%, and 50% mAP"`, tự ghép tất cả các giá trị trong danh sách với cùng metric (và tự bù nếu tagger bỏ sót giá trị đứng trước), đồng thời chặn không lấy nhầm số gắn với tên model (như `"ResNet-50 and 45% mAP"`). Hỗ trợ ghép song song 1-1 cho danh sách metric & giá trị (`"AP and AR reach 45% and 50%, respectively"`).
   - **`HPARAM` (`HPARAM_NAME` – `HPARAM_VALUE`):**
     - Ghép danh sách song song cùng độ dài (`"batch size and learning rate are set to 64 and 0.001, respectively"` → 2 cặp đúng thứ tự); bỏ qua nếu chỉ có 1 tên nhưng 2 giá trị nhập nhằng;
     - Ghép dạng `"300 epochs"` chỉ khi giữa số và tên chỉ có khoảng trắng;
     - Lấy `HPARAM_NAME` gần nhất bên trái trong 40 ký tự, bỏ qua cụm `"learning rate multiplier / decay / schedule / warmup"`.
   - **`OPTIMIZER-HPARAM`:** ghép `OPTIMIZER` với mọi `HPARAM_NAME` đặc thù optimizer trong cùng câu (như `β1`, `β2`, `eps`, `momentum`).
   - **`DATASET-METRIC`:** ghép `DATASET` với `METRIC` trong cùng câu.

### 5.2. Quy trình sinh dữ liệu train/val/test cho Model 3 (`research/consistency_v2/model2/build_pairs.py`)
Từ các cặp thật trích ra từ `hand_{dev,val,test}.jsonl`:
1. **Gán nhãn cặp thật (`src = "real"`):** dùng tri thức miền `knowledge.py` gán `COMPATIBLE`, `UNUSUAL`, `UNKNOWN`. Nếu một cặp thật bị rule đánh `INCOMPATIBLE` (do lỗi trích hoặc ca ngoại lệ), nó bị ghi vào `dropped_*.jsonl` và loại khỏi tập train để không làm nhiễu nhãn.
2. **Sinh cặp hỏng có kiểm soát (`src = "corrupt"`) từ các cặp `COMPATIBLE`:**
   - **`METRIC-VALUE`:** bỏ qua các giá trị delta (`+3.7`, `improves by 2%`); thay giá trị bằng số ngoài miền `[0, 100]` / `[0, 1]` → **`INCOMPATIBLE`** (`160.8`, `1.42`); với `PSNR` (`75–150`) hoặc `FID` (`600–5000`) → **`UNUSUAL`**.
   - **`HPARAM`:** với tham số đếm nguyên (`batch size`, `epochs`) thay bằng số thập phân (`0.5`, `2.5`) hoặc `0` → **`INCOMPATIBLE`**, hoặc số lớn gấp 3–50 lần ngưỡng → **`UNUSUAL`**; với `learning rate` thay bằng `0` → **`INCOMPATIBLE`**, hoặc `5, 10, 50, 1e-10` → **`UNUSUAL`**; với tham số `[0,1]` (`momentum`, `dropout`) thay bằng `1.1–9.0` → **`INCOMPATIBLE`**.
   - **`OPTIMIZER-HPARAM`:** tráo `Adam/AdamW ↔ SGD` (ví dụ `SGD` kèm `β2`) → **`INCOMPATIBLE`** / **`UNUSUAL`**.
   - **`DATASET-METRIC`:** bỏ qua nhóm `cost` (`FLOPs`, `latency`); thay metric bằng metric thuộc nhóm bài toán khác với dataset đó (ví dụ `COCO` kèm `PSNR`/`BLEU`) → **`UNUSUAL`**.
3. **Đánh dấu cặp trong câu:** bọc 2 span bằng thẻ đặc biệt `<a> ... </a>` và `<b> ... </b>`, tính lại offset chính xác sau khi thay chuỗi.

**Phân bố bộ dữ liệu cặp Model 3 (`pairs_dev.jsonl`, `pairs_val.jsonl`, `pairs_test.jsonl`):**

| Tập | Số bài | Tổng cặp | `COMPATIBLE` | `UNUSUAL` | `INCOMPATIBLE` | `UNKNOWN` |
|---|---:|---:|---:|---:|---:|---:|
| **`pairs_dev`** | 120 | **3.360** | 1.310 (39,0%) | 925 (27,5%) | 707 (21,0%) | 418 (12,4%) |
| **`pairs_val`** | 19 | **536** | 182 (34,0%) | 112 (20,9%) | 152 (28,4%) | 90 (16,8%) |
| **`pairs_test`** | 40 | **1.606** | 499 (31,1%) | 371 (23,1%) | 456 (28,4%) | 280 (17,4%) |

Chi tiết từng loại cặp trên `pairs_dev.jsonl`: `HPARAM` 1.482 (44,1%) · `DATASET-METRIC` 1.115 (33,2%) · `METRIC-VALUE` 673 (20,0%) · `OPTIMIZER-HPARAM` 90 (2,7%).

---

## 6. Bước 4 — Huấn luyện Model 3 (`FieldCompat`) & Định tuyến Hybrid

### 6.1. Kiến trúc & Huấn luyện trên Kaggle (`quchotriu/fieldcompat-train-v1`)
- **Kiến trúc:** `AutoModelForSequenceClassification` trên nền **`allenai/scibert_scivocab_cased`**, 4 nhãn (`0: COMPATIBLE`, `1: UNUSUAL`, `2: INCOMPATIBLE`, `3: UNKNOWN`).
- **Đầu vào chuỗi kép (Sentence-Pair Classification):**
  - Segment A: `"{type} : {a} | {b}"` (ví dụ `"METRIC-VALUE : SSIM | 1.42"`).
  - Segment B: cửa sổ ngữ cảnh tối đa 600 ký tự xung quanh cặp thẻ `<a>...</a>` và `<b>...</b>` (4 special tokens mới được thêm vào tokenizer và `resize_token_embeddings`).
- **Siêu tham số:** `EPOCHS = 6`, `LR = 3e-5`, `BS = 16`, `MAX_LEN = 160`, `SEED = 7`, `AdamW (weight_decay = 0.01)` + linear warmup 10%, `truncation = "only_second"`.
- **Chọn checkpoint:** chọn **epoch 4** trên `pairs_val.jsonl` (`acc = 0,8843`, `macro_f1 = 0,8730`; F1 từng nhãn: `COMPATIBLE 0,8550`, `UNUSUAL 0,8611`, `INCOMPATIBLE 0,9838`, `UNKNOWN 0,7922`).

### 6.2. Định tuyến Hybrid trong Production (`CompatChecker`)
| Loại cặp | Cơ chế quyết định | Nguồn (`by`) | Chi tiết xử lý |
|---|---|---|---|
| `HPARAM` | Luật miền giá trị (`knowledge.judge_hparam`) | `rule` | Kiểm tra số nguyên dương (`batch size`, `epochs`), số dương + khoảng thường gặp (`learning rate`: `1e-7–1`), đoạn `[0, 1]` (`momentum`, `dropout`). |
| `OPTIMIZER-HPARAM` | Luật tương thích (`knowledge.judge_optimizer`) | `rule` | Kiểm tra tham số đặc thù từng họ optimizer (`Adam/AdamW` có `β1/β2/eps`, `SGD` không có `β2`). |
| `METRIC-VALUE` | **SciBERT `FieldCompat`** + bảo vệ bằng `knowledge.judge_metric_value` | `model` | SciBERT đọc ngữ cảnh câu (phân biệt delta, khoảng, lỗi gõ); lớp bảo vệ chỉ giữ cảnh báo khi giá trị thực sự vượt miền cho phép của metric (kèm chuẩn hoá tên metric PA1: `validation AP` → `AP`, `accuracy rate` → `accuracy`, `overall average accuracy` → `accuracy`). |
| `DATASET-METRIC` | Kho `seen_datasets.json` (từ `dev`) + **ngữ cảnh nội bài** | `paper` / `rule` | Gom các nhóm bài toán mà chính bài báo đó báo cáo cùng dataset ở các câu khác + chuẩn hoá hậu tố (`COCO val` → `COCO`). Metric nhóm `cost` luôn `COMPATIBLE`; dataset lạ chưa đủ bằng chứng → `UNKNOWN`, không đoán bừa. |

### 6.3. Sinh giải thích tiếng Việt (`fields/explain.py`)
Mỗi phát hiện (`INCOMPATIBLE` / `UNUSUAL`) được gắn 3 trường tiếng Việt rõ ràng:
- **`message`:** câu tóm tắt 1 dòng (ví dụ: *"Giá trị 160.8 không hợp lệ với metric PCK@0.1."*).
- **`why`:** lý do cụ thể (khoảng giá trị hợp lệ, nhóm bài toán của dataset, hoặc nhận định từ Model 3 SciBERT).
- **`fix`:** gợi ý khoảng giá trị / cách viết hợp lý để tác giả kiểm tra và sửa.

---

## 7. Bước 5 — Tích hợp vào Backend (`FastAPI`) & Pipeline thực tế

### 7.1. Luồng xử lý trong `pipeline.py` và `document.py`
1. **Thứ tự giai đoạn (`STAGES`):** `parse` → `layout` (Model 1) → `structure` (PaperIR) → `format` → **`consistency`** (Model 2 v2 + Model 3).
2. **Dựng câu và ánh xạ toạ độ PDF (`document.py`):**
   - Trong lúc chạy job mới: dùng trực tiếp danh sách từ kèm `bbox` từ `ParsedDocument.pages` (`words_from_pages`).
   - Khi mở bài cũ (chưa có `consistency.json` hoặc đổi schema): đọc lại từ trực tiếp từ `input.pdf` bằng PyMuPDF (`words_from_pdf`), **không phải chạy lại Model 1 (`PGLayoutNet`)**.
   - `attach_labels()` đối chiếu tâm mỗi từ vào khung khối PaperIR để biết khối/mục của từng từ.
   - `sentences()` ghép từ thành câu hoàn chỉnh, giữ nguyên từ viết tắt học thuật (`e.g.`, `Fig.`, `Eq.`, `et al.`, `w.r.t.`, …) và **không cắt nhầm câu tại số thập phân bị PDF tách khoảng trắng trước dấu chấm** (`\d\s*\.$` + `\s+\d`, như `"0 . 9"`, cập nhật 24/11), bỏ qua mục `references` và `back`.
   - `Sentence.boxes(lo, hi)` quy đổi mọi cặp span ký tự `(lo, hi)` ngược về danh sách toạ độ `[[page, [x0, y0, x1, y1]], ...]` gộp theo từng dòng trên PDF để khoanh chính xác trên trang.

### 7.2. Nạp model, Caching & Schema `pg-consistency-2.3`
- **Nạp model 1 lần/tiến trình:** khi server FastAPI khởi động (`app.py`), một daemon thread gọi `_load_consistency_models()` nạp sẵn `FieldTagger v2` và `CompatChecker` vào bộ nhớ (bảo vệ bằng `threading.Lock`). Nếu máy chưa cài model hoặc thiếu PyTorch, `check_fields()` trả `available: false` mà không làm lỗi toàn bộ job.
- **Đường dẫn trọng số (git-ignored, đồng bộ lên S3/EC2):** `platform/backend/models/field_tagger/` và `platform/backend/models/field_compat/` (có thể ghi đè bằng `PAPERGUARD_FIELD_TAGGER_DIR`, `PAPERGUARD_FIELD_COMPAT_DIR`).
- **Caching & tự nâng cấp schema (`services/jobs.py`):**
  - Kết quả lưu tại `data/jobs/<id>/consistency.json` với **`schema = "pg-consistency-2.3"`**, **`fields_schema = "pg-fieldcheck-1.3"`**.
  - Khi client gọi `/api/jobs/{id}/consistency`, nếu `consistency.json` chưa có hoặc mang schema cũ hơn `pg-consistency-2.3`, backend tự tính lại bằng Model 2 v2 và cập nhật `job["consistency"]`.

### 7.3. API Endpoints & Cấu trúc JSON đầu ra
- `GET /api/jobs/{jid}/consistency` (và alias `/api/jobs/{jid}/fields`): trả báo cáo đầy đủ (`Cache-Control: no-store`).
- `POST /api/jobs/{jid}/consistency/rerun`: chạy lại Consistency cho job.
- `GET /api/health`: báo trạng thái nạp model (`consistency_models: "ready" | "not loaded" | ...`).
- `GET /api/export?format=xlsx|csv`: xuất bảng tổng hợp 19 cột gồm cột **`Lỗi nhất quán`**.

**Cấu trúc JSON của `consistency.json` (`pg-consistency-2.3`):**
```json
{
  "paper_id": "ten_bai",
  "schema": "pg-consistency-2.3",
  "fields_schema": "pg-fieldcheck-1.3",
  "available": true,
  "n_sentences": 312,
  "n_pairs": 48,
  "labels": { "COMPATIBLE": 39, "UNKNOWN": 7, "UNUSUAL": 1, "INCOMPATIBLE": 1 },
  "by_type": {
    "METRIC-VALUE": { "COMPATIBLE": 18, "UNKNOWN": 2 },
    "HPARAM": { "COMPATIBLE": 12, "INCOMPATIBLE": 1 },
    "OPTIMIZER-HPARAM": { "COMPATIBLE": 3 },
    "DATASET-METRIC": { "COMPATIBLE": 6, "UNKNOWN": 5, "UNUSUAL": 1 }
  },
  "card": { "MODEL": ["..."], "DATASET": ["..."], "METRIC": ["..."], "...": "NOT_MENTIONED" },
  "locations": { "DATASET": { "ImageNet": [[1, [x0, y0, x1, y1]]] } },
  "pairs": [
    {
      "id": "P-001", "type": "HPARAM", "label": "INCOMPATIBLE", "by": "rule",
      "a": "batch size", "b": "0.5", "page": 9, "section": "4 Experiments",
      "sentence": "...", "boxes": [[9, [x0, y0, x1, y1]]],
      "message": "...", "why": "...", "fix": "..."
    }
  ],
  "findings": [ "... (chỉ gồm INCOMPATIBLE và UNUSUAL) ..." ],
  "elapsed_ms": 640.2
}
```

---

## 8. Bước 6 — Tích hợp lên Giao diện Web v3 (`React 19 + TypeScript + Vite`)

1. **Tab `Consistency` ([ConsistencyTab.tsx](file:///C:/Capstone_PaperGuard/PaperGuard/platform/web/src/components/ConsistencyTab.tsx) & [FieldsPanel.tsx](file:///C:/Capstone_PaperGuard/PaperGuard/platform/web/src/components/FieldsPanel.tsx)):**
   - **Bố cục 2 cột (Warm Slate):** bên trái là `PageViewer` hiển thị ảnh trang PDF sắc nét có đánh dấu khung màu theo mức độ (`error` đỏ cho `INCOMPATIBLE`, `warning` vàng cho `UNUSUAL`, `info` xanh dương cho `COMPATIBLE`/`UNKNOWN` khi chọn); bên phải là danh sách cặp và thẻ field.
   - **Header tổng quan & 2 thanh lọc nhanh:** hiển thị tổng số cặp ghép, bộ đếm đủ **4 nhãn Model 3** (`Incompatible · Unusual · Compatible · Unknown`) và bộ lọc **4 loại cặp ghép** (`Metric – Value`, `HParam`, `Optimizer – HParam`, `Dataset – Metric`).
   - **Thẻ chi tiết từng cặp:** mặc định sắp xếp `INCOMPATIBLE → UNUSUAL → COMPATIBLE → UNKNOWN` theo số trang; bấm vào bất kỳ cặp nào sẽ mở câu gốc có bôi sáng `<mark>` ở `a` và `b`, nguồn quyết định (`Theo rule kiến thức` / `Theo Model 3 (SciBERT)` / `Theo ngữ cảnh trong bài`), phần giải thích tiếng Việt (`Vì sao` / `Thế nào thì hợp lý`) và tự cuộn PDF tới đúng vị trí trên trang.
   - **Thẻ `Các field trong bài (Model 2 – FieldTagger)`:** liệt kê đủ 8 nhóm trường; bấm liên tiếp vào một chip sẽ nhảy lần lượt qua từng lần xuất hiện của thực thể đó trong bài PDF.
2. **Sổ theo dõi bài nộp ([SubmissionLedger.tsx](file:///C:/Capstone_PaperGuard/PaperGuard/platform/web/src/components/home/SubmissionLedger.tsx)):**
   - Cột **Nhất quán** nằm giữa cột **Định dạng** và **Tài liệu tham khảo**: hiện badge đỏ `X lỗi` (nếu có `Incompatible`), badge vàng `X lỗi` (nếu chỉ có `Unusual`), badge xanh `✓ 0 lỗi` (nếu sạch), kèm lọc `Có lỗi nhất quán (Consistency)` và sắp xếp `Nhiều lỗi nhất quán nhất`.
3. **Trang Tổng quan & Luồng chấm bài ([Overview.tsx](file:///C:/Capstone_PaperGuard/PaperGuard/platform/web/src/components/Overview.tsx), [JobView.tsx](file:///C:/Capstone_PaperGuard/PaperGuard/platform/web/src/pages/JobView.tsx), [useGrading.ts](file:///C:/Capstone_PaperGuard/PaperGuard/platform/web/src/hooks/useGrading.ts)):**
   - Thẻ tóm tắt Consistency ở tab Tổng quan v3 và huy hiệu đếm số lỗi trên thanh tab điều hướng.

---

## 9. Tổng hợp toàn bộ Kết quả Benchmark & Phân tích lỗi (Cập nhật 24/11/2026)

### 9.1. So sánh Production v2 (`FieldTagger v2` + PA1) so với Baseline v1 trên 40 bài Test (`8.595` câu)
Nguồn: [benchmark_full_test_v2.json](file:///C:/Capstone_PaperGuard/PaperGuard/research/consistency_v2/runs/benchmark_full_test_v2.json) và [benchmark_models.md](file:///C:/Capstone_PaperGuard/PaperGuard/docs/platform/benchmark_models.md).

| Giai đoạn (40 bài test sạch, 8.595 câu) | Baseline v1 | **Production v2 (PA1 + PA2)** | Thay đổi |
|---|---:|---:|---:|
| **Model 2 (`FieldTagger`) — Micro Exact F1** | 0,749 (Hybrid v1) | **0,7866** *(P 0,8120 / R 0,7626)* | **+3,76%** |
| **Model 2 (`FieldTagger`) — Macro Exact / Overlap F1** | 0,810 (Overlap) | **0,7986 / 0,8304** | **+2,04%** |
| **Luật ghép (`links` PA1) — Micro Exact / Overlap F1** | 0,6147 (Exact) | **0,6879 / 0,7683** | **+7,32%** |
| • `OPTIMIZER-HPARAM` (Exact / Overlap F1) | 0,7500 | **0,8500 / 0,9500** | **+10,00%** |
| • `DATASET-METRIC` (Exact / Overlap F1) | 0,4678 | **0,5613 / 0,6774** | **+9,35%** |
| • `METRIC-VALUE` (Exact / Overlap F1) | 0,5217 | **0,5782 / 0,6682** | **+5,65%** |
| • `HPARAM` (Exact / Overlap F1) | 0,7424 | **0,7841 / 0,8424** | **+4,17%** |
| **Model 3 (`FieldCompat`) — 40 bài test sạch** | 4 cảnh báo (0,10/bài) | **2 cảnh báo (0,05/bài)** (`492` COMPAT · `266` UNKNOWN · `1` UNUSUAL · `1` INCOMP) | **-50% báo nhầm** |

### 9.2. Chi tiết Exact F1 theo từng loại trường của Model 2 (`v1` → `v2` trên 40 bài Test)

| Trường | `gold` | `FieldTagger v1` F1 | **`FieldTagger v2` F1** | Precision v2 | Recall v2 | Tăng trưởng |
|---|---:|---:|---:|---:|---:|---:|
| `STAGE` *(rule)* | 1.069 | 0,957 | **0,9676** | 0,9855 | 0,9504 | **+1,06%** |
| `OPTIMIZER` | 29 | 0,824 | **0,9091** | 0,9615 | 0,8621 | **+8,51%** |
| `HPARAM_VALUE` | 425 | 0,798 | **0,8329** | 0,8715 | 0,7976 | **+3,49%** |
| `DATASET` | 1.042 | 0,758 | **0,7816** | 0,7980 | 0,7658 | **+2,36%** |
| `HPARAM_NAME` | 467 | 0,746 | **0,7720** | 0,8162 | 0,7323 | **+2,60%** |
| `MODEL` | 2.459 | 0,711 | **0,7528** | 0,7813 | 0,7263 | **+4,18%** |
| `VALUE` | 566 | 0,685 | **0,7208** | 0,8473 | 0,6272 | **+3,58%** |
| `METRIC` | 616 | 0,594 | **0,6519** | 0,6141 | 0,6948 | **+5,79%** |

### 9.3. Kết quả Model 3 & End-to-End PDF thật (Benchmark v2)
- **Model 1 (`PGLayoutNet` P2, 80 bài test / 1.404 trang):** Block macro-F1 **0,980** · Word macro-F1 **0,974**.
- **Model 3 (`FieldCompat`, `pairs_test` 1.606 cặp):** Macro-F1 bản hybrid đang dùng **0,870** (accuracy 0,879; theo loại cặp: `HPARAM` 1,000 · `OPTIMIZER-HPARAM` 1,000 · `METRIC-VALUE` 0,819 · `DATASET-METRIC` 0,412) · hybrid cũ 0,945 · chỉ SciBERT 0,879. Trên 536 cặp validation, bản đang dùng đạt macro-F1 0,848.
- **End-to-End PDF thật (Benchmark v2 — 47 PDF `TC081–TC127`):** Recall **19/22 (86%)** · Precision **18/19 (95%)** *(trước sửa links: 58%)* · Báo sai trên 10 bài sạch: **0/10 (0,00/bài)**.

### 9.4. Nguyên nhân gốc của sai số còn lại (Forensic Analysis)
1. **Lệch ranh giới span bị phạt kép (~35–45% lỗi):** khi đo theo **Overlap Span** thay vì Exact Span tuyệt đối trên 40 bài test với v2, Micro F1 ghép cặp tăng từ `68,8%` → **`76,8%`** (`OPTIMIZER-HPARAM` đạt **95,0%**, `HPARAM` **84,2%**, `DATASET-METRIC` **67,7%**, `METRIC-VALUE` **66,8%**).
2. **Độ khó của nhãn `METRIC` & tích Đề-các `DATASET × METRIC`:** dù `METRIC` đã tăng mạnh `+5,79%` lên `0,6519`, đây vẫn là trường phân tán nhất (493 tên unique); 1 nhận nhầm của Model 2 có thể nhân thành nhiều cặp FP ở `DATASET-METRIC`.

---

## 10. Kiểm thử tự động, Hạn chế & Hướng phát triển

### 10.1. Kiểm thử tự động
- **Backend:** **`209+` pytest pass** trên toàn hệ thống (trong đó **`27` test riêng của Consistency**: `26` trong [test_fields.py](file:///C:/Capstone_PaperGuard/PaperGuard/platform/backend/tests/test_fields.py) và `1` trong [test_consistency.py](file:///C:/Capstone_PaperGuard/PaperGuard/platform/backend/tests/test_consistency.py), phủ whole-word decoding, phục hồi số thập phân/phần trăm bị PDF tách, backfill danh sách giá trị dùng chung metric, ghép 4 loại cặp, chặn xuyên mệnh đề, chuẩn hoá tên metric/dataset, luật tri thức, ngữ cảnh bài báo, giải thích tiếng Việt và chạy end-to-end từ PDF).
- **Frontend & CI/CD:** `tsc -b && vite build` biên dịch thành công, `eslint` 0 lỗi; tích hợp tự động test qua GitHub Actions và triển khai trên AWS EC2.

### 10.2. Hạn chế hiện tại
- Mới kiểm tra tính tương thích **trong phạm vi 1 câu**, chưa đối chiếu số liệu giữa câu văn và bảng kết quả hoặc giữa Abstract với phần Experiments/Conclusion.
- Còn 3 ca bỏ sót trên Benchmark v2: `"F1 = 1.57"` (hiểu nhầm thang %), `"learning rate (10)"` (giá trị nằm trong ngoặc), và `"BLEU on Tiny ImageNet"` (dataset mới chưa có trong kho → `UNKNOWN`).
- Dataset đa tác vụ (ví dụ `ScanNet` dùng cả cho segmentation lẫn PSNR) đôi khi vẫn bị báo `UNUSUAL`.
- Nhãn test của Model 2 được duyệt từ silver bằng AI (chưa có người duyệt độc lập); Benchmark v2 dùng lỗi cài tự động theo mẫu sinh viên, chưa có bộ bài lỗi thật do người viết.

### 10.3. Hướng phát triển tiếp theo
1. **Mở rộng Model 3 lên 5 nhãn (PA3 — thêm nhãn `NOT_A_PAIR`):** dạy trực tiếp Model 3 vừa lọc cặp ghép nhầm ngữ nghĩa vừa phân loại độ tương thích trong 1 lượt chạy duy nhất mà không cần thêm mô hình phụ gây nặng VRAM.
2. **Xử lý 3 ca biên còn lại:** hỗ trợ ghép giá trị trong ngoặc (`learning rate (10)`), phân biệt rõ thang `[0, 1]` vs `%` cho `F1` theo ngữ cảnh bài báo, và mở rộng kho `seen_datasets.json` từ các chuẩn benchmark phổ biến.
3. **Xây tập đánh giá người thật:** thu thập 30–50 bài báo có lỗi thực nghiệm do người thật viết/sửa tay và để người duyệt độc lập chấm Precision/Recall thực tế.
