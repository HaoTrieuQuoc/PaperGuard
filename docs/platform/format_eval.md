# Check Format: đánh giá trên 80 bài LNCS đã xuất bản (split `test`)

Sinh bởi `scripts/evaluate_format.py` ngày 2026-11-01. Engine: NVIDIA GeForce RTX 3050 4GB Laptop GPU, fp16=True, fast_attention=True.

## Tốc độ

| Chỉ số | Giá trị |
|---|---|
| Số bài · số trang | 80 · 1404 |
| Thời gian trung bình / bài | 2.32 s |
| Thời gian trung bình / trang | 132 ms |
| Đọc PDF / trang | 51 ms |
| LayoutNet v2 / trang | 60 ms |
| Dựng PaperIR / trang | 17 ms |
| Chạy 73 rule / trang | 0.4 ms |
| Thông lượng | 7.5 trang/s |

Điểm tuân thủ trung bình: **94.2** (thấp nhất 54.9, cao nhất 98.8).

## Tỉ lệ rule báo lỗi trên bài đã xuất bản

Cột *báo lỗi* = số bài mà rule có ít nhất một phát hiện. Rule báo lỗi trên nhiều bài đã qua khâu xuất bản cần xem lại: hoặc là sai lệch phổ biến có thật, hoặc là báo sai.

| Rule | Tên | Mức | Đạt | Báo lỗi | Không áp dụng | Phát hiện (lỗi/cảnh báo/gợi ý) |
|---|---|---|---|---|---|---|
| F-PAGE-01 | Khổ trang hợp lệ | warning | 80 | 0 | 0 | 0/0/0 |
| F-PAGE-02 | Khổ trang thống nhất | warning | 80 | 0 | 0 | 0/0/0 |
| F-PAGE-03 | Bố cục một cột | error | 80 | 0 | 0 | 0/0/0 |
| F-PAGE-04 | Chiều rộng vùng chữ 12,2 cm | error | 79 | 1 | 0 | 1/0/0 |
| F-PAGE-05 | Chiều cao vùng chữ 19,3 cm | warning | 77 | 3 | 0 | 0/12/0 |
| F-PAGE-06 | Không tràn lề ngang | warning | 55 | 25 | 0 | 0/24/37 |
| F-PAGE-07 | Số trang trong giới hạn | warning | 0 | 0 | 80 | 0/0/0 |
| F-PAGE-08 | Mọi trang có lớp chữ | error | 80 | 0 | 0 | 0/0/0 |
| N-PAGE-09 | Có dòng đầu trang (running head) | info | 80 | 0 | 0 | 0/0/0 |
| N-PAGE-10 | Không có trang trống | info | 80 | 0 | 0 | 0/0/0 |
| N-PAGE-11 | Không còn dấu nháp, watermark | error | 79 | 1 | 0 | 1/0/0 |
| N-PAGE-14 | Hình/bảng không vượt lề | info | 45 | 34 | 1 | 0/0/81 |
| N-PAGE-15 | PDF không bị khoá | error | 80 | 0 | 0 | 0/0/0 |
| F-FRONT-01 | Có tên bài ở trang 1 | error | 80 | 0 | 0 | 0/0/0 |
| F-FRONT-02 | Tên bài cỡ 14 pt, in đậm | warning | 79 | 1 | 0 | 0/2/0 |
| F-FRONT-03 | Tên bài viết hoa kiểu Title Case | info | 71 | 9 | 0 | 0/9/0 |
| F-FRONT-04 | Có khối tác giả và đơn vị | error | 80 | 0 | 0 | 0/0/0 |
| F-FRONT-05 | Có Abstract, mở đầu bằng “Abstract.” | error | 79 | 1 | 0 | 0/0/1 |
| F-FRONT-06 | Abstract dài 150–250 từ | warning | 52 | 28 | 0 | 0/2/26 |
| F-FRONT-07 | Abstract cỡ chữ 9 pt | warning | 80 | 0 | 0 | 0/0/0 |
| F-FRONT-08 | Có Keywords, mở đầu bằng “Keywords:” | warning | 66 | 14 | 0 | 0/13/1 |
| F-FRONT-09 | Số từ khoá và dấu phân cách | info | 59 | 8 | 13 | 0/0/8 |
| F-FRONT-10 | Thứ tự phần đầu bài | warning | 80 | 0 | 0 | 0/0/0 |
| N-FRONT-11 | Tên bài không quá dài | info | 80 | 0 | 0 | 0/0/0 |
| N-FRONT-13 | Có ORCID tác giả | info | 36 | 44 | 0 | 0/0/44 |
| N-FRONT-15 | Abstract không có công thức, hình | info | 78 | 2 | 0 | 0/0/6 |
| N-FRONT-16 | Có tên bài rút gọn khi tên dài | info | 77 | 3 | 0 | 0/0/3 |
| F-SEC-01 | Có đủ các mục bắt buộc | error | 77 | 3 | 0 | 4/0/0 |
| F-SEC-02 | Thứ tự các mục chuẩn | warning | 80 | 0 | 0 | 0/0/0 |
| F-SEC-03 | Đề mục cấp 1 đánh số liên tục | error | 78 | 0 | 2 | 0/0/0 |
| F-SEC-04 | Đề mục cấp 2 đánh số liên tục trong mục cha | error | 75 | 0 | 5 | 0/0/0 |
| F-SEC-05 | Định dạng số đề mục | warning | 79 | 1 | 0 | 0/10/0 |
| F-SEC-06 | Chỉ References, Acknowledgments, Appendix được không đánh số | warning | 77 | 3 | 0 | 0/12/0 |
| F-SEC-07 | Kiểu chữ đề mục | warning | 79 | 1 | 0 | 0/13/0 |
| F-SEC-08 | Đề mục viết hoa kiểu Title Case | info | 52 | 28 | 0 | 0/0/128 |
| F-SEC-09 | Tối đa 2 cấp đánh số | warning | 80 | 0 | 0 | 0/0/0 |
| F-SEC-10 | Không có đề mục mồ côi cuối trang | warning | 77 | 3 | 0 | 0/3/0 |
| N-SEC-11 | Có mục Related Work | info | 74 | 6 | 0 | 0/0/6 |
| N-SEC-12 | Có mục Conclusion | error | 77 | 3 | 0 | 3/0/0 |
| N-SEC-13 | Acknowledgments đặt trước References | info | 21 | 0 | 59 | 0/0/0 |
| N-SEC-14 | Có Disclosure of Interests | info | 19 | 61 | 0 | 0/0/61 |
| N-SEC-16 | Không có đề mục rỗng | info | 79 | 1 | 0 | 0/0/1 |
| N-SEC-17 | Đề mục không kết thúc bằng dấu chấm | info | 78 | 2 | 0 | 0/0/2 |
| F-CAP-01 | Nhãn caption đúng kiểu LNCS | warning | 75 | 1 | 4 | 0/9/0 |
| F-CAP-02 | Dấu sau số caption | info | 34 | 42 | 4 | 0/0/42 |
| F-CAP-03 | Hình đánh số liên tục | error | 75 | 0 | 5 | 0/0/0 |
| F-CAP-04 | Bảng đánh số liên tục | error | 64 | 2 | 14 | 3/0/0 |
| F-CAP-05 | Caption bảng nằm trên bảng | warning | 60 | 5 | 15 | 0/16/0 |
| F-CAP-06 | Caption hình nằm dưới hình | warning | 68 | 4 | 8 | 0/4/0 |
| F-CAP-07 | Caption cỡ chữ 9 pt | warning | 60 | 16 | 4 | 0/102/0 |
| F-CAP-08 | Nhãn caption in đậm | info | 57 | 11 | 12 | 0/0/11 |
| F-CAP-09 | Mọi hình/bảng được nhắc tới trong bài | warning | 63 | 13 | 4 | 0/21/0 |
| F-CAP-10 | Không nhắc tới hình/bảng không tồn tại | warning | 78 | 2 | 0 | 0/10/0 |
| F-CAP-11 | Hình/bảng đặt sau lần nhắc đầu tiên | info | 72 | 4 | 4 | 0/6/0 |
| F-CAP-12 | Hình/bảng phải có caption | warning | 68 | 8 | 4 | 0/8/0 |
| N-CAP-13 | Chú thích không quá dài | info | 45 | 31 | 4 | 0/0/51 |
| F-EQ-01 | Công thức đánh số liên tục | warning | 51 | 7 | 22 | 0/18/0 |
| F-EQ-02 | Không nhắc tới công thức không tồn tại | warning | 29 | 3 | 48 | 0/4/0 |
| F-TYPO-01 | Thân bài cỡ chữ 10 pt | error | 79 | 1 | 0 | 1/0/0 |
| F-TYPO-02 | Không thu nhỏ chữ thân bài cục bộ | warning | 68 | 12 | 0 | 0/47/0 |
| F-TYPO-03 | Font thân bài thống nhất, có chân | warning | 72 | 8 | 0 | 0/8/0 |
| F-TYPO-04 | Mọi font được nhúng | error | 72 | 8 | 0 | 20/0/0 |
| F-TYPO-05 | Không dùng font Type 3 | info | 43 | 37 | 0 | 0/0/37 |
| F-TYPO-06 | Chữ trong hình/bảng không quá nhỏ | info | 21 | 51 | 8 | 0/0/140 |
| F-REF-01 | Có mục “References” không đánh số | warning | 77 | 3 | 0 | 0/1/2 |
| F-REF-02 | Tài liệu đánh số liên tục từ 1 | error | 76 | 3 | 1 | 12/0/0 |
| F-REF-03 | Kiểu đánh số thống nhất | warning | 77 | 2 | 1 | 0/0/2 |
| F-REF-04 | Mỗi tài liệu có năm xuất bản | warning | 71 | 8 | 1 | 0/18/0 |
| F-REF-05 | Tác giả theo kiểu LNCS “Họ, T.” | info | 71 | 8 | 1 | 0/0/8 |
| F-REF-06 | Không trùng lặp tài liệu | warning | 0 | 0 | 0 | 0/0/0 |
| F-REF-07 | Danh mục cỡ chữ 9 pt | warning | 76 | 3 | 1 | 0/3/0 |
| F-REF-08 | DOI đúng định dạng | info | 0 | 0 | 0 | 0/0/0 |
| N-REF-11 | Trích dẫn dạng số | info | 79 | 1 | 0 | 0/0/1 |

## Ví dụ phát hiện

**F-PAGE-04**
- 978-3-031-26422-1_28: Vùng chữ rộng 88.6 mm, lệch 27.4% so với chuẩn LNCS 122 mm.

**F-PAGE-05**
- 978-3-031-26422-1_28: Trang 1: nội dung cao 243 mm, vượt vùng chữ LNCS 193 mm.
- 978-3-031-26422-1_28: Trang 2: nội dung cao 244 mm, vượt vùng chữ LNCS 193 mm.
- 978-3-031-26422-1_28: Trang 3: nội dung cao 244 mm, vượt vùng chữ LNCS 193 mm.

**F-PAGE-06**
- 978-3-031-26390-3_27: Trang 8: khối body_text tràn lề phải 15.9 pt.
- 978-3-031-26390-3_30: Trang 9: khối body_text tràn lề phải 7.3 pt (dòng tràn nhẹ, overfull hbox).
- 978-3-031-26390-3_40: Trang 4: khối section_heading tràn lề trái 6.2 pt (dòng tràn nhẹ, overfull hbox).

**N-PAGE-11**
- 978-3-031-26422-1_28: Trang 1: còn dấu arXiv “arXiv:2306.14857v2 [cs.CY]”.

**N-PAGE-14**
- 978-3-031-26390-3_37: Trang 10: bảng rộng quá vùng chữ 62 pt.
- 978-3-031-26390-3_37: Trang 11: bảng rộng quá vùng chữ 12 pt.
- 978-3-031-26409-2_27: Trang 3: hình rộng quá vùng chữ 77 pt.

**F-FRONT-02**
- 978-3-031-26422-1_28: Tên bài cỡ 23.9 pt, chuẩn LNCS là 14 pt.
- 978-3-031-26422-1_28: Tên bài không in đậm.

**F-FRONT-03**
- 978-3-031-43412-9_23: Tên bài có 1 từ chưa viết hoa chữ cái đầu: using.
- 978-3-031-43418-1_25: Tên bài có 1 từ chưa viết hoa chữ cái đầu: models.
- 978-3-031-43427-3_12: Tên bài có 1 từ chưa viết hoa chữ cái đầu: performance.

**F-FRONT-05**
- 978-3-031-26422-1_28: Abstract mở đầu bằng “Abstract —”, LNCS dùng “Abstract.” (chữ A hoa, dấu chấm).

**F-FRONT-06**
- 978-3-031-04083-2_6: Abstract có 60 từ, ngoài khoảng 150–250 từ của LNCS.
- 978-3-031-26390-3_37: Abstract có 124 từ, ngoài khoảng 150–250 từ của LNCS.
- 978-3-031-43412-9_32: Abstract có 146 từ, ngoài khoảng 150–250 từ của LNCS.

**F-FRONT-08**
- 978-3-031-04083-2_6: Không tìm thấy danh sách Keywords sau Abstract.
- 978-3-031-26409-2_27: Không tìm thấy danh sách Keywords sau Abstract.
- 978-3-031-26422-1_28: Không tìm thấy danh sách Keywords sau Abstract.

**F-FRONT-09**
- 978-3-031-43424-2_7: Có 2 từ khoá, khuyến nghị 3–6.
- 978-3-031-72652-1_8: Có 2 từ khoá, khuyến nghị 3–6.
- 978-3-031-72661-3_18: Có 2 từ khoá, khuyến nghị 3–6.

**N-FRONT-13**
- 978-3-031-04083-2_6: Không thấy ORCID của tác giả nào.
- 978-3-031-26390-3_27: Không thấy ORCID của tác giả nào.
- 978-3-031-26390-3_30: Không thấy ORCID của tác giả nào.

**N-FRONT-15**
- 978-3-031-72624-8_4: Abstract chứa hình.
- 978-3-031-72624-8_4: Abstract chứa hình.
- 978-3-031-72624-8_4: Abstract chứa hình.

**N-FRONT-16**
- 978-3-031-26422-1_28: Tên bài dài 95 ký tự nhưng dòng đầu trang lẻ in nguyên tên.
- 978-3-031-43421-1_22: Tên bài dài 76 ký tự nhưng dòng đầu trang lẻ in nguyên tên.
- 978-3-032-11108-1_5: Tên bài dài 88 ký tự nhưng dòng đầu trang lẻ in nguyên tên.

**F-SEC-01**
- 978-3-031-26422-1_28: Thiếu mục “Introduction”.
- 978-3-031-26422-1_28: Thiếu mục “References”.
- 978-3-032-11108-1_3: Thiếu mục “Introduction”.

**F-SEC-05**
- 978-3-031-26422-1_28: Đề mục “A. Epidemic Forecasting Models” có dấu chấm sau số.
- 978-3-031-26422-1_28: Đề mục “B. SIR Model and Metapopulation SIR Model” có dấu chấm sau số.
- 978-3-031-26422-1_28: Đề mục “A. Metapopulation SIR Module” có dấu chấm sau số.

**F-SEC-06**
- 978-3-031-26422-1_28: Mục “III. P ROBLEM F ORMULATION” không được đánh số.
- 978-3-031-26422-1_28: Mục “IV. M ETHODOLOGY” không được đánh số.
- 978-3-031-26422-1_28: Mục “VI. E XPERIMENTS” không được đánh số.

**F-SEC-07**
- 978-3-031-26422-1_28: Đề mục cấp 1 “A. Epidemic Forecasting Models” cỡ 10.0 pt.
- 978-3-031-26422-1_28: Đề mục cấp 1 “B. SIR Model and Metapopulation SIR Model” cỡ 10.0 pt.
- 978-3-031-26422-1_28: Đề mục cấp 1 “A. Metapopulation SIR Module” cỡ 10.0 pt.

**F-SEC-08**
- 978-3-031-26390-3_37: “2.1 Mitigating intrinsic biases”: chưa viết hoa intrinsic, biases.
- 978-3-031-26390-3_37: “2.2 Knowledge distillation”: chưa viết hoa distillation.
- 978-3-031-26390-3_37: “3.2 Obtaining probabilistic rules”: chưa viết hoa probabilistic, rules.

**F-SEC-10**
- 978-3-031-70352-2_23: Đề mục “4.5 Ablation Experiments” nằm cuối trang 14, nội dung sang trang sau.
- 978-3-031-72661-3_9: Đề mục “2 Related Work” nằm cuối trang 3, nội dung sang trang sau.
- 978-3-031-98668-0_9: Đề mục “2 2 3” nằm cuối trang 8, nội dung sang trang sau.

**N-SEC-11**
- 978-3-031-26422-1_28: Không thấy mục Related Work hoặc Background.
- 978-3-031-43421-1_22: Không thấy mục Related Work hoặc Background.
- 978-3-031-44900-0_7: Không thấy mục Related Work hoặc Background.

**N-SEC-12**
- 978-3-031-26422-1_28: Thiếu mục kết luận (Conclusion).
- 978-3-031-65627-9_21: Thiếu mục kết luận (Conclusion).
- 978-3-032-11108-1_36: Thiếu mục kết luận (Conclusion).

**N-SEC-14**
- 978-3-031-04083-2_6: Không thấy đoạn “Disclosure of Interests”.
- 978-3-031-26390-3_27: Không thấy đoạn “Disclosure of Interests”.
- 978-3-031-26390-3_30: Không thấy đoạn “Disclosure of Interests”.

**N-SEC-16**
- 978-3-031-98668-0_9: Đề mục “45” không có nội dung, ngay sau là “7.2 Results”.

**N-SEC-17**
- 978-3-031-70341-6_17: Đề mục “4.5 Comparison with State-of-the-art Method.” kết thúc bằng dấu chấm.
- 978-3-031-73235-5_25: Đề mục “5.2 Comparison with other contrastive masked autoencoders.” kết thúc bằng dấu chấm.

**F-CAP-01**
- 978-3-031-72933-1_15: Caption “Tab. 1: State of the art on Pascal VOC . The mIoU ” dùng nhãn “Tab.”.
- 978-3-031-72933-1_15: Caption “Tab. 2: Class-Wise IoU on Pascal VOC with 92 Label” dùng nhãn “Tab.”.
- 978-3-031-72933-1_15: Caption “Tab. 3: Comparison with state-of-the-art methods o” dùng nhãn “Tab.”.

**F-CAP-02**
- 978-3-031-26390-3_27: 5 caption dùng dấu “:” sau số (ví dụ “Table 2: Micro- F 1 -Scores for PPI.”).
- 978-3-031-26409-2_27: 13 caption dùng dấu “:” sau số (ví dụ “Fig. 1: Comparing AP for small objects (”).
- 978-3-031-26419-1_9: 5 caption dùng dấu “:” sau số (ví dụ “Fig. 1: The evaluation of an integrator ”).

**F-CAP-04**
- 978-3-031-72640-8_3: Sau bảng 1 là bảng 3: thiếu bảng 2.
- 978-3-031-72640-8_3: Bảng 2 đứng sau bảng 3: số thứ tự phải tăng dần.
- 978-3-031-73254-6_14: Bảng đầu tiên mang số 2, đáng lẽ bắt đầu từ 1.

**F-CAP-05**
- 978-3-031-43415-0_37: Caption “Table 1: Statistics of the text retrieval datasets” nằm dưới bảng (LNCS: caption bảng ở trên).
- 978-3-031-43415-0_37: Caption “Table 2: Results on three web search datasets. The” nằm dưới bảng (LNCS: caption bảng ở trên).
- 978-3-031-43415-0_37: Caption “Table 4: Zero-shot dense retrieval nDCG@10 perform” nằm dưới bảng (LNCS: caption bảng ở trên).

**F-CAP-06**
- 978-3-031-26422-1_28: Caption “Fig. 8. Spatial distribution of daily confirmed ca” nằm trên hình (LNCS: caption hình ở dưới).
- 978-3-031-43412-9_32: Caption “Fig. 2. ROC AUC scores (higher better) of 20 000 C” nằm trên hình (LNCS: caption hình ở dưới).
- 978-3-031-65627-9_21: Caption “Fig. 1. Linear benchmarks.” nằm trên hình (LNCS: caption hình ở dưới).

**F-CAP-07**
- 978-3-031-26390-3_27: Caption “Table 2: Micro- F 1 -Scores for PPI.” cỡ 10.0 pt.
- 978-3-031-26390-3_27: Caption “Table 1: Properties of datasets used for evaluatio” cỡ 10.0 pt.
- 978-3-031-26390-3_27: Caption “Table 3: Time and epochs needed until PPRGNN surpa” cỡ 10.0 pt.

**F-CAP-08**
- 978-3-031-26390-3_27: 5 caption có nhãn không in đậm (ví dụ “Table 2: Micro- F 1 -Scores for PPI.”).
- 978-3-031-26409-2_27: 13 caption có nhãn không in đậm (ví dụ “Fig. 1: Comparing AP for small objects (”).
- 978-3-031-26419-1_9: 5 caption có nhãn không in đậm (ví dụ “Fig. 1: The evaluation of an integrator ”).

**F-CAP-09**
- 978-3-031-26390-3_27: Bảng 3 không được nhắc tới trong thân bài.
- 978-3-031-26390-3_27: Bảng 4 không được nhắc tới trong thân bài.
- 978-3-031-26412-2_4: Hình 5 không được nhắc tới trong thân bài.

**F-CAP-10**
- 978-3-031-26390-3_27: Văn bản nhắc tới “Figure 3” nhưng không có hình 3.
- 978-3-031-73235-5_21: Văn bản nhắc tới “Tab. 6” nhưng không có bảng 6.
- 978-3-031-73235-5_21: Văn bản nhắc tới “Tab. 10” nhưng không có bảng 10.

**F-CAP-11**
- 978-3-031-26419-1_9: Hình 2 ở trang 11 nhưng được nhắc lần đầu ở trang 13.
- 978-3-031-26419-1_9: Bảng 1 ở trang 12 nhưng được nhắc lần đầu ở trang 14.
- 978-3-031-43424-2_21: Hình 1 ở trang 2 nhưng được nhắc lần đầu ở trang 4.

**F-CAP-12**
- 978-3-031-26409-2_3: Trang 6: vùng bảng chiếm 15% trang không có caption gần đó.
- 978-3-031-26422-1_28: Trang 9: vùng bảng chiếm 7% trang không có caption gần đó.
- 978-3-031-43427-3_12: Trang 6: vùng bảng chiếm 14% trang không có caption gần đó.

**N-CAP-13**
- 978-3-031-04083-2_6: Caption hình 5 dài 86 từ.
- 978-3-031-04083-2_6: Caption hình 6 dài 104 từ.
- 978-3-031-26390-3_37: Caption bảng 1 dài 97 từ.

**F-EQ-01**
- 978-3-031-26419-1_9: Công thức (4) bị đánh số trùng.
- 978-3-031-26422-1_28: Sau công thức (2) là công thức (5): thiếu công thức (3)–(4).
- 978-3-031-26422-1_28: Sau công thức (7) là công thức (11): thiếu công thức (8), (10).

**F-EQ-02**
- 978-3-031-26422-1_28: Văn bản nhắc tới “Eq. 9)” nhưng không thấy công thức (9).
- 978-3-031-26422-1_28: Văn bản nhắc tới “Eq. 16” nhưng không thấy công thức (16).
- 978-3-031-72633-0_21: Văn bản nhắc tới “Eq. (6)” nhưng không thấy công thức (6).

**F-TYPO-01**
- 978-3-031-98668-0_6: Thân bài cỡ 9.0 pt, chuẩn LNCS là 10 pt.

**F-TYPO-02**
- 978-3-031-43412-9_41: Trang 9: đoạn thân bài cỡ 9.0 pt (thân bài chung 10.0 pt).
- 978-3-031-43412-9_41: Trang 10: đoạn thân bài cỡ 9.0 pt (thân bài chung 10.0 pt).
- 978-3-031-43412-9_41: Trang 10: đoạn thân bài cỡ 9.0 pt (thân bài chung 10.0 pt).

**F-TYPO-03**
- 978-3-031-65627-9_21: Thân bài dùng nhiều họ font: SFRM, CMR, SFTI, SFBX, CMBX.
- 978-3-031-65633-0_7: Thân bài dùng nhiều họ font: SFRM, SFTI, CMR, CMTI, SFBX.
- 978-3-031-65633-0_9: Thân bài dùng nhiều họ font: SFRM, SFTI, CMR, SFBX, CMSS.

**F-TYPO-04**
- 978-3-031-26422-1_28: Font “Times-Roman” (Type1) không được nhúng.
- 978-3-031-43412-9_41: Font “Helvetica” (Type1) không được nhúng.
- 978-3-031-43412-9_41: Font “Helvetica-Bold” (Type1) không được nhúng.

**F-TYPO-05**
- 978-3-031-26390-3_27: 3 font Type 3 (trang 1, 13, 13), thường do hình chèn từ matplotlib/PS cũ.
- 978-3-031-26390-3_30: 1 font Type 3 (trang 1), thường do hình chèn từ matplotlib/PS cũ.
- 978-3-031-26390-3_37: 2 font Type 3 (trang 1, 3, 5), thường do hình chèn từ matplotlib/PS cũ.

**F-TYPO-06**
- 978-3-031-04083-2_6: Trang 18: chữ trong hình/bảng nhỏ hơn 6 pt (nhỏ nhất 5.4 pt).
- 978-3-031-26390-3_27: Trang 13: chữ trong hình/bảng nhỏ hơn 6 pt (nhỏ nhất 5.7 pt).
- 978-3-031-26390-3_30: Trang 3: chữ trong hình/bảng nhỏ hơn 6 pt (nhỏ nhất 4.6 pt).

**F-REF-01**
- 978-3-031-26422-1_28: Không tìm thấy đề mục References.
- 978-3-031-43412-9_41: Đề mục là “Bibliography”, LNCS dùng “References”.
- 978-3-032-32589-1_21: Đề mục là “Reference”, LNCS dùng “References”.

**F-REF-02**
- 978-3-031-26422-1_28: Tài liệu đầu tiên mang số 14, đáng lẽ bắt đầu từ 1.
- 978-3-031-26422-1_28: Tài liệu 1 đứng sau tài liệu 30: số thứ tự phải tăng dần.
- 978-3-031-26422-1_28: Tài liệu 2 đứng sau tài liệu 30: số thứ tự phải tăng dần.

**F-REF-03**
- 978-3-031-26390-3_37: Danh mục đánh số kiểu “[n]”, template yêu cầu “n.”.
- 978-3-031-26422-1_28: Danh mục đánh số kiểu “[n]”, template yêu cầu “n.”.

**F-REF-04**
- 978-3-031-26409-2_27: Tài liệu “Krizhevsky, A., Nair, V., Hinton, G.: Cifar-10 (canadian institute for” không có năm xuất bản.
- 978-3-031-43412-9_9: Tài liệu “Kurakin, A., Goodfellow, I.J., Bengio, S.: Adversarial machine learnin” không có năm xuất bản.
- 978-3-031-70378-2_11: Tài liệu “Li, W., Bao, R., Harimoto, K., Chen, D., Xu, J., Su, Q.: Modeling the ” không có năm xuất bản.

**F-REF-05**
- 978-3-031-26390-3_40: 27 mục không theo kiểu tác giả “Họ, T.” (ví dụ “Ortega D, Vu N T. 2017. Neural-based Context Representation ”).
- 978-3-031-26422-1_28: 30 mục không theo kiểu tác giả “Họ, T.” (ví dụ “J. Dehning, J. Zierenberg, F. P. Spitzner, M. Wibral, J. P. ”).
- 978-3-031-44900-0_7: 3 mục không theo kiểu tác giả “Họ, T.” (ví dụ “Arbeitskreis Bildungsstandards SII: Bildungsstandards Inform”).

**F-REF-07**
- 978-3-031-26390-3_37: Danh mục tài liệu cỡ 10.0 pt.
- 978-3-031-26419-1_9: Danh mục tài liệu cỡ 10.0 pt.
- 978-3-031-26422-1_28: Danh mục tài liệu cỡ 8.0 pt.

**N-REF-11**
- 978-3-031-43412-9_41: Bài trích dẫn kiểu tác giả–năm (ví dụ “(Govaert and Nadif, 2010)”) thay vì số [n].
