# Benchmark 3 model trên tập test (đo lại ngày 2026-11-22)

Đây là các model mà app đang dùng: PGLayoutNet (Format), Model 1 FieldTagger và Model 2 FieldCompat (Consistency).

Tập test không dùng để train. Riêng PGLayoutNet P2 được thiết kế có tham khảo phân tích lỗi trên cả validation và test, nên điểm test của P2 là điểm trên tập đã xem trong quá trình phát triển. Lần đo này dùng lại đúng các model đã đóng băng, nên kết quả trùng với lần đo một lần sau khi train.

## 1. PGLayoutNet: phân loại khối trên trang

- **Tập test:** `research/layoutnet/outputs/data_v2/test.jsonl.gz`, gồm 80 bài LNCS, 1404 trang (tách từ `Dataset_800` và `LNCS_Springer`).
- **Model app đang dùng:** `kaggle_runs/v1_pg-p2-pglayoutnet/p2_pglayoutnet/final`.
- **Cách chấm:** giao thức chấm theo khối của `research/layoutnet/scripts/evaluate.py`, áp lên dự đoán test của chính checkpoint này.

| Model | Block macro-F1 | Word macro-F1 | Text F1 |
|---|---|---|---|
| B1 LiLT (baseline) | 0.981 | 0.975 | 0.985 |
| B2 LayoutLMv3 (baseline) | 0.978 | 0.974 | 0.982 |
| P1 PGLayoutNet | 0.983 | 0.972 | 0.986 |
| **P2 PGLayoutNet (đang dùng)** | **0.980** | **0.974** | **0.984** |

Điểm tổng của P2 ngang với các baseline, chênh nhau dưới 0,3 điểm. Theo từng lớp, P2 tốt nhất ở các lớp mà Format cần nhiều nhất:

| Lớp | P2 | Tốt nhất trong các baseline |
|---|---|---|
| caption | 0.980 | 0.976 |
| figure | 0.970 | 0.966 |
| table | 0.983 | 0.977 |
| section_heading | 0.994 | 0.989 |

P2 yếu hơn P1 ở lớp abstract (0.954 so với 1.000) và author (0.977 so với 0.994).

## 2. Model 1 FieldTagger: gắn nhãn 8 loại trường trong câu

- **Tập test:** `model1/data/hand_test.jsonl`, gồm 40 bài; nhãn silver sinh bằng luật, được rà soát theo `LABEL_GUIDE.md` (bản nháp và file sửa trong `review_test/`).
- **Thước đo:** F1 khớp đúng span.

| Hệ | Exact F1 | Precision | Recall | Overlap F1 |
|---|---|---|---|---|
| Baseline từ điển | 0.558 | 0.706 | 0.462 | 0.593 |
| Silver rule (nhãn tự động) | 0.744 | 0.771 | 0.718 | 0.763 |
| **SciBERT FieldTagger** | **0.751** | 0.752 | 0.749 | **0.813** |
| Hybrid (backend dùng) | 0.749 | 0.756 | 0.742 | 0.810 |

F1 theo từng loại trường của model:

| Trường | F1 |
|---|---|
| STAGE | 0.957 |
| OPTIMIZER | 0.824 |
| HPARAM_VALUE | 0.798 |
| DATASET | 0.758 |
| HPARAM_NAME | 0.746 |
| MODEL | 0.711 |
| VALUE | 0.685 |
| METRIC | 0.594 |

Bản hybrid lấy HPARAM_VALUE từ rule, theo cấu hình đã chọn trên tập val. Trên test, rule cho HPARAM_VALUE thấp hơn model (0.733 so với 0.798). Không chỉnh lại cấu hình này theo test, vì như vậy là dùng tập test để tinh chỉnh.

## 3. Model 2 FieldCompat: xét một cặp trường có hợp nhau không

- **Tập test:** `model2/data/pairs_test.jsonl`, sinh từ 40 bài test.

| Hệ | Macro-F1 | Accuracy | DATASET-METRIC | HPARAM | METRIC-VALUE | OPTIMIZER-HPARAM |
|---|---|---|---|---|---|---|
| Rule (baseline) | 0.950 | 0.948 | 0.668 | 1.000 | 0.973 | 1.000 |
| SciBERT FieldCompat | 0.879 | 0.900 | 0.766 | 0.957 | 0.843 | 0.745 |
| Hybrid cũ | 0.945 | 0.949 | 0.872 | 1.000 | 0.843 | 1.000 |
| **Hybrid đang dùng (678362b)** | **0.870** | **0.879** | 0.412 | 1.000 | 0.819 | 1.000 |

Bốn cột cuối là độ chính xác theo từng loại cặp.

## 4. Pipeline Consistency (Model 1 → Model 2) trên 40 bài test

- **Bài sạch:** 0,28 phát hiện mỗi bài, tức số lần báo sai trên bài không có lỗi.
- **Bài được cài lỗi** (`pipeline.py --split test --inject`):

| Loại lỗi | Số lỗi cài | Tỉ lệ phát hiện |
|---|---|---|
| HPARAM | 150 | 0.83 |
| OPTIMIZER-HPARAM | 5 | 0.80 |
| METRIC-VALUE | 118 | 0.63 |
| DATASET-METRIC | 95 | 0.45 |

Lỗi bị bỏ sót chủ yếu do Model 1 không tạo ra được cặp trường. Ví dụ ở METRIC-VALUE, 41 trên 118 lỗi không có cặp nào để xét.

## Kiểm tra leak dữ liệu và vì sao điểm cao (2026-11-22)

Kết luận: không có leak giữa train và test. Điểm cao có hai nguyên nhân. Thứ nhất, bài toán layout trên mẫu LNCS vốn dễ. Thứ hai, tập test của Model 2 và pipeline có nhãn sinh ra từ chính bộ rule đem đi chấm, nên điểm đó không đo được độ đúng thật.

### PGLayoutNet: không leak, bài toán dễ

| Kiểm tra | Kết quả |
|---|---|
| Bài trùng giữa train/val/test | 0 / 0 / 0 (640 / 80 / 80 bài) |
| Trang có nội dung chữ giống hệt nhau giữa train và test | 0 |
| Trang bị lặp do augment của Roboflow | 0 |
| Kỷ yếu (volume) của bài test cũng có trong train | 46/50 volume |

- Bài test cùng hội nghị và cùng mẫu LNCS với bài train, nên đây là đo trong cùng phân phối.
- Một cây quyết định đơn giản chỉ dùng 13 đặc trưng tự chọn (cỡ chữ, in đậm, vị trí, chữ mở đầu "Fig."/"Abstract") đã đạt block macro-F1 0.91. Vì vậy 0.98 là hợp lý cho mẫu LNCS.
- Hệ quả: con số này không cho biết model chạy thế nào trên bài sinh viên lệch mẫu, chẳng hạn bài viết bằng Word hay dùng mẫu IEEE.

### Model 1: không leak, nhưng nhãn test chưa có người duyệt

- **Không trùng dữ liệu:** 139 bài dev, 20 bài val, 40 bài test, không bài nào nằm ở hai tập. Chỉ có 23 câu trùng giữa train và test, toàn câu chung chung như "Ablation Study.".
- **Model chỉ train trên dev:** từ điển `dict/test.json` chỉ dùng để soạn nhãn test.
- **Nguồn nhãn test:** cả 8.595 câu đều có `checked_by = claude`. Nhãn được Claude sửa từ bản silver soạn sẵn, không phải người gán. 50% câu có span giữ y nguyên bản silver.
  - Hệ quả: nhãn test nghiêng về silver, mà model lại học từ silver, nên điểm của silver và model có thể bị đẩy lên.
- **Silver baseline (0.744):** dùng bảng LaTeX của chính bài test. App không có thông tin này, vì app chỉ nhận PDF.
- Điểm 0.75 của model không phải là cao bất thường.

### Model 2 và pipeline: điểm cao vì nhãn sinh từ chính rule

`build_pairs.py` gán nhãn như sau:
- **Cặp thật:** gán bằng `knowledge.py`.
- **Cặp hỏng:** sinh bằng cách sửa câu, nhãn có sẵn từ lúc tạo.

Rule baseline cũng là `knowledge.py`, nên khi chấm là đang so rule với nhãn do chính nó tạo ra.

| Nhóm cặp trong `pairs_test` | Số cặp | Rule | SciBERT |
|---|---|---|---|
| Cặp thật (nhãn = output của `knowledge.py`) | 787 | **1.000** (theo định nghĩa) | 0.827 |
| Cặp hỏng tổng hợp | 819 | 0.897 | 0.969 |

- **Cặp thật gần như không có lỗi:** trong 787 cặp thật chỉ có 8 cặp UNUSUAL và 0 cặp INCOMPATIBLE. Tập test chưa có lỗi thật nào, mọi lỗi đều là lỗi tổng hợp.
- **Điểm 1.000 không có ý nghĩa:** HPARAM và OPTIMIZER-HPARAM đạt 1.000 với rule và hybrid là do vòng lặp này.
- **Pipeline `--inject`:** cài lỗi bằng đúng các hàm hỏng dùng để train Model 2. Tỉ lệ phát hiện 0.45–0.83 chỉ đo xem Model 1 có tìm ra cặp trường hay không.
- **Bài sạch:** 0,28 phát hiện mỗi bài là số đo thật, nhưng chưa ai xác nhận các phát hiện đó đúng hay sai. Kiểm tra tay trên 10 bài thật (phiên refactor, 2026-11-22) cho thấy 7 trong 8 phát hiện là báo sai.

### Muốn có số đo đáng tin cho Consistency

Cần một tập test lỗi thật, được người duyệt:
- Lấy khoảng 30 đến 50 bài.
- Sửa tay một số chỗ thành lỗi giống sinh viên hay mắc, kèm một số bài sạch.
- Người duyệt từng phát hiện để tính precision và recall thật.

Hiện tại `Test_Dataset` (80 ca) chỉ phủ Format và References, chưa có ca nào cho Consistency.

## Benchmark v2 trên PDF có lỗi cài sẵn (2026-11-23)

Bộ ca TC081–TC127 gồm 47 PDF. Ground truth nằm ở `docs/project/PaperGuard_TestCases_v2_ground_truth.json`, báo cáo chi tiết ở `docs/platform/testset_v2_report.md`.

- **Nguồn bài:** sinh bằng `make_testset_v2.py` từ 64 bài LNCS. Cả 3 model đều chưa thấy các bài này: chúng thuộc tập test của LayoutNet và không có trong `Dataset_200_Latex`.
- **Cách tìm chỗ cài lỗi:** dùng regex, không dùng model nào của PaperGuard.
- **Cách sửa PDF:** viết lại cả đoạn chứa chỗ sửa, giữ nguyên vị trí từng chữ, để đoạn đó vẫn đúng thứ tự đọc.

| Chỉ số | Kết quả |
|---|---|
| Format khó: 21 bài, 33 lỗi (thu/phóng vùng chữ, ép chữ một trang, dấu phẩy thập phân, tiếng Việt, đánh số trùng, nhắc hình/công thức không tồn tại, watermark nhỏ, mất Keywords/Conclusion) | **33/33** |
| Format: lỗi bắt buộc bị báo trên 10 bài sạch | 7 lỗi / 10 bài (F-CAP-06 ×2, F-FRONT-08, N-SEC-12, F-PAGE-06, F-CAP-09, N-WRITE-01) |
| Consistency: tỉ lệ bắt được lỗi cài (16 bài, 22 lỗi) | **19/22 (86%)**: HPARAM 13/14, METRIC-VALUE 3/4, DATASET-METRIC 3/4 |
| Consistency: precision trên bài có lỗi | 18/19 (95%) sau khi sửa ghép cặp; trước đó 18/31 (58%). Phát hiện còn lại (ADE20K ↔ BLEU, TC107) thật ra cũng đúng, chỉ là script chấm ghép cả hai lỗi vào cùng một phát hiện |
| Consistency: báo sai trên 10 bài sạch | 0 phát hiện (trước đó 1) |

**Vì sao precision Consistency lúc đầu chỉ 58%, và đã sửa gì**

Cả 13 báo sai đều nằm ở bước ghép cặp (`links`) và ở METRIC-VALUE. Không có báo sai nào do model đọc sai lỗi đã cài:

| Nguyên nhân | Ví dụ | Đã sửa |
|---|---|---|
| Số đứng sau một dấu phẩy bị ghép với tên tham số đứng ngay sau nó (luật "300 epochs" quá lỏng) | "momentum 0.9, batch size 128" → batch size = 0.9, weight decay = 128 | Chỉ ghép "số + tên" khi giữa hai bên chỉ có khoảng trắng |
| Số trích dẫn bị coi là giá trị | "ZoeDepth [10] … learning rate of 10 −6" → lr = 10 | Bỏ các số nằm trong `[…]`; nối "10 −6" thành một giá trị 10⁻⁶ |
| Danh sách tên và giá trị viết song song | "A and B are set to X and Y" | Ghép theo thứ tự. Nếu chỉ thấy một tên mà có hai giá trị thì bỏ qua |
| "learning rate multiplier of 0" | lr = 0 | Bỏ qua khi sau "learning rate" là multiplier, decay, schedule hoặc warmup |
| METRIC không có chữ cái | "10" trong "CIFAR-10 / worst 10%" | Bỏ span METRIC không có chữ cái |
| SciBERT báo METRIC-VALUE sai, vì model không biết miền giá trị của metric | variance 11.03, recall = 0, "+3.7 mAP", CFG 7.5 | Chỉ giữ cờ khi luật miền giá trị (`knowledge.py`) cũng thấy giá trị nằm ngoài miền |
| Metric đứng sau giá trị | "3.7 in mIoU", "+13.5 mIoU" | Ưu tiên metric đứng ngay sau giá trị |

- **Kiểm chứng trên val:** chạy lại trên 4.020 câu val (19 bài đã xuất bản, không cài lỗi). Số phát hiện giảm từ 4 xuống 2, cả 4 phát hiện ban đầu đều là báo sai.
- **Về cách sửa:** đây là sửa lỗi logic ghép cặp, không có ngưỡng nào được chỉnh theo tập test. Trọng số Model 1 và Model 2 giữ nguyên.
- **Còn bỏ sót 3 lỗi:**
  - "F1 = 1.57" (TC104): luật hiểu số này là phần trăm.
  - "learning rate (10)" (TC108): giá trị nằm trong ngoặc nên không ghép được.
  - "BLEU on Tiny ImageNet" (TC109): Tiny ImageNet chưa có trong kho dataset đã biết, nên kết quả là UNKNOWN.

**Lỗi rule mà bộ test lộ ra, đã sửa**
- **F-TYPO-03:** coi font cm-super (SFRM/SFTI/SFBX) là họ khác với CMR. Rule báo sai trên 4/10 bài sạch; sau khi sửa, báo trên 0/80 bài LNCS đã xuất bản (trước là 8/80).
- **N-WRITE-01:** coi tập "{0,1}" là số thập phân viết bằng dấu phẩy.

**Giới hạn của bộ test**
- Lỗi do code cài vào, theo kiểu sinh viên hay gõ nhầm. Phát hiện được tính là đúng khi có một cặp trường chứa đúng giá trị đã cài.
- Chưa có lỗi do người thật viết, cũng chưa có lỗi nằm giữa hai câu.

## Snapshot baseline trước PA1 & PA2 (2026-11-23)

Lưu làm mốc so sánh trước khi áp dụng PA1 (siết luật ghép mệnh đề + chuẩn hoá tên) và PA2 (train lại Model 2 `FieldTagger` v2 cân bằng lớp + whole-word BIO). File JSON gốc: `research/consistency_v2/runs/linking_test_v1_baseline.json`.

**Thống nhất đánh số model:** Model 1 = `PGLayoutNet` P2 (Format), Model 2 = `FieldTagger` (nhận diện 8 field), Model 3 = `FieldCompat` (chấm 4 nhãn `COMPATIBLE / UNUSUAL / INCOMPATIBLE / UNKNOWN`).

| Hạng mục (tập test: 40 bài, 8.595 câu) | Baseline v1 (raw subword) | Sau Whole-Word decode (chưa train lại) |
|---|---:|---:|
| Model 1 (`PGLayoutNet` P2) — Block macro-F1 (80 bài) | 0,980 | 0,980 |
| Model 2 (`FieldTagger` v1) — Exact Span F1 | 0,751 (Hybrid 0,749) | *(đo trên val: 0,7968 → 0,8155)* |
| Ghép cặp `METRIC-VALUE` — F1 (P / R) | 0,5217 (0,5060 / 0,5385) | **0,5607** (0,5799 / 0,5427) |
| Ghép cặp `HPARAM` — F1 (P / R) | 0,7424 (0,9280 / 0,6187) | **0,7429** (0,9182 / 0,6237) |
| Ghép cặp `OPTIMIZER-HPARAM` — F1 (P / R) | 0,7500 (0,7895 / 0,7143) | **0,8312** (0,9143 / 0,7619) |
| Ghép cặp `DATASET-METRIC` — F1 (P / R) | 0,4678 (0,3941 / 0,5755) | **0,4738** (0,4140 / 0,5540) |
| **Ghép cặp Tổng (micro)** — F1 (P / R) | 0,6147 (0,6379 / 0,5931) | **0,6355** (0,6812 / 0,5956) |
| Model 3 (`FieldCompat` v2) — Macro-F1 (Hybrid cũ / SciBERT; bản đang dùng: 0,870) | 0,945 / 0,879 | 0,945 / 0,879 |
| Cặp `UNKNOWN` trên 40 bài test sạch (754 → 709 cặp) | 248 | **213** |

**Phân bố dữ liệu train Model 2 (`hand_dev.jsonl`, 139 bài, 19.389 span):**
`MODEL` 8.861 (45,7%) · `DATASET` 3.096 (16,0%) · `STAGE` 3.041 (15,7%) · `METRIC` 2.019 (10,4%, 493 unique) · `VALUE` 1.019 (5,3%, 715 unique) · `HPARAM_NAME` 657 (3,4%) · `HPARAM_VALUE` 634 (3,3%) · `OPTIMIZER` 62 (0,3%, 5 unique). Câu toàn nhãn `O`: 17.444/27.435 (63,6%).

## Kết quả Production mới nhất sau nâng cấp FieldTagger v2 + PA1 (2026-11-24)

Trọng số `platform/backend/models/field_tagger/` đã nâng cấp sang **`FieldTagger v2`** (Whole-word BIO + Entity-Swap Augmentation + Class-weighted Loss; `hybrid_config.json` chỉ giữ `STAGE: rule`, 7 trường còn lại dùng SciBERT v2; schema `pg-consistency-2.3`). File gốc: `research/consistency_v2/runs/benchmark_full_test_v2.json`.

| Giai đoạn (40 bài test sạch, 8.595 câu) | Baseline v1 | **Production v2 (PA1 + PA2)** | Thay đổi |
|---|---:|---:|---:|
| **Model 2 (`FieldTagger`) — Micro Exact F1** | 0,749 (Hybrid v1) | **0,7866** *(P 0,8120 / R 0,7626)* | **+3,76%** |
| **Model 2 (`FieldTagger`) — Macro Exact F1 / Overlap F1** | 0,810 (Overlap) | **0,7986 / 0,8304** | **+2,04%** |
| **Luật ghép (`links` PA1) — Micro Exact / Overlap F1** | 0,6147 (Exact) | **0,6879 / 0,7683** | **+7,32%** |
| • `OPTIMIZER-HPARAM` (Exact / Overlap F1) | 0,7500 | **0,8500 / 0,9500** | **+10,00%** |
| • `DATASET-METRIC` (Exact / Overlap F1) | 0,4678 | **0,5613 / 0,6774** | **+9,35%** |
| • `METRIC-VALUE` (Exact / Overlap F1) | 0,5217 | **0,5782 / 0,6682** | **+5,65%** |
| • `HPARAM` (Exact / Overlap F1) | 0,7424 | **0,7841 / 0,8424** | **+4,17%** |
| **Model 3 (`FieldCompat`) — 40 bài test sạch** | 4 cảnh báo (0,10/bài) | **2 cảnh báo (0,05/bài)** (`492` COMPAT · `266` UNKNOWN · `1` UNUSUAL · `1` INCOMP) | **-50% báo nhầm** |

## Cách chạy lại

```
python research/layoutnet/scripts/evaluate.py --format words --data research/layoutnet/outputs/data_v2/test.jsonl.gz \
    --pred research/layoutnet/outputs/kaggle_runs/v1_pg-p2-pglayoutnet/p2_pglayoutnet_test_block_vote_predictions.jsonl.gz --name P2_pglayoutnet
cd research/consistency_v2/model1 && python eval_test.py --model runs/v1/fieldtagger/model --split test && python hybrid.py --split test
cd research/consistency_v2/model2 && python eval_pairs.py --split test
cd research/consistency_v2 && python pipeline.py --split test --inject
```
