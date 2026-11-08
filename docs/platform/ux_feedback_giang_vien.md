# Góp ý từ góc nhìn giảng viên: phiên dùng thử ngày 2026-11-01

**Vai:** giảng viên ngành AI, khoảng 40 tuổi. Hướng dẫn 3 nhóm đồ án và chấm bài báo cuối kỳ của khoảng 40 sinh viên. Đọc nhiều bài LNCS, quen LaTeX, không có thời gian đọc kỹ từng bài chỉ để soát định dạng.

**Đã làm:** tải lên một "bài của nhóm 3". Thực chất đó là một bài trình bày theo mẫu IEEE hai cột, có dấu arXiv ở lề, giống trường hợp sinh viên nộp sai mẫu. Sau đó đi qua trang chủ, Tổng quan, Format và References, rồi mở thêm vài bài LNCS đúng chuẩn để so sánh.

---

## 1. Ấn tượng chung

> "Nhanh. Kéo file vào, khoảng 2–3 giây là có kết quả, kèm vùng khoanh ngay trên trang. Phần References tra Crossref và OpenAlex là thứ tôi chưa thấy công cụ nào làm cho tôi. Trước đây tôi phải tự copy từng tên bài vào Google Scholar."

Những điểm tôi thích:
- Ba ô **Cần sửa / Gợi ý thêm / Đã đạt** cho tôi biết ngay bài ở mức nào, không cần điểm số.
- Mỗi lỗi chỉ đúng trang, đúng vùng, kèm "theo mẫu LNCS" và "trong bài" ngay bên dưới. Tôi xác nhận được trong vài giây.
- Bắt được **dấu arXiv ở lề** (“arXiv:2306.14857v2 [cs.CY]”). Với tôi đây là tín hiệu đáng chú ý: có thể sinh viên nộp bản tải từ arXiv chứ không phải bản tự biên dịch.
- Bảng đối chiếu References ("Bài ghi" và "Crossref ghi" đặt cạnh nhau) rất rõ ràng.

---

## 2. Lỗi tôi gặp (cần sửa trước)

### 2.1 Không nhận ra bài hai cột (mẫu IEEE)
- **Hiện tượng:** bài rõ ràng dàn hai cột, nhưng rule "Bố cục một cột" vẫn **đạt** ("0 trang có dấu hiệu hai cột").
- **Hậu quả dây chuyền:**
  - Thứ tự đọc sai: danh mục tài liệu bị đọc thành 14 → 30 rồi mới 1 → 13, nên hiện 10 lỗi "Tài liệu đánh số sai".
  - Mục "I. Introduction" (chữ hoa nhỏ) không được nhận, nên báo "Thiếu Introduction" và "Thiếu Conclusion".
  - Dàn ý bài hiện "A, B, A, III. P ROBLEM F ORMULATION…".
- **Nguyên nhân:** rule đo "khối hẹp" so với bề rộng vùng chữ **của chính bài đó**. Với bài hai cột, bề rộng này chính là bề rộng một cột, nên cột không bao giờ bị coi là "hẹp". Nên so với bề rộng chuẩn LNCS (12,2 cm), hoặc dò hai khối nằm cạnh nhau mà không dùng ngưỡng tương đối.
- **Mong muốn:** khi phát hiện sai mẫu (hai cột, lớp IEEE/ACM), đưa lên đầu một chẩn đoán duy nhất: *"Bài không dùng mẫu Springer LNCS (dàn hai cột kiểu IEEE)"*. Các lỗi kéo theo nên gom lại hoặc tạm ẩn. Tôi không muốn đọc 7 lỗi mà thực chất chỉ có 1 nguyên nhân.

### 2.2 Biểu đồ References tự mâu thuẫn
- **Hiện tượng:** vòng ghi **"30/30 đạt"** nhưng chú thích bên cạnh lại có **"3 không đạt, cần xem lại"**.
- **Nguyên nhân:** số "cần xem lại" gồm cả 3 tài liệu *đã xác minh nhưng không được trích dẫn*.
- **Mong muốn:** tách hai loại cho đúng nghĩa: "30 tài liệu có thật" và "3 tài liệu không được trích dẫn trong bài". "Không đạt" chỉ nên dùng cho tài liệu sai hoặc không tìm thấy.

---

## 3. Những gì tôi cần với tư cách giảng viên (quan trọng nhất)

### 3.1 Chấm nhiều bài một lúc
Tôi có 40 bài. Hiện ô tải chỉ nhận **một file mỗi lần**: kéo 10 file vào thì chỉ file đầu tiên được nhận, và không báo gì.
- Cho phép kéo thả nhiều file hoặc một file zip.
- Cho phép **gắn tên lớp/đợt** ("AI401 – cuối kỳ 2026") và **tên sinh viên/nhóm** cho từng bài.
- Danh sách bài cần **lọc, sắp xếp và tìm kiếm**: theo số lỗi bắt buộc, theo lớp, theo "có tài liệu không tìm thấy".
- Hiện danh sách chỉ hiện tên file và tên bài. Tôi cần biết bài của ai.

### 3.2 Xuất kết quả để gửi cho sinh viên
Nút "Tải báo cáo (JSON)" vô dụng với tôi. Tôi cần:
- **Báo cáo PDF hoặc Word cho từng bài**: danh sách lỗi bắt buộc kèm ảnh vùng khoanh và cách sửa, để gửi thẳng cho sinh viên.
- **Bảng tổng hợp CSV/Excel cho cả lớp**: mỗi dòng một bài, gồm số lỗi bắt buộc, số tài liệu không tìm thấy, số trích dẫn hỏng.
- Một ô để tôi **ghi nhận xét riêng** vào từng lỗi hoặc từng bài, rồi xuất kèm.

### 3.3 Lời lẽ đang viết cho tác giả, không phải cho giảng viên
- Trang chủ ghi "Kiểm tra bài báo **trước khi nộp**", "**Sửa** theo hướng dẫn"; thẻ lỗi ghi "**Bài của bạn**", nút "✓ **Đã sửa**".
- Giảng viên không sửa bài. Tôi cần "Trong bài" thay vì "Bài của bạn", và các nút "**Xác nhận lỗi / Không phải lỗi / Thêm nhận xét**" thay vì "Đã sửa / Bỏ qua".
- Nút "Không phải lỗi" còn giúp nhóm phát triển biết rule nào báo sai.

### 3.4 Dấu hiệu liêm chính học thuật (rất có giá trị với ngành AI)
Những thứ PaperGuard đã có dữ liệu, chỉ cần hiển thị:
- **Bài đã có trên arXiv hoặc đã xuất bản?** Có dấu arXiv; tên bài tra được trên OpenAlex. Bài "của nhóm 3" thật ra là bài đã đăng ở hội nghị, và PaperGuard có thể nói điều đó trong 1 giây. Phần này hợp với module Memory.
- **Tài liệu tham khảo không tồn tại** (dấu hiệu tài liệu do AI bịa ra): nên đưa lên khung tổng quan và cột trong danh sách bài, không chỉ nằm trong tab References.
- **Tỉ lệ tự trích dẫn** (đã có cờ `self_citation`).

### 3.5 Trang chủ
- Cột "Thời gian 2.40 s" không có ý nghĩa với tôi. Thay bằng "Tên sinh viên/nhóm" hoặc "Lớp".
- Ba ô số "4 3 13" ở cột "Bắt buộc / Nên sửa / Gợi ý" thiếu nhãn khi di chuột vào.
- Khi mở trong khung hẹp (laptop chia đôi màn hình), bảng bị tràn ngang, cột "Tài liệu tham khảo" bị cắt.

---

## 4. Đề xuất ưu tiên

| Mức | Việc | Lý do |
|---|---|---|
| P0 | Sửa nhận diện bài hai cột và đưa chẩn đoán "sai mẫu" lên đầu | Lỗi gốc sinh ra nhiều lỗi dây chuyền, làm giảng viên mất niềm tin |
| P0 | Sửa biểu đồ References (30/30 đạt nhưng 3 không đạt) | Số liệu tự mâu thuẫn ngay ở khung đầu tiên |
| P1 | Tải nhiều bài, gắn lớp và sinh viên, lọc/sắp xếp danh sách | Đúng quy trình thật của giảng viên |
| P1 | Xuất báo cáo PDF từng bài và CSV cả lớp | Giảng viên cần gửi kết quả cho sinh viên |
| P1 | Đổi lời lẽ sang giảng viên; nút Xác nhận / Không phải lỗi / Nhận xét | Đúng vai người dùng; thu được phản hồi về rule báo sai |
| P2 | Khung "Liêm chính": bài đã xuất bản/arXiv, tài liệu không tồn tại, tự trích dẫn | Giá trị riêng cho ngành AI, dữ liệu đã có sẵn |
| P2 | Trang chủ: bỏ cột thời gian, thêm nhãn khi di chuột, bảng không tràn trong khung hẹp | Gọn và dễ đọc |
| Sau | Consistency (khi có mô hình) | Đã thống nhất để sau |
