# Benchmark v2: Format khó hơn + Consistency trên PDF thật

Sinh bởi `platform/backend/scripts/run_testset_v2.py` trên các ca TC081+ do `make_testset_v2.py` tạo từ bài LNCS chưa model nào thấy. Pipeline giống hệt app (chế độ tiêu chuẩn). Ground truth: `research/datasets/Test_Dataset/ground_truth_v2.json`.

Số ca: 21 ca Format, 16 ca Consistency, 10 bài sạch đối chứng.

## Tổng kết

| Chỉ số | Kết quả |
|---|---|
| Format: lỗi mong đợi phát hiện đúng khu vực, đúng trang | 33/33 (100%) |
| Format: lỗi bắt buộc khác bị báo trên bài sạch | 7 lỗi / 10 bài |
| Consistency: lỗi cài được phát hiện (recall) | 19/22 (86%) |
| Consistency: phát hiện đúng / tổng phát hiện trên bài có lỗi (precision) | 18/19 (95%) |
| Consistency: báo sai trên bài sạch | 0 phát hiện / 10 bài (0.00 mỗi bài) |
| Consistency: báo sai trên các ca Format (bài không cài lỗi Consistency) | 4 phát hiện / 21 bài |

## Format theo rule

| Rule | Phát hiện |
|---|---|
| `F-CAP-04` | 3/3 (100%) |
| `F-CAP-09` | 2/2 (100%) |
| `F-CAP-10` | 2/2 (100%) |
| `F-EQ-02` | 2/2 (100%) |
| `F-FRONT-08` | 2/2 (100%) |
| `F-PAGE-04` | 3/3 (100%) |
| `F-REF-02` | 2/2 (100%) |
| `F-SEC-03` | 2/2 (100%) |
| `F-SEC-04` | 3/3 (100%) |
| `F-TYPO-01` | 2/2 (100%) |
| `F-TYPO-02` | 1/1 (100%) |
| `N-PAGE-11` | 2/2 (100%) |
| `N-SEC-12` | 1/1 (100%) |
| `N-WRITE-01` | 3/3 (100%) |
| `N-WRITE-02` | 3/3 (100%) |

## Consistency theo loại lỗi

| Loại | Phát hiện |
|---|---|
| DATASET-METRIC | 3/4 (75%) |
| HPARAM | 13/14 (93%) |
| METRIC-VALUE | 3/4 (75%) |

## Từng ca

| Ca | Loại | Lỗi cài | Kết quả | Chi tiết | Báo thêm (Format bắt buộc / Consistency) |
|---|---|---|---|---|---|
| TC081 | format | `F-PAGE-04` tr.*<br>`F-TYPO-01` tr.* | ✅<br>✅ | Cần sửa, trang [1]: Vùng chữ rộng 114.7 mm, lệch 6.0% so với chuẩn LNCS 122 mm.<br>Cần sửa, trang [1]: Thân bài cỡ 9.4 pt, chuẩn LNCS là 10 pt. |  |
| TC082 | format | `F-PAGE-04` tr.* | ✅ | Cần sửa, trang [8]: Vùng chữ rộng 118.7 mm, lệch 2.7% so với chuẩn LNCS 122 mm. | F-CAP-04, F-CAP-09 |
| TC083 | format | `F-PAGE-04` tr.*<br>`F-TYPO-01` tr.* | ✅<br>✅ | Cần sửa, trang [8]: Vùng chữ rộng 128.1 mm, lệch 5.0% so với chuẩn LNCS 122 mm.<br>Cần sửa, trang [1]: Thân bài cỡ 10.5 pt, chuẩn LNCS là 10 pt. | F-PAGE-06, F-CAP-09, F-CAP-10 / HPARAM weight decay↔1 (tr.12) |
| TC084 | format | `F-TYPO-02` tr.3 | ✅ | Gợi ý thêm, trang [3]: Trang 3: đoạn thân bài cỡ 9.0 pt (thân bài chung 10.0 pt). |  |
| TC085 | format | `N-WRITE-01` tr.10 | ✅ | Cần sửa, trang [10, 11]: Trang 10: số thập phân viết bằng dấu phẩy (0,27, 0,25). |  |
| TC086 | format | `N-WRITE-02` tr.7 | ✅ | Cần sửa, trang [7]: Trang 7: caption còn tiếng Việt (“Kết quả độ của phương…”). |  |
| TC087 | format | `F-SEC-04` tr.8 | ✅ | Cần sửa, trang [6, 8, 9]: Mục con 4.2 bị đánh số trùng (trang 6 và 8). |  |
| TC088 | format | `F-SEC-03` tr.14 | ✅ | Cần sửa, trang [8, 14]: Mục 5 bị đánh số trùng (trang 8 và 14). |  |
| TC089 | format | `F-CAP-09` tr.2 | ✅ | Cần sửa, trang [2]: Hình 1 không được nhắc tới trong thân bài. | HPARAM momentum↔0 (tr.8); HPARAM masking ratio↔75 (tr.12) |
| TC090 | format | `F-CAP-10` tr.8 | ✅ | Cần sửa, trang [8]: Văn bản nhắc tới “Figure 3” nhưng không có hình 3. | F-PAGE-06 |
| TC091 | format | `F-EQ-02` tr.6 | ✅ | Cần sửa, trang [6]: Văn bản nhắc tới “Eq.19)” nhưng không thấy công thức (19). |  |
| TC092 | format | `F-CAP-04` tr.15 | ✅ | Cần sửa, trang [3, 15, 16]: Bảng 1 bị đánh số trùng (trang 3 và 15). | F-FRONT-08, F-CAP-12, F-TYPO-01 |
| TC093 | format | `F-REF-02` tr.22 | ✅ | Cần sửa, trang [22]: Tài liệu 11 bị đánh số trùng. | F-FRONT-08, F-CAP-09 |
| TC094 | format | `N-SEC-12` tr.13 | ✅ | Cần sửa, trang [13]: Thiếu mục kết luận (Conclusion). | F-FRONT-08, F-REF-02 |
| TC095 | format | `N-PAGE-11` tr.5 | ✅ | Cần sửa, trang [5]: Trang 5: còn dấu bản nháp “Preprint”. |  |
| TC096 | format | `F-FRONT-08` tr.1 | ✅ | Cần sửa, trang [1]: Không tìm thấy danh sách Keywords sau Abstract. |  |
| TC097 | format | `N-WRITE-01` tr.8<br>`F-SEC-04` tr.6<br>`F-CAP-10` tr.11 | ✅<br>✅<br>✅ | Cần sửa, trang [8]: Trang 8: số thập phân viết bằng dấu phẩy (0,7676, 0,71).<br>Cần sửa, trang [6, 8]: Mục con 4.1 bị đánh số trùng.<br>Cần sửa, trang [11]: Văn bản nhắc tới “Fig. 4” nhưng không có hình 4. | F-CAP-05, F-TYPO-03 |
| TC098 | format | `N-WRITE-02` tr.11<br>`F-REF-02` tr.16<br>`F-EQ-02` tr.8 | ✅<br>✅<br>✅ | Cần sửa, trang [11]: Trang 11: caption còn tiếng Việt (“Kết quả độ của phương…”).<br>Cần sửa, trang [16]: Tài liệu 15 bị đánh số trùng.<br>Cần sửa, trang [8]: Văn bản nhắc tới “Eq. (17)” nhưng không thấy công thức (17). | HPARAM learning rate↔0 (tr.10) |
| TC099 | format | `F-CAP-04` tr.12<br>`N-PAGE-11` tr.11<br>`F-SEC-03` tr.9 | ✅<br>✅<br>✅ | Cần sửa, trang [11, 12, 13]: Bảng 2 bị đánh số trùng (trang 11 và 12).<br>Cần sửa, trang [11]: Trang 11: còn dấu bản nháp “Preprint”.<br>Cần sửa, trang [6, 9]: Mục 3 bị đánh số trùng (trang 6 và 9). |  |
| TC100 | format | `N-WRITE-01` tr.12<br>`F-CAP-09` tr.15<br>`F-FRONT-08` tr.1 | ✅<br>✅<br>✅ | Cần sửa, trang [12]: Trang 12: số thập phân viết bằng dấu phẩy (0,46).<br>Cần sửa, trang [15]: Hình 4 không được nhắc tới trong thân bài.<br>Cần sửa, trang [1]: Không tìm thấy danh sách Keywords sau Abstract. |  |
| TC101 | format | `F-SEC-04` tr.11<br>`N-WRITE-02` tr.4<br>`F-CAP-04` tr.10 | ✅<br>✅<br>✅ | Cần sửa, trang [10, 11]: Mục con 3.3 bị đánh số trùng (trang 10 và 11).<br>Cần sửa, trang [4]: Trang 4: caption còn tiếng Việt (“Kết quả độ của phương…”).<br>Cần sửa, trang [9, 10, 11]: Bảng 1 bị đánh số trùng (trang 9 và 10). |  |
| TC102 | consistency | HPARAM tr.10: 32 → 0.5 | ✅ | INCOMPATIBLE HPARAM: batch size ↔ 0.5 |  |
| TC103 | consistency | HPARAM tr.11: 0.5 → 1.5<br>HPARAM tr.11: 64 → 0.5 | ✅<br>✅ | INCOMPATIBLE HPARAM: momentum factor ↔ 1.5<br>INCOMPATIBLE HPARAM: batch size ↔ 0.54 | F-PAGE-06 |
| TC104 | consistency | METRIC-VALUE tr.14: 0.57 → 1.57 | ❌ | không có phát hiện chứa “1.57” ở trang 14 | F-CAP-06 |
| TC105 | consistency | METRIC-VALUE tr.10: 83.6 → 183.6<br>HPARAM tr.9: 0.01 → 10 | ✅<br>✅ | INCOMPATIBLE METRIC-VALUE: final accuracy ↔ 183.6%<br>UNUSUAL HPARAM: learning rate ↔ 10 |  |
| TC106 | consistency | HPARAM tr.9: 1024 → 0.5 | ✅ | INCOMPATIBLE HPARAM: batch size ↔ 0.5 | F-CAP-09 |
| TC107 | consistency | DATASET-METRIC tr.4: mIoU → BLEU<br>DATASET-METRIC tr.4: mIoU → BLEU | ✅<br>✅ | UNUSUAL DATASET-METRIC: COCO ↔ BLEU<br>UNUSUAL DATASET-METRIC: COCO ↔ BLEU | DATASET-METRIC ADE20K↔BLEU (tr.4) |
| TC108 | consistency | HPARAM tr.8: 0.0001 → 10 | ❌ | không có phát hiện chứa “10” ở trang 8 | F-SEC-06 |
| TC109 | consistency | HPARAM tr.12: 0.01793 → 10<br>DATASET-METRIC tr.13: accuracy → BLEU | ✅<br>❌ | UNUSUAL HPARAM: learning rate ↔ 10<br>không có phát hiện chứa “BLEU” ở trang 13 | F-FRONT-08 |
| TC110 | consistency | HPARAM tr.10: 32 → 0.5 | ✅ | INCOMPATIBLE HPARAM: batch size ↔ 0.5 |  |
| TC111 | consistency | HPARAM tr.10: 8 → 0.5 | ✅ | INCOMPATIBLE HPARAM: batch size ↔ 0.5 | F-FRONT-08 |
| TC112 | consistency | METRIC-VALUE tr.12: 26.2 → 126.2<br>METRIC-VALUE tr.12: 24.8 → 124.8 | ✅<br>✅ | INCOMPATIBLE METRIC-VALUE: mIoU ↔ 126.2%<br>INCOMPATIBLE METRIC-VALUE: mIoU ↔ 124.8% |  |
| TC113 | consistency | HPARAM tr.9: 0.9 → 1.9 | ✅ | INCOMPATIBLE HPARAM: momentum value ↔ 1.9 |  |
| TC114 | consistency | HPARAM tr.9: 1e-3 → 10 | ✅ | UNUSUAL HPARAM: initial learning rate ↔ 10 |  |
| TC115 | consistency | HPARAM tr.13: 0.001 → 10 | ✅ | UNUSUAL HPARAM: learning rate ↔ 10 |  |
| TC116 | consistency | HPARAM tr.10: 1 → 0.5 | ✅ | INCOMPATIBLE HPARAM: batch size ↔ 0.5 | F-CAP-09, F-CAP-12 |
| TC117 | consistency | HPARAM tr.9: 128 → 0.5<br>DATASET-METRIC tr.12: accuracy → BLEU | ✅<br>✅ | INCOMPATIBLE HPARAM: batch size ↔ 0.5<br>UNUSUAL DATASET-METRIC: ImageNet ↔ BLEU |  |
| TC118 | clean | bài sạch | — |  |  |
| TC119 | clean | bài sạch | — |  | F-FRONT-08 |
| TC120 | clean | bài sạch | — |  | N-SEC-12, F-CAP-06 |
| TC121 | clean | bài sạch | — |  | N-WRITE-01 |
| TC122 | clean | bài sạch | — |  | F-PAGE-06 |
| TC123 | clean | bài sạch | — |  |  |
| TC124 | clean | bài sạch | — |  |  |
| TC125 | clean | bài sạch | — |  | F-CAP-06 |
| TC126 | clean | bài sạch | — |  |  |
| TC127 | clean | bài sạch | — |  | F-CAP-09 |
