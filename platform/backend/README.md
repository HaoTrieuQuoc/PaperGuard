# PaperGuard platform

Nền tảng chạy local để kiểm tra bài báo khoa học. Bản này có **chức năng 1: Check Format** cho template
**Springer LNCS**. Hệ thống dùng LayoutNet v2 để nhận diện cấu trúc bài, sau đó chạy 56 rule định dạng.
Ba chức năng còn lại (Consistency, References, Memory) đã có chỗ trên giao diện và sẽ đọc lại cùng PaperIR.

```
PDF ─► Đọc PDF (PyMuPDF, 4 tiến trình) ─► LayoutNet v2 (GPU fp16) ─► PaperIR ─► Check Format (56 rule) ─► báo cáo
         từ · bbox · font · lệnh vẽ          12 nhãn / từ, block        tên bài, đề mục,     YAML template      điểm + phát hiện
         ảnh 224×224 render trực tiếp                                    caption, hình/bảng,                     kèm trang + bbox
                                                                         công thức, tài liệu
```

## Chạy

Cần Python 3.11, Node 20+ và checkpoint LayoutNet v2 tại
`research/layoutnet/outputs/kaggle_runs/v1_pg-p2-pglayoutnet/p2_pglayoutnet/final` (đường dẫn nằm trong `configs/platform.yaml`).

```bash
pip install -r requirements.txt            # cài bản torch CUDA trước nếu có GPU (xem đầu file)
cd ../web && npm install && npm run build      # build giao diện một lần
cd ../backend && python run.py                      # http://127.0.0.1:8000
```

Khi sửa giao diện, chạy `python run.py` và `cd ../web && npm run dev` (http://localhost:5173, tự proxy `/api` sang :8000).

Chạy test: `python -m pytest tests`. Đánh giá trên 80 bài test: `python scripts/evaluate_format.py`, kết quả ở
[docs/platform/format_eval.md](../../docs/platform/format_eval.md).

## Cấu trúc thư mục

| Đường dẫn | Vai trò |
|---|---|
| `configs/platform.yaml` | thiết bị, checkpoint, số tiến trình parse, cổng; backend `local` hoặc `remote` |
| `configs/templates/springer_lncs.yaml` | mọi ngưỡng của rule (cỡ chữ, vùng chữ, giới hạn trang…), tách khỏi code |
| `src/paperguard/parsing/` | đọc PDF: từ, font, cỡ chữ, vùng đồ hoạ (bản sao y hệt parser lúc train), font nhúng |
| `src/paperguard/layout/` | LayoutNet v2: đặc trưng, model, engine suy luận tối ưu, attention SDPA |
| `src/paperguard/ir/builder.py` | PaperIR: block, front matter, đề mục, caption, vùng hình/bảng, công thức, tham chiếu, tài liệu |
| `src/paperguard/format_engine/` | rule engine + 56 rule theo 7 nhóm |
| `src/paperguard/api/` | FastAPI: hàng đợi job, lưu kết quả, render trang, `/v1/layout` |
| `../web/` | giao diện React + Vite (TypeScript) |
| `tests/` | 34 test: engine khớp tokenizer gốc, attention nhanh cho cùng nhãn, 25 lỗi cài sẵn, lỗi sửa thẳng trên PDF |

## Tốc độ

Đo trên RTX 3050 Laptop 4 GB, 80 bài test (1.404 trang), xem `docs/format_eval.md`:
khoảng **2 s một bài**, tức 116 ms/trang (đọc PDF 46, LayoutNet 56, PaperIR 12, rule 3).

Các tối ưu, mỗi bước đều được kiểm tra là cho nhãn trùng 100% với dự đoán gốc của model trên Kaggle (40.350 từ):

| Bước | Model cho bài 22 trang |
|---|---|
| Ban đầu: fp16, batch 8, đệm mọi đoạn lên 512 token | 2,37 s |
| Bias vị trí 1D/2D tính một lần + `scaled_dot_product_attention` thay cho 12 lần cộng/softmax CogView | 1,35 s |
| Đệm bias một lần theo bội 16 (bỏ phép pad trong mỗi lớp) | 1,18 s |
| Gom đoạn cùng độ dài, chỉ đệm tới đoạn dài nhất của batch | 0,98 s |
| Bước chuẩn bị: gọi thẳng tokenizer Rust thay cho vòng lặp Python của HF (0,39 → 0,08 s) | tổng 1,05 s |

Ngoài ra: ảnh trang render thẳng ở 224×224, đọc PDF bằng 4 tiến trình được khởi động sẵn,
model nạp một lần lúc chạy server, và kết quả được cache theo SHA-256 của file.

## Rule

7 nhóm, 56 rule, mỗi rule có 3 mức: lỗi / cảnh báo / gợi ý. Mỗi rule trả về một trong các trạng thái:
đạt, không đạt, không áp dụng (ví dụ bài không có bảng), hoặc đã tắt. Danh sách đầy đủ xem ở `GET /api/rules`
hoặc tab Format → Checklist.

| Nhóm | Rule |
|---|---|
| Trang & bố cục (8) | khổ trang, khổ thống nhất, một cột, vùng chữ 122 × 193 mm, tràn lề, giới hạn trang, có lớp chữ |
| Phần đầu bài (10) | tên bài 14 pt đậm, Title Case, tác giả, “Abstract.” 150–250 từ 9 pt, “Keywords:”, thứ tự |
| Đề mục (10) | mục bắt buộc, thứ tự, đánh số cấp 1/2 liên tục, “1 Intro” không dấu chấm, chỉ References/Ack… không số, 12/10 pt đậm, tối đa 2 cấp số, đề mục mồ côi |
| Hình & bảng (12) | “Fig.”/“Table”, dấu sau số, đánh số liên tục, caption bảng ở trên / hình ở dưới, 9 pt, nhãn đậm, được nhắc tới, tham chiếu treo, vị trí so với lần nhắc, thiếu caption |
| Công thức (2) | đánh số (1), (2)… liên tục, tham chiếu “Eq. (n)” có thật |
| Kiểu chữ & font (6) | thân bài 10 pt, không thu nhỏ cục bộ, font có chân thống nhất, font nhúng, không Type 3, chữ trong hình ≥ 6 pt |
| Tài liệu tham khảo (8) | “References” không số, đánh số 1..N, kiểu số thống nhất, có năm, tác giả “Họ, T.”, trùng lặp, 9 pt, DOI |

Ngưỡng được đối chiếu với 640 bài LNCS của tập train: thân bài trung vị 9,96 pt, tên bài 14,35 pt,
caption/abstract/references 8,97 pt, vùng chữ rộng 345,8 pt.

## Đưa lên cloud sau này

Model và phần còn lại tách nhau qua `LayoutEngine` / `RemoteLayoutEngine`.

- **Máy GPU trên cloud:** chạy `python run.py` như bình thường. Máy này phục vụ luôn `POST /v1/layout`.
- **Máy chạy web/API:** đặt `layout.backend: remote` và `layout.remote_url: https://<máy-gpu>:8000`
  trong `configs/platform.yaml`, hoặc dùng biến môi trường `PAPERGUARD_LAYOUT_BACKEND` và `PAPERGUARD_LAYOUT_URL`.
