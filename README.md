# PaperGuard

> **AI-Assisted Academic Paper Review Platform for Springer LNCS** — Tự động kiểm tra định dạng, xác minh tài liệu tham khảo, phát hiện bất nhất thực nghiệm và đối chiếu tương đồng ngữ nghĩa kèm giải thích AI.

**Live HTTPS (CloudFront):** `https://d3iqei3ta2gxzk.cloudfront.net` · **Chi tiết codebase:** [docs/PROJECT_OVERVIEW.md](docs/PROJECT_OVERVIEW.md) · **Kiến trúc AWS:** [docs/AWS_ARCHITECTURE.md](docs/AWS_ARCHITECTURE.md)

---

## 1. Overall Architecture (Kiến trúc tổng thể)

![PaperGuard AWS Cloud Architecture](docs/diagrams/paperguard-aws/paperguard-aws.png)

> Mở sơ đồ tương tác (bấm từng flow 1–5 và từng icon AWS): [docs/diagrams/paperguard-aws/paperguard-aws.html](docs/diagrams/paperguard-aws/paperguard-aws.html) · Records mode: [sources.md](docs/diagrams/paperguard-aws/paperguard-aws.sources.md) · [decisions.md](docs/diagrams/paperguard-aws/paperguard-aws.decisions.md)

---

## 2. Problem Statement (Vấn đề cần giải quyết)

Trong các học phần và đồ án nghiên cứu khoa học theo mẫu **Springer LNCS (`llncs.cls`, `splncs04`)**, giảng viên phải đọc và soát hàng chục đến hàng trăm bài báo PDF mỗi học kỳ. Quy trình thủ công gặp 4 điểm nghẽn lớn:

1. **Lỗi định dạng nhỏ nhưng tốn thời gian soát**: Sai khổ giấy, tràn lề, trang trắng sót, sai nhãn `Abstract.` / `Fig.` / `Table` (kể cả gõ nhầm ký tự đặc biệt như `Abtr@ct`, `Tbl`, `fix`), đánh số nhảy/trùng, hoặc đặt caption sai phía hình/bảng.
2. **Tài liệu tham khảo thiếu tin cậy**: Sinh viên dễ trích dẫn nguồn không tồn tại, sai năm/tác giả/DOI, hoặc liệt kê tài liệu nhưng không trích dẫn trong thân bài.
3. **Bất nhất số liệu & cấu hình thực nghiệm**: Các lỗi ẩn trong văn bản như `accuracy = 170.5%`, `batch size = 0.5`, `SGD` đi kèm `β2`, hoặc đo `PSNR` cho bài toán nhận dạng trên `ImageNet` rất khó phát hiện bằng mắt thường.
4. **Rủi ro sao chép & trùng lặp nội dung giữa các khóa/lớp**: Khó đối chiếu nhanh bài nộp mới với kho bài cũ và khó giải thích rõ đoạn nào trùng ý hay diễn đạt lại (paraphrase).

---

## 3. Proposed Solution (Giải pháp đề xuất)

**PaperGuard** giải quyết trọn vẹn 4 vấn đề trên bằng một nền tảng web tập trung gồm **4 module AI chuyên biệt**, chỉ rõ bằng chứng kèm tọa độ trực tiếp trên trang PDF và triển khai trên hạ tầng **AWS Cloud tối ưu chi phí**:

- **Module 1 - Format Engine**: Dùng `PGLayoutNet` phân vùng trang + `PaperIR` + 78 quy tắc Springer LNCS (`springer_lncs.yaml`), có thuật toán LIS chống lỗi dây chuyền đánh số, ghép cặp Hình/Bảng – Caption ưu tiên đúng hướng LNCS, bắt trang trống và bắt nhãn sai chính tả/ký tự đặc biệt.
- **Module 2 - Reference Checker**: Tách từng mục tài liệu, đối chiếu trích dẫn trong bài và xác minh trực tuyến song song qua **OpenAlex** + **Crossref** (kèm cache 30 ngày).
- **Module 3 - Consistency v2**: Kết hợp **Model 1 (`FieldTagger` + Hybrid Rules)** trích xuất 8 loại trường thực nghiệm và **Model 2 (`CompatChecker` SciBERT + Knowledge Rules)** phát hiện cặp giá trị bất thường/không tương thích.
- **Module 4 - Paper Memory v2**: Truy xuất 2 tầng (**BGE embeddings** trên kho 640 bài / 35.960 đoạn + **Cross-Encoder `stsb-roberta-base`** xác minh ngữ nghĩa) và nút **AI giải thích đoạn này** theo yêu cầu qua **OpenRouter (`@preset/memory-paperguard`)**.
- **Hạ tầng AWS CloudFront (không Elastic IP)**: Dùng **CloudFront Always Free (1 TB/tháng, HTTPS)** + **S3 Web (OAC)** + **EC2 `c7i.xlarge` IPv4 động** + **Lambda `auto_stop` (bật 10:00–13:00 & 15:00–22:00 ICT) & `origin_sync`** giúp loại bỏ phí Elastic IP 24/7 và đảm bảo HTTPS toàn trình.

---

## 4. End-to-End Workflow and Architecture (Luồng xử lý từng bước)

### 4.1. Luồng xử lý 1 bài báo PDF (AI Pipeline Workflow)

```mermaid
flowchart LR
    A["1. Upload PDF / ZIP (Batch)"] --> B["2. PDF Parsing (PyMuPDF)"]
    B --> C["3. Layout Detection (PGLayoutNet)"]
    C --> D["4. Build PaperIR (Front, Sections, Captions, Refs)"]

    D --> M1["5a. Format Engine (78 LNCS Rules)"]
    D --> M2["5b. Consistency v2 (FieldTagger + CompatChecker)"]
    D --> M3["5c. Reference Checker (OpenAlex + Crossref)"]
    D --> M4["5d. Paper Memory v2 (BGE + Cross-Encoder)"]

    M1 --> UI["6. Interactive Review UI (Overview + 4 Tabs + PDF Pins)"]
    M2 --> UI
    M3 --> UI
    M4 --> UI

    UI -->|"On-demand click"| RAG["7a. Grounded AI Explain (OpenRouter)"]
    UI -->|"Confirm & Export"| EXP["7b. Grading Status + Excel / CSV"]
```

**Diễn giải từng bước:**
1. **Upload**: Giảng viên tải lên 1 PDF, nhiều PDF hoặc file `.zip` gắn nhãn lớp (`batch`) qua giao diện web (`POST /api/jobs/batch`).
2. **Parsing**: `PyMuPDF` đọc toàn bộ từ, tọa độ bounding box, font, cỡ chữ, kiểu đậm/nghiêng và vùng hình/đường kẻ trên từng trang.
3. **Layout Detection**: `PGLayoutNet` gán nhãn bố cục 12 lớp (`title`, `abstract_block`, `section_heading`, `body_text`, `caption`, `figure`, `table`, `equation`, `references_block`...).
4. **PaperIR Construction**: Chuẩn hóa cấu trúc bài báo, ghép cặp Hình/Bảng – Caption 2 vòng 1-1 đúng hướng LNCS, nhận diện nhãn Abstract/Keywords/Caption kể cả sai chính tả/ký tự đặc biệt.
5. **Chạy 4 Module Kiểm Tra**:
   - **Format**: Chạy 78 rule theo `springer_lncs.yaml` (nhóm `core` Cần sửa và `advisory` Gợi ý thêm).
   - **Consistency v2**: Trích xuất 8 loại trường thực nghiệm, ghép cặp trong câu (`METRIC-VALUE`, `HPARAM`, `OPTIMIZER-HPARAM`, `DATASET-METRIC`) và kiểm tra tính hợp lệ.
   - **References**: Xác minh song song danh mục tài liệu trên OpenAlex/Crossref (dùng cache 30 ngày để tăng tốc).
   - **Paper Memory v2**: Cắt đoạn `block-token-v2` (≤ 220 token), truy xuất ứng viên bằng BGE trên kho 640 bài và xác minh ngữ nghĩa bằng Cross-Encoder.
6. **Review & Xác nhận**: Giảng viên xem tổng quan 4 module, bấm từng lỗi để nhảy tới đúng vị trí khoanh vùng trên trang PDF, nhập nhận xét (nhấn `Enter` lưu ngay), bấm **Xác nhận** qua từng module.
7. **On-Demand AI & Export**: Bấm **AI giải thích đoạn này** trên đoạn nghi ngờ trùng để nhận phân tích đối chiếu có trích dẫn nguyên văn; xuất bảng tổng hợp toàn lớp ra `.xlsx` / `.csv`.

### 4.2. Luồng triển khai & vận hành trên AWS Cloud (Cloud & Ops Workflow)

```mermaid
flowchart TB
    Dev["Developer push to main"] --> GHA["GitHub Actions CI/CD"]
    GHA -->|"Build & sync dist/"| S3W["S3 Web SPA (Private + OAC)"]
    GHA -->|"Invalidate /*"| CF["Amazon CloudFront (HTTPS)"]
    GHA -->|"Pull & restart systemd"| EC2["EC2 c7i.xlarge (Nginx + FastAPI)"]

    User["Lecturer Browser (HTTPS)"] --> CF
    CF -->|"/* Static SPA"| S3W
    CF -->|"/api/* Dynamic API"| EC2
    EC2 --> EBS["EBS gp3 50GB (jobs/, memory_v2/, refcache/)"]
    EC2 -->|"IAM Instance Profile"| S3M["S3 Models (Weights)"]
    EC2 -.->|"Outbound HTTPS"| EXT["OpenRouter + Crossref + OpenAlex"]

    EB["EventBridge"] -->|"start 10:00, 15:00 · stop 13:00, 22:00 ICT"| L1["Lambda auto_stop"]
    L1 -->|"Stop instance"| EC2
    EB -->|"EC2 state = running"| L2["Lambda origin_sync"]
    L2 -->|"Update /api/* origin DNS"| CF
```

---

## 5. Service Responsibilities (Trách nhiệm từng thành phần)

### 5.1. Application & AI Services (`platform/`)

| Thành phần | Vị trí trong repo | Trách nhiệm chính |
|---|---|---|
| **Web Frontend (React + Vite)** | `platform/web/src/` | Cung cấp Submission Ledger, Overview Ribbon 4 module, PageViewer có ghim tọa độ, nhận xét giảng viên, trạng thái chấm bài (`useGrading.ts`) và giao diện giải thích AI trong `MemoryTab.tsx`. |
| **FastAPI Gateway & Routes** | `platform/backend/src/paperguard/api/` | Tiếp nhận upload, điều phối API `/api/jobs`, `/result`, `/references`, `/consistency`, `/memory`, `/memory/explain`, `/pages/*.png`, `/crop.png`, `/export`. |
| **Job & Memory Services** | `platform/backend/src/paperguard/services/` | Quản lý hàng đợi job nền, lưu trữ trạng thái `job.json`, render ảnh trang PDF/crop vùng lỗi, cache báo cáo Memory theo `config_fingerprint` & `corpus.revision`, xuất Excel/CSV. |
| **PDF Parser + PGLayoutNet + IR** | `parsing/`, `layout/`, `ir/` | Trích xuất dữ liệu thô từ PDF, phân loại bố cục bằng mô hình sâu `PGLayoutNet`, dựng cấu trúc chuẩn `PaperIR` cho cả 4 module phía sau. |
| **Format Engine (Module 1)** | `format_engine/` | Thực thi 78 rule Springer LNCS theo template YAML, chống báo lỗi dây chuyền đánh số (LIS), bắt trang trống (`N-PAGE-10`) và sai nhãn (`F-FRONT-05/08`, `F-CAP-01`). |
| **Consistency v2 (Module 2)** | `consistency/` | Chạy `FieldTagger` + `CompatChecker` + `knowledge.py` phát hiện bất nhất chỉ số, siêu tham số, optimizer và dataset, kèm giải thích tiếng Việt. |
| **Reference Checker (Module 3)** | `references/` | Parse mục tài liệu, đối chiếu trích dẫn trong thân bài và xác minh chéo qua OpenAlex + Crossref với bộ đệm `refcache/`. |
| **Paper Memory v2 (Module 4)** | `memory/` | Chunker `block-token-v2`, truy xuất vector BGE trên Qdrant/SQLite/NumPy RAM, xác minh ngữ nghĩa bằng Cross-Encoder (`device: auto`), gọi OpenRouter sinh giải thích có trích dẫn. |

### 5.2. AWS Cloud Infrastructure Services (`infra/terraform/`)

| Dịch vụ AWS | Tài nguyên thực tế | Trách nhiệm chính |
|---|---|---|
| **Amazon CloudFront** | `E18WFUNUUAGHU9` (`d3iqei3ta2gxzk.cloudfront.net`) | Chấm dứt HTTPS (TLS), phân phối frontend tĩnh từ S3 Web qua OAC, định tuyến `/api/*` về EC2 và tiết kiệm băng thông trong gói Always Free 1 TB/tháng. |
| **Amazon S3 (Web)** | `paperguard-web-80239807` | Lưu bản build tĩnh `platform/web/dist` hoàn toàn private, chỉ cho phép CloudFront đọc qua SigV4 OAC. |
| **Amazon EC2 + Nginx** | `i-07b7676302a955c5e` (`c7i.xlarge`) | Máy chủ chạy Nginx (`:80`) và FastAPI (`:8000`, `systemd`); dùng IPv4 động thay Elastic IP để không tốn phí IP khi máy tắt. |
| **Amazon EBS (`gp3`)** | 50 GB root volume | Lưu bền vững bài nộp (`jobs/`), cache tài liệu (`refcache/`) và kho vector 640 bài (`memory_v2/`). |
| **Amazon S3 (Models)** | `paperguard-models-80239807` | Kho private chứa trọng số `PGLayoutNet`, `field_tagger`, `field_compat`; EC2 đọc bằng IAM Instance Profile (không dùng key tĩnh). |
| **EventBridge + Lambda** | `paperguard-auto-stop-ec2` & `paperguard-origin-sync-cf` | Tự bật EC2 lúc 10:00 & 15:00, tự tắt lúc 13:00 & 22:00 ICT mỗi ngày, và tự cập nhật lại `/api/*` origin DNS của CloudFront mỗi khi EC2 khởi động lại. |
| **IAM & AWS Budgets** | `paperguard-ec2-role`, Lambda roles, Monthly Budget | Cấp quyền tối thiểu (least-privilege) không dùng access key cứng; gửi cảnh báo chi phí ở ngưỡng 50% và 80%. |

---

## 6. Expected Output (Đầu ra dự kiến của hệ thống)

Khi hoàn tất xử lý một bài nộp hoặc cả một lớp học, hệ thống cung cấp các đầu ra cụ thể sau:

1. **Báo cáo Định dạng (Format Report)**:
   - Danh sách tách rõ **Cần sửa (`core`)**, **Gợi ý thêm (`advisory`)** và **Đã đạt**, kèm ảnh cắt vùng lỗi (`crop.png`), ghim tọa độ trên trang PDF, giá trị thực tế vs quy định Springer LNCS và khung nhập nhận xét giảng viên.
2. **Báo cáo Tài liệu tham khảo (References Report)**:
   - Trạng thái xác minh từng mục (`VERIFIED`, `PARTIAL`, `MISMATCH`, `NOT_FOUND`), tỷ lệ `X/Y đạt`, danh sách tài liệu không được trích dẫn và trích dẫn không tồn tại.
3. **Báo cáo Tính nhất quán (Consistency v2 Report)**:
   - Bảng hồ sơ thực nghiệm (**Field Card** 8 trường) và danh sách các cặp `INCOMPATIBLE` / `UNUSUAL` kèm câu ngữ cảnh, giải thích tiếng Việt (`why`, `fix`) và ghim trang PDF.
4. **Báo cáo Tương đồng & Giải thích AI (Paper Memory v2 Report)**:
   - Tỷ lệ văn bản khớp (`similarity_pct`), điểm ngữ nghĩa (`semantic_pct`), danh sách bài trùng cao / cảnh báo trùng cục bộ, tối đa 10 đoạn bằng chứng kèm link mở đúng trang PDF gốc và hộp **Giải thích AI** có trích dẫn nguyên văn (`query_quote` ↔ `match_quote`).
5. **Tổng hợp lớp học & Xuất dữ liệu**:
   - Bảng điều phối theo lớp (**Submission Ledger**) với trạng thái **Đã chấm / Chưa chấm** từng bài và file báo cáo tổng hợp định dạng **Excel (`.xlsx`) / CSV (`.csv`)**.

---

## 7. Quick Start (Chạy local & Kiểm thử)

Xem hướng dẫn cài đặt đầy đủ cho thành viên mới tại **[SETUP.md](SETUP.md)**.

```bash
# Cài dependencies backend & build frontend
pip install -r platform/backend/requirements.txt
cd platform/web && npm install && npm run build && cd ../..

# (Chạy 1 lần) Nạp 640 bài train vào kho Paper Memory v2
python platform/backend/scripts/build_memory_index.py

# Khởi động nền tảng (API + Web UI tại http://127.0.0.1:8000)
python platform/backend/run.py

# Chạy kiểm thử
python -m pytest platform/backend/tests/ -q
```
