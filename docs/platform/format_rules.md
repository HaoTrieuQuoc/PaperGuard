# Danh sách rule module Format (mẫu Springer LNCS)

Cập nhật ngày 08/11/2026. Danh sách lấy trực tiếp từ engine
([springer_lncs.yaml](../../platform/backend/configs/templates/springer_lncs.yaml)). Cách cấu hình từng rule:
[format_rule_engine.md](format_rule_engine.md). Bản có tìm kiếm và hướng dẫn sửa: [rubric_format.html](rubric_format.html).

## Các mức

| Mức | Nghĩa | Số rule |
|---|---|---|
| **Bắt buộc** | Lỗi hiện ở "Cần sửa". F-PAGE-03 (bài hai cột) còn làm cả bài bị tính là sai mẫu | 25 |
| **Gợi ý** | Hiện ở "Gợi ý thêm", không tính là lỗi bắt buộc | 33 |
| **Module References** | Kiểm tra ở tab References, Format không báo lại | 2 |
| **Tắt** | Không chạy ở chế độ tiêu chuẩn (chế độ nghiêm ngặt vẫn chạy) | 18 |
| **Tổng** | | **78** |

🆕 rule mới thêm lần này · 🔁 rule đổi mức lần này.

Cột cuối là số bài **đã xuất bản** (bài thật của Springer, coi như đã đúng định dạng) mà rule vẫn báo, trên số bài rule
áp dụng được. Số càng cao thì rule càng dễ báo nhầm, hoặc lỗi đó phổ biến ngay cả trong bài đã in. Nguồn:
[format_eval.md](format_eval.md), chạy ở chế độ nghiêm ngặt trên 80 bài test.

## 1. Toàn bộ rule

| Mã | Rule | Mức | Kiểm tra gì | Bài đã xuất bản bị báo |
|---|---|---|---|---|
| **Trang & bố cục** | | | | |
| `F-PAGE-01` | Khổ trang hợp lệ | Bắt buộc | Trang phải là A4, Letter (bản nộp từ llncs.cls) hoặc khổ in Springer 155 × 235 mm (bản đã xuất bản). | 0/79 |
| `F-PAGE-02` | Khổ trang thống nhất | Bắt buộc | Mọi trang trong bài phải cùng một khổ giấy. | 0/79 |
| `F-PAGE-03` | Bố cục một cột | Bắt buộc · loại bài | LNCS dàn trang một cột; hai khối thân bài nằm cạnh nhau theo chiều ngang là dấu hiệu bố cục hai cột. | 1/80 |
| `F-PAGE-04` | Chiều rộng vùng chữ 12,2 cm | Tắt | Dòng thân bài đầy đủ phải rộng 122 mm (≈ 345,8 pt); lệch nhiều là dấu hiệu sửa lề hoặc không dùng llncs.cls. | 0/79 |
| `F-PAGE-05` | Chiều cao vùng chữ 19,3 cm | Tắt | Nội dung mỗi trang (không tính header chạy và số trang) không được cao quá 193 mm (≈ 547 pt). | 2/79 |
| `F-PAGE-06` | Không tràn lề ngang | Gợi ý | Dòng chữ, công thức, caption không được vượt ra ngoài vùng chữ (overfull hbox). | 24/79 |
| `F-PAGE-07` | Số trang trong giới hạn | Tắt | Số trang (không tính tài liệu tham khảo nếu cấu hình) không vượt giới hạn của hội nghị. | — |
| `F-PAGE-08` | Mọi trang có lớp chữ | Gợi ý | Trang không có lớp chữ (ảnh scan) không thể kiểm tra và không đạt yêu cầu PDF của Springer. | 0/79 |
| `N-PAGE-09` | Có dòng đầu trang (running head) | Gợi ý | Từ trang 2, mỗi trang có dòng đầu trang của llncs.cls: số trang kèm tên tác giả (trang chẵn) hoặc tên bài (trang lẻ). | 0/79 |
| `N-PAGE-10` | Không có trang trống | Gợi ý | Không có trang trắng (không chữ, không hình) giữa hoặc cuối bài. | 0/79 |
| `N-PAGE-11` | Không còn dấu nháp, watermark | Bắt buộc | Bản nộp không được còn chữ đóng dấu như DRAFT, Confidential, Under review, Preprint hay dấu arXiv ở lề trang. | 0/79 |
| `N-PAGE-14` | Hình/bảng không vượt lề | Gợi ý | Hình và bảng phải nằm gọn trong vùng chữ 12,2 cm (thu nhỏ hoặc xoay ngang nếu quá rộng). | 34/78 |
| `N-PAGE-15` | PDF không bị khoá | Bắt buộc | File PDF không có mật khẩu và không chặn in, sao chép chữ: Springer cần mở và xử lý được file. | 0/79 |
| **Phần đầu bài** | | | | |
| `F-FRONT-01` | Có tên bài ở trang 1 | Bắt buộc | Trang đầu phải có tên bài (\title). | 0/79 |
| `F-FRONT-02` | Tên bài cỡ 14 pt, in đậm | Gợi ý | Tên bài LNCS là 14 pt đậm (\LARGE\bfseries của llncs.cls). | 0/79 |
| `F-FRONT-03` | Tên bài viết hoa kiểu Title Case | Bắt buộc | LNCS: viết hoa chữ cái đầu mọi từ trong tên bài, trừ mạo từ, giới từ, liên từ ngắn. | 9/79 |
| `F-FRONT-04` | Có khối tác giả và đơn vị | Bắt buộc | Ngay dưới tên bài phải có tên tác giả và đơn vị (\author, \institute). | 0/79 |
| `F-FRONT-05` | Có Abstract, mở đầu bằng “Abstract.” | Bắt buộc | Tóm tắt bắt buộc, mở đầu bằng chữ “Abstract.” in đậm (môi trường abstract của llncs.cls). | 0/79 |
| `F-FRONT-06` | Abstract dài 150–250 từ | Tắt | LNCS: tóm tắt nên dài 150–250 từ. | 28/79 |
| `F-FRONT-07` | Abstract cỡ chữ 9 pt | Tắt | Tóm tắt LNCS in cỡ \small = 9 pt. | 0/79 |
| `F-FRONT-08` | Có Keywords, mở đầu bằng “Keywords:” | Gợi ý | Sau Abstract là danh sách từ khoá (\keywords) mở đầu bằng “Keywords:”. | 13/79 |
| `F-FRONT-09` | Số từ khoá và dấu phân cách | Tắt | LNCS: 3–5 từ khoá (khuyến nghị), phân cách bằng dấu “·” (\and trong \keywords). | 8/67 |
| `F-FRONT-10` | Thứ tự phần đầu bài | Gợi ý | Thứ tự đúng: Tên bài → Tác giả → Abstract → Keywords → mục 1. | 0/79 |
| `N-FRONT-11` | Tên bài không quá dài | Gợi ý | Tên bài nên ngắn gọn, không quá ~20 từ, để dễ đọc, dễ trích dẫn và vừa dòng đầu trang. | 0/79 |
| `N-FRONT-13` | Có ORCID tác giả | Tắt | Springer khuyến khích ghi ORCID của tác giả (\orcidID{…}), hiện thành biểu tượng hoặc mã 0000-0000-0000-0000. | 43/79 |
| `N-FRONT-15` | Abstract không có công thức, hình | Gợi ý | Abstract là đoạn văn thuần: không có công thức hiển thị, hình hay bảng, hạn chế ký hiệu toán. | 2/79 |
| `N-FRONT-16` | Có tên bài rút gọn khi tên dài | Gợi ý | Tên bài dài phải có bản rút gọn (	itlerunning) cho dòng đầu trang lẻ, nếu không dòng đầu trang sẽ tràn. | 2/79 |
| `N-FRONT-20` 🆕 | Tên tác giả không có tiền tố thứ tự | Bắt buộc | Tên tác giả không mang tiền tố “1st”, “2nd”, “3rd”… (dấu vết của mẫu IEEE). Thứ tự tác giả là thứ tự ghi tên. | 0/79 |
| `N-FRONT-21` 🆕 | Có email liên hệ | Gợi ý | Khối tác giả có email của ít nhất tác giả liên hệ (\email trong \institute). | 12/79 |
| `N-FRONT-22` 🆕 | Đơn vị không chỉ là chữ viết tắt | Gợi ý | Tên đơn vị (\institute) phải viết đầy đủ; chữ viết tắt như “AVR3” không cho biết đơn vị là gì. | 0/79 |
| **Đề mục** | | | | |
| `F-SEC-01` | Có đủ các mục bắt buộc | Bắt buộc | Bài phải có các mục bắt buộc của template (mặc định: Introduction, Conclusion, References). | 2/79 |
| `F-SEC-02` | Thứ tự các mục chuẩn | Bắt buộc | Introduction là mục đánh số đầu tiên; Conclusion là mục nội dung cuối; References sau mọi mục nội dung. | 0/79 |
| `F-SEC-03` | Đề mục cấp 1 đánh số liên tục | Bắt buộc | Các mục cấp 1 đánh số 1, 2, 3, … theo thứ tự từ trên xuống: sau mục 2 là mục 3, không nhảy số, không trùng. | 0/78 |
| `F-SEC-04` | Đề mục cấp 2 đánh số liên tục trong mục cha | Bắt buộc | Trong mỗi mục, các mục con đánh số x.1, x.2, x.3, … theo thứ tự từ trên xuống và mang đúng số của mục cha. | 0/75 |
| `F-SEC-05` | Định dạng số đề mục | Tắt | LNCS in số đề mục không có dấu chấm cuối: “1 Introduction”, “2.1 Data” (không phải “1. Introduction”). | 0/79 |
| `F-SEC-06` | Chỉ References, Acknowledgments, Appendix được không đánh số | Bắt buộc | Mọi mục nội dung khác phải đánh số; mục không số chỉ dành cho References, Acknowledgments, Disclosure of Interests và Appendix. | 2/79 |
| `F-SEC-07` | Kiểu chữ đề mục | Tắt | Đề mục cấp 1: 12 pt đậm; cấp 2: 10 pt đậm. | 0/79 |
| `F-SEC-08` | Đề mục viết hoa kiểu Title Case | Gợi ý | Đề mục cấp 1 và 2 viết hoa chữ cái đầu mọi từ chính (trừ mạo từ, giới từ, liên từ ngắn). | 28/79 |
| `F-SEC-09` | Tối đa 2 cấp đánh số | Tắt | llncs.cls chỉ đánh số đến cấp 2 (secnumdepth = 2); cấp 3, 4 là đề mục chạy (run-in) không số. | 0/79 |
| `F-SEC-10` | Không có đề mục mồ côi cuối trang | Gợi ý | Đề mục không được nằm cuối trang mà nội dung của nó bắt đầu ở trang sau. | 2/79 |
| `N-SEC-11` | Có mục Related Work | Gợi ý | Bài nên có phần tổng quan công trình liên quan (Related Work, Background, Preliminaries…) để đặt đóng góp vào bối cảnh. | 5/79 |
| `N-SEC-12` | Có mục Conclusion | Bắt buộc | Bài phải kết thúc phần nội dung bằng mục kết luận (Conclusion, Summary, Concluding Remarks, hoặc mục Discussion đứng cuối). | 2/79 |
| `N-SEC-13` | Acknowledgments đặt trước References | Gợi ý | Lời cảm ơn (Acknowledgments) là mục không số, đặt sau Conclusion và trước References. | 0/21 |
| `N-SEC-14` | Có Disclosure of Interests | Gợi ý | Từ 2023 Springer yêu cầu bài LNCS có đoạn “Disclosure of Interests” (khai báo xung đột lợi ích) trước References. | 60/79 |
| `N-SEC-16` | Không có đề mục rỗng | Gợi ý | Mỗi đề mục phải có nội dung bên dưới trước đề mục cùng cấp hoặc cấp cao hơn tiếp theo. | 1/79 |
| `N-SEC-17` | Đề mục không kết thúc bằng dấu chấm | Gợi ý | Đề mục cấp 1 và 2 của LNCS không có dấu chấm cuối (chỉ đề mục chạy cấp 3, 4 mới kết thúc bằng dấu chấm). | 2/79 |
| **Hình & bảng** | | | | |
| `F-CAP-01` | Nhãn caption đúng kiểu LNCS | Gợi ý | Caption hình bắt đầu bằng “Fig. N”, caption bảng bằng “Table N” (không dùng “Figure”, “Tab.”, chữ in hoa). | 1/75 |
| `F-CAP-02` 🔁 | Dấu sau số caption | Gợi ý | llncs.cls in “Fig. 1.” và “Table 1.” (dấu chấm sau số); dấu hai chấm là kiểu của template khác. | 42/75 |
| `F-CAP-03` | Hình đánh số liên tục | Bắt buộc | Hình đánh số 1, 2, 3, … theo thứ tự từ trên xuống: sau Hình 2 là Hình 3, không nhảy số, không trùng. | 0/74 |
| `F-CAP-04` | Bảng đánh số liên tục | Bắt buộc | Bảng đánh số 1, 2, 3, … theo thứ tự từ trên xuống: sau Bảng 2 là Bảng 3, không nhảy số, không trùng. | 2/66 |
| `F-CAP-05` | Caption bảng nằm trên bảng | Gợi ý | LNCS: caption của bảng đặt phía trên bảng. | 5/65 |
| `F-CAP-06` | Caption hình nằm dưới hình | Gợi ý | LNCS: caption của hình đặt phía dưới hình. | 3/71 |
| `F-CAP-07` | Caption cỡ chữ 9 pt | Tắt | Caption LNCS in cỡ \small = 9 pt. | 15/75 |
| `F-CAP-08` | Nhãn caption in đậm | Tắt | llncs.cls in đậm phần “Fig. 1.” / “Table 1.” của caption. | 10/67 |
| `F-CAP-09` | Mọi hình/bảng được nhắc tới trong bài | Gợi ý | Mỗi hình và bảng phải được tham chiếu trong thân bài (Fig. N / Table N). | 13/75 |
| `F-CAP-10` | Không nhắc tới hình/bảng không tồn tại | Bắt buộc | Mọi tham chiếu “Fig. N” / “Table N” phải trỏ tới một hình/bảng có thật (trừ khi trỏ sang bài khác hoặc phụ lục). | 2/79 |
| `F-CAP-11` | Hình/bảng đặt sau lần nhắc đầu tiên | Bắt buộc | Hình/bảng nên xuất hiện cùng trang hoặc sau trang nhắc tới nó lần đầu. | 13/75 |
| `F-CAP-12` | Hình/bảng phải có caption | Bắt buộc | Mỗi hình hoặc bảng phải có caption đánh số. | 9/75 |
| `N-CAP-13` | Chú thích không quá dài | Gợi ý | Caption nên ngắn gọn (dưới ~80 từ); phần giải thích dài nên đưa vào thân bài. | 31/75 |
| **Công thức** | | | | |
| `F-EQ-01` | Công thức đánh số liên tục | Gợi ý | Công thức đánh số (1), (2), (3), … theo thứ tự xuất hiện, không trùng, không nhảy số. | 6/57 |
| `F-EQ-02` | Không nhắc tới công thức không tồn tại | Gợi ý | Mọi tham chiếu “Eq. (N)” / “Equation N” phải trỏ tới công thức có thật. | 2/31 |
| **Kiểu chữ & font** | | | | |
| `F-TYPO-01` | Thân bài cỡ chữ 10 pt | Tắt | Thân bài LNCS là 10 pt (llncs.cls chỉ hỗ trợ 10 pt). | 1/79 |
| `F-TYPO-02` | Không thu nhỏ chữ thân bài cục bộ | Tắt | Mọi đoạn thân bài phải cùng cỡ chữ; đoạn nhỏ hơn (\small, \footnotesize) thường là để ép trang. | 12/79 |
| `F-TYPO-03` | Font thân bài thống nhất, có chân | Gợi ý | Thân bài dùng một họ font có chân (Times / Computer Modern) như llncs.cls; không dùng font không chân. | 8/79 |
| `F-TYPO-04` | Mọi font được nhúng | Gợi ý | Springer yêu cầu PDF nhúng toàn bộ font; font không nhúng sẽ hiển thị/in sai. | 7/79 |
| `F-TYPO-05` | Không dùng font Type 3 | Tắt | Font Type 3 (bitmap) hiển thị mờ và bị Springer khuyến cáo; nên dùng Type 1 hoặc TrueType. | 37/79 |
| `F-TYPO-06` | Chữ trong hình/bảng không quá nhỏ | Tắt | Chữ trong hình và bảng phải đọc được khi in; Springer khuyến nghị cỡ chữ hình ≥ 6–8 pt. | 51/71 |
| `N-TYPO-07` 🆕 | Dùng dấu nháy cong | Gợi ý | Trích dẫn trong ngoặc kép dùng dấu nháy cong “…”, không dùng dấu nháy thẳng "…" hay ”…” (gõ "…" trong LaTeX). | 10/79 |
| **Tài liệu tham khảo** | | | | |
| `F-REF-01` | Có mục “References” không đánh số | Bắt buộc | Danh mục tài liệu đặt dưới đề mục “References”, không đánh số (\bibliography với splncs04). | 2/79 |
| `F-REF-02` | Tài liệu đánh số liên tục từ 1 | Bắt buộc | Các mục trong danh mục đánh số 1, 2, 3, … liên tục (kiểu số của splncs04). | 2/78 |
| `F-REF-03` | Kiểu đánh số thống nhất | Bắt buộc | Mọi mục dùng cùng một kiểu số; splncs04 in “1.”, một số template dùng “[1]”. | 1/78 |
| `F-REF-04` | Mỗi tài liệu có năm xuất bản | Gợi ý | Mỗi mục phải có năm xuất bản. | 8/78 |
| `F-REF-05` | Tác giả theo kiểu LNCS “Họ, T.” | Tắt | splncs04 ghi tác giả dạng “Họ, Tên viết tắt.” (ví dụ “Smith, J., Doe, A.:”). | 7/78 |
| `F-REF-06` | Không trùng lặp tài liệu | Module References | Một tài liệu không được liệt kê hai lần. | — |
| `F-REF-07` | Danh mục cỡ chữ 9 pt | Tắt | Danh mục tài liệu LNCS in cỡ \small = 9 pt. | 2/78 |
| `F-REF-08` | DOI đúng định dạng | Module References | DOI (nếu có) phải có dạng 10.xxxx/…, không bị ngắt dòng hay dính ký tự lạ. | — |
| `N-REF-11` | Trích dẫn dạng số | Gợi ý | LNCS (splncs04) trích dẫn bằng số trong ngoặc vuông [1], [2–4], không dùng kiểu (Tác giả, năm). | 1/79 |
| `N-REF-12` 🆕 | Không trộn kiểu trích dẫn | Bắt buộc | Bài đã trích dẫn bằng số [n] thì không có trích dẫn kiểu tác giả–năm “(Smith et al., 2020)” lẫn vào. | 0/78 |

## 2. Rule mới thêm lần này (từ góp ý camera-ready)

Năm rule Format mới và một rule đổi mức. Tất cả đã chạy thử trên 80 bài đã xuất bản và bộ 40 bài test; không có rule
nào làm bài test bị báo nhầm thêm.

| Mã | Rule | Mức | Giải thích | Lý do chọn mức |
|---|---|---|---|---|
| `N-FRONT-20` | Tên tác giả không có tiền tố thứ tự | **Bắt buộc** | Bắt "1st John Smith", "2nd …": phần tác giả còn sót của mẫu IEEE. Bài LNCS chỉ ghi tên, thứ tự tác giả là thứ tự ghi tên. | Dấu hiệu chắc chắn của sai mẫu. 0/79 bài đã xuất bản bị báo |
| `N-REF-12` | Không trộn kiểu trích dẫn | **Bắt buộc** | Bài trích dẫn bằng số [n] nhưng có chỗ ghi "(Reimer et al., 2026)" hoặc "Smith et al. (2020)". Chỉ bắt khi có tên người kèm "et al.", "and" hoặc dấu phẩy, nên tên như "(SV-COMP 2023)" không bị coi là trích dẫn. | Sai rõ ràng với splncs04. 0/78 |
| `N-FRONT-21` | Có email liên hệ | Gợi ý | Trang 1 có ít nhất một email (kể cả dạng {a,b}@trường.edu hoặc link mailto). LNCS chỉ cần email tác giả liên hệ, nên không đòi đủ từng người. Không kiểm tra ORCID. | 12/79 bài đã xuất bản thật sự không có email ở trang 1, nên chỉ nhắc |
| `N-FRONT-22` | Đơn vị không chỉ là chữ viết tắt | Gợi ý | Dòng đơn vị chỉ là một từ viết tắt (≥ 3 ký tự) như "AVR3", không có chữ University/Institute/Lab… Bỏ qua tên quen thuộc (MIT, ETH, KAIST, FPT…) và mã bang hai chữ (MI, CA). | Có thể nhầm với viết tắt ít gặp. 0/79 |
| `N-TYPO-07` | Dùng dấu nháy cong | Gợi ý | Bắt dấu nháy thẳng "…" và lỗi LaTeX khi gõ "word" (ra ”word”, dấu đóng ở cả hai đầu). Bỏ qua khối mã nguồn (font đơn cách). | Lỗi trình bày, không ảnh hưởng nội dung. 10/79 bài đã in vẫn mắc |
| `F-CAP-02` 🔁 | Dấu sau số caption | Tắt → **Gợi ý** | LNCS dùng "Fig. 1." và "Table 1.", không dùng "Fig. 1:". | 42/75 bài đã in dùng dấu ":" (hội nghị cho phép), nên chỉ nhắc, không bắt buộc |

**Đã có sẵn trong References, không cần rule mới:** thiếu DOI (cờ "Có thể thêm DOI") và tài liệu arXiv đã có bản
chính thức (cờ "Đã có bản chính thức"). Hai kiểm tra này cần tra cứu online.

**Thêm vào module References** (hiện ở tab References, không nằm trong 78 rule Format):

| Cờ | Mức | Giải thích | Trên 3.544 tài liệu của 80 bài đã in |
|---|---|---|---|
| Số trang để trống | Không đạt | "pp. –" hoặc "pp." không có số trang | 0 tài liệu |
| DOI sai cú pháp | Không đạt | "DOI: abc.123/x": DOI luôn bắt đầu bằng 10. | 0 tài liệu |
| Thiếu nơi đăng | Lưu ý | Không thấy tên hội nghị, tạp chí, sách hay nhà xuất bản (bỏ qua trang web, arXiv, tài liệu có DOI) | 123 tài liệu (3,5%), phần lớn là sách và báo cáo kỹ thuật thật sự thiếu nhà xuất bản |
| Tên riêng bị viết thường | Lưu ý | Offline: tên mô hình có số phiên bản bị viết thường ("yolov8", "qwen2.5-vl", "3d"). Online: so với tên gốc trên Crossref/OpenAlex ("Sam 2" thay vì "SAM 2") | 182 tài liệu, phần lớn là "3d" thay vì "3D" (lỗi BibTeX thiếu {}) |

**Không đưa vào:**
- **Chữ trong hình quá nhỏ (F-TYPO-06):** giữ ở mức Tắt, vì 51/71 bài đã in bị báo, quá dễ báo nhầm.
- **Khổ giấy A4 (F-PAGE-01):** giữ nguyên, vì LNCS chấp nhận cả A4 và Letter.
- **Kiểm tra URL mở được không:** không đưa vào, vì trang web chặn bot hoặc hết hạn sẽ gây báo nhầm.

## 3. Rule đề xuất bỏ (chưa bỏ, chờ anh quyết)

Các rule dưới đây đang chạy ở mức Gợi ý. Chúng báo trên rất nhiều bài đã xuất bản, hoặc không phải quy định của mẫu LNCS
mà chỉ là ý kiến trình bày. Bỏ đi thì mục "Gợi ý thêm" gọn hơn, giảng viên tập trung được vào lỗi thật.

| Mã | Rule | Bài đã in bị báo | Lý do đề xuất bỏ |
|---|---|---|---|
| `N-PAGE-14` | Hình/bảng không vượt lề | 34/78 | Báo nhầm nhiều (hình rộng sát lề vẫn được Springer chấp nhận) và trùng ý với F-PAGE-06 |
| `N-CAP-13` | Chú thích không quá dài (≤ 80 từ) | 31/75 | Không phải quy định của LNCS; caption dài là cách trình bày phổ biến |
| `N-SEC-11` | Có mục Related Work | 5/79 | Là yêu cầu về nội dung, không phải định dạng; nhiều bài hợp lệ gộp phần này vào Introduction |

**Cân nhắc giữ nhưng nên biết:**
- **F-PAGE-06** Không tràn lề ngang (24/79): có ích khi chữ tràn thật, nhưng hay báo bảng rộng.
- **F-SEC-08** Đề mục Title Case (28/79): đúng quy định LNCS, nhưng bài đã in cũng hay sai.
- **N-SEC-14** Có Disclosure of Interests (60/79): Springer chỉ bắt buộc mục này từ 2023, nên bài cũ không có. Với bài sinh viên nộp bây giờ thì vẫn đúng.

Để bỏ một rule: thêm mã của nó vào danh sách `disabled` trong `springer_lncs.yaml`.
