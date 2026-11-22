# Hướng dẫn cài đặt PaperGuard

Dành cho thành viên clone repo về máy để chạy nền tảng (Windows, macOS hoặc Linux).
Làm theo thứ tự, mất khoảng 15–20 phút (phần lớn là thời gian tải thư viện).

## 1. Cần có trước

| Công cụ | Phiên bản | Kiểm tra |
|---|---|---|
| Git | bất kỳ | `git --version` |
| Python | **3.11** (3.12 cũng được) | `python --version` |
| Node.js | 20 trở lên | `node --version` |
| GPU NVIDIA | không bắt buộc | chạy được trên CPU, chỉ chậm hơn (GPU RTX 3050: khoảng 2 s/bài) |

## 2. Nhận file từ trưởng nhóm

Repo **không** chứa các file lớn và khoá bí mật. Xin trưởng nhóm:

| Nhận gì | Bắt buộc? | Đặt vào đâu |
|---|---|---|
| Thư mục checkpoint `final/` của PGLayoutNet (~515 MB, 6 file: `config.json`, `model.safetensors`, `processor_config.json`, `tokenizer.json`, `tokenizer_config.json`, `training_args.bin`) | **Bắt buộc** | `research/layoutnet/outputs/kaggle_runs/v1_pg-p2-pglayoutnet/p2_pglayoutnet/final/` |
| OpenAlex API key | Nên có | `platform/backend/.env` (bước 5) |
| Dữ liệu nghiên cứu (`research/datasets/`, `research/layoutnet/outputs/data_v2/`) | Chỉ khi làm model hoặc chạy đánh giá | đúng các đường dẫn đó |

## 3. Clone repo

```bash
git clone https://github.com/HaoTrieuQuoc/PaperGuard.git
cd PaperGuard
```

Mọi lệnh bên dưới chạy từ thư mục gốc `PaperGuard/`, trừ khi có ghi khác.

## 4. Cài backend (Python)

Tạo môi trường ảo:

```bash
python -m venv .venv
```

Kích hoạt môi trường. Windows (PowerShell):

```powershell
.venv\Scripts\Activate.ps1
```

macOS / Linux:

```bash
source .venv/bin/activate
```

Cài PyTorch **trước**, chọn một trong hai:

```bash
pip install torch --index-url https://download.pytorch.org/whl/cu126
```

(máy có GPU NVIDIA)

```bash
pip install torch --index-url https://download.pytorch.org/whl/cpu
```

(máy không có GPU)

Sau đó cài phần còn lại:

```bash
pip install -r platform/backend/requirements.txt
```

## 5. Tạo file khoá `.env`

Copy file mẫu:

```bash
cp platform/backend/.env.example platform/backend/.env
```

(Windows PowerShell: `Copy-Item platform\backend\.env.example platform\backend\.env`)

Mở `.env` và điền ít nhất:

```
PAPERGUARD_OPENALEX_KEY=<key nhận từ trưởng nhóm hoặc tự đăng ký miễn phí ở openalex.org>
PAPERGUARD_CONTACT_EMAIL=<email của bạn, không bắt buộc, giúp Crossref trả lời nhanh hơn>
```

File này đã nằm trong `.gitignore`, **không bao giờ commit nó**. Không có key app vẫn chạy, nhưng module
References chỉ tra được rất ít tài liệu mỗi ngày. Các biến khác (cổng, thiết bị, thư mục model) có giải thích
ngay trong `.env.example`.

Máy đã có `configs/secrets.yaml` từ trước vẫn chạy bình thường; biến môi trường và `.env` được ưu tiên hơn nó.

## 6. Build giao diện web

```bash
cd platform/web
npm install
npm run build
cd ../..
```

## 7. Chạy

```bash
python platform/backend/run.py
```

Mở http://127.0.0.1:8000. Lần đầu khởi động mất khoảng 10–30 giây để nạp model, sau đó tải thử một file PDF
bài LNCS để kiểm tra.

## 8. Kiểm tra cài đặt

```bash
cd platform/backend
python -m pytest
```

Thiếu checkpoint hoặc PDF mẫu trong `research/datasets/` thì một số test sẽ được **bỏ qua (skipped)**, không phải lỗi.

## Khi sửa code

| Việc | Lệnh |
|---|---|
| Sửa giao diện, xem thay đổi ngay | chạy server (bước 7), rồi `cd platform/web && npm run dev` → http://localhost:5173 |
| Sửa rule Format | `platform/backend/src/paperguard/format_engine/rules/` và `configs/templates/springer_lncs.yaml` |
| Cập nhật trang rubric | `python platform/backend/scripts/build_rubric_page.py` |
| Đánh giá trên 80 bài test (cần dữ liệu nghiên cứu) | `python platform/backend/scripts/evaluate_format.py` |

Cấu trúc thư mục: xem [README.md](README.md).

## Lỗi thường gặp

| Hiện tượng | Cách xử lý |
|---|---|
| `checkpoint ... not found` / server không khởi động | kiểm tra đúng đường dẫn ở bước 2, thư mục `final/` phải chứa trực tiếp `model.safetensors` |
| Trang trắng ở http://127.0.0.1:8000 | chưa build web: làm lại bước 6 |
| `Activate.ps1 cannot be loaded` (Windows) | chạy `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` một lần |
| Cổng 8000 đang bị dùng | đặt `PAPERGUARD_PORT=8001` trong `.env` (hoặc `server.port` trong `platform.yaml`) |
| Chạy chậm dù có GPU | `python -c "import torch; print(torch.cuda.is_available())"` phải in `True`; nếu `False`, cài lại torch bản CUDA |
| Thiếu bộ nhớ GPU | đặt `layout.batch_size: 4` hoặc `layout.device: cpu` trong `platform.yaml` |
| References báo "offline" | kiểm tra mạng và key trong `.env` |
