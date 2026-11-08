# Kiến trúc 3 model của PaperGuard – Model 1 (Layout Recognition)

Tài liệu dành cho người **chưa biết gì về kiến trúc model**. Đọc theo thứ tự: bảng tổng quan → chi tiết từng model → bảng "thay đổi gì" → **giải thích thuật ngữ** ở cuối (các từ in **đậm** trong bài đều có ở phần thuật ngữ).

---

## 0. Bài toán model phải giải

Đầu vào: **một trang PDF** của bài báo khoa học.
Đầu ra: **nhãn cho từng chữ / từng khối chữ** trên trang, thuộc 12 loại:

| Nhãn | Nghĩa | Nhãn | Nghĩa |
|---|---|---|---|
| `title` | tiêu đề bài | `caption` | chú thích hình/bảng ("Fig. 1 …", "Table 2 …") |
| `author_block` | tên tác giả, đơn vị | `figure` | hình vẽ / biểu đồ |
| `abstract_block` | phần tóm tắt | `table` | bảng số liệu |
| `keywords_block` | từ khoá | `equation` | công thức toán |
| `section_heading` | tiêu đề mục ("1 Introduction") | `references_block` | danh mục tài liệu tham khảo |
| `body_text` | đoạn văn thường | `ignore` | header/footer/số trang (bỏ qua) |

Cả 3 model **không phải tự đọc chữ từ ảnh** (không làm OCR): chữ và toạ độ của từng chữ được lấy trực tiếp từ file PDF bằng thư viện PyMuPDF. Việc của model là **đoán nhãn**.

---

## 1. Bảng tổng quan

| | **B1 – LiLT** | **B2 – LayoutLMv3** | **P1 – PGLayoutNet** (model của nhóm) |
|---|---|---|---|
| Tên đầy đủ | **L**anguage-**i**ndependent **L**ayout **T**ransformer | LayoutLM version 3 (*Pre-training for Document AI with Unified Text and Image Masking*) | **P**aper**G**uard **Layout Net**work |
| Nguồn | Wang, Jin, Ding – ACL 2022 (SCUT) | Huang và cộng sự – ACM Multimedia 2022 (Microsoft) | Nhóm PaperGuard xây trên B2 |
| Checkpoint dùng | `SCUT-DLVCLab/lilt-roberta-en-base` | `microsoft/layoutlmv3-base` | `microsoft/layoutlmv3-base` + phần thêm mới |
| Đầu vào | Chữ + vị trí | Chữ + vị trí + **ảnh trang** | Chữ + vị trí + ảnh trang + **font, vùng hình vẽ, vị trí trang trong bài** |
| Kiến trúc lõi | **2 luồng Transformer** song song (luồng chữ + luồng vị trí) trao đổi với nhau | **1 Transformer chung** cho chữ và ảnh | Như B2 + **embedding mới** ở đầu vào + **Block Context Head** ở đầu ra |
| Số lớp Transformer | 12 (mỗi luồng) | 12 | 12 (+ 2 lớp ở Block Head) |
| Số tham số | ≈ 130 triệu | ≈ 126 triệu | ≈ 134 triệu |
| Đơn vị phân loại | Từng **token** | Từng **token** | Token **và** khối chữ (**block**) |
| Hàm loss | **Cross-entropy** | Cross-entropy | **Focal loss** (token + block) |
| Kết quả test (block chữ, 11 lớp) | 320 block sai, MCC 0,971 | 244 block sai, MCC 0,978 | *đang train* |

---

## 2. B1 – LiLT (Language-independent Layout Transformer)

### Ý tưởng
Tách việc hiểu **nội dung chữ** và hiểu **vị trí trên trang** thành 2 "luồng" riêng, cho chúng trao đổi thông tin ở mỗi lớp. Không dùng ảnh.

### Sơ đồ
```
 chữ:  "1"  "Introduction"  "Deep" ...           vị trí: [x0,y0,x1,y1] của từng chữ
          │                                              │
   Tokenizer (tách chữ thành token)                       │
          ▼                                              ▼
 ┌───────────────────────┐                 ┌───────────────────────┐
 │ Text Embedding (768)  │                 │ Layout Embedding (192)│
 └──────────┬────────────┘                 └──────────┬────────────┘
            ▼                                         ▼
 ┌───────────────────────┐   chia sẻ điểm  ┌───────────────────────┐
 │ Luồng chữ: 12 lớp     │◄──attention───►│ Luồng vị trí: 12 lớp  │   ← BiACM
 │ Transformer (RoBERTa) │                 │ Transformer (nhỏ)     │
 └──────────┬────────────┘                 └──────────┬────────────┘
            └──────────── ghép 2 luồng ──────────────┘
                              ▼
                 Classifier (Linear) → 12 nhãn cho mỗi token
```

### Thành phần
| Thành phần | Làm gì | Giải thích dễ hiểu |
|---|---|---|
| Tokenizer | Tách chữ thành **token** | "Introduction" → 1 token; từ lạ có thể bị tách thành 2–3 mảnh |
| Text Embedding | Biến mỗi token thành 1 vector 768 số | "Mã hoá" nghĩa của từ thành con số |
| Layout Embedding | Biến toạ độ (x0, y0, x1, y1) thành vector 192 số | "Mã hoá" vị trí: trên/dưới, trái/phải, to/nhỏ |
| Luồng chữ (Text flow) | 12 lớp Transformer, khởi tạo từ RoBERTa | Hiểu ngữ nghĩa câu |
| Luồng vị trí (Layout flow) | 12 lớp Transformer nhỏ | Hiểu bố cục trang |
| **BiACM** | Hai luồng dùng chung điểm attention | Luồng chữ biết "từ này nằm ở đâu", luồng vị trí biết "từ này nghĩa gì" |
| Classifier | 1 lớp Linear → 12 nhãn | Ra quyết định nhãn cho từng token |

**Điểm mạnh:** nhẹ, nhanh (43 ms/trang), tốt ở lớp nhận biết bằng nội dung chữ (`abstract_block`, `references_block`).
**Điểm yếu:** không nhìn ảnh → kém ở lớp cần nhìn hình dạng (`table`, `equation`, chữ trong hình).

---

## 3. B2 – LayoutLMv3

### Ý tưởng
Đưa **chữ, vị trí và ảnh trang** vào **cùng một Transformer** để mọi token chữ có thể "nhìn" các mảnh ảnh và ngược lại.

### Sơ đồ
```
 chữ + vị trí                                       ảnh trang (thu nhỏ 224×224)
      │                                                     │
 ┌────────────────────────────────────┐        cắt thành 14×14 = 196 mảnh (patch) 16×16 pixel
 │ Word Embedding        (nghĩa từ)   │                     │
 │ + 1D Position Embedding (thứ tự)   │        Linear Projection → 196 vector 768 số
 │ + 2D Layout Embedding  (toạ độ)    │        + Position Embedding của mảnh ảnh
 └──────────────┬─────────────────────┘                     │
                └──────────── nối thành 1 dãy ──────────────┘
                     [≤512 token chữ] + [196 mảnh ảnh]
                                  ▼
            ┌──────────────────────────────────────────┐
            │ 12 lớp Transformer (768 chiều, 12 head)  │
            │ self-attention có thêm 1D & 2D relative  │
            │ position bias                            │
            └──────────────────┬───────────────────────┘
                               ▼  (chỉ lấy phần token chữ)
            Classification Head: Dense → tanh → Dropout → Linear → 12 nhãn / token
                               ▼
                       Loss: Cross-entropy
```

### Thành phần
| Thành phần | Làm gì | Giải thích dễ hiểu |
|---|---|---|
| Word Embedding | Token → vector 768 | Nghĩa của từ |
| 1D Position Embedding | Thứ tự của token trong dãy (0, 1, 2, …) | "Đây là từ thứ mấy" |
| 2D Layout Embedding | Toạ độ x0, y0, x1, y1, rộng, cao → vector | "Từ này nằm ở đâu trên trang" |
| Image Patch Embedding | Ảnh 224×224 cắt 196 mảnh, mỗi mảnh → vector 768 | Biến ảnh thành "các từ hình ảnh" (không dùng CNN) |
| Transformer Encoder (12 lớp) | Self-attention giữa tất cả token chữ và mảnh ảnh | Mỗi token xem mọi token khác + mọi mảnh ảnh để hiểu ngữ cảnh |
| Relative position bias | Cộng thêm điểm theo khoảng cách 1D/2D vào attention | Token gần nhau thì "chú ý" nhau nhiều hơn |
| Classification Head | Dense + tanh + Dropout + Linear | Từ vector của token → điểm cho 12 nhãn |
| Pre-training (MLM, MIM, WPA) | Đã được Microsoft huấn luyện sẵn trên 11 triệu trang tài liệu | Nhóm chỉ **fine-tune** lại cho 12 nhãn của PaperGuard |

**Điểm mạnh:** ít lỗi nhất trong 2 baseline (244 block), tốt ở `table`, `equation`, `figure`, `caption`; độ tin cậy dự đoán đáng tin (ECE 0,014).
**Điểm yếu:**
- ảnh chỉ 224×224 → không thấy chữ **đậm**, **font toán**, nét vẽ nhỏ;
- mỗi token phân loại **độc lập**, không biết "khối chữ" (block);
- chỉ thấy 1 trang lẻ → không biết trang đó ở **đầu hay cuối bài** (nhầm `abstract`, `references`);
- nhóm lỗi lớn nhất: `equation → body_text` (62), `section_heading → body_text` (19).

---

## 4. P1 – PGLayoutNet (model của nhóm)

### Ý tưởng
Giữ nguyên "bộ não" của B2 (12 lớp Transformer đã pre-train), **sửa 3 chỗ** để bổ sung đúng những thông tin B2 đang thiếu — mỗi chỗ sửa gắn với một nhóm lỗi đo được trên tập test.

### Sơ đồ (màu ◆ = phần mới)
```
 chữ + vị trí + ảnh trang (như B2)              thông tin lấy thêm từ PDF
      │                                                  │
 ┌──────────────────────────────────────────────────────────────────┐
 │ EMBEDDING  = Word + 1D Pos + 2D Layout              (như B2)     │
 │            ◆ + Style Embedding     (cỡ chữ, đậm, nghiêng, font)  │
 │            ◆ + Graphic Embedding   (có nằm trên hình vẽ không)   │
 │            ◆ + Doc-Position Emb.   (trang đầu/giữa/cuối bài)     │
 └──────────────────────────┬───────────────────────────────────────┘
                            ▼
            12 lớp Transformer + 196 mảnh ảnh          (như B2)
                            ▼
      ┌─────────────────────┴───────────────────────┐
      ▼                                             ▼
 Token Head (như B2)                    ◆ BLOCK CONTEXT HEAD
 điểm 12 nhãn / token                     gộp token theo khối PDF (mean pooling)
      │                                   + vị trí khối
      │                                   → 2 lớp Transformer giữa các khối
      │                                     (attention có bias theo khoảng cách 2D)
      │                                   → điểm 12 nhãn / khối
      └──────────────── (+) cộng ◄────────── trả điểm khối về từng token
                            ▼
              ◆ Loss = Focal loss(token) + Focal loss(block)
```

### Thành phần mới và lý do
| # | Thành phần mới | Vị trí | Thông tin bổ sung | Nhóm lỗi của B2 muốn giảm |
|---|---|---|---|---|
| 1 | **Style Embedding** (4 bảng: cỡ chữ 9 mức, đậm, nghiêng, nhóm font 5 loại) | Đầu vào | Font đọc trực tiếp từ PDF | `equation → body_text` (62), `section_heading → body_text` (19) |
| 2 | **Graphic-Context Embedding** (7 mức) | Đầu vào | Chữ có nằm trên vùng hình vẽ không, vùng lớn cỡ nào | Chữ trong hình bị nhầm thành body/table/equation (~77) |
| 3 | **Document-Position Embedding** (5 mức) | Đầu vào | Trang 1 / đầu / giữa / cuối / trang cuối | `abstract_block` (precision 0,911), `references_block → body_text` (11) |
| 4 | **Block Context Head** (2 lớp Transformer, 8 head) | Đầu ra | Quan hệ giữa các khối chữ trên trang | Nhãn lẫn lộn trong 1 khối, `caption ↔ table`, tiêu đề ngắn |
| 5 | **Focal loss** (γ = 2) | Hàm loss | Tập trung vào mẫu khó / lớp hiếm | `title`, `keywords`, `abstract` |

Bằng chứng tín hiệu mới có ích (đo trên tập val):

| Tín hiệu | Ở lớp bị nhầm | Ở `body_text` |
|---|---|---|
| In đậm | `section_heading` 88% | 1% |
| Font toán | `equation` 59% | 7% |
| Nằm trên hình vẽ | `figure` 90% | 1% |

### Nguyên tắc thiết kế để thí nghiệm công bằng
- **Zero-initialization:** mọi embedding mới và lớp ra của Block Head bắt đầu bằng 0 → lúc bắt đầu train, P1 **giống hệt B2**; mọi cải thiện về sau là do phần mới học được.
- **Residual:** điểm của Block Head được *cộng thêm* vào điểm của Token Head, không thay thế → nếu Block Head không có ích, model vẫn tốt như B2.
- **Cùng protocol** với B1/B2: cùng dữ liệu, cùng chia train/val/test theo bài, AdamW, learning rate 3e-5, cosine, batch 16, tối đa 20 epoch, early stopping 5, fp16, không augmentation, GPU 2×T4.

---

## 5. Bảng "thay đổi gì" giữa 3 model

| Khối | B1 – LiLT | B2 – LayoutLMv3 | P1 – PGLayoutNet |
|---|---|---|---|
| Embedding chữ | ✅ | ✅ | ✅ |
| Embedding vị trí (bbox) | ✅ (luồng riêng) | ✅ (cộng chung) | ✅ |
| Ảnh trang | ❌ | ✅ 224×224 | ✅ 224×224 |
| Font (cỡ, đậm, nghiêng, nhóm font) | ❌ | ❌ | ◆ ✅ |
| Vùng hình vẽ | ❌ | ❌ | ◆ ✅ |
| Vị trí trang trong bài | ❌ | ❌ | ◆ ✅ |
| Encoder | 2 luồng × 12 lớp + BiACM | 1 luồng 12 lớp chữ + ảnh | Như B2 |
| Head | Linear / token | Dense–tanh–Linear / token | Như B2 **+ ◆ Block Context Head** |
| Loss | Cross-entropy | Cross-entropy | ◆ Focal (token + block) |
| Hậu xử lý | Nhãn block = đa số nhãn token | Như B1 | Như B1 (Block Head đã học sẵn tính nhất quán khối) |

---

## 6. Giải thích thuật ngữ

| Thuật ngữ | Giải thích |
|---|---|
| **Token** | Mảnh chữ nhỏ nhất model xử lý. Một từ có thể là 1 token ("table") hoặc bị tách thành nhiều token ("LayoutLMv3" → "Layout", "LM", "v", "3"). |
| **Tokenizer** | Công cụ tách chữ thành token và đổi mỗi token thành 1 số (id) trong từ điển. |
| **Embedding** | Cách đổi một thứ rời rạc (một token, một toạ độ, "chữ đậm") thành một **vector** (dãy số, ví dụ 768 số). Model chỉ làm việc với số. Bảng embedding là bảng tra: mỗi giá trị → một vector, được **học** trong lúc train. |
| **Vector / chiều (dimension)** | Dãy số mô tả một token. "768 chiều" = dãy 768 số. |
| **bbox (bounding box)** | Hình chữ nhật bao quanh một chữ, ghi bằng 4 số: (x0, y0) góc trên-trái, (x1, y1) góc dưới-phải. Ở đây đổi về thang 0–1000. |
| **Transformer** | Kiến trúc mạng nơ-ron gồm nhiều **lớp** giống nhau; mỗi lớp có *self-attention* + *mạng truyền thẳng* (feed-forward). Là nền tảng của BERT, GPT, LayoutLM… |
| **Lớp (layer)** | Một tầng xử lý. Dữ liệu đi qua 12 lớp nối tiếp, mỗi lớp làm thông tin "hiểu sâu" hơn. |
| **Self-attention** | Cơ chế để mỗi token **nhìn tất cả token khác** và quyết định nên "chú ý" token nào. Ví dụ token "Table" chú ý tới dãy số bên dưới để biết vùng đó là bảng. |
| **Head (trong attention)** | Self-attention chạy song song nhiều "góc nhìn" (12 head ở B2, 8 head ở Block Head); mỗi head có thể học một kiểu quan hệ khác nhau. |
| **Attention bias / relative position bias** | Điểm cộng thêm vào attention theo khoảng cách. Bias âm theo khoảng cách → khối ở xa ít được chú ý hơn. |
| **Patch (mảnh ảnh)** | Ảnh được cắt thành các ô vuông nhỏ 16×16 pixel; mỗi ô được coi như một "từ hình ảnh". |
| **Linear / Dense** | Lớp nhân với ma trận trọng số: biến vector này thành vector khác (ví dụ 768 số → 12 điểm cho 12 nhãn). |
| **tanh, Dropout** | *tanh*: hàm phi tuyến ép giá trị về khoảng (−1, 1). *Dropout*: khi train tắt ngẫu nhiên một phần số để model không học vẹt. |
| **Classifier / Head (đầu ra)** | Phần cuối của model, biến vector thành **điểm (logit)** cho từng nhãn; nhãn có điểm cao nhất là dự đoán. |
| **Logit** | Điểm thô của mỗi nhãn trước khi đổi thành xác suất (qua *softmax*). |
| **Pre-training / Fine-tuning** | *Pre-training*: hãng lớn huấn luyện sẵn model trên hàng triệu tài liệu để model "hiểu" tài liệu nói chung. *Fine-tuning*: nhóm huấn luyện tiếp trên dữ liệu PaperGuard để model học 12 nhãn riêng. |
| **MLM / MIM / WPA** | 3 bài tập pre-training của LayoutLMv3: đoán từ bị che (*Masked Language Modeling*), đoán mảnh ảnh bị che (*Masked Image Modeling*), đoán từ có khớp với mảnh ảnh tương ứng không (*Word-Patch Alignment*). |
| **RoBERTa** | Model ngôn ngữ (họ BERT) của Meta; LiLT dùng nó làm luồng chữ. |
| **BiACM** | *Bi-directional Attention Complementation Mechanism* của LiLT: luồng chữ và luồng vị trí cộng điểm attention của nhau ở mỗi lớp để trao đổi thông tin. |
| **Block (khối chữ)** | Nhóm dòng chữ liền nhau mà PDF đã gom sẵn (một đoạn văn, một tiêu đề, một chú thích). Format Engine làm việc trên block. |
| **Mean pooling** | Lấy trung bình các vector token trong cùng một block → 1 vector đại diện cho cả block. |
| **Residual** | Cộng phần mới vào kết quả cũ thay vì thay thế; nếu phần mới vô dụng, kết quả cũ vẫn giữ nguyên. |
| **Zero-initialization** | Khởi tạo trọng số của phần mới bằng 0, để lúc bắt đầu train model mới giống hệt model cũ. |
| **Loss / hàm mất mát** | Con số đo model đoán sai bao nhiêu; train = điều chỉnh trọng số để loss giảm. |
| **Cross-entropy** | Loss chuẩn cho phân loại: phạt nặng khi model gán xác suất thấp cho nhãn đúng. |
| **Focal loss** | Biến thể của cross-entropy (γ = 2): **giảm trọng số mẫu dễ** (đã đoán đúng chắc chắn) để model dồn sức vào mẫu khó và lớp hiếm. |
| **Epoch / early stopping** | *Epoch*: model xem hết dữ liệu train một lượt. *Early stopping*: dừng sớm nếu điểm trên tập val không tăng sau 5 epoch, tránh học vẹt (overfit). |
| **Overfit** | Model thuộc lòng dữ liệu train nhưng làm kém trên dữ liệu mới. |
| **Tham số (parameter)** | Các con số model học được trong lúc train; "126 triệu tham số" là độ lớn của model. |
| **Train / Val / Test** | 640 bài để học / 80 bài để chọn model tốt nhất / 80 bài chỉ dùng để chấm điểm cuối cùng. Chia theo **bài** để model không "thấy trước" bài trong tập test. |
| **MCC, ECE, McNemar** | *MCC*: điểm tương quan giữa dự đoán và đáp án (1 = hoàn hảo), ổn định khi các lớp lệch số lượng. *ECE*: độ lệch giữa "độ tự tin" và "độ đúng" thực tế (càng nhỏ càng tốt). *McNemar*: kiểm định thống kê xem chênh lệch giữa 2 model có phải do may mắn không. |
