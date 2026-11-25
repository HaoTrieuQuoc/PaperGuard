# PaperGuard - Project Overview (Codebase Snapshot)

Tài liệu tổng hợp toàn bộ kiến trúc phần mềm, các module AI, giao diện người dùng, API và bộ kiểm thử của **PaperGuard** tại thời điểm codebase hiện tại.

---

## 1. Mục tiêu sản phẩm

**PaperGuard** là nền tảng hỗ trợ giảng viên rà soát nhanh bài báo khoa học sinh viên nộp theo mẫu **Springer LNCS** (`llncs.cls`, `splncs04`). Hệ thống tập trung chỉ ra bằng chứng lỗi kèm tọa độ trực quan trên từng trang PDF và hỗ trợ quy trình xác nhận chấm bài theo từng module.

---

## 2. Kiến trúc hệ thống & 4 Module AI

Mỗi bài PDF tải lên đi qua đường ống xử lý thống nhất trong `platform/backend/src/paperguard/`:

1. **Parsing & Layout (`parsing/`, `layout/`, `ir/`)**:
   - `PyMuPDF` trích xuất toàn bộ từ, tọa độ bounding box, font, cỡ chữ, kiểu đậm/nghiêng và vùng hình/vẽ (`raster`, `vector`, `rules`).
   - **PGLayoutNet** phân loại cấu trúc trang (`title`, `author_block`, `abstract_block`, `keywords_block`, `section_heading`, `body_text`, `caption`, `figure`, `table`, `equation`, `references_block`, `ignore`).
   - `ir/builder.py` dựng **PaperIR** chuẩn hóa:
     - Nhận diện cả nhãn **Abstract / Keywords / Caption viết sai chính tả hoặc chứa ký tự đặc biệt** (`Abtr@ct`, `abtracct`, `Keyw0rds:`, `Tbl 1.`, `fix 1.`, `F1g. 2.`).
     - Ghép cặp **Hình/Bảng – Caption 2 vòng 1-1** ưu tiên đúng hướng LNCS (`Hình`: đối tượng phía trên caption; `Bảng`: đối tượng phía dưới caption; có chặn văn bản xen giữa) trước khi xét hướng ngược lại.

2. **Module 1 - Format Engine (`format_engine/`)**:
   - 78 quy tắc cấu hình qua YAML (`configs/templates/springer_lncs.yaml`), chia rõ nhóm `core` (Cần sửa), `advisory` (Gợi ý thêm), `system` (cảnh báo trang scan `F-PAGE-08`), `merged`, `elsewhere`.
   - `rules/_numbering.py` dùng thuật toán **Longest Increasing Subsequence (LIS)** chống lỗi dây chuyền cho mọi chuỗi đánh số (`References`, `Hình`, `Bảng`, `Mục`, `Phương trình`): một mục gõ nhầm như `[25], [2], [3], [4]` chỉ báo đúng 1 lỗi tại `[25]`.
   - `N-PAGE-10` (trang trống) và `F-CAP-01` (nhãn caption chuẩn LNCS) thuộc nhóm `core`.

3. **Module 2 - Consistency v2 (`consistency/`)**:
   - **Model 1 (`FieldTagger`) + Hybrid Rules (`fields/rules.py`)**: trích xuất 8 loại trường (`MODEL`, `DATASET`, `METRIC`, `OPTIMIZER`, `STAGE`, `HPARAM_NAME`, `HPARAM_VALUE`, `VALUE`).
   - Hỗ trợ giữ nguyên câu với số thập phân kiểu toán học PDF (`0 . 05`), mở rộng trọn token số tới dấu cách (`TOKEN_TAIL`), và loại dấu phẩy liệt kê (`0.05, 0.06`).
   - **Model 2 (`CompatChecker`) + Knowledge Rules (`fields/knowledge.py`)**: kiểm tra tương thích các cặp `METRIC-VALUE`, `HPARAM`, `OPTIMIZER-HPARAM`, `DATASET-METRIC` và sinh giải thích tiếng Việt (`fields/explain.py`).

4. **Module 3 - References (`references/`)**:
   - Trích xuất mục tài liệu, đối chiếu trích dẫn trong thân bài, xác minh trực tuyến song song qua **OpenAlex** và **Crossref** (cache cục bộ 30 ngày tại `data/refcache/`).

5. **Module 4 - Paper Memory v2 (`memory/`, `services/memory.py`)**:
   - **Chunker `block-token-v2`**: cắt đoạn không chồng lấp ≤ 220 token (khớp giới hạn 512 token của Cross-Encoder).
   - **Truy xuất 2 giai đoạn**:
     - Giai đoạn 1: `BAAI/bge-small-en-v1.5` tìm ứng viên trên kho **Qdrant + SQLite + NumPy RAM cache** (`data/memory_v2`, 640 bài / 35.960 đoạn).
     - Giai đoạn 2: Cross-Encoder `cross-encoder/stsb-roberta-base` xác minh ngữ nghĩa từng cặp đoạn (`device: auto` tự dùng CUDA khi có GPU và fallback CPU trên EC2).
   - **Giải thích AI theo yêu cầu (`memory/explainer.py`)**: gọi `POST /api/jobs/{id}/memory/explain` gửi duy nhất đoạn bằng chứng đã chọn tới **OpenRouter** (`@preset/memory-paperguard`, cấu hình qua `platform/backend/.env`) hoặc Gemini/OpenAI, có cache và fallback an toàn.

---

## 3. Giao diện người dùng (`platform/web/`)

- **Stack**: React 19, TypeScript 5.8, Vite 6, CSS custom properties (zero external UI bloat).
- **Thiết kế thị giác**: Bảng màu **Warm Slate × Ink Indigo** (Light & Dark mode dịu mắt trong `src/styles/tokens.css`).
- **Luồng làm việc của giảng viên**:
  - **Submission Ledger (`components/home/SubmissionLedger.tsx`)**: bảng bài nộp theo lớp, thanh tỷ lệ References `X/Y đạt`, cột trạng thái **Chấm bài** (`hooks/useGrading.ts`, lưu `localStorage`), lưới nút thao tác 2 cột cố định.
  - **Overview (`components/Overview.tsx`)**: Ribbon 4 module theo ngữ nghĩa 3 màu (Đỏ lỗi / Xanh đạt / Xanh dương đang chạy), Paper Outline, Pipeline thu gọn 4 module, nút **Xác nhận đã chấm xong**.
  - **JobView & Tabs (`pages/JobView.tsx`)**: nút xác nhận từng module chuyển thẳng sang module kế tiếp; nhận xét giảng viên nhấn `Enter` lưu trực tiếp trên từng lỗi (`IssueDetail.tsx`); tab **Memory** (`MemoryTab.tsx`) có nút **AI giải thích đoạn này** và link mở đúng trang PDF nguồn.

---

## 4. API chính (`platform/backend/src/paperguard/api/routes/`)

| Nhóm | Endpoint tiêu biểu | Chức năng |
|---|---|---|
| **System** | `GET /api/health`, `/api/templates`, `/api/rules` | Trạng thái GPU/CPU, Consistency, kho Memory v2 |
| **Jobs** | `POST /api/jobs/batch`, `GET /api/jobs`, `DELETE /api/jobs/{id}`, `GET /api/export` | Tải 1/nhiều PDF hoặc `.zip`, quản lý lớp, xuất `.xlsx`/`.csv` |
| **Reports** | `GET /api/jobs/{id}/result`, `/references`, `/consistency`, `/memory` | Lấy báo cáo từng module |
| **Actions** | `POST /api/jobs/{id}/memory/save`, `/memory/rerun`, `/memory/explain` | Lưu/gỡ kho Memory, quét lại, gọi AI giải thích đoạn trùng |
| **Media** | `GET /api/jobs/{id}/pdf`, `/pages/{n}.png`, `/crop.png` | Xem PDF gốc, render trang, cắt vùng bằng chứng |

---

## 5. Cấu hình & Bảo mật

Thứ tự ưu tiên trong `platform/backend/src/paperguard/config.py`:
`Biến môi trường (PAPERGUARD_*)` > `platform/backend/.env` (git-ignored) > `configs/secrets.yaml` > `configs/platform.yaml`.

Các file nhạy cảm và dữ liệu lớn (`.env`, `platform/backend/.env`, `infra/terraform/.keys/`, `platform/backend/data/`, `platform/backend/models/`, `Guild.zip`) đều được chặn trong `.gitignore`.

---

## 6. Bộ kiểm thử hiện có (`platform/backend/tests/`)

- `test_format_rules.py`: **68 tests** (78 rule LNCS, chống cascade đánh số, ghép cặp caption 2 vòng, trang trống, lỗi chính tả nhãn Abstract/Keywords/Caption).
- `test_fields.py` & `test_consistency.py`: **34 tests** (trích xuất số thập phân/liệt kê hyperparameter, linking, compatibility rules, giải thích).
- `test_memory*.py` (6 file): **88 tests** (chunker v2, matcher, reranker, store, OpenRouter/Gemini explainer, fallback).
