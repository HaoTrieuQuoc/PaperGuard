# Script thuyết trình: từ LayoutLMv3 đến LayoutNet v1 và LayoutNet v2

> Người trình bày: Triệu Quốc Hào (Model 1 – PGLayoutNet) · Thời lượng gợi ý: 18–22 phút + hỏi đáp
>
> Quy ước trong script:
> - **🎤** là lời nói (đọc gần như nguyên văn).
> - **🖥️** là gợi ý nên chiếu gì.
> - **❓** là câu hỏi hội đồng có thể hỏi, kèm ý trả lời.
>
> Với mỗi thành phần, mình luôn trả lời theo cùng một khuôn: **(1) thêm vào đâu → (2) nó là gì, gồm những gì → (3) tại sao cần → (4) tại sao thiết kế như vậy mà không khác đi → (5) nó có ảnh hưởng tới phần khác không → (6) kết quả.**

---

## Phần 0. Mở đầu (1 phút)

🖥️ Slide tiêu đề + một trang LNCS có tô màu 12 nhãn.

🎤 "Em xin trình bày phần Model 1 của PaperGuard: mô hình gán nhãn bố cục cho từng khối chữ trong một trang bài báo LNCS. Đầu vào là một trang PDF; đầu ra là nhãn cho mỗi từ và mỗi khối: title, author, abstract, keywords, section heading, body text, caption, figure, table, equation, references, và ignore cho phần như số trang, header.

Em sẽ đi theo đúng con đường nhóm em đã đi: bắt đầu từ **LayoutLMv3** làm nền, phân tích nó **thiếu gì và yếu ở đâu** trên dữ liệu của mình, rồi cải tiến thành **LayoutNet v1**, phân tích lỗi của v1, rồi cải tiến tiếp thành **LayoutNet v2**. Ở mỗi bước, em sẽ nói rõ thêm cái gì, gắn vào đâu, tại sao, và nó có ảnh hưởng gì tới phần còn lại."

🎤 (Bối cảnh dữ liệu, nói nhanh) "Dữ liệu gồm 800 bài, 14.303 trang, 83.944 box có nhãn. Nhóm em chia theo **bài**, 640 / 80 / 80, để không trang nào của cùng một bài nằm ở hai tập. Dữ liệu lệch mạnh: body_text có 28.515 box, còn keywords chỉ 648 box, tức chênh khoảng 44 lần. Con số này sẽ quay lại khi em nói về hàm loss."

---

## Phần 1. LayoutLMv3: kiến trúc nền (4 phút)

### 1.1 Vì sao chọn LayoutLMv3 làm nền

🎤 "Bài toán của mình là gán nhãn cho chữ dựa trên **3 nguồn thông tin**: chữ viết gì, chữ nằm ở đâu trên trang, và trang trông như thế nào. LayoutLMv3 của Microsoft (Huang và cộng sự, ACM Multimedia 2022) là mô hình được pre-train để hiểu đúng 3 nguồn đó cùng lúc. Nó đã học trên 11 triệu trang tài liệu (IIT-CDIP), nên thay vì train từ đầu với 800 bài, mình kế thừa kiến thức đó và chỉ fine-tune."

❓ *Sao không train từ đầu?* → 800 bài là quá ít để học cả ngôn ngữ lẫn bố cục; mô hình pre-train đã biết "tiêu đề thường to, nằm trên cùng" từ hàng triệu tài liệu.

### 1.2 Đầu vào

🖥️ Sơ đồ: PDF → (từ, bbox) + ảnh trang.

🎤 "Từ mỗi trang, PyMuPDF trích ra danh sách từ và bounding box của từng từ. Toạ độ được chuẩn hoá về thang 0–1000 để không phụ thuộc kích thước trang. Ảnh trang được thu về 224 × 224 pixel. Khác với ảnh scan, ở đây mình lấy chữ thẳng từ PDF nên không cần OCR và chữ chính xác tuyệt đối."

### 1.3 Nhánh chữ: embedding là phép cộng của 3 thành phần

🖥️ Công thức: `e = word[w] + pos1D[i] + layout2D[box]` → LayerNorm.

🎤 "Mỗi token chữ được biến thành **một vector 768 chiều** bằng cách **cộng** ba vector:
- **Word embedding**: bảng 50.265 × 768, cho biết token là chữ gì.
- **Position 1D**: bảng 514 × 768, cho biết token đứng thứ mấy trong chuỗi.
- **Layout 2D**: mã hoá bbox. Có 4 bảng con cho x, y, chiều cao, chiều rộng, mỗi bảng 1024 hàng × 128 chiều. Lấy 6 giá trị (x0, y0, x1, y1, w, h), mỗi giá trị cho một vector 128 chiều, ghép lại được 6 × 128 = 768 chiều.

Ba vector cùng 768 chiều nên cộng được với nhau, rồi qua LayerNorm. Em xin nhấn mạnh **cơ chế cộng này**, vì lát nữa LayoutNet sẽ dùng lại đúng nó."

### 1.4 Nhánh ảnh

🎤 "Ảnh 224 × 224 được cắt thành các ô 16 × 16 pixel bằng một lớp Conv có stride 16. Vậy có 14 × 14 = 196 ô, mỗi ô thành một vector 768 chiều. Thêm 1 token CLS là 197 vector ảnh, cộng embedding vị trí cho ảnh."

### 1.5 Encoder

🎤 "512 token chữ và 197 token ảnh được nối thành **một chuỗi 709 token** đưa vào **12 lớp Transformer**, mỗi lớp 12 head attention, FFN 3072 chiều. Trong attention có thêm **bias vị trí tương đối**: 32 bucket cho khoảng cách 1D và 64 bucket cho khoảng cách 2D, để token gần nhau trên trang dễ chú ý tới nhau. Nhờ chung một chuỗi, chữ có thể nhìn ảnh và ảnh có thể nhìn chữ."

### 1.6 Head và loss

🎤 "Sau encoder, mình chỉ lấy 512 vector của chữ, bỏ 197 vector ảnh. Mỗi vector qua **token head**: Dense 768 → tanh → Dropout → Linear 768 → 12 nhãn. Loss là cross-entropy trên từng token. Tổng cộng **125.925.260 tham số**. Bản fine-tune nguyên gốc này nhóm em gọi là **B2**."

---

## Phần 2. LayoutLMv3 thiếu gì, yếu ở đâu (2 phút)

🖥️ Bảng lỗi của B2 trên test + 6 ô "điểm yếu".

🎤 "Sau khi train B2 với cùng protocol cho mọi model, nhóm em phân tích ma trận nhầm lẫn và từng trang sai. Kết quả là 6 điểm yếu, và mỗi điểm yếu là lý do cho một cải tiến:"

| # | Điểm yếu của LayoutLMv3 trên dữ liệu LNCS | Bằng chứng (B2, test) | Cải tiến ở v1 |
|---|---|---|---|
| 1 | **Không thấy kiểu chữ.** Ảnh 224 px quá thô: mỗi ô 16 × 16 phủ khoảng 42 × 60 pt trên trang A4, gồm nhiều từ, nên không phân biệt được chữ đậm hay font toán | `equation → body_text` 62, `section_heading → body_text` 19 | Style embedding |
| 2 | **Không biết nền dưới chữ.** Chữ "Accuracy" trong biểu đồ và trong đoạn văn giống hệt nhau | 77 block chữ trong hình bị nhầm | Graphic embedding |
| 3 | **Mỗi trang xử lý độc lập.** Không biết đang ở trang 1 hay trang cuối | nhầm abstract ở trang 2, nhầm references | DocPos embedding |
| 4 | **Quyết định từng token riêng lẻ.** Không có khái niệm "khối chữ"; các từ trong cùng một block bị gán nhiều nhãn | block có dự đoán lẫn nhãn sai khoảng 17% | Block Context Head |
| 5 | **Dữ liệu lệch lớp.** Cross-entropy để hàng chục nghìn token thân bài dễ chiếm gradient | body 28.515 box so với keywords 648 | Focal loss |
| 6 | **Thêm module mới dễ phá trọng số pre-train** | (rủi ro kỹ thuật) | Khởi tạo bằng 0 |

🎤 "Điểm chung của 1, 2 và 3: thông tin cần thiết **đã có sẵn trong file PDF**, chính xác tuyệt đối và miễn phí, nhưng LayoutLMv3 không dùng tới, vì nó được thiết kế cho ảnh scan. Đó là ý tưởng cốt lõi của LayoutNet: **đưa thông tin PDF vào mô hình**, không thêm mô hình phụ."

---

## Phần 3. LayoutNet v1: 5 thay đổi + 1 kỹ thuật khởi tạo (7 phút)

🖥️ Sơ đồ kiến trúc 5 tầng: xám là LayoutLMv3 giữ nguyên, xanh là phần thêm.

🎤 "Nguyên tắc của v1: **giữ nguyên toàn bộ LayoutLMv3**, gồm embedding, nhánh ảnh và 12 lớp encoder cùng trọng số pre-train, rồi gắn thêm ở **hai đầu**:
- **Đầu vào**: 3 loại embedding mới, gồm 6 bảng.
- **Đầu ra**: 1 head mới và 1 hàm loss mới.

Encoder ở giữa không bị đụng tới. Phần mới là 7,92 triệu tham số, tức +6,3%."

### 3.0 Cách gắn: lớp con, không sửa thư viện

🎤 "Về kỹ thuật, nhóm em viết lớp `PGLayoutNet` **kế thừa** `LayoutLMv3ForTokenClassification` của HuggingFace. Tên các trọng số giữ nguyên, nên `from_pretrained` vẫn nạp đúng trọng số pre-train. Nhóm em chỉ viết lại hàm `forward` để có 2 điểm can thiệp: trước encoder, tự tra word embedding, cộng embedding mới rồi đưa vào qua tham số `inputs_embeds`; sau encoder, cộng thêm kết quả của Block Head.

**Tại sao không sửa mã nguồn thư viện?** Vì Kaggle cài lại thư viện mỗi phiên, sửa thư viện thì không tái lập được. **Có ảnh hưởng gì không?** Có một chi tiết dễ sót: khi truyền `inputs_embeds`, mô hình không còn `input_ids` để tự tính vị trí 1D, nên nhóm em phải tự gọi hàm tạo position ids. Thiếu bước này thì vị trí sai và mô hình không còn giống B2."

---

### 3.1 Style embedding

🖥️ Công thức với phần xanh + hình "3 cách đưa font vào model".

**(1) Thêm vào đâu**

🎤 "Style embedding được cộng vào **word embedding, trước encoder**. Sau đó lớp embedding của LayoutLMv3 cộng tiếp vị trí 1D, layout 2D và LayerNorm như cũ:

`e = word + size + bold + italic + font + pos1D + layout2D`"

**(2) Nó là gì, gồm những gì: tại sao là 4 bảng**

🎤 "Mỗi từ có 4 thuộc tính font đọc từ PDF, mỗi thuộc tính là một mã số nguyên nhỏ, mỗi mã tra một bảng riêng:

| Bảng | Số hàng | Ý nghĩa từng hàng |
|---|---|---|
| `size_emb` | 9 | 0 = token đặc biệt; 1–8 = 8 ngăn của **tỉ lệ cỡ chữ / cỡ thân bài**, ngưỡng 0,7 · 0,85 · 0,95 · 1,05 · 1,2 · 1,5 · 2,0 |
| `bold_emb` | 3 | 0 = đặc biệt, 1 = thường, 2 = đậm |
| `italic_emb` | 3 | 0 = đặc biệt, 1 = thường, 2 = nghiêng |
| `font_emb` | 6 | 0 = đặc biệt; 1 thường, 2 toán (CMMI, CMSY…), 3 mono (CMTT, Courier), 4 sans (Arial, Helvetica), 5 không rõ (font Type3 tên kiểu F12, T3) |

Mỗi hàng là một vector 768 chiều học được. Tổng (9 + 3 + 3 + 6) × 768 = **16.128 tham số**."

🎤 "**Tại sao 4 bảng riêng mà không gộp thành 1 bảng tổ hợp?** Nếu gộp thì có 8 × 2 × 2 × 5 = 160 tổ hợp, mỗi tổ hợp một vector riêng. Nhiều tổ hợp rất hiếm, ví dụ 'chữ toán, đậm, nghiêng, rất to', nên vector của chúng gần như không được học. Tách 4 bảng thì mỗi thuộc tính học từ **mọi** từ có thuộc tính đó: vector 'đậm' học từ cả tiêu đề, chữ 'Abstract.' lẫn tên bảng, rồi tổ hợp bằng phép cộng. Ít tham số hơn mà tổng quát hơn."

🎤 "**Tại sao có mã 0?** Token đặc biệt như CLS, SEP, padding không phải là từ thật, không có font. Mã 0 tách riêng chúng, để không bị gán nhầm đặc trưng của từ thật."

**(3) Tại sao cần**

🎤 "Như phần điểm yếu: công thức dùng font toán, tiêu đề mục in đậm và to hơn. Thông tin này nằm sẵn trong PDF với độ chính xác 100%, nhưng B2 chỉ có thể đoán qua ảnh 224 px. Đó là gốc của 62 lỗi `equation → body_text` và 19 lỗi `heading → body_text`."

**(4) Tại sao thiết kế như vậy**

🎤 "**Tại sao cộng mà vector vẫn 768 chiều, không đổi kích thước?** Mỗi bảng được thiết kế để trả ra vector **đúng 768 chiều**, bằng chiều của word embedding. Cộng hai vector 768 chiều vẫn ra 768 chiều. Điều này quan trọng vì 12 lớp encoder pre-train **chỉ nhận đầu vào 768 chiều**; mọi ma trận trọng số trong đó có kích thước cố định theo 768.

Nếu thay vào đó nối vector, ví dụ 768 chữ + 64 font = 832 chiều, thì phải thêm một lớp chiếu 832 → 768 khởi tạo ngẫu nhiên, và ngay bước đầu đầu vào encoder đã bị xáo trộn.

Thực ra cộng embedding **tương đương toán học** với nối vector one-hot rồi nhân ma trận. Tức là phép cộng chính là cách nối, nhưng lớp chiếu đã được 'gộp sẵn' vào 768 chiều. Đây cũng chính là cách BERT cộng vị trí và cách LayoutLM cộng toạ độ 2D vào chữ."

❓ *Cộng vào thì có làm 'lẫn' thông tin chữ không?* → Không đáng kể. Trong không gian 768 chiều, mô hình học đặt các thông tin vào các hướng gần như vuông góc. Vị trí 1D và layout 2D vốn đã được cộng theo cách này từ BERT và LayoutLM, và mô hình vẫn đọc tốt.

🎤 "**Tại sao dùng tỉ lệ cỡ chữ mà không dùng cỡ tuyệt đối?** Mỗi bài, mỗi trang có thể có cỡ thân bài khác nhau. 'To hơn thân bài 20%' mới là dấu hiệu của tiêu đề, bất kể thân bài là 9 hay 10 pt. Cỡ thân bài lấy bằng trung vị cỡ chữ của trang. GROBID, hệ trích xuất bài báo nổi tiếng, cũng dùng cỡ chữ tương đối."

🎤 "**Tại sao chia ngăn mà không đưa một số thực qua lớp Linear?** Linear ép quan hệ tuyến tính, nhưng quan hệ thật không đơn điệu: chữ **nhỏ hơn** thân bài (chú thích, chỉ số) và chữ **to hơn** (tiêu đề) đều 'khác thân bài' theo hai hướng ngược nhau. Chia ngăn cho phép mỗi ngăn có vector riêng, học được hàm tuỳ ý."

🎤 "**Tại sao không chèn token đánh dấu như `[B]...[/B]`?** Vì tốn chỗ trong giới hạn 512 token, và đó là token lạ mà mô hình chưa thấy khi pre-train."

🎤 "**Tại sao 'đậm' dùng cờ của PDF HOẶC tên font?** Font LaTeX như CMBX (Computer Modern Bold Extended) thường không bật cờ bold trong PDF; phải nhận ra qua tên font."

**(5) Ảnh hưởng tới phần khác**

🎤 "Số token không đổi, chiều không đổi, encoder không đổi, chi phí tính toán gần như bằng 0 (chỉ là 4 lần tra bảng và 4 phép cộng). Ảnh hưởng duy nhất: phụ thuộc chất lượng parser. Font Type3 không có tên rõ ràng thì rơi vào nhóm 'không rõ'. Các bảng được khởi tạo bằng 0, em sẽ giải thích ở mục 3.6."

**(6) Kết quả**

🎤 "`heading → body_text` giảm từ 19 xuống **6**; `equation → body_text` từ 62 xuống 57."

---

### 3.2 Graphic embedding

**(1) Thêm vào đâu**

🎤 "Cùng chỗ với style: cộng vào word embedding trước encoder. Thêm **1 bảng** `region_emb` 7 × 768 = **5.376 tham số**."

**(2) Nó là gì**

🎤 "PDF không chỉ chứa chữ mà còn chứa **lệnh vẽ**: kẻ đường, tô hình, đặt ảnh. Parser lấy toàn bộ lệnh vẽ qua `get_bboxlog()` của PyMuPDF, đánh dấu lên một lưới ô 2 pt, nở ra một chút để nối các nét gần nhau, rồi gom thành các **vùng liên thông**. Mỗi vùng là một vùng đồ họa.

Mỗi từ được gán mã theo **vùng nhỏ nhất chứa tâm của từ**:
- 0: token đặc biệt
- 1: không nằm trên đồ họa
- 2–6: 5 ngăn theo diện tích vùng / diện tích trang, ngưỡng 1% · 5% · 15% · 40%

Vậy bảng có 7 hàng."

🎤 "**Tại sao lấy vùng nhỏ nhất?** Vì các vùng có thể lồng nhau, ví dụ một khung lớn chứa nhiều biểu đồ nhỏ. Vùng nhỏ nhất mô tả sát nhất thứ mà chữ đang nằm trên."

**(3) Tại sao cần**

🎤 "B2 nhầm 77 block chữ nằm trong hình thành thân bài, công thức hoặc bảng. Nội dung giống chữ thường; khác biệt nằm ở **nền**."

**(4) Tại sao thiết kế như vậy**

🎤 "Có hai cách khác. Một là để nhánh ảnh tự thấy, nhưng ảnh 224 px làm nhoè nét mảnh, đó chính là hiện trạng B2. Hai là thêm một mô hình phát hiện hình/bảng, nhưng như vậy phải train và chạy thêm một mô hình, và lỗi của nó chồng lên lỗi của mình. Đọc lệnh vẽ PDF thì miễn phí, vì parser đã mở file. PDFFigures 2.0 (Clark & Divvala, 2016) cũng định vị hình trong bài báo bằng các phần tử đồ họa của PDF."

**(5) Ảnh hưởng**

🎤 "Giống style: không đổi chiều, không thêm token, khởi tạo 0."

**(6) Kết quả, và đây là chỗ v1 sai**

🎤 "`figure → table` giảm 15 → 3. Nhưng `table → figure` **tăng từ 8 lên 49**. Lý do: mã chỉ nói vùng **to cỡ nào**, không nói vùng **làm bằng gì**. Bảng cũng là một vùng vẽ, vì có đường kẻ, nên bảng và hình cùng cỡ nhận cùng mã, và mô hình học 'chữ trên vùng đồ họa thì là hình' quá mạnh. Em giữ lỗi này lại cho phần v2."

---

### 3.3 DocPos embedding

**(1) Thêm vào đâu**

🎤 "Cũng cộng vào word embedding trước encoder. Bảng `docpos_emb` 6 × 768 = **4.608 tham số**."

**(2) Nó là gì**

🎤 "Một mã cho **cả trang**: 1 = trang đầu, 2/3/4 = một phần ba đầu / giữa / cuối bài, 5 = trang cuối; 0 cho token đặc biệt. Nó giống embedding vị trí nhưng ở cấp tài liệu: không phải 'token thứ mấy' mà là 'trang thứ mấy trong bài'."

**(3) Tại sao cần**

🎤 "LayoutLMv3 xử lý từng trang độc lập. Trong khi title, author, abstract, keywords chỉ có ở trang 1, còn references dồn về cuối bài. Đó là thông tin rất mạnh mà mô hình không có."

**(4) Tại sao thiết kế như vậy**

🎤 "**Tại sao không đưa cả bài vào một lần?** Một bài 12–20 trang có hàng nghìn token, trong khi LayoutLMv3 chỉ có 512 vị trí pre-train và chi phí attention tăng theo bình phương độ dài.

**Tại sao không dùng số trang tuyệt đối?** Trang 10 có thể là giữa bài hoặc trang cuối, tuỳ bài dài hay ngắn.

**Tại sao không dùng tỉ lệ 0–1 qua Linear?** Trang đầu và trang cuối là trường hợp **đặc biệt**, tức một bước nhảy, không tuyến tính. Nên dùng 5 ngăn, trong đó đầu và cuối được tách riêng."

**(5) Ảnh hưởng, và đây là sai lầm thiết kế của v1**

🎤 "Vì cộng vào **mọi token**, cả trang cuối bị đẩy cùng một hướng 'references' xuyên qua 12 lớp encoder, kể cả phần kết luận hay bảng nằm trên trang đó. Trên val, lỗi `body_text → references` xuất hiện từ 0 lên 5; trên test v1 có 8 lỗi loại này. v2 sẽ sửa bằng cách chuyển DocPos đi chỗ khác."

---

### 3.4 Block Context Head (thay đổi lớn nhất)

🖥️ Sơ đồ 4 bước: pool → Transformer trên block → phân loại → rải ngược.

**(1) Thêm vào đâu**

🎤 "Thêm ở **sau encoder**, chạy **song song** với token head gốc. Token head vẫn giữ nguyên. Kết quả của Block Head được **cộng** vào logits của token head. Phần này là 7.894.804 tham số, chiếm 99,7% phần mới."

**(2) Nó là gì: 4 bước**

🎤 "PDF đã chia sẵn chữ thành các **block**: đoạn văn, caption, tiêu đề. Trong dữ liệu, một block gần như luôn chỉ có **một nhãn**. Block Head biến ý đó thành kiến trúc:

1. **Gộp**: vector của block = **trung bình** vector các token của nó, cộng hình chiếu bbox của block (Linear 4 → 768, 3.840 tham số). Một trang 512 token rút gọn còn vài chục vector block, tối đa 128.
2. **Cho các block nhìn nhau**: một Transformer nhỏ, 2 lớp, 8 head, FFN 1024, pre-LayerNorm (7.880.192 tham số). Điểm attention được trừ đi `softplus(k) × khoảng cách` giữa tâm hai block, mỗi head có một k riêng (8 tham số), nên block gần được ưu tiên.
3. **Phân loại block**: LayerNorm + Linear 768 → 12 (10.764 tham số).
4. **Rải ngược**: mỗi token nhận logits của block chứa nó, cộng vào logits của token head."

**(3) Tại sao cần**

🎤 "Ba lý do. Một: B2 quyết định từng token riêng, nên các từ trong cùng một block bị gán lẫn nhãn, và những block đó sai khoảng 17%. Hai: nhiều nhãn phụ thuộc **quan hệ giữa các khối**, như caption nằm cạnh bảng hay hình, tiêu đề ngắn đứng trước đoạn văn. Ba: Format Engine của PaperGuard kiểm tra định dạng **theo khối**, nên cần đầu ra cấp block."

**(4) Tại sao thiết kế như vậy**

🎤 "**Tại sao Transformer mà không phải CRF hay GNN?** CRF chỉ nối nhãn liền nhau theo thứ tự đọc 1D, còn caption và bảng có thể cách xa trong thứ tự đó. GNN thì phải tự xây cạnh, ví dụ nối k block gần nhất, và phải chọn k. Transformer coi mọi cặp block là có cạnh, và độ mạnh của cạnh do attention học. Bias khoảng cách đóng vai trò một 'đồ thị mềm' ưu tiên hàng xóm. Ý tưởng bias này giống ALiBi (Press và cộng sự, ICLR 2022), nhưng nhóm em dùng khoảng cách 2D và cho độ dốc học được.

**Tại sao lấy trung bình mà không lấy token đầu?** Trung bình không thêm tham số và đại diện cho cả block. Sentence-BERT cũng ghi nhận lấy trung bình tốt hơn dùng token CLS.

**Tại sao CỘNG vào token head mà không THAY token head?** Nếu PDF gộp nhầm hai khối khác nhãn vào một block, ví dụ caption dính đoạn văn, thì token head vẫn gán được từng từ. Cộng là cách giữ cả hai: chi tiết của token, ngữ cảnh của block.

**Tại sao 2 lớp, 8 head?** Chủ yếu theo ngân sách: 768 / 8 = 96 chiều mỗi head, đủ cho ≤ 128 block. Tham số này chưa được dò.

**Tại sao softplus?** softplus luôn dương, nên bias luôn ≤ 0: càng xa càng bị trừ, không bao giờ 'thưởng' cho block xa."

🎤 "Block Head có **loss riêng** trên nhãn block, với nhãn block là nhãn chiếm đa số trong các từ của block, trọng số 1,0. Loss này cho Block Head tín hiệu học trực tiếp, kể cả khi token head đã đúng."

**(5) Ảnh hưởng**

🎤 "Encoder không đổi. Chi phí tăng ít vì Transformer chạy trên ≤ 128 vector thay vì 709: suy luận từ 91 lên 101 ms/trang, tính cả các embedding. Dataset phải trả thêm 3 tensor: `block_index` (token thuộc block nào), `block_boxes`, `block_labels`. Giới hạn 128 block mỗi đoạn là một điểm yếu sẽ sửa ở v2."

**(6) Kết quả**

🎤 "Macro F1 test của v1 là **0,9860**, cao nhất trong 4 mô hình; tỉ lệ bài đúng hoàn toàn tăng từ 0,400 lên 0,463."

---

### 3.5 Focal loss

**(1) Thay vào đâu**

🎤 "Thay **cross-entropy** ở hàm mục tiêu, áp cho cả logits token và logits block. Không thêm tham số."

**(2) Nó là gì**

🎤 "Focal loss của Lin và cộng sự, ICCV 2017, ban đầu cho RetinaNet trong phát hiện vật thể:

`FL = −(1 − p)^γ · log p`, với p là xác suất mô hình cho **nhãn đúng**, γ = 2.

Hệ số (1 − p)^γ làm mẫu dễ gần như biến mất: mẫu đúng 90% bị giảm loss 100 lần, còn mẫu khó với p = 0,3 vẫn giữ khoảng một nửa."

**(3) Tại sao cần**

🎤 "Body text gấp 44 lần keywords, và phần lớn token thân bài được đoán đúng trên 99% chỉ sau vài epoch. Với cross-entropy, trong một batch giả định 900 token dễ, 80 caption, 20 công thức khó, token dễ vẫn chiếm khoảng 15% tổng loss. Với focal loss chỉ còn khoảng 0,006%, và công thức khó chiếm hơn 80%."

**(4) Tại sao focal mà không phải hàm khác**

🎤 "**Cross-entropy có trọng số lớp** là trọng số tĩnh và theo lớp: một caption đã đúng 99% vẫn bị nhân ×4, còn một dòng thân bài khó vẫn chỉ ×1. **Oversampling** không làm được vì đơn vị huấn luyện là trang: lặp một trang có title thì lặp luôn hàng trăm token thân bài. **Dice loss** dao động khi lớp vắng mặt trong batch. Focal loss cho trọng số **động, theo từng mẫu**, tự giảm khi mẫu đã học xong, và chỉ có một siêu tham số. γ = 2 là giá trị bài báo gốc chọn.

**Tại sao bỏ α của bài gốc?** Trong RetinaNet α cân bằng 2 lớp vật thể/nền. Với 12 lớp, α thành trọng số lớp, quay lại đúng nhược điểm vừa nói."

**(5) Ảnh hưởng**

🎤 "Xác suất đầu ra thường được hiệu chỉnh tốt hơn (Mukhoti và cộng sự, NeurIPS 2020). Điều này có ích vì PaperGuard dùng độ tin cậy để quyết định khi nào cần người kiểm tra lại. Em cũng xin nói trung thực: nhóm chưa chạy thí nghiệm chỉ đổi cross-entropy sang focal, nên chưa đo được riêng tác dụng của nó."

---

### 3.6 Khởi tạo bằng 0: vì sao thêm module mà không phá mô hình

🎤 "Đây không phải lớp mới mà là một quyết định quan trọng. Khi tạo mô hình, phần LayoutLMv3 được nạp trọng số pre-train, còn các module mới được khởi tạo **ngẫu nhiên**. Nếu để ngẫu nhiên, 6 bảng embedding sẽ cộng 'nhiễu' vào mọi token ngay bước đầu, làm lệch đầu vào mà 12 lớp encoder đã quen.

Nên nhóm em đặt **về 0**: 6 bảng embedding, và lớp cuối của Block Head. Khi đó cộng thêm bằng cộng 0, và logits block cũng bằng 0. Hệ quả: **ở bước 0, v1 cho đúng kết quả của LayoutLMv3 gốc**. Sau đó gradient dần 'mở' các phần mới, phần nào vô ích sẽ ở gần 0.

Kỹ thuật này có tiền lệ: Goyal 2017 khởi tạo 0 cho BatchNorm cuối mỗi khối residual, ControlNet 2023 dùng 'zero convolution'. Nó cũng làm so sánh **công bằng**: v1 và B2 xuất phát từ cùng một hàm."

❓ *Trọng số bằng 0 thì có học được không?* → Có. Gradient theo một hàng embedding bằng gradient tại đầu vào encoder, không phụ thuộc giá trị hiện tại của hàng đó. Lớp `out` cũng nhận gradient khác 0 ngay. Chỉ các lớp đứng trước `out` phải chờ sang bước thứ hai.

---

### 3.7 Tổng kết v1 và phân tích lỗi để đi tiếp

🖥️ Bảng điểm yếu của v1 (dưới).

🎤 "v1 có macro F1 cao nhất, giảm mạnh lỗi tiêu đề. Nhưng tổng số block sai trên test **không giảm** (244 → 252). Nhóm em phân tích lỗi của v1 trên **tập val**, để không dùng test cho việc ra quyết định, và tìm được 6 điểm yếu. Mỗi điểm yếu là một thay đổi của v2:"

| # | Điểm yếu của LayoutNet v1 trên dữ liệu LNCS | Bằng chứng (v1) | Cải tiến ở v2 |
|---|---|---|---|
| 1 | **Không biết vùng đồ họa vẽ bằng gì.** Graphic embedding chỉ biết vùng to cỡ nào, nên bảng (đường kẻ mảnh) và biểu đồ cùng cỡ nhận cùng một mã | `table → figure` 49 (B2 chỉ 8), `figure → equation` 29 | Graphic v2 (loại vùng + mật độ chữ) |
| 2 | **Bias giữa các block không có hướng.** Chỉ dựa vào khoảng cách nên "ở trên" và "ở dưới" như nhau, trong khi caption bảng nằm trên, caption hình nằm dưới | `equation → body_text` 57; caption ở trên 85% bảng, ở dưới 96% hình | Bias quan hệ có hướng |
| 3 | **DocPos cộng vào mọi token.** Cả trang cuối bị đẩy về `references`, kể cả kết luận hay bảng trên trang đó | `body_text → references`: val 0 → 5, test 8 | DocPos chuyển xuống Block Head |
| 4 | **Block Head thấy thiếu block.** Chỉ nhận 128 block mỗi đoạn, và cắt đoạn có thể xé đôi caption, tiêu đề | đoạn dày nhất có 220 block | Cắt đoạn theo block + MAX_BLOCKS 256 |
| 5 | **Module mới học chậm.** Phần mới bắt đầu từ 0 nhưng dùng chung LR nhỏ 3e-5 với backbone | (suy ra từ thiết kế, chưa đo riêng) | LR riêng cho module mới |
| 6 | **Điểm val bị tính sai.** Thiếu `label_names` nên `Trainer` coi cả `block_labels` là nhãn | val accuracy hiện 0,45, thật là 0,989 | Sửa `label_names` |

🎤 "Điểm 1 và 2 là lỗi về **thông tin**: mô hình thiếu tín hiệu để phân biệt. Điểm 3 và 4 là lỗi về **thiết kế**: thông tin có, nhưng đặt sai chỗ hoặc bị cắt mất. Điểm 5 và 6 là lỗi về **huấn luyện**."

---

## Phần 4. LayoutNet v2: so với v1 thì giữ gì, thay gì, thêm gì (5 phút)

> **Nhãn dùng trong phần này**
> - 🟢 **THÊM MỚI**: v1 không có, v2 thêm vào.
> - 🟡 **CẢI TIẾN**: v1 đã có, v2 đổi **từ A thành B**.
> - 🔵 **DI CHUYỂN**: vẫn là thành phần cũ, nhưng đặt ở chỗ khác.
> - 🔴 **SỬA LỖI**: không phải cải tiến mô hình, mà sửa một lỗi cấu hình của v1.
> - ⚪ **GIỮ NGUYÊN**: giống hệt v1.

### 4.0 Bảng so sánh v1 và v2 (chiếu slide này trước, rồi đi từng dòng có màu)

🖥️ Chiếu nguyên bảng dưới.

🎤 "v2 không làm lại từ đầu. Em đặt v1 và v2 cạnh nhau theo từng thành phần: dòng trắng là giữ nguyên, dòng có màu là chỗ v2 thay đổi."

| Tầng | Thành phần | LayoutNet v1 | LayoutNet v2 | Loại |
|---|---|---|---|---|
| Backbone | LayoutLMv3-base (embedding, ảnh, 12 lớp encoder) | fine-tune toàn bộ | fine-tune toàn bộ | ⚪ GIỮ NGUYÊN |
| Đầu vào | Style embedding (size, bold, italic, font) | 4 bảng, cộng vào word emb | như v1 | ⚪ GIỮ NGUYÊN |
| Đầu vào | `region_emb` (diện tích vùng đồ họa) | 7 × 768 | như v1 | ⚪ GIỮ NGUYÊN |
| Parser PDF | Thông tin về vùng đồ họa | chỉ có **bbox** của vùng | bbox **+ đếm 4 loại nét vẽ** (ảnh, nét, nét mảnh, ô tô màu) | 🟡 CẢI TIẾN |
| Đầu vào | `region_kind_emb` (vùng vẽ bằng gì) | không có | 5 × 768 | 🟢 THÊM MỚI |
| Đầu vào | `region_dens_emb` (mật độ chữ trong vùng) | không có | 6 × 768 | 🟢 THÊM MỚI |
| Đầu vào → Block Head | `docpos_emb` (trang ở đâu trong bài) | cộng vào **mọi token**, trước encoder | cộng vào **mọi block**, trong Block Head | 🔵 DI CHUYỂN |
| Dữ liệu | `style_ids` mỗi token | 6 cột (4 style + region + docpos) | 7 cột (4 style + region + **kind** + **dens**) | 🟡 CẢI TIẾN |
| Block Head | Mean pooling, `box_proj`, Transformer 2 lớp, LN + Linear | có | như v1 | ⚪ GIỮ NGUYÊN |
| Block Head | Bias attention giữa các block | `−softplus(k)·khoảng cách`, 8 tham số, **đối xứng** | MLP trên **8 đặc trưng hình học**, 1.096 tham số, **có hướng** | 🟡 CẢI TIẾN |
| Block Head | Số block tối đa mỗi đoạn | 128 | 256 | 🟡 CẢI TIẾN |
| Dữ liệu | Cách cắt trang dài thành đoạn 512 token | cắt cứng khi đủ 510 token | vẫn 510, nhưng **không xé đôi block ngắn** (≤ 128 token) | 🟡 CẢI TIẾN |
| Loss | Focal loss γ = 2 cho token + block | có | như v1 | ⚪ GIỮ NGUYÊN |
| Khởi tạo | Khởi tạo 0 cho phần mới | 6 bảng emb + lớp `out` | như v1 + 2 bảng mới + **lớp cuối của MLP quan hệ** | 🟡 CẢI TIẾN (mở rộng) |
| Huấn luyện | Learning rate | **1 mức** 3e-5 cho mọi tham số | **2 mức**: backbone 3e-5, phần mới 1e-4 | 🟡 CẢI TIẾN |
| Huấn luyện | `label_names=["labels"]` | thiếu, nên điểm val tính sai | có | 🔴 SỬA LỖI |
| Hậu xử lý | Bỏ phiếu trong block | có | như v1 | ⚪ GIỮ NGUYÊN |
| **Tổng** | Tham số mới so với LayoutLMv3 | 7.920.916 | 7.930.452 (**+9.536** so với v1) | |

🎤 "Tóm lại: **2 thứ thêm mới**, đều ở đầu vào; **7 chỗ cải tiến** (trong đó 3 chỗ chỉ là hệ quả đi kèm: parser đếm thêm nét, `style_ids` đổi cột, khởi tạo 0 mở rộng cho phần mới); **1 thứ di chuyển**; **1 lỗi được sửa**. Encoder, style embedding, khung Block Head và focal loss giữ nguyên. Mỗi thay đổi xuất phát từ một lỗi của v1 mà em vừa nêu ở phần 3.7. Em đi lần lượt."

---

### 4.1 🟢 THÊM MỚI `region_kind_emb` + `region_dens_emb` (cùng 🟡 CẢI TIẾN parser)

| | LayoutNet v1 | LayoutNet v2 |
|---|---|---|
| Parser biết gì về một vùng đồ họa | chỉ bbox, nên chỉ suy ra **diện tích** | bbox + số ảnh raster, số nét vẽ, số **nét mảnh** (< 1,5 pt), số ô tô màu |
| Mã gán cho mỗi từ | 1 mã: diện tích vùng (`region_emb`) | 3 mã: diện tích (giữ) + **loại vùng** (mới) + **mật độ chữ** (mới) |
| Bảng embedding đồ họa | 1 bảng | 3 bảng (**+2 bảng mới**, +8.448 tham số) |

**Hai bảng mới chứa gì**

| Bảng mới | Hàng | Ý nghĩa |
|---|---|---|
| `region_kind_emb` | 5 | 0 đặc biệt · 1 không trên đồ họa · **2 rules**: ≥ 80% nét là nét mảnh, giống bảng · **3 vector**: nét dày, ô tô màu, giống hình · **4 raster**: có ảnh |
| `region_dens_emb` | 6 | 0 đặc biệt · 1 không trên đồ họa · 2–5: 4 ngăn mật độ chữ (số từ / 1.000 pt²), ngưỡng 0,5 · 1,5 · 3,0 |

🎤 "**Vì sao thêm:** lỗi lớn nhất v1 tự gây ra là nhầm bảng thành hình, 49 lần. Lý do là v1 chỉ biết vùng **to cỡ nào**, không biết vùng **vẽ bằng gì**. Một bảng và một biểu đồ cùng cỡ nhận cùng mã.

Nhóm em kiểm tra và thấy tỉ lệ nét mảnh của bảng (trung vị) là 1,00, của hình chỉ 0,05, vì bảng LNCS gần như chỉ có vài đường kẻ ngang mảnh. Bảng còn dày chữ, biểu đồ thưa chữ. Một cây quyết định chỉ dùng thành phần vùng đã tách bảng khỏi hình đúng 94,7%.

**Vì sao không đổi kiến trúc encoder:** hai bảng mới vẫn ra vector 768 chiều và được cộng vào cùng chỗ với `region_emb`, nên encoder không đổi, đúng như style embedding ở v1. Hai bảng mới được khởi tạo 0.

**Ảnh hưởng:** parser chạy thêm một vòng đếm nét, không đáng kể.

**Kết quả:** `table → figure` **49 → 2**; `figure → equation` 29 → 6. Đổi lại `figure → table` tăng 3 → 11, do các hình vẽ bằng lưới mảnh như ma trận nhầm lẫn."

---

### 4.2 🟡 CẢI TIẾN: bias attention trong Block Head, từ "khoảng cách" thành "quan hệ có hướng"

| | LayoutNet v1 | LayoutNet v2 |
|---|---|---|
| Công thức bias giữa block i và j | `−softplus(k_h) × khoảng_cách(i, j)` | `MLP(8 đặc trưng hình học của cặp i, j)` |
| Đầu vào | 1 số: khoảng cách tâm | 8 số: `dx`, `dy` có dấu, `gap_below`, `gap_above`, độ chồng ngang `hov`, tỉ lệ cao `lh`, tỉ lệ rộng `lw`, khoảng cách `dist` |
| Tham số | 8 (một k cho mỗi head) | 1.096 (Linear 8→64, GELU, Linear 64→8) |
| Đối xứng? | **Có**: i nhìn j giống j nhìn i | **Không**: phân biệt trên/dưới, trái/phải |
| Bias lúc bắt đầu train | −0,69 × khoảng cách | 0 cho mọi cặp (lớp cuối MLP khởi tạo 0) |
| Bỏ đi | `dist_scale` (8 tham số) | |

🎤 "**Vì sao đổi:** khoảng cách không có hướng. 'Caption nằm dưới hình' và 'caption nằm trên bảng' cùng khoảng cách thì v1 cho cùng một bias. Nhưng trong dữ liệu, caption nằm **trên 85% bảng** và **dưới 96% hình**. Công thức là block **hẹp**, kẹp **giữa** hai block rộng. Để thấy được những điều đó cần dấu của `dy`, khe hở theo mép, độ chồng và tỉ lệ bề rộng. MLP nhận cả 8 số cùng lúc nên học được tổ hợp như 'ở ngay trên VÀ cùng cột VÀ rộng hơn'. Ý tưởng này tương tự Relation Networks (CVPR 2018) và bias liên tục của Swin V2 (CVPR 2022).

**Vẫn giữ nguyên:** mean pooling, `box_proj`, Transformer 2 lớp 8 head, lớp phân loại block. Chỉ phần bias được thay.

**Kết quả:** `equation → body_text` **57 → 40**. Nhưng `body_text → equation` **5 → 53**. Giả thuyết của nhóm là MLP học 'block hẹp kẹp giữa là công thức' quá mạnh, nên các dòng văn ngắn bị nhầm thành công thức. Giả thuyết này chưa được kiểm chứng; bước tiếp theo là ablation `use_rel_bias=False`."

---

### 4.3 🔵 DI CHUYỂN `docpos_emb`: từ đầu vào encoder xuống Block Head

| | LayoutNet v1 | LayoutNet v2 |
|---|---|---|
| Cộng vào đâu | vector của **mọi token**, **trước** 12 lớp encoder | vector của **mọi block**, **sau** encoder, trong Block Head |
| Dạng dữ liệu | cột thứ 6 của `style_ids` (lặp lại cho từng token) | 1 số cho cả đoạn (`docpos`) |
| Bảng | 6 × 768 | 6 × 768 (không đổi, **±0 tham số**) |

🎤 "**Vì sao đổi:** ở v1, cả trang cuối bị cộng cùng một vector 'trang cuối' ở mọi token, nên bị đẩy về `references` xuyên suốt 12 lớp, kể cả phần kết luận hay bảng trên trang đó. Trên val, lỗi `body_text → references` xuất hiện từ 0 lên 5.

Thông tin 'trang thứ mấy' chỉ cần lúc suy luận giữa các khối, nên đặt nó ở Block Head. Encoder giữ nguyên biểu diễn nội dung.

**Vì sao không bỏ hẳn:** nó vẫn rất có ích cho title, author, abstract ở trang 1 và references ở cuối bài.

**Kết quả:** `body_text → references` trên test **8 → 0**."

---

### 4.4 🟡 CẢI TIẾN cách chia đoạn: cắt cứng thành không xé block ngắn, MAX_BLOCKS 128 → 256

| | LayoutNet v1 | LayoutNet v2 |
|---|---|---|
| Chỗ cắt khi trang dài hơn 510 token | ngay khi đủ 510 token, dù đang giữa block | vẫn tối đa 510, nhưng nếu đang giữa một block **ngắn** (≤ 128 token) thì lùi về đầu block, đẩy cả block sang đoạn sau |
| Số block tối đa Block Head nhận mỗi đoạn | 128 | 256 |
| Tham số | 0 | 0 |

🎤 "**Vì sao đổi:** caption, tiêu đề, ô bảng bị xé đôi thì Block Head ở mỗi đoạn chỉ thấy một mảnh, và hai mảnh có thể bị gán hai nhãn khác nhau. Đoạn dày nhất có 220 block, nên giới hạn 128 của v1 bỏ sót block.

**Vì sao ngưỡng 128 token:** nếu đẩy mọi block bị xé thì số đoạn tăng 12,5%, train chậm hơn, mà đoạn văn dài thì đằng nào cũng không vừa. Với ngưỡng 128, số đoạn chỉ tăng 0,5%.

**Ảnh hưởng:** ma trận attention của Block Head lớn hơn (256² thay vì 128²), vẫn rất nhỏ so với 709² của encoder."

---

### 4.5 🟡 CẢI TIẾN learning rate: từ 1 mức thành 2 mức

| Nhóm tham số | LayoutNet v1 | LayoutNet v2 |
|---|---|---|
| Backbone LayoutLMv3 + token head | 3e-5 | 3e-5 (**giữ nguyên**, đúng protocol chung) |
| Phần mới (7 bảng embedding + Block Head) | 3e-5 | **1e-4** |
| Weight decay của bảng embedding mới | 0,01 | **0** |

🎤 "**Vì sao đổi:** phần mới bắt đầu từ 0. Ở 3e-5, LR dành cho backbone đã pre-train, chúng học rất chậm trong giới hạn 10 giờ của Kaggle. Tăng LR cho cả mô hình thì backbone dễ 'quên' kiến thức pre-train và phá protocol chung với B1, B2, nên chỉ tăng cho phần mới. Cách này gọi là discriminative fine-tuning, giống ULMFiT.

**Vì sao bỏ weight decay của bảng mới:** decay kéo trọng số về 0, tức kéo phần mới về lại điểm xuất phát.

**Công bằng không:** có. Backbone vẫn đúng LR, batch, epoch, scheduler và seed như mọi mô hình. Giá trị 1e-4 chưa được dò."

---

### 4.6 🔴 SỬA LỖI `label_names`

| | LayoutNet v1 (bản đã chạy) | LayoutNet v2 |
|---|---|---|
| Khai báo `label_names` | thiếu | `label_names=["labels"]` |
| Val accuracy hiển thị | 0,45 (sai; thật là 0,989) | đúng |
| Chọn checkpoint, early stopping | dựa trên điểm sai | đúng (chọn epoch 8) |

🎤 "Vì `forward` nhận cả `labels` lẫn `block_labels`, `Trainer` của HuggingFace coi cả hai là nhãn và tính điểm val trên sai mảng. Một dòng khai báo sửa được. Đây là sửa lỗi chứ không phải cải tiến mô hình, nhưng em nêu ra vì nó ảnh hưởng tới cách đọc kết quả của v1: v1 đã chọn checkpoint dựa trên điểm sai."

---

### 4.7 Tóm tắt một câu cho từng thay đổi (dùng làm slide chốt phần v2)

| # | Loại | Từ (v1) | Thành (v2) | Sửa lỗi nào | Kết quả test |
|---|---|---|---|---|---|
| 1 | 🟢 Thêm mới | chỉ biết diện tích vùng | + loại vùng + mật độ chữ | `table → figure` | 49 → 2 |
| 2 | 🟡 Cải tiến | bias theo khoảng cách | bias theo quan hệ có hướng | `equation → body` | 57 → 40 (nhưng `body → equation` 5 → 53) |
| 3 | 🔵 Di chuyển | DocPos ở mọi token | DocPos ở mọi block | `body → references` | 8 → 0 |
| 4 | 🟡 Cải tiến | cắt cứng, 128 block | không xé block ngắn, 256 block | block bị xé, bị bỏ sót | (hỗ trợ Block Head) |
| 5 | 🟡 Cải tiến | 1 LR 3e-5 | 3e-5 + 1e-4 | phần mới học chậm | (hỗ trợ huấn luyện) |
| 6 | 🔴 Sửa lỗi | thiếu `label_names` | có | chọn checkpoint sai | v2 chọn đúng epoch 8 |

🎤 "Kết quả chung: số block sai trên test giảm từ 252 xuống **220**, ít nhất trong 4 mô hình, trong khi kiến trúc chỉ thêm 9.536 tham số so với v1."

---

## Phần 5. Kết quả 4 mô hình và kết luận (2 phút)

🖥️ Bảng tổng hợp test (13.747 block).

| Chỉ số (test) | LiLT (B1) | LayoutLMv3 (B2) | LayoutNet v1 | LayoutNet v2 |
|---|---|---|---|---|
| Số block sai | 320 | 244 | 252 | **220** |
| Accuracy | 0,9767 | 0,9823 | 0,9817 | **0,9840** |
| Macro F1 | 0,9847 | 0,9829 | **0,9860** | 0,9835 |
| MCC | 0,9706 | 0,9776 | 0,9768 | **0,9798** |
| Trang LNCS đúng hoàn toàn | 0,891 | 0,913 | 0,902 | **0,918** |
| Tham số | 130,17M | 125,93M | 133,85M | 133,86M |
| Suy luận (ms/trang) | 43 | 91 | 101 | 98 |

🎤 "v2 ít lỗi nhất, accuracy, MCC và tỉ lệ trang đúng hoàn toàn cao nhất, với chi phí thêm khoảng 6% tham số và 7 ms mỗi trang so với LayoutLMv3. Quan trọng hơn, mỗi thay đổi **sửa đúng lỗi nó nhắm tới**: `table → figure` từ 49 xuống 2, `heading → body` từ 19 xuống 6 hoặc 8, `body → references` về 0.

Về ý nghĩa thống kê, em xin nói trung thực: v2 so với v1 có ý nghĩa trên test (McNemar p = 0,038); v2 so với LayoutLMv3 có ý nghĩa trên val (p = 0,006) nhưng chưa đạt trên test (p = 0,12); và trên val, v2 lại sai nhiều hơn v1 (279 so với 256).

Hạn chế lớn nhất là `body_text → equation` tăng lên 53, chưa có ablation từng thành phần, và chỉ chạy một seed. Hướng tiếp theo là ablation `use_rel_bias`, thêm đặc trưng phân biệt dòng văn ngắn với công thức, và chạy nhiều seed."

🎤 (Câu chốt) "Tóm lại, con đường từ LayoutLMv3 đến LayoutNet v2 là: **giữ nguyên bộ não pre-train, cho nó thêm 'mắt' đọc thông tin PDF ở đầu vào, thêm 'tư duy theo khối' ở đầu ra, và mỗi bước đều xuất phát từ một lỗi đo được**. Em xin cảm ơn thầy và các bạn."

---

## Phụ lục A. Bảng tra nhanh số liệu khi bị hỏi

| Thành phần | Vị trí | Kích thước | Tham số |
|---|---|---|---|
| size_emb | đầu vào, cộng vào word emb | 9 × 768 | 6.912 |
| bold_emb / italic_emb | như trên | 3 × 768 mỗi bảng | 2.304 mỗi bảng |
| font_emb | như trên | 6 × 768 | 4.608 |
| region_emb | như trên | 7 × 768 | 5.376 |
| docpos_emb | v1: đầu vào · v2: Block Head | 6 × 768 | 4.608 |
| region_kind_emb (v2) | đầu vào | 5 × 768 | 3.840 |
| region_dens_emb (v2) | đầu vào | 6 × 768 | 4.608 |
| box_proj | Block Head | Linear 4 → 768 | 3.840 |
| Transformer block | Block Head | 2 lớp, 8 head, FFN 1024 | 7.880.192 |
| dist_scale (v1) | Block Head | 8 | 8 |
| rel_mlp (v2) | Block Head | 8 → 64 → 8 | 1.096 |
| LayerNorm + out | Block Head | 768 → 12 | 10.764 |
| **Tổng phần mới** | | | **v1 7.920.916 · v2 7.930.452** |

Tính nhanh Transformer: mỗi lớp có attention 4 × (768 × 768 + 768) = 2.362.368, FFN 768 × 1024 + 1024 + 1024 × 768 + 768 = 1.574.656, 2 LayerNorm = 3.072, tổng 3.940.096; hai lớp = 7.880.192.

## Phụ lục B. Câu hỏi dự phòng

- **"Thêm embedding thì cần pre-train lại không?"** → Không. Khởi tạo 0 nên bước đầu bằng B2; các bảng mới học trong lúc fine-tune.
- **"Nếu PDF là ảnh scan, không có font thì sao?"** → Các mã rơi về nhóm 'không rõ' hoặc 'không trên đồ họa'. Mô hình vẫn còn chữ, vị trí và ảnh như B2. Phạm vi PaperGuard là PDF sinh từ LaTeX/Word nên trường hợp này hiếm.
- **"Sao v1 có macro F1 cao nhất mà vẫn chọn v2?"** → Macro F1 tính theo từ và lấy trung bình đều các lớp. v2 ít block sai nhất, MCC và tỉ lệ trang đúng hoàn toàn cao nhất, và sửa lỗi hệ thống `table → figure` mà v1 gây ra. Đây là thứ Format Engine cần.
- **"Tại sao Block Head 8 head mà encoder 12 head?"** → Block Head là module độc lập, không dùng trọng số pre-train. 8 head × 96 chiều đủ cho ≤ 256 block, và cũng là số head mà MLP quan hệ của v2 sinh bias.
- **"Tăng tham số 6% thì cải thiện có phải chỉ do mô hình to hơn?"** → 99,7% phần mới nằm ở Block Head, chạy trên vector block chứ không thêm năng lực cho encoder. Từ v1 lên v2 chỉ thêm 9.536 tham số mà lỗi giảm 252 → 220, cho thấy cải thiện đến từ thông tin và cấu trúc, không phải từ kích thước. Tuy vậy, cần ablation để khẳng định chắc chắn.

## Phụ lục C. Bảng so sánh chi tiết từng thành phần

Xem file riêng [bang_so_sanh_layoutnet.md](bang_so_sanh_layoutnet.md): 2 bảng LayoutLMv3 → v1 và v1 → v2, với ý nghĩa từng hàng của mỗi bảng embedding, nhãn được lợi, kết quả, và lập luận vì sao DocPos được chuyển vào Block Head.
