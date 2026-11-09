# Rule đề xuất từ góp ý camera-ready (AIBThings, Paper 315)

Nguồn: file "Camera-ready comments.pdf" (góp ý của ban tổ chức cho một bài mẫu IEEE). Mỗi góp ý được đối chiếu với
rubric hiện có (73 rule, xem [rubric_format.html](rubric_format.html)) và chia thành:

- **Rule Format mới**: kiểm tra được từ PDF bằng luật, đưa vào module Format.
- **Đã có**: rubric đã có rule tương ứng, chỉ cần bật hoặc đổi tham số.
- **Module References / Consistency**: không phải định dạng, giao cho module khác để không báo trùng.
- **Không đưa vào**: cần dữ liệu ngoài bài (ví dụ hệ thống nộp bài CMT) hoặc dễ báo nhầm.

**Cách dùng:** ở cột "Anh chọn", ghi **Chấm** (bắt buộc, hiện ở "Cần sửa"), **Gợi ý** (hiện ở "Gợi ý thêm") hoặc **Bỏ**.
Cột "Đề xuất" là ý kiến của em. Mã rule mới là mã tạm, chốt khi làm.

## 1. Rule Format mới

| # | Góp ý gốc | Rule đề xuất | Cách kiểm tra | Độ tin cậy | Đề xuất | Anh chọn |
|---|---|---|---|---|---|---|
| 1 | Bỏ tiền tố "1st", "2nd", … "6th" khỏi tên tác giả | **N-FRONT-20** Tên tác giả không có tiền tố thứ tự | Khối tác giả có token `1st`, `2nd`, `3rd`, `Nth` đứng trước tên (dấu vết của mẫu IEEE) | Cao | Chấm | |
| 2 | Ghi email cho mỗi tác giả thay vì chỉ link ORCID | **N-FRONT-21** Có email liên hệ | Khối tác giả có ít nhất một email (LNCS chỉ cần email của tác giả liên hệ, nên không đòi đủ từng người). Không kiểm tra ORCID, theo quyết định trước | Cao | Gợi ý | |
| 3 | Viết đầy đủ tên viết tắt của đơn vị ("AVR3") | **N-FRONT-22** Đơn vị không chỉ là chữ viết tắt | Dòng đơn vị chỉ gồm một từ viết hoa toàn bộ, không có tên trường hoặc viện | Trung bình (tên như "MIT", "KAIST" là hợp lệ) | Gợi ý | |
| 4 | Thay trích dẫn tác giả–năm "(Reimer et al., 2026)" bằng trích dẫn số [34] | **N-REF-12** Không trộn kiểu trích dẫn | Danh mục đánh số nhưng thân bài có trích dẫn dạng `(Tên et al., 2026)` / `Tên et al. (2026)` | Cao | Chấm | |
| 5 | Thay dấu nháy thẳng ("…") bằng dấu nháy cong ("…") | **N-TYPO-07** Dùng dấu nháy cong | Thân bài có cặp dấu `"` thẳng (lỗi hay gặp khi gõ `"text"` trong LaTeX thay vì ``` ``text'' ```) | Cao | Gợi ý | |

## 2. Đã có trong rubric: chỉ cần bật hoặc chỉnh

| # | Góp ý gốc | Rule hiện có | Trạng thái hiện tại | Đề xuất | Anh chọn |
|---|---|---|---|---|---|
| 6 | Khổ trang US Letter, phải đổi sang A4 | F-PAGE-01 Khổ trang hợp lệ | Bắt buộc, chấp nhận A4, Letter và khổ in Springer | Giữ nguyên với LNCS. Nếu hội nghị chỉ nhận A4: bỏ Letter khỏi `allowed_sizes` trong template của hội nghị đó | |
| 7 | Caption theo mẫu ("Fig. 1." thay vì "Fig. 1:") | F-CAP-01 Nhãn caption · F-CAP-02 Dấu sau số caption | F-CAP-01 là gợi ý, F-CAP-02 đang tắt | Bật F-CAP-02 thành Gợi ý | |
| 8 | Chữ và nhãn trong Fig. 4 quá nhỏ, in ra không đọc được | F-TYPO-06 Chữ trong hình/bảng không quá nhỏ | Đang tắt; chỉ đọc được chữ trong hình vẽ vector, không đọc được hình chụp (cần OCR) | Bật thành Gợi ý | |
| 9 | Thêm DOI khi có | References: cờ "Có thể thêm DOI" | Đã có (mức thông tin, cần tra online) | Giữ nguyên | |

## 3. Giao cho module References (kiểm tra danh mục, hiện ở tab References)

| # | Góp ý gốc | Kiểm tra đề xuất | Offline / Online | Đề xuất | Anh chọn |
|---|---|---|---|---|---|
| 10 | [3] thiếu tên sách/hội nghị và nhà xuất bản | Tài liệu thiếu nơi đăng (venue) hoặc nhà xuất bản | Offline (bộ tách tài liệu đã tách ra `venue`) | Thêm (mức cảnh báo) | |
| 11 | [29] có số trang rỗng "pp. –" | Số trang rỗng hoặc sai dạng (`pp. –`, `pp. 5–`) | Offline | Thêm (mức cảnh báo) | |
| 12 | Giữ chữ hoa của tên riêng trong tên bài trích dẫn (YOLOv8, SAM 2, Qwen2.5-VL…) | Tên bài trong danh mục bị viết thường mất chữ hoa (lỗi BibTeX thiếu `{}`): so với bản gốc trên Crossref/OpenAlex, hoặc phát hiện từ có cả chữ và số bị viết thường ("yolov8") | Online (chính xác), offline (một phần) | Thêm (mức gợi ý) | |
| 13 | Tài liệu arXiv: dùng định dạng arXiv của IEEE hoặc trích bản đã xuất bản | Tài liệu arXiv đã có bản xuất bản chính thức (OpenAlex cho biết bản xuất bản) | Online | Thêm (mức gợi ý) | |
| 14 | [33] URL thiếu dấu gạch dưới ("paper files" → "paper_files") | Kiểm tra URL có mở được không | Online, dễ báo nhầm (trang chặn bot, trang hết hạn) | Bỏ, hoặc để sau | |

## 4. Giao cho module Consistency (sau khi có model)

Đây là các lỗi về **nội dung**, không phải định dạng. Đưa vào bộ dữ liệu và danh sách loại lỗi của module Consistency
(bước D10–D11 trong plan).

| # | Góp ý gốc | Loại lỗi Consistency |
|---|---|---|
| 15 | Tần số lấy mẫu không thống nhất: 15→5 Hz ở mục II-A, 10 Hz ở caption Fig. 2, 30 Hz ở phần trích xuất | Cùng một đại lượng mang giá trị khác nhau ở các chỗ |
| 16 | Cửa sổ "five frames" ở lời văn nhưng cài đặt dùng "20-frame memory window" | Cùng một đại lượng mang giá trị khác nhau ở các chỗ |
| 17 | Độ phân giải 1920 px mâu thuẫn với thông số camera (cx = 384, cy = 256 → ảnh 768 × 512) | Số liệu mâu thuẫn với số liệu suy ra được |
| 18 | Dòng "Overall average" của Table III không phải trung bình các dòng | Phép tính trong bảng sai (cần bảng dạng JSON) |
| 19 | Chỉ đánh giá trên 70 khung hình, mAP thấp hơn YOLOv8 gốc nhưng lại khẳng định "hiệu năng ổn định" | Kết luận không khớp với kết quả |
| 20 | Vòng lặp T0→T0 được mô tả hai lần (Scene 2 và Scene 3) | Đoạn nội dung lặp lại |

## 5. Không đưa vào

| # | Góp ý gốc | Lý do |
|---|---|---|
| 21 | Thứ tự tác giả trong PDF khác với hệ thống nộp bài (CMT) | Cần danh sách tác giả từ hệ thống nộp bài, PDF không có. Nếu cần, có thể làm thành tuỳ chọn: giảng viên nhập danh sách sinh viên của nhóm, hệ thống so với khối tác giả |
| 22 | Tên "Huy Phan" khác "Thanh Huy Phan" trên CMT | Như trên |
