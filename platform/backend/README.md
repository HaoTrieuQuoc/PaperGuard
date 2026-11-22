# PaperGuard platform

Nền tảng chạy local để giảng viên kiểm tra bài báo LNCS của sinh viên. Ba module dùng chung một PaperIR:
**Format** (78 rule theo template YAML), **References** (kiểm offline + tra Crossref/OpenAlex ở luồng nền) và
**Consistency** (Model 1 Field Tagger + Model 2 Field Compatibility Checker). Memory mới có chỗ trên giao diện.

```
PDF ─► parsing (PyMuPDF, 4 tiến trình) ─► layout: LayoutNet v2 (GPU fp16) ─► ir: PaperIR ─┬─► format_engine (78 rule)
                                                                                         ├─► consistency/fields (Model 1 + 2)
                                                                                         └─► references (offline, rồi online ở nền)
```

## Chạy

Cần Python 3.11, Node 20+, checkpoint LayoutNet v2 tại
`research/layoutnet/outputs/kaggle_runs/v1_pg-p2-pglayoutnet/p2_pglayoutnet/final` và hai model Consistency tại
`models/field_tagger`, `models/field_compat` (không lên git; nhận từ trưởng nhóm). Thiếu model Consistency thì
tab Consistency báo "chưa có model", các module khác vẫn chạy.

```bash
pip install -r requirements.txt                 # cài bản torch CUDA trước nếu có GPU (xem đầu file)
cp .env.example .env                            # điền key nếu có (xem "Cấu hình và secret")
cd ../web && npm install && npm run build       # build giao diện một lần
cd ../backend && python run.py                  # http://127.0.0.1:8000
```

Sửa giao diện: chạy `python run.py` và `cd ../web && npm run dev` (http://localhost:5173, tự proxy `/api` sang :8000).
Test: `python -m pytest tests -q` (209 test; test cần checkpoint hay PDF mẫu tự bỏ qua khi thiếu).
Đánh giá trên 80 bài test: `python scripts/evaluate_format.py`, kết quả ở
[docs/platform/format_eval.md](../../docs/platform/format_eval.md).

## Cấu trúc thư mục

| Đường dẫn | Vai trò |
|---|---|
| `run.py` | khởi động uvicorn (host/port từ cấu hình, `PORT` nếu có) |
| `.env.example` | mọi biến môi trường `PAPERGUARD_*`; copy thành `.env` (git-ignore) |
| `configs/platform.yaml` | mặc định không chứa secret: thiết bị, checkpoint, số tiến trình parse, cổng, References |
| `configs/templates/springer_lncs.yaml` | mọi ngưỡng của rule (cỡ chữ, vùng chữ, giới hạn trang…), tách khỏi code |
| `src/paperguard/config.py` | nạp cấu hình một chỗ: env > `.env` > `secrets.yaml` > `platform.yaml` |
| `src/paperguard/pipeline.py` | chạy các bước cho một bài, đo thời gian từng bước |
| `src/paperguard/api/app.py` | tạo app: lifespan (nạp LayoutNet, pool parse, JobManager, nạp sẵn model Consistency), middleware, web tĩnh |
| `src/paperguard/api/deps.py` | trạng thái dùng chung của process (`STATE`) và helper 404/409 |
| `src/paperguard/api/routes/` | HTTP theo nhóm: `system` (health, templates, rules, `/v1/layout`), `jobs` (upload, danh sách, xoá, xuất Excel), `reports` (result, references, consistency), `media` (PDF, ảnh trang, ảnh cắt bằng chứng) |
| `src/paperguard/services/` | việc không dính HTTP: `jobs.py` (hàng đợi, lưu file job, luồng tra cứu References), `render.py` (render trang/cắt vùng), `export.py` (Excel/CSV, đọc zip) |
| `src/paperguard/parsing/` | đọc PDF: từ, font, cỡ chữ, vùng đồ hoạ (bản sao y hệt parser lúc train), font nhúng |
| `src/paperguard/layout/` | AI module 1: LayoutNet v2 (`LayoutEngine` nạp một lần, hoặc `RemoteLayoutEngine` gọi máy khác) |
| `src/paperguard/ir/builder.py` | PaperIR: block, front matter, đề mục, caption, hình/bảng, công thức, tham chiếu, tài liệu |
| `src/paperguard/format_engine/` | Module 1: rule engine + 78 rule theo 7 nhóm |
| `src/paperguard/consistency/` | Module 2: `check_paper()` → câu + vị trí từ → `fields/` (AI module 2: `get_engine()` giữ Model 1 + 2 trong process, có khoá). Các file khác (`tables.py`, `claim_frames.py`, `anchor.py`…) là thư viện cho `research/` và test, app không gọi |
| `src/paperguard/references/` | Module 3: tách mục, trích dẫn, kiểm offline, client Crossref/OpenAlex/Semantic Scholar có cache |
| `models/` | weight Model 1, Model 2 (không lên git) |
| `data/` | job đã tải lên, cache References (không lên git) |
| `tests/`, `scripts/` | test pytest; script đánh giá, dựng trang rubric |

Mỗi job nằm trong `data/jobs/<id>/`: `input.pdf`, `job.json`, `result.json`, `references.json`, `consistency.json`,
`fields.json`, `pages/`. Job còn nguyên sau khi restart server.

## Cấu hình và secret

Thứ tự ưu tiên: biến môi trường thật > `platform/backend/.env` > `configs/secrets.yaml` (cách cũ, vẫn đọc) >
`configs/platform.yaml`. `.env` và `secrets.yaml` đều git-ignore; lịch sử git đã được quét, không có key nào.

| Biến | Ý nghĩa |
|---|---|
| `PAPERGUARD_OPENALEX_KEY` | key OpenAlex (miễn phí), thiếu thì References tra được rất ít mỗi ngày |
| `PAPERGUARD_CONTACT_EMAIL` | email cho "polite pool" của Crossref/OpenAlex, chỉ gửi tới hai dịch vụ này |
| `PAPERGUARD_S2_KEY` | key Semantic Scholar (khi `references.semantic_scholar: true`) |
| `PAPERGUARD_REFS_ONLINE` | `false` để chỉ kiểm offline |
| `PAPERGUARD_HOST`, `PAPERGUARD_PORT` (hoặc `PORT`) | địa chỉ server |
| `PAPERGUARD_DATA_DIR`, `PAPERGUARD_CONFIG` | thư mục dữ liệu, file cấu hình khác |
| `PAPERGUARD_CHECKPOINT`, `PAPERGUARD_DEVICE` | checkpoint LayoutNet, `auto`/`cuda`/`cpu` |
| `PAPERGUARD_LAYOUT_BACKEND`, `PAPERGUARD_LAYOUT_URL` | `local` hoặc `remote` + URL máy GPU |
| `PAPERGUARD_FIELD_TAGGER_DIR`, `PAPERGUARD_FIELD_COMPAT_DIR` | thư mục Model 1, Model 2 |

`GET /api/health` cho biết thiết bị, template và trạng thái model Consistency (`consistency_models`).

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

7 nhóm, 78 rule, mỗi rule có 3 mức: lỗi / cảnh báo / gợi ý. Mỗi rule trả về một trong các trạng thái:
đạt, không đạt, không áp dụng (ví dụ bài không có bảng), hoặc đã tắt. Danh sách đầy đủ xem ở `GET /api/rules`
hoặc tab Format → Checklist.

| Nhóm | Rule |
|---|---|
| Trang & bố cục (13) | khổ trang, khổ thống nhất, một cột, vùng chữ 122 × 193 mm, tràn lề, giới hạn trang, có lớp chữ |
| Phần đầu bài (17) | tên bài 14 pt đậm, Title Case, tác giả, “Abstract.” 150–250 từ 9 pt, “Keywords:”, thứ tự |
| Đề mục (16) | mục bắt buộc, thứ tự, đánh số cấp 1/2 liên tục, “1 Intro” không dấu chấm, chỉ References/Ack… không số, 12/10 pt đậm, tối đa 2 cấp số, đề mục mồ côi |
| Hình & bảng (13) | “Fig.”/“Table”, dấu sau số, đánh số liên tục, caption bảng ở trên / hình ở dưới, 9 pt, nhãn đậm, được nhắc tới, tham chiếu treo, vị trí so với lần nhắc, thiếu caption |
| Công thức (2) | đánh số (1), (2)… liên tục, tham chiếu “Eq. (n)” có thật |
| Kiểu chữ & font (7) | thân bài 10 pt, không thu nhỏ cục bộ, font có chân thống nhất, font nhúng, không Type 3, chữ trong hình ≥ 6 pt |
| Tài liệu tham khảo (10) | “References” không số, đánh số 1..N, kiểu số thống nhất, có năm, tác giả “Họ, T.”, trùng lặp, 9 pt, DOI |

Ngưỡng được đối chiếu với 640 bài LNCS của tập train: thân bài trung vị 9,96 pt, tên bài 14,35 pt,
caption/abstract/references 8,97 pt, vùng chữ rộng 345,8 pt.

## Triển khai

Model và phần còn lại tách nhau qua `LayoutEngine` / `RemoteLayoutEngine`.

- **Máy GPU trên cloud:** chạy `python run.py` như bình thường. Máy này phục vụ luôn `POST /v1/layout`.
- **Máy chạy web/API:** đặt `layout.backend: remote` và `layout.remote_url: https://<máy-gpu>:8000`
  trong `configs/platform.yaml`, hoặc dùng biến môi trường `PAPERGUARD_LAYOUT_BACKEND` và `PAPERGUARD_LAYOUT_URL`.
  Chỉ mở `/v1/layout` của máy GPU cho máy API (firewall/VPN), vì endpoint này không có xác thực.

Khi cho nhiều người dùng qua mạng:

- API **không có đăng nhập**. Giữ `PAPERGUARD_HOST=127.0.0.1` và đặt sau reverse proxy có xác thực (nginx/Caddy
  với basic auth hoặc SSO của trường), proxy tới `127.0.0.1:8000`, bật HTTPS ở proxy.
- Chạy **một** worker (`run.py` đã đặt `workers=1`): hàng đợi job và model nằm trong process.
- Secret qua biến môi trường của dịch vụ (systemd `EnvironmentFile=`, Docker `--env-file`) hoặc `.env`;
  không đưa key vào `platform.yaml`.
- Giới hạn tải lên: `server.max_upload_mb` (mặc định 60 MB); zip bị giới hạn số file và tổng dung lượng giải nén.
