# Báo cáo Kỹ thuật Toàn diện: Module References — Từ Bóc tách PDF đến Xác minh Trực tuyến & Tích hợp Web (PaperGuard)

> **Cập nhật:** 24/11/2026 · **Nhánh:** `main`  
> **Mục đích tài liệu:** Trình bày chi tiết toàn bộ quy trình thiết kế, xử lý văn bản PDF học thuật, kiểm tra offline, xác minh trực tuyến đa nguồn (OpenAlex, Crossref, Semantic Scholar), thuật toán so khớp, phát hiện tài liệu ảo/bị rút, tích hợp Backend FastAPI, Giao diện Web v3 và triển khai thực tế của Module ③ **References** trong hệ thống **PaperGuard**.

---

## 1. Tổng quan & Mục tiêu

**Check References** (Module ③ trong kiến trúc 4 module của PaperGuard: **Format · Consistency · References · Paper Memory**) giải quyết một trong những lỗi phổ biến và nghiêm trọng nhất của bài báo sinh viên/khoa học hiện nay: **trích dẫn sai quy cách, trích dẫn không khớp danh mục, sai lệch thông tin xuất bản, trích dẫn bài đã bị rút (retracted), và đặc biệt là tài liệu tham khảo ảo (hallucinated references) do AI sinh ra**.

### Hai pha xử lý tách biệt (Fast Offline + Live Background Online)
1. **Pha 1 — Kiểm tra Offline (`offline_check`, chạy ngay trong pipeline, < 50 ms, không cần mạng):**
   - Bóc tách từng mục tài liệu từ PaperIR, sửa lỗi ligature PDF, phân tích các trường (tác giả, tiêu đề, hội nghị/tạp chí, năm, trang, DOI, arXiv, URL).
   - Quét toàn bộ trích dẫn trong thân bài (`[1]`, `[1, 3–5]`, `(Author et al., 2023)`) và đối chiếu 2 chiều với danh mục tài liệu tham khảo (tìm tài liệu không được trích dẫn `uncited` và trích dẫn không tồn tại `unresolved`).
   - Kiểm tra chất lượng danh mục: trùng lặp (`duplicate`), tự trích dẫn (`self_citation`), tỉ lệ tài liệu mới trong 5 năm (`recent_share`), lỗi cú pháp cục bộ (`doi_format`, `empty_pages` `"pp. –"`, thiếu nơi đăng `incomplete`, viết thường tên riêng BibTeX `lowercase_name`).
2. **Pha 2 — Xác minh Trực tuyến nền (`verify_online`, chạy đa luồng không chặn UI):**
   - Đối chiếu từng tài liệu với các cơ sở dữ liệu học thuật quốc tế (**OpenAlex**, **Crossref**, tuỳ chọn **Semantic Scholar**).
   - Phân loại rõ ràng từng mục vào 4 trạng thái: **`VERIFIED`**, **`PARTIAL`**, **`MISMATCH`**, **`NOT_FOUND`**.
   - Làm giàu cảnh báo: phát hiện bài đã bị rút (**`retracted`**), tìm bản xuất bản chính thức của bản nháp arXiv (**`published_version`**), phát hiện DOI trỏ sai bài (**`doi_mismatch`**) hoặc DOI không tồn tại (**`doi_invalid`**), gợi ý bổ sung DOI (**`missing_doi`**).

---

## 2. Kiến trúc tổng thể & Luồng xử lý

```mermaid
flowchart LR
    IR["PaperIR\n(references.entries\n+ body blocks)"] --> PARSE["parser.py + ligatures.py\n(sửa ligature 'tra c ow',\ntách authors/title/year/DOI/arXiv)"]
    PARSE --> CITE["citations.py\n(quét trích dẫn thân bài\n& đối chiếu 2 chiều)"]
    CITE --> QUAL["offline_check()\n(duplicate, self-cite, recent 5y,\ndoi_format, pp.–, lowercase)"]
    QUAL --> SAVE1["Lưu references.json\n(status = PENDING,\nUI hiển thị ngay)"]
    SAVE1 --> WORKER["ref_worker nền\n(ThreadPoolExecutor 6 workers)"]
    WORKER --> SRC["sources.py\nOpenAlex (batch DOI + title)\nCrossref (DOI + full string)\nSemantic Scholar (fallback)\n+ Disk Cache 30 ngày"]
    SRC --> MATCH["matcher.py\n(rapidfuzz title_sim,\ntác giả, năm, DOI -> verdict)"]
    MATCH --> ENRICH["_enrich()\n(retracted + published_version\n+ lost_capitals + missing_doi)"]
    ENRICH --> SAVE2["Cập nhật live references.json\n& job.references summary"]
    SAVE2 --> UI["Web UI v3\n(ReferencesTab polling 1s\n+ Submission Ledger + Excel/CSV)"]
```

### Cấu trúc mã nguồn
```text
platform/backend/src/paperguard/references/
├── __init__.py       # export offline_check, verify_online, summarize
├── ligatures.py      # sửa lỗi rớt chữ ghép (fi/fl/ffi/ffl) và dính từ trong text PDF
├── parser.py         # phân tích cú pháp mục tài liệu (LNCS numeric & author-year), trích DOI/arXiv/URL/tác giả/tiêu đề/năm
├── citations.py      # trích xuất trích dẫn trong thân bài và đối chiếu 2 chiều (cited_at, uncited, unresolved)
├── sources.py        # Client gọi OpenAlex, Crossref, Semantic Scholar với RateLimiter, Semaphore, retry & disk cache 30 ngày
├── matcher.py        # tính độ tương đồng RapidFuzz, xếp hạng ứng viên (rank) và ra quyết định (verdict)
└── checker.py        # điều phối offline_check, verify_online, _enrich, outcome/needs_attention, summarize

platform/backend/tests/test_references.py        # 14 test tự động phủ parser, citations, matcher, offline & online flow
platform/web/src/components/ReferencesTab.tsx    # giao diện tra cứu live, lọc 9 nhóm, bản đồ trích dẫn, xác minh lại
```

---

## 3. Bước 1 — Bóc tách, Làm sạch & Phân tích Cú pháp (`ligatures.py`, `parser.py`)

### 3.1. Xử lý đặc thù văn bản PDF (`ligatures.py`)
PDF xuất từ LaTeX thường bị mất ký tự ghép (ligatures `fi`, `fl`, `ff`, `ffi`, `ffl`) hoặc rớt dấu gạch ngang khi ngắt dòng:
- `repair()`: phục hồi các từ bị rớt ligature phổ biến trong tiêu đề học thuật (ví dụ `"tra c ow"` → `"traffic flow"`, `"classi cation"` → `"classification"`).
- `split_glued()`: tách các từ bị dính liền do mất dấu gạch nối (ví dụ `"naive bayeswhich naive bayes"` → `"naive bayes which naive bayes"`) khi tra cứu tiêu đề trên OpenAlex.

### 3.2. Phân tích từng mục tài liệu (`parser.py`)
Hỗ trợ cả kiểu đánh số (`1.`, `[1]` — chuẩn LNCS) và kiểu tác giả–năm (`Author (2023)`):
- Trích xuất cấu trúc gồm 10 trường (`PARSED_KEYS`): `authors`, `title`, `venue`, `year`, `pages`, `doi`, `arxiv`, `url`, `style`, `confidence`.
- Chuẩn hoá họ tác giả (`surname()`) để so khớp bất biến với cách viết đảo thứ tự (`"Sycara, Katia"` vs `"Katia Sycara"`).
- Chuẩn hoá khoá tiêu đề (`title_key()`) loại bỏ dấu câu, chữ hoa và khoảng trắng thừa để so sánh trùng lặp và fuzzy matching.

---

## 4. Bước 2 — Kiểm tra Offline (`citations.py` & `checker.offline_check`)

Chạy ngay sau khi dựng PaperIR (không cần internet):
1. **Đối chiếu trích dẫn 2 chiều (`citations.py`):**
   - Quét toàn bộ khối thân bài để tìm các vị trí trích dẫn kèm `(page, bbox, label)`.
   - Ghi danh sách `cited_at` cho từng tài liệu; gom danh sách **`uncited`** (tài liệu có trong danh mục nhưng không hề được nhắc trong bài) và **`unresolved`** (bài nhắc `[42]` nhưng danh mục không có số 42).
2. **Kiểm tra cờ lỗi cú pháp từng mục (`entry_flags`):**
   - `doi_format` (*warning*): ghi nhãn `DOI: ...` nhưng sai chuẩn `10.xxxx/...`.
   - `empty_pages` (*warning*): trang bị để trống kiểu `"pp. –"`.
   - `incomplete` (*info*): thiếu nơi đăng (hội nghị/tạp chí/NXB) khi không có arXiv/DOI và không phải trang web.
   - `lowercase_name` (*info*): tên riêng/phiên bản bị mất chữ hoa trong tiêu đề (ví dụ `yolov8`, `qwen2.5-vl`, `gpt-4`, `3d`) — nhắc tác giả bọc `{...}` trong BibTeX.
3. **Kiểm tra chất lượng toàn danh mục (`quality`):**
   - `duplicates` (*warning*): phát hiện các mục trùng DOI hoặc trùng `title_key` (> 12 ký tự).
   - `self_citations` (*info*): so khớp họ tác giả của bài nộp (từ `front.authors`) với họ tác giả trong danh mục.
   - `recent_share`: tỉ lệ tài liệu xuất bản trong vòng 5 năm gần nhất so với năm của bài báo.

---

## 5. Bước 3 — Xác minh Trực tuyến Đa nguồn (`sources.py` & `checker.verify_online`)

### 5.1. Kiến trúc `Client` gọi nguồn học thuật (`sources.py`)
Mọi nguồn đều chuẩn hoá về một định dạng bản ghi thống nhất:
`{source, id, title, authors, surnames, year, venue, doi, url, type, is_retracted, is_preprint}`.

| Nguồn | Vai trò | Giới hạn tốc độ (`RateLimiter` / `Semaphore`) | Ghi chú |
|---|---|---|---|
| **OpenAlex** | Nguồn chính (tra hàng loạt 40 DOI/lượt + tìm theo tiêu đề + kiểm tra `is_retracted`) | 8 req/s · 4 luồng đồng thời | Miễn phí; hỗ trợ `openalex_api_key` (đặt qua `configs/secrets.yaml` hoặc biến môi trường `PAPERGUARD_OPENALEX_KEY`) |
| **Crossref** | Tra DOI trực tiếp + tìm kiếm toàn chuỗi tài liệu (`crossref_search`) + tìm bản chính thức của preprint | 1 req/s (public) hoặc 8 req/s (polite pool khi có `contact_email`) | Miễn phí, phân tích rất tốt chuỗi tài liệu gốc chưa tách sạch |
| **Semantic Scholar** | Nguồn dự phòng tuỳ chọn cho các hội nghị ML không có DOI (NeurIPS/ICML/ICLR) | 0,3 req/s (không key) hoặc 1 req/s (có key) | Tắt mặc định (`semantic_scholar: false`), bật trong `platform.yaml` |

- **Disk Cache 30 ngày (`data/refcache/<source>/<sha1>.json`):** lưu toàn bộ kết quả API bằng SHA-1 của URL trong 30 ngày → khi chạy lại hoặc kiểm tra nhiều bài dùng chung tài liệu kinh điển (ResNet, Transformer, BERT…), gần như trả về tức thì từ cache.
- **Bảo vệ chống sập nguồn:** retry tối đa 3 lần với backoff khi gặp `429 / 5xx`; nếu `retry-after > 10s` (hết quota ngày), tự đánh dấu tạm tắt nguồn đó (`self.disabled`) để không treo worker và tiếp tục dùng các nguồn còn lại.
- **Cấu hình mặc định (`platform.yaml`):** `online: true`, `workers: 6`, `timeout_s: 12`, `cache_dir: data/refcache`.

### 5.2. Thứ tự tra cứu 1 mục tài liệu (`_verify_one`)
Chạy song song trên `ThreadPoolExecutor(max_workers=6)`, cập nhật tiến độ trực tiếp vào `references.json`:
1. **Batch DOI qua OpenAlex:** trước khi chạy từng mục, gom toàn bộ DOI (và arXiv quy đổi sang `10.48550/arxiv.<id>`) tra 1 lượt theo lô 40 DOI.
2. **Fallback DOI qua Crossref:** nếu có DOI nhưng OpenAlex không thấy → gọi `crossref_doi()`. Nếu Crossref trả 404 → gắn cờ `doi_invalid`; nếu DOI trỏ tới bài có `title_sim < 0,75` → gắn cờ **`doi_mismatch`** và xoá ứng viên sai đó để tìm lại theo tiêu đề.
3. **Tìm toàn chuỗi qua Crossref (`crossref_search`):** nếu chưa khớp sạch (`_clean`: `title ≥ 0,90` và khớp tác giả đầu), gửi toàn bộ chuỗi tài liệu đã sửa ligature cho Crossref.
4. **Tìm theo tiêu đề qua OpenAlex (`openalex_title`):** nếu vẫn chưa khớp sạch và `confidence ≥ 0,6`, tìm theo `title` (và thử thêm `split_glued(title)` nếu có từ bị dính).
5. **Semantic Scholar (nếu bật):** fallback cuối cùng cho bài ML không có DOI.

### 5.3. Thuật toán So khớp & Quyết định Trạng thái (`matcher.py`)
- **Độ tương đồng tiêu đề (`title_sim`):** dùng `rapidfuzz` lấy `max(token_sort_ratio, space_free_ratio)` (sống sót qua lỗi mất ligature/dấu cách) và hỗ trợ trường hợp bản ghi nguồn cắt mất phụ đề sau dấu `:` (chỉ tính khi là tiền tố thật dài ≥ 25 ký tự, hoặc tiêu đề chính khớp ≥ 0,95 kèm đúng tác giả đầu và năm lệch ≤ 1).
- **Xếp hạng ứng viên (`rank`):**
  $$\text{rank\_score} = \text{title\_sim} + 0{,}15 \cdot \mathbb{I}[\text{first\_author}] + 0{,}05 \cdot \mathbb{I}[\text{doi\_same}] - 0{,}05 \cdot \mathbb{I}[\text{is\_preprint}]$$
  *(Ưu tiên bản xuất bản chính thức hơn bản preprint khi cùng điểm.)*
- **Quyết định 4 trạng thái (`verdict`, ngưỡng `T_SAME = 0,90`, `T_CLOSE = 0,75`):**

| Trạng thái | Điều kiện ra quyết định | Ý nghĩa nghiệp vụ |
|---|---|---|
| **`VERIFIED`** | `title ≥ 0,90`, khớp tác giả (≥ 67% & khớp tác giả đầu), năm khớp (dung sai ±1 năm, hoặc ±3 năm nếu `title ≥ 0,97` + tác giả khớp hoàn toàn để bao dung online-first vs bản in), DOI khớp (nếu có) | Tài liệu có thật và ghi đúng thông tin |
| **`PARTIAL`** | Tìm đúng bài (`title ≥ 0,75` kèm tác giả đầu, hoặc `title ≥ 0,90`) nhưng có ít nhất 1 trường sai lệch trong `diffs` (Tên bài / Tác giả / Năm / DOI) | Bài có thật nhưng tác giả ghi sai/thiếu thông tin |
| **`MISMATCH`** | `title ≥ 0,90` (≥ 4 từ) nhưng **0% tác giả trùng khớp** (`no_author_overlap`), hoặc DOI trỏ tới bài khác và không tìm thấy bài gốc | Dấu hiệu mạnh của **tài liệu bịa đặt (hallucination)** hoặc gán nhầm DOI |
| **`NOT_FOUND`** | Không nguồn nào tìm thấy bản ghi có `title ≥ 0,75` (hoặc `0,75 ≤ title < 0,90` mà sai tác giả đầu) | Không tìm thấy trên CSDL quốc tế (phân biệt riêng **`web_resource`** cho GitHub/HuggingFace/Kaggle/UCI/website bằng `WEB_RE` để không báo nhầm thành tài liệu ảo) |

### 5.4. Hậu xử lý làm giàu (`_enrich`)
Sau khi khớp xong toàn bộ danh mục:
- **Kiểm tra rút bài (`retracted`, mức `error`):** gọi batch OpenAlex cho mọi DOI vừa tìm được; nếu `is_retracted = true` → gắn cờ đỏ *"Bài này đã bị rút (retracted)."*
- **Phát hiện bản xuất bản chính thức của Preprint (`published_version`, mức `info`):** với mọi mục là arXiv / CoRR / preprint, tra `crossref_published(title)` để gợi ý trích dẫn bản hội nghị/tạp chí chính thức (kèm năm, venue và link).
- **Gợi ý bổ sung DOI (`missing_doi`) & Tên riêng mất chữ hoa (`lost_capitals`):** so sánh tiêu đề trích dẫn với tiêu đề gốc để phát hiện từ mất viết hoa giữa từ (ví dụ `YOLOv8`, `SAM`, `VideoHallu`, `3D`).

### 5.5. Thống kê quy gọn (`outcome` & `summarize`)
Mỗi mục tài liệu được xếp vào **đúng 1 trong 4 thùng** (tổng 4 thùng luôn bằng tổng số tài liệu):
- `ok`: `VERIFIED` và không có cờ `warning`/`error`.
- `problem`: có cờ `warning`/`error` (như `retracted`, `duplicate`, `doi_invalid`, `doi_mismatch`), hoặc trạng thái `PARTIAL` / `MISMATCH` / `NOT_FOUND` (không phải `web_resource`).
- `web`: `NOT_FOUND` nhưng là tài nguyên web/mã nguồn/dataset (`web_resource`).
- `pending`: đang tra cứu (`PENDING`) hoặc lỗi mạng (`ERROR`).
- Đếm riêng `uncited` (tài liệu chưa được trích dẫn trong bài) và `attention` (tổng số mục cần giảng viên xem lại, đồng bộ 1-1 giữa `checker.needs_attention()` ở backend và `needsAttention()` ở frontend).

---

## 6. Bước 4 — Tích hợp Backend FastAPI, Giao diện Web v3 & Triển khai Production

### 6.1. Backend API & Worker nền (`services/jobs.py`, `api/routes/reports.py`, `services/export.py`)
- Ngay khi `run_pipeline()` chạy xong `offline_check()`, kết quả được lưu vào `data/jobs/<id>/references.json` và đẩy vào hàng đợi riêng `ref_q` (`paperguard-references` worker thread — tách biệt hoàn toàn với worker suy luận AI để không cản trở xử lý PDF mới).
- Khi server khởi động lại, `JobManager.__init__` tự động tiếp tục các tác vụ xác minh đang dở (`pending`/`running`), đồng thời bảo vệ không cho xoá job trong khi luồng xác minh đang chạy (`test_delete_refuses_while_references_are_verifying`).
- **API Endpoints:**
  - `GET /api/jobs/{jid}/references`: trả báo cáo sống (live snapshot với `Cache-Control: no-store` trong khi `online.status == "running"`).
  - `POST /api/jobs/{jid}/references/verify`: kích hoạt xác minh lại toàn bộ danh mục (`force=True`).
  - `GET /api/jobs/{jid}/report`: tải báo cáo tổng hợp JSON (`<stem>_paperguard.json`) đã gắn bản `references` sau xác minh trực tuyến.
  - `GET /api/export?format=xlsx|csv`: xuất bảng tổng hợp lớp 19 cột (trong đó có 5 cột riêng cho References: `Tài liệu tham khảo`, `Tài liệu đạt`, `Tài liệu không đạt`, `Tài liệu không được trích dẫn`, `Trích dẫn không có trong danh mục`, đi cùng cột `Lỗi nhất quán` và 2 cột `Paper Memory`).

### 6.2. Giao diện Web v3 (`ReferencesTab.tsx`, `Overview.tsx`, `SubmissionLedger.tsx`)
- **Cập nhật trực tiếp (Live Polling):** `ReferencesTab` tự poll mỗi 1 giây khi `online.status` là `pending` hoặc `running`, hiển thị thanh tiến độ `done/total` theo thời gian thực và tự tắt polling khi xong.
- **9 bộ lọc linh hoạt:** `Tất cả`, `Cần xem lại (attention)`, `Bị gắn cờ (flagged)`, `Đã xác minh (verified)`, `Lệch thông tin (partial)`, `Không tìm thấy (not_found)`, `Thiếu thông tin (missing_info)`, `Chưa trích dẫn (uncited)`, `Trích dẫn thiếu trong danh mục (unresolved)`.
- **So sánh trực tiếp (`diffs`) & Liên kết nguồn:** với từng mục tài liệu, hiển thị đối chiếu 2 cột *Bài nộp ghi* ↔ *CSDL quốc tế ghi* (Tên bài, Tác giả, Năm, DOI), danh sách cờ cảnh báo, số lần & trang trích dẫn trong bài, link mở trực tiếp DOI/URL gốc, chế độ xem bản đồ trích dẫn (`showMap`) và nút **Xác minh lại**.
- **Tích hợp UI v3 (Warm Slate) & Luồng chấm bài (`useGrading.ts`):**
  - **Sổ theo dõi (`SubmissionLedger.tsx`):** cột **Tài liệu tham khảo** hiển thị tỷ lệ `ok/total hợp lệ` kèm nhãn đỏ `X chưa hợp lệ`, hỗ trợ lọc `Cần xác minh trích dẫn / Cảnh báo ảo` và sắp xếp `Nghi vấn trích dẫn nhiều nhất`.
  - **Tổng quan (`Overview.tsx`):** tóm tắt tình trạng xác minh tài liệu tham khảo cùng 3 module còn lại và liên kết trực tiếp sang tab References.

### 6.3. Triển khai thực tế (AWS EC2 & Docker)
- Đã triển khai vận hành trên **AWS EC2** (`c7i.xlarge`, Nginx reverse proxy + systemd `paperguard.service` + GitHub Actions auto-deploy) và đóng gói **Docker** (`Dockerfile` + `docker-compose.yml` + GHCR CI/CD), mount persistent volume `/data/refcache` để giữ nguyên cache tra cứu 30 ngày qua các lần cập nhật.

---

## 7. Kiểm thử tự động, Hạn chế & Hướng phát triển

- **Kiểm thử tự động (`platform/backend/tests/test_references.py` — 14/14 test pass, cùng 2 test bảo vệ worker/xoá job trong `test_api_safety.py`, nằm trong tổng số 209+ test backend pass):** kiểm tra bóc tách LNCS/author-year, sửa ligature, quét trích dẫn số và tác giả–năm, đối chiếu `uncited`/`unresolved`, tính `title_sim` và `verdict` (`VERIFIED`, `PARTIAL`, `MISMATCH`, `NOT_FOUND`), phát hiện `duplicate`, `self_citation`, `doi_invalid`, `retracted`, `published_version` và `web_resource`.
- **Hạn chế hiện tại:**
  - Phụ thuộc kết nối internet cho pha xác minh trực tuyến (nếu offline, hệ thống vẫn hoàn tất đầy đủ toàn bộ pha kiểm tra trích dẫn & chất lượng danh mục offline).
  - Các tài liệu tiếng Việt, sách giáo trình nội bộ hoặc hội thảo địa phương chưa được lập chỉ mục trên Crossref/OpenAlex sẽ rơi vào `NOT_FOUND` (UI đã ghi chú rõ để giảng viên tự phân biệt với tài liệu ảo).
  - Khi không đặt `openalex_api_key` / `contact_email`, quota miễn phí theo IP có thể chạm ngưỡng nếu nộp hàng loạt hàng trăm bài cùng lúc.
- **Hướng phát triển:**
  - Tích hợp thêm nguồn tra cứu chuyên ngành (DBLP API cho bài báo Khoa học Máy tính, arXiv API trực tiếp cho preprint mới chưa kịp đồng bộ lên OpenAlex/Crossref).
  - Kiểm tra link sống (HTTP HEAD check) tự động cho các mục `web_resource` (GitHub, HuggingFace, dataset URL).
