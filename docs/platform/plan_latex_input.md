# Kế hoạch: thêm đầu vào LaTeX (.tex / .zip) cho PaperGuard

Trạng thái: **bản đề xuất, chờ duyệt** · 2026-11-01

## 1. Mục tiêu

Ngoài PDF, người dùng có thể tải lên:

- một file `.tex`, hoặc
- một file `.zip` chứa cả dự án LaTeX: nhiều `.tex` gọi nhau bằng `\input`/`\include`, kèm `.bib`/`.bbl`, `.cls`/`.sty`, hình. Đây là đúng định dạng Overleaf xuất ra (Menu → Download → Source).

Luồng LaTeX **không dùng LayoutNet**. Mã nguồn đã nói rõ đâu là tên bài (`\title`), đề mục (`\section`), caption (`\caption`), tài liệu (`\bibitem` hoặc `.bib`), nên không cần mô hình đoán nhãn.

Kết quả hiển thị trên **cùng giao diện**, cùng mã rule và cùng ba thẻ Cần sửa / Gợi ý thêm / Đã đạt. Khác biệt duy nhất: bằng chứng chỉ tới **file + dòng** trong mã nguồn thay vì trang + vùng khoanh trên PDF.

## 2. Hiện trạng liên quan

- Máy chưa có trình biên dịch TeX (pdflatex, latexmk, tectonic đều không có), chưa có `pylatexenc`/`bibtexparser`.
- Rule Format hiện đọc `PaperIR`, trong đó có `Block` với toạ độ, cỡ chữ, font. Khoảng 1/3 số rule phụ thuộc vào hình ảnh trang (khổ giấy, lề, font nhúng…).
- Module References có parser tách chuỗi tài liệu từ PDF. Với LaTeX, ta có sẵn dữ liệu có cấu trúc (khoá `\cite`, trường BibTeX), nên chính xác hơn nhiều.

## 3. Kiến trúc đề xuất

```
                 ┌─ PDF ──► đọc PDF ──► LayoutNet ──► dựng PaperIR ─┐
upload ─► phân loại                                                  ├─► rule Format ─► báo cáo ─► giao diện
                 └─ .tex/.zip ─► giải nén an toàn ─► tìm file chính  │        (cùng mã rule,
                                 ─► gộp \input ─► phân tích LaTeX     │         hàm kiểm tra
                                 ─► dựng PaperIR (nguồn: latex) ─────┘         riêng theo nguồn)
                                                         └─► References (bib/bbl + khoá \cite)
```

### 3.1 Nhận bài và giải nén (`src/paperguard/latex/intake.py`)

- `POST /api/jobs` nhận thêm `.tex` và `.zip`. Job có thêm trường `source: "pdf" | "latex"`.
- Giải nén an toàn:
  - chặn zip-slip (`../`, đường dẫn tuyệt đối) và symlink;
  - giới hạn tổng dung lượng giải nén (ví dụ 200 MB), số file (2 000) và tỉ lệ nén (chống zip bomb);
  - chỉ giữ phần mở rộng hợp lệ: tex, bib, bbl, cls, sty, bst, ảnh, pdf hình.
- **Tìm file chính:**
  - ứng viên là file có `\documentclass` và `\begin{document}`;
  - nhiều ứng viên thì ưu tiên tên `main.tex`/`paper.tex`, rồi file có `\maketitle`, rồi file lớn nhất;
  - vẫn còn mơ hồ thì trả danh sách để người dùng chọn.
- Không bao giờ chạy mã trong file người dùng: không biên dịch, không `\write18`/shell-escape.

### 3.2 Gộp và làm sạch (`latex/flatten.py`)

- Thay `\input{…}`, `\include{…}`, `\subfile{…}`, `\import{dir}{file}` bằng nội dung file con, có đệ quy và chống vòng lặp.
- Giữ **bản đồ dòng**: mỗi dòng sau khi gộp nhớ `(file gốc, số dòng gốc)` để báo lỗi đúng chỗ.
- Bỏ comment `%` (giữ `\%`), bỏ khối `\iffalse … \fi` và `\begin{comment}`.
- Ghi lại các macro đơn giản do tác giả định nghĩa (`\newcommand{\method}{XYZ}`) để đọc đúng tên bài và đề mục.

### 3.3 Phân tích LaTeX (`latex/parse.py`)

- Dùng **pylatexenc 2.11**: thuần Python, chịu được mã chưa chuẩn, cho vị trí từng node.
- Dùng **bibtexparser 2.x** cho `.bib`.
- Rút ra:

| Thành phần | Lấy từ |
|---|---|
| lớp tài liệu, tuỳ chọn, gói | `\documentclass[…]{llncs}`, `\usepackage` |
| phần đầu | `\title`, `\titlerunning`, `\author`, `\institute`, `\orcidID`, `abstract`, `\keywords` |
| đề mục | `\section`, `\subsection`, dạng có sao `*`, `\appendix`, `\setcounter`/`\addtocounter` |
| hình, bảng | môi trường `figure`/`table`/`figure*`, `\caption` (đứng trước hay sau nội dung), `\label` |
| công thức | `equation`, `align`… có số, `\label`, `\nonumber`/`\notag` |
| tham chiếu | `\ref`, `\eqref`, `\autoref`, `\cref`; chữ gõ tay “Fig. 3” |
| trích dẫn | `\cite`, `\citep`, `\citet`… cùng khoá |
| tài liệu | `thebibliography`/`\bibitem`, hoặc `.bbl`, hoặc `.bib` lọc theo khoá đã trích dẫn; `\bibliographystyle` |
| dấu hiệu sửa mẫu | `geometry`, `fullpage`, `\setlength{\textwidth}`, `\vspace{-…}`, `\baselinestretch`, `[11pt]`, `twocolumn`, `draftwatermark`, `[draft]`, `\linenumbers` |

### 3.4 Dựng PaperIR từ LaTeX (`latex/to_ir.py`)

- Tạo cùng các khoá `front`, `sections`, `captions`, `objects`, `equations`, `mentions`, `references` mà rule đang dùng.
- Số thứ tự **do LaTeX tự đánh** được tính lại như trình biên dịch: đếm `\section` không sao, xét `\setcounter`, `\appendix` (đổi sang A, B…), số công thức trừ `\nonumber`.
- Mỗi phần tử có `loc = {file, line}` thay cho `page/bbox`. Thêm `ir["source"] = "latex"` và `ir["tex"]` chứa các tín hiệu riêng (gói, tuỳ chọn, macro, nhãn, chỗ gọi tham chiếu).

### 3.5 Rule: cùng mã, kiểm tra theo nguồn

- `@rule` nhận thêm một hàm cho LaTeX, ví dụ `@rule(..., latex=fn_tex)`. Hai cách khai báo đều được chấp nhận; báo cáo vẫn một mã rule duy nhất, nên rubric, hướng dẫn sửa và giao diện giữ nguyên.
- Rule chỉ có ý nghĩa với PDF (font nhúng, PDF bị khoá, tràn lề đo bằng toạ độ…) trả **“không áp dụng: cần bản PDF”**.

| Rule (bắt buộc) | Cách kiểm tra từ LaTeX |
|---|---|
| F-PAGE-01/02 khổ trang | `llncs`, không `a4paper`/`letterpaper` lạ, không `geometry` đổi khổ |
| F-PAGE-03 một cột | không `twocolumn`, `multicol` cho thân bài, không lớp IEEE/ACM |
| N-PAGE-11 bản nháp | `draftwatermark`, `\SetWatermarkText`, `[draft]`, `\linenumbers`, `todonotes` |
| N-PAGE-15 PDF khoá | không áp dụng |
| F-FRONT-01/03/04/05 | `\title` có và đúng Title Case, `\author` + `\institute`, môi trường `abstract` |
| F-SEC-01/02/06, N-SEC-12 | danh sách `\section`, dạng có sao chỉ cho References/Acknowledgments/Appendix |
| F-SEC-03/04 đánh số | LaTeX tự đánh nên chỉ sai khi: số gõ tay trong tên (`\section{2. Method}`), `\section*` lẫn `\section`, `\setcounter`/`\addtocounter` làm nhảy số |
| F-CAP-03/04 | `\caption` gõ số tay (“Table 2:”), `\setcounter{figure}`, hình không có `\caption` |
| F-CAP-10 | `\ref{key}` không có `\label{key}` (đúng nghĩa “??” trong PDF); “Fig. 5” gõ tay vượt quá số hình |
| F-CAP-11 | môi trường hình đứng trước lần `\ref` đầu tiên quá xa (theo thứ tự nguồn) |
| F-CAP-12 | `figure`/`table` không có `\caption` |
| F-REF-01/02/03 | `\bibliographystyle{splncs04}`, `\bibliography{…}`/`thebibliography`, kiểu số |

Gợi ý thêm cũng ánh xạ được phần lớn, thậm chí chính xác hơn PDF: caption bảng ở trên / hình ở dưới (vị trí `\caption` trong môi trường), có `\keywords`, `\titlerunning` khi tên dài, Disclosure of Interests (`credits`/`\discintname`), đề mục kết thúc bằng dấu chấm, `\cite` kiểu tác giả–năm (natbib).

### 3.6 References từ LaTeX

- Nối trích dẫn ↔ tài liệu bằng **khoá** `\cite{key}`: chính xác tuyệt đối, không phải đoán số [n].
- Có `.bib`: dùng luôn các trường (title, author, year, doi), bỏ qua bước tách chuỗi.
- Chỉ có `\bibitem`: đưa chuỗi vào parser hiện có.
- Phần tra cứu online (Crossref, OpenAlex), cache và cờ retracted/preprint giữ nguyên.
- Thêm cờ mới chỉ LaTeX mới có:
  - khoá được `\cite` nhưng không có trong `.bib`;
  - mục `.bib` trùng DOI hoặc trùng tên.

### 3.7 Giao diện

- Trang chủ: ô kéo thả nhận `.pdf`, `.tex` và `.zip`. Zip có nhiều file chính thì hiện hộp chọn.
- Tab Format ở chế độ LaTeX: khung trái là **trình xem mã nguồn** (cây file bên trái, mã có số dòng, dòng lỗi được tô) thay cho ảnh trang. Thẻ lỗi hiện `main.tex:42` và đoạn mã quanh dòng đó.
- Tổng quan: khung "PaperGuard đọc được gì" và dàn ý dùng chung. Thêm một dòng "Nguồn: LaTeX (n file)".
- Các rule "cần bản PDF" gom vào một mục riêng ở thẻ Đã đạt, có ghi chú: tải thêm bản PDF để kiểm tra các mục này.

## 4. Các giai đoạn

| GĐ | Nội dung | Kết quả kiểm chứng |
|---|---|---|
| 1 | Nhận bài, giải nén an toàn, tìm file chính, gộp `\input` có bản đồ dòng | test zip nhiều cấp, zip độc (zip-slip, bomb), vòng `\input` |
| 2 | Phân tích LaTeX → PaperIR (front, sections, captions, equations, refs) | so khớp với bản PDF của cùng bài: cùng tên bài, cùng số mục/hình/bảng |
| 3 | Hàm kiểm tra LaTeX cho 23 rule bắt buộc, rồi các rule gợi ý | mỗi rule có test bài đúng + bài cài lỗi (giống bộ test hiện tại) |
| 4 | References từ bib/bbl + khoá `\cite` | test bib thiếu khoá, trùng mục; tra cứu online như cũ |
| 5 | Giao diện: upload nhiều loại, trình xem mã nguồn, thẻ lỗi theo dòng | kiểm tra trên trình duyệt, màn hẹp và rộng |
| 6 | Đánh giá: lấy mã nguồn arXiv của một số bài LNCS đã có PDF, chạy hai luồng, so sánh kết quả | bảng đối chiếu Format/References giữa PDF và LaTeX |

Đề xuất làm theo thứ tự 1 → 2 → 3 (rule bắt buộc) → 5 (giao diện tối thiểu) để có bản chạy được sớm, sau đó mới làm 4 và 6.

## 5. Rủi ro và cách xử lý

- **Macro tự định nghĩa, gói lạ:** pylatexenc không chạy TeX. Ta chỉ cần các lệnh cấu trúc; macro đơn giản được thay thế, phần không hiểu thì bỏ qua và ghi chú độ tin cậy thấp.
- **Mã nguồn ≠ PDF cuối cùng:** một số lỗi chỉ thấy sau khi biên dịch (tràn lề, quá số trang, "??"). Báo rõ "cần bản PDF" và cho phép tải kèm PDF (xem câu hỏi 2).
- **Bảo mật:** không biên dịch, không shell-escape, giải nén có giới hạn, file người dùng không bao giờ được thực thi.
- **Overleaf có `latexmkrc`, nhiều thư mục:** gộp theo đường dẫn tương đối từ file chính, có thử thêm phần mở rộng `.tex`.

## 6. Cần anh quyết định

1. **Có biên dịch không?** Đề xuất: **giai đoạn đầu không biên dịch**, chỉ đọc mã nguồn (an toàn, nhanh, không cần cài TeX). Biên dịch (cài Tectonic/TeX Live) để lấy thêm log overfull, "??", số trang thì để giai đoạn sau, vì cần cài khoảng 1 GB và phải chạy trong môi trường cách ly.
2. **Tải kèm PDF?** Cho phép tải `.zip` mã nguồn **cùng** file PDF đã biên dịch. Khi đó rule hình ảnh chạy trên PDF (vẫn qua LayoutNet hoặc chỉ phần đọc PDF), rule cấu trúc chạy trên LaTeX. Đề xuất: làm sau GĐ 5.
3. **Phạm vi mẫu:** chỉ `llncs` như hiện tại, đúng không? Bài dùng lớp khác vẫn chạy được nhưng sẽ bị báo sai mẫu.
4. **Đánh giá GĐ 6** cần tải mã nguồn từ arXiv cho một số bài trong bộ test. Anh đồng ý cho em tải không?
