# Kết quả kiểm thử end-to-end trên 40 PDF test

Sinh bởi `platform/backend/scripts/run_testset.py`. Mỗi PDF chạy qua đúng pipeline của app (đọc PDF → PGLayoutNet → PaperIR → Format, chế độ tiêu chuẩn → References offline). Ground truth: `docs/project/PaperGuard_40_Test_Cases.md`.

**39/40** lỗi mong đợi (Format + References) được phát hiện đúng khu vực và đúng trang. Lỗi Consistency (case 31) chưa tính vì module chưa có.

| Case | File | Lỗi mong đợi | Kết quả | Chi tiết | Lỗi bắt buộc khác (có thể báo nhầm) |
|---|---|---|---|---|---|
| 00 | `00_clean_control.pdf` | đối chứng | ✅ |  |  |
| 01 | `01_only_table_2.pdf` | `F-CAP-04` (Cần sửa) | ✅ | Cần sửa, trang [2]: Bảng đầu tiên mang số 2, đáng lẽ bắt đầu từ 1. |  |
| 02 | `02_fig_1_then_3.pdf` | `F-CAP-03` (Cần sửa) | ✅ | Cần sửa, trang [2]: Sau hình 1 là hình 3: thiếu hình 2. |  |
| 03 | `03_duplicate_table_1.pdf` | `F-CAP-04` (Cần sửa) | ✅ | Cần sửa, trang [2]: Bảng 1 bị đánh số trùng. |  |
| 04 | `04_duplicate_fig_1.pdf` | `F-CAP-03` (Cần sửa) | ✅ | Cần sửa, trang [1, 2]: Hình 1 bị đánh số trùng (trang 1 và 2). |  |
| 05 | `05_table_without_caption.pdf` | `F-CAP-12` (Cần sửa) | ✅ | Cần sửa, trang [2]: Trang 2: vùng bảng chiếm 4% trang không có caption gần đó. |  |
| 06 | `06_figure_without_caption.pdf` | `F-CAP-12` (Cần sửa) | ✅ | Cần sửa, trang [1]: Trang 1: vùng hình chiếm 5% trang không có caption gần đó. |  |
| 07 | `07_table_caption_below.pdf` | `F-CAP-05` (Gợi ý thêm) | ✅ | Gợi ý thêm, trang [2]: Caption “Table 1. Evaluation results on the NovaText-1200 b” nằm dưới bảng (LNCS: caption bảng ở trên). |  |
| 08 | `08_figure_caption_above.pdf` | `F-CAP-06` (Gợi ý thêm) | ✅ | Gợi ý thêm, trang [1]: Caption “Fig. 1. Processing stages in the synthetic evaluat” nằm trên hình (LNCS: caption hình ở dưới). |  |
| 09 | `09_nonexistent_fig_reference.pdf` | `F-CAP-10` (Cần sửa) | ✅ | Cần sửa, trang [2]: Văn bản nhắc tới “Fig. 7” nhưng không có hình 7. |  |
| 10 | `10_unmentioned_figure.pdf` | `F-CAP-09` (Gợi ý thêm) | ✅ | Gợi ý thêm, trang [2]: Hình 2 không được nhắc tới trong thân bài. |  |
| 11 | `11_figure_before_first_mention.pdf` | `F-CAP-11` (Cần sửa) | ❌ | sai khu vực (mong đợi Cần sửa): Gợi ý thêm, trang [1]: Hình 1 ở trang 1 nhưng được nhắc lần đầu ở trang 2. Nếu đây không phải hình minh hoạ đầu bài, nên đặt hình sau đoạn nhắc tới nó. |  |
| 12 | `12_nonstandard_caption_labels.pdf` | `F-CAP-01` (Gợi ý thêm) | ✅ | Gợi ý thêm, trang [1, 2]: Caption “Figure 1: Processing stages in the synthetic evalu” dùng nhãn “Figure”. |  |
| 13 | `13_section_number_gap.pdf` | `F-SEC-03` (Cần sửa) | ✅ | Cần sửa, trang [2]: Sau mục 3 là mục 5: thiếu mục 4. |  |
| 14 | `14_subsection_number_gap.pdf` | `F-SEC-04` (Cần sửa) | ✅ | Cần sửa, trang [1]: Sau mục con 3.1 là mục con 3.3: thiếu mục con 3.2. |  |
| 15 | `15_no_conclusion.pdf` | `N-SEC-12` (Cần sửa) | ✅ | Cần sửa, trang [3]: Thiếu mục kết luận (Conclusion). |  |
| 16 | `16_no_abstract.pdf` | `F-FRONT-05` (Cần sửa) | ✅ | Cần sửa, trang [1]: Không tìm thấy phần Abstract ở trang 1–2. |  |
| 17 | `17_no_author_block.pdf` | `F-FRONT-04` (Cần sửa) | ✅ | Cần sửa, trang [1]: Không tìm thấy khối tác giả/đơn vị ở trang 1. |  |
| 18 | `18_reference_number_gap.pdf` | `F-REF-02` (Cần sửa) | ✅ | Cần sửa, trang [3]: Tài liệu đầu tiên mang số 2, đáng lẽ bắt đầu từ 1. |  |
| 19 | `19_mixed_reference_numbering.pdf` | `F-REF-03` (Cần sửa) | ✅ | Cần sửa, trang [3]: Danh mục dùng lẫn kiểu số n. và [n]. |  |
| 20 | `20_duplicate_reference_entry.pdf` | `F-REF-06` (References) | ✅ | tài liệu bị gắn cờ: [1, 4] |  |
| 21 | `21_invalid_doi_format.pdf` | `F-REF-08` (References) | ✅ | tài liệu bị gắn cờ: [2] |  |
| 22 | `22_citation_without_reference.pdf` | `N-REF-10` (References) | ✅ | trích dẫn không có trong danh mục: [{'label': '[9]', 'page': 1, 'bbox': [124.0, 408.59, 419.44, 421.4], 'text': 'An additional comparison supposedly demonstrated this property [9], but the', 'missing': [9]}] |  |
| 23 | `23_reference_never_cited.pdf` | `N-REF-09` (References) | ✅ | không được trích dẫn: [4] |  |
| 24 | `24_draft_watermark.pdf` | `N-PAGE-11` (Cần sửa) | ✅ | Cần sửa, trang [1]: Trang 1: còn dấu bản nháp “DRAFT”. |  |
| 25 | `25_two_column_reject.pdf` | `F-PAGE-03` (Từ chối cả bài) | ✅ | Bài dàn trang 3/3 trang thành hai cột (kiểu IEEE/ACM), không phải mẫu Springer LNCS một cột. |  |
| 26 | `26_invalid_page_size.pdf` | `F-PAGE-01` (Cần sửa) | ✅ | Cần sửa, trang [1, 2, 3, 4]: Trang 1 có khổ 500 × 700 pt (176 × 247 mm), không phải khổ LNCS. |  |
| 27 | `27_mixed_page_sizes.pdf` | `F-PAGE-02` (Cần sửa) | ✅ | Cần sửa, trang [2]: Trang 2 có khổ 612 × 792 pt, khác khổ chính 595 × 842 pt. |  |
| 28 | `28_missing_keywords.pdf` | `F-FRONT-08` (Gợi ý thêm) | ✅ | Gợi ý thêm, trang [1]: Không tìm thấy danh sách Keywords sau Abstract. |  |
| 29 | `29_formula_number_gap.pdf` | `F-EQ-01` (Gợi ý thêm) | ✅ | Gợi ý thêm, trang [2]: Sau công thức (1) là công thức (3): thiếu công thức (2). |  |
| 30 | `30_multiple_independent_errors.pdf` | `F-CAP-04` (Cần sửa)<br>`F-SEC-03` (Cần sửa)<br>`F-REF-02` (Cần sửa) | ✅<br>✅<br>✅ | Cần sửa, trang [2]: Bảng đầu tiên mang số 2, đáng lẽ bắt đầu từ 1.<br>Cần sửa, trang [2]: Sau mục 3 là mục 5: thiếu mục 4.<br>Cần sửa, trang [3]: Tài liệu đầu tiên mang số 2, đáng lẽ bắt đầu từ 1. |  |
| 31 | `31_same_context_metric_conflict.pdf` | `CONSISTENCY-F1-MISMATCH` (Consistency) | — | chưa có module Consistency |  |
| 32 | `32_different_model_metrics_control.pdf` | đối chứng | ✅ |  |  |
| 33 | `33_missing_title.pdf` | `F-FRONT-01` (Cần sửa) | ✅ | Cần sửa, trang [1]: Không tìm thấy tên bài ở trang 1. |  |
| 34 | `34_lowercase_title.pdf` | `F-FRONT-03` (Cần sửa) | ✅ | Cần sửa, trang [1]: Tên bài có 4 từ chưa viết hoa chữ cái đầu: screening, synthetic, research, documents. |  |
| 35 | `35_numbered_references_heading.pdf` | `F-REF-01` (Cần sửa) | ✅ | Cần sửa, trang [3]: Đề mục “6 References” được đánh số. |  |
| 36 | `36_no_references_section.pdf` | `F-REF-01` (Cần sửa)<br>`F-SEC-01` (Cần sửa) | ✅<br>✅ | Cần sửa, trang [3]: Bài không có mục References và danh mục tài liệu tham khảo.<br>Cần sửa, trang [3]: Thiếu mục “References”. |  |
| 37 | `37_blank_middle_page.pdf` | `N-PAGE-10` (Gợi ý thêm) | ✅ | Gợi ý thêm, trang [2]: Trang 2 là trang trống. |  |
| 38 | `38_rasterized_page_no_text_layer.pdf` | `F-PAGE-08` (Gợi ý thêm) | ✅ | Gợi ý thêm, trang [2]: Trang 2 chỉ có ảnh, không có lớp chữ (ảnh scan hoặc trang chụp). |  |
| 39 | `39_ghost_equation_8.pdf` | `F-EQ-02` (Gợi ý thêm) | ✅ | Gợi ý thêm, trang [2]: Văn bản nhắc tới “Eq. (8)” nhưng không thấy công thức (8). |  |
