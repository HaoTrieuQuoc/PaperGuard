# PaperGuard: audit codebase và đề xuất refactor (Phase 1 + 2)

Ngày: 2026-11-22 · Nhánh: `feature/consistency-matcher` (HEAD `0dcad8e`) · Mốc: 205 test backend pass, `npm run build` pass.

**PaperGuard làm gì:** người dùng (giảng viên) tải PDF bài LNCS lên; backend đọc PDF, chạy LayoutNet để nhận cấu trúc,
dựng PaperIR, rồi chạy 3 kiểm tra: Format (rule YAML), References (offline + tra OpenAlex/Crossref ở luồng nền),
Consistency (Model 1 field tagger + Model 2 compatibility checker). Web React hiển thị kết quả cạnh trang PDF.

**Tải giả định:** một máy, 1 GPU, một lớp học (vài chục tới vài trăm bài mỗi đợt), chạy trên `127.0.0.1`.
Không có đăng nhập; nếu đưa lên mạng thì phải thêm xác thực (xem mục 12).

Phạm vi đọc: toàn bộ `platform/backend/src/paperguard/api`, `config.py`, `pipeline.py`, `consistency/__init__.py`,
`consistency/fields/`, đầu `layout/engine.py`, `references/sources.py` + `checker.py` (phần dùng chung),
`platform/web/src` (cấu trúc, App, api, main, CSS token). Không đọc chi tiết: các rule trong `format_engine/rules/`,
`ir/builder.py`, các module consistency cũ (chỉ còn cho research), `research/`.

---

## Phase 1: Kết quả audit

### Phải sửa

1. **Đọc được file `.png` bất kỳ trên máy qua `/crop.png`** (`api/app.py:299-326`)
   - **Là gì:** endpoint cắt vùng bằng chứng, tham số `color` được ghép thẳng vào tên file cache.
   - **Vấn đề:** `color=/../../../x` tạo đường dẫn `pages/crop_…_\..\..\..\x.png`; Windows rút gọn `..` nên
     `cache.exists()` đúng và server trả về file đó (đã thử: đọc được file ngoài thư mục job). Thêm nữa `scale` không
     bị chặn (khác `/pages/{n}.png`), `scale=200` sẽ render ảnh khổng lồ và làm đầy RAM.
   - **Sửa:** kiểm `color` bằng regex `^[0-9a-fA-F]{6}$` (400 nếu sai) và kẹp `scale` vào `[0.3, 4]` như endpoint trang.
     Thêm 1 test.
   - **Nếu bỏ qua:** ai gọi được API là đọc được ảnh trên ổ đĩa; một request làm treo server.

2. **Xoá bài đang tra cứu References làm chết luồng tra cứu nền** (`api/jobs.py:179-205`, `:240-247`)
   - **Là gì:** một luồng nền duy nhất (`_ref_loop`) tra OpenAlex/Crossref cho mọi bài.
   - **Vấn đề:** `delete()` chỉ chặn job `running`, không chặn job đang tra cứu (khác `delete_all()`). Thư mục bị xoá
     giữa chừng thì `_save_refs` ném `FileNotFoundError` nằm ngoài `try` nên luồng chết; mọi bài sau đó kẹt
     "đang tra cứu" mãi tới khi restart.
   - **Sửa:** bọc toàn bộ thân vòng lặp trong `try/except` (giống `_loop`), và cho `delete()` dùng cùng điều kiện
     "bận" với `delete_all()`.
   - **Nếu bỏ qua:** References âm thầm ngừng chạy cho cả lớp.

### Nên sửa

3. **Model 1 + 2 nạp lười, không khoá, không báo trạng thái** (`consistency/fields/__init__.py:224-235`)
   - **Là gì:** `get_engine()` giữ 2 model SciBERT trong một dict cấp module (đã là instance bền, tốt).
   - **Vấn đề:** nạp ở job đầu tiên (job đầu chậm thêm vài giây); 2 request `/consistency` cho bài cũ cùng lúc có thể
     nạp model 2 lần (thêm ~0.9 GB); `/api/health` không cho biết model có nạp được không.
   - **Sửa:** thêm `threading.Lock`, gọi `get_engine()` một lần lúc khởi động (luồng nền, không chặn server),
     đưa `{"consistency": "ready" | lý do}` vào `/api/health`. Không đụng logic suy luận.

4. **`app.py` trộn 4 việc trong 406 dòng** (`api/app.py`)
   - **Vấn đề:** khởi tạo engine/pool, route upload/job, render ảnh bằng PyMuPDF + PIL, phục vụ web tĩnh nằm chung;
     khó test riêng phần render, khó tìm route.
   - **Sửa:** tách theo việc (xem Phase 2). Không đổi URL, không đổi JSON.

5. **`Home.tsx` là một component 1.934 dòng, 18 `useState`** (`web/src/pages/Home.tsx`)
   - **Vấn đề:** upload, bộ lọc, bảng job, polling, xuất Excel, xoá hàng loạt nằm trong một hàm; sửa một chỗ phải đọc cả file.
   - **Sửa:** tách thành `components/home/*` + `hooks/useJobs.ts` theo đúng các khối giao diện đang có.

6. **3 file CSS 4.385 dòng, token định nghĩa nhiều lần** (`index.css`, `review.css`, `refs.css`)
   - **Vấn đề:** token màu khai báo 3 lần trong `index.css` (`:root`, `prefers-color-scheme`, `[data-theme=dark]`) và một bộ
     riêng trong `refs.css`; khối sidebar dark viết 2 lần (`index.css:298-475` và `:1309-1395`, khối sau đè khối trước);
     32 mã hex cứng trong TSX (`Home.tsx` 23, `Overview.tsx` 9).
   - **Sửa:** một file `styles/tokens.css` là nguồn duy nhất; xoá khối trùng; thay hex trong TSX bằng `var(--…)`.

7. **Quy tắc "Cần xem lại" viết 2 nơi** (`references/checker.py:162` và `web/src/components/ReferencesTab.tsx:42`)
   - **Vấn đề:** hiện cho cùng kết quả, nhưng sửa một bên là badge ở danh sách và bộ lọc trong tab lệch nhau.
   - **Sửa:** backend ghi `attention: bool` vào mỗi entry; web đọc trường đó, giữ hàm cũ làm dự phòng cho file
     `references.json` cũ.

8. **`main.tsx` xoá mọi phần tử con của `<body>` ngoài `#root`** (`web/src/main.tsx:8-20`)
   - **Vấn đề:** nhằm chặn nút do extension chèn vào, nhưng cũng xoá overlay báo lỗi của Vite khi dev và mọi portal/modal
     sau này; `MutationObserver` chạy suốt đời trang.
   - **Sửa:** xoá đoạn này (cần bạn xác nhận, có thể bạn thêm vì một extension cụ thể).

9. **Secret: cơ chế đúng nhưng chưa có `.env`** (`config.py`)
   - **Hiện trạng:** `configs/secrets.yaml` (có OpenAlex key thật) **đã bị git-ignore và chưa từng commit**; quét
     29 commit lịch sử không thấy key/token/email nào. Biến môi trường đã có cho OpenAlex key và email; thiếu cho
     Semantic Scholar key.
   - **Sửa:** thêm `PAPERGUARD_S2_KEY`; `platform/backend/.env.example` liệt kê mọi biến `PAPERGUARD_*`; `config.py` đọc
     `.env` nếu có (vài dòng stdlib, không thêm thư viện, không ghi đè biến môi trường thật); thêm `.env` vào `.gitignore`.
     `secrets.yaml` vẫn đọc được để không phá máy đang chạy.

10. **README backend lỗi thời** (`platform/backend/README.md`): vẫn ghi "chỉ có Check Format, 56 rule", chưa có
    References, Consistency v2, model Field Tagger/Compat, biến môi trường. Cập nhật ở Phase 6.

### Nên có

11. **Hai file khởi động giống nhau** (`run.py` và `api/__main__.py`): giữ cả hai (launch.json dùng `run.py`,
    README dùng `-m`), chỉ ghi chú; không đáng sửa.
12. **Không có xác thực**: ổn khi host là `127.0.0.1`. Nếu deploy cho nhiều người, đặt sau reverse proxy có đăng nhập
    (ghi trong docs deploy), không tự viết auth trong 7 ngày còn lại.

**Kết luận:** sửa #1 và #2 trước (nhỏ, rủi ro thấp). Còn lại là tách file và gom token.
**Gọn được:** khoảng -300 dòng CSS trùng, 0 dependency bỏ được (dự án đã rất ít dependency: React + Vite; backend
không có gói thừa).

---

## Phase 2: Đề xuất kiến trúc

Nguyên tắc: refactor từng bước, mỗi bước chạy test + build; **không đổi URL API, không đổi JSON, không đụng weight
hay logic suy luận**; giữ nguyên các module consistency cũ (`tables.py`, `claim_frames.py`, `anchor.py`, … được
`research/` và 9 file test import).

### Backend (`platform/backend/src/paperguard/`)

```
paperguard/
  config.py              # đã là nơi nạp config duy nhất; + đọc .env, + PAPERGUARD_S2_KEY
  pipeline.py            # giữ nguyên: PDF -> parse -> layout -> IR -> format -> consistency -> refs
  api/
    app.py               # chỉ còn: lifespan (tạo engine, pool, JobManager, nạp sẵn model consistency),
                         #   middleware, include_router, phục vụ web/dist
    deps.py              # STATE, job_or_404, done_or_409, public(job)       (đang nằm rải trong app.py)
    routes/
      system.py          # /api/health, /api/templates, /api/rules, /v1/layout
      jobs.py            # upload (đơn + batch/zip), list, get, delete, batches, export
      reports.py         # result, report download, references (+verify), consistency (+rerun), fields
      media.py           # pdf, pages/{n}.png, crop.png  (gọi services/render.py)
  services/
    jobs.py              # = api/jobs.py hiện tại (JobManager: hàng đợi, lưu file, luồng References)
    render.py            # render trang / cắt vùng bằng PyMuPDF + PIL (tách khỏi route, test được)
    export.py            # = api/export.py hiện tại (Excel/CSV, đọc zip)
  layout/                # AI module 1: LayoutEngine / RemoteLayoutEngine (giữ nguyên, tạo 1 lần trong lifespan)
  consistency/fields/    # AI module 2: get_engine() -> (FieldTagger, CompatChecker), thêm lock + nạp sẵn
  parsing/ ir/ format_engine/ references/   # giữ nguyên
```

Không thêm: lớp "repository", DI container, Pydantic response model cho mọi route (API trả file JSON có sẵn; thêm
schema là đổi hợp đồng, rủi ro cao, ít lợi). Hợp đồng API được giữ bằng một test snapshot các khoá JSON chính
(`/api/health`, `/api/jobs`, `/result`, `/references`, `/consistency`) chạy trước và sau refactor.

### Frontend (`platform/web/src/`)

```
src/
  main.tsx  App.tsx       # App chỉ còn khung + router
  api.ts  types.ts        # giữ nguyên (đã gọn, là bản sao hợp đồng API)
  hooks/
    useRoute.ts  useTheme.ts      # tách từ App.tsx
    useJobs.ts                    # danh sách job + polling (tách từ Home.tsx)
    useReview.ts                  # đang nằm trong issues.ts
  pages/
    Home.tsx  JobView.tsx
  components/
    layout/Sidebar.tsx            # tách từ App.tsx
    home/UploadPanel.tsx  JobFilters.tsx  JobTable.tsx  RefCell.tsx   # tách từ Home.tsx
    ui/Icon.tsx  Badge.tsx  …     # chỉ những gì đang lặp thật (≈30 SVG inline, badge mức độ)
    FormatTab  ReferencesTab  ConsistencyTab  FieldsPanel  Overview  PageViewer  IssueDetail   # giữ
  lib/
    issues.ts  labels.ts  format.ts   # hàm thuần (buildIssues, where, formatDateTime, fileSize)
  styles/
    tokens.css            # nguồn token duy nhất: màu, chữ, khoảng cách, bo góc, bóng; light + dark
    base.css  layout.css  # từ index.css, đã bỏ khối trùng
    review.css  refs.css  # giữ theo màn hình, chỉ dùng var(--…)
```

### Secret và cấu hình

| Biến | Thay cho |
|---|---|
| `PAPERGUARD_CONFIG` | đường dẫn `platform.yaml` |
| `PAPERGUARD_CHECKPOINT`, `PAPERGUARD_DEVICE`, `PAPERGUARD_LAYOUT_BACKEND`, `PAPERGUARD_LAYOUT_URL` | `layout.*` |
| `PAPERGUARD_FIELD_TAGGER_DIR`, `PAPERGUARD_FIELD_COMPAT_DIR` | thư mục Model 1 / Model 2 |
| `PAPERGUARD_REFS_ONLINE`, `PAPERGUARD_CONTACT_EMAIL`, `PAPERGUARD_OPENALEX_KEY`, `PAPERGUARD_S2_KEY` (mới) | `references.*` |

`.env.example` commit, `.env` và `secrets.yaml` git-ignore. Không có secret nào trong lịch sử git nên không cần
xoay key hay viết lại lịch sử.

### Thứ tự làm (mỗi bước: pytest + build + mở app)

1. Sửa #1, #2 + test (backend, nhỏ).
2. Config: `.env`, `.env.example`, `.gitignore`, S2 key; nạp sẵn model consistency + health (#3, #9).
3. Tách `app.py` thành `routes/` + `services/` (#4); test snapshot hợp đồng trước/sau.
4. Phase 3: design system (UI UX Pro Max) → `styles/tokens.css`.
5. Frontend: gom token, xoá CSS trùng (#6), tách App/Home (#5), `attention` từ backend (#7), `main.tsx` (#8).
6. Phase 5 unslop các trang chính; Phase 6 kiểm chứng + README/docs.

---

## Phase 3–6: Kết quả (branch `Factory`)

### Đã làm

| Phase | Commit | Nội dung |
|---|---|---|
| 4 | `fix(api)` | #1 chặn path traversal ở `/crop.png` (màu phải là 6 chữ số hex, kẹp `scale`/`margin`); #2 luồng References không chết khi một job lỗi, không xoá được bài đang tra cứu. 4 test mới |
| 4 | `refactor(backend)` | `api/app.py` → `api/routes/{system,jobs,reports,media}.py` + `api/deps.py`; `services/{jobs,render,export}.py`; model Consistency nạp sẵn ở nền, có khoá, `/api/health.consistency_models`; `config.py` đọc `.env`, bảng biến `PAPERGUARD_*` (thêm host, port, data dir, S2 key); `.env.example`; `PORT` |
| 3 | `refactor(web)` | design system `platform/web/DESIGN.md` (UI UX Pro Max, giữ Inter + Source Serif 4 vì Atkinson không có tiếng Việt); `styles/tokens.css` là nơi duy nhất định nghĩa token |
| 4 | `refactor(web)` | 1.400 dòng `<style>` inline → `styles/home.css`, `overview.css` (nạp `?inline`, vẫn chỉ áp dụng khi component hiển thị); `App.tsx` → `hooks/useRoute`, `hooks/useTheme`, `layout/Sidebar`, `ui/ThemeButton`; `Home.tsx` (1.934 dòng) → `home/UploadPanel`, `home/SubmissionLedger`, `hooks/useJobs` (Home còn 19 dòng) |
| 5 | `style(web)` | unslop (polish mode): bỏ gradient/vệt màu/glow ở sidebar, logo, vùng tải lên, nút chính, thanh overview; emoji trạng thái → bộ icon SVG; nhãn viết hoa giãn chữ → chữ thường đầu câu; đậm tối đa 600; bỏ hiệu ứng nhấp nháy lặp ở chỗ không "sống"; `transition: all` → thuộc tính cụ thể |
| 6 | `docs` | README gốc, `platform/backend/README.md` (cấu trúc, vai trò module, biến môi trường, chạy, triển khai), `SETUP.md` (bước `.env`) |

### Kiểm chứng

- **Test backend:** 205 → **209 pass** (`python -m pytest tests -q`).
- **Web:** `npm run build` pass; `eslint` 0 lỗi, 2 cảnh báo có từ trước (`FieldsPanel.tsx`, fast refresh).
- **Hợp đồng API:** bảng route (method + path, 22 route) trước và sau **giống hệt**; 15 endpoint gọi thử trên server
  thật đều đúng mã và content-type; `crop.png?color=/../../../x` giờ trả 400.
- **Pipeline AI trước/sau:** tải lại một bài đã chạy bằng code cũ (`spacejam_errors.pdf`, batch khác để không dùng
  cache): `paper`, `format`, References offline, Consistency (`card`, `findings`, `labels`, `n_pairs`) **giống hệt**.
  Không đụng weight hay code suy luận; model Consistency báo `ready` ngay khi khởi động.
- **Trình duyệt:** trang chủ, Tổng quan, Format, References, Consistency, đổi theme sáng/tối, không lỗi console.
- **Secret trong lịch sử git:** quét 33 commit: không có OpenAlex key (so khớp chính xác), không có token dạng
  `hf_`/`ghp_`/`sk-`/`AKIA`/private key, `secrets.yaml` và `.env` chưa từng được commit. **Không cần xoay key hay
  viết lại lịch sử.**
- **Chạy từ `.claude/launch.json` (`paperguard`):** cổng 8000 đang bị một server khác giữ (PID 28108, chạy từ
  15:20 bằng code cũ), nên lần kiểm tra chạy ở 8001 nhờ biến `PORT`. Cần khởi động lại server đó để dùng code mới.

### Nợ kỹ thuật còn lại

1. `main.tsx` xoá mọi phần tử ngoài `#root` (chặn nút của extension, nhưng cũng xoá overlay lỗi của Vite): chờ bạn quyết.
2. `styles/app.css`: khối `.sidebar` cũ bị khối `.app-shell .sidebar` phía sau đè gần hết (~150 dòng chết); cần so
   computed style trước khi xoá.
3. `ReferencesTab.tsx` (960 dòng), `Overview.tsx` (630), `review.css`/`refs.css` (~1.300–1.500 dòng) vẫn lớn; tách
   tiếp theo cùng cách đã làm với Home.
4. Quy tắc "Cần xem lại" vẫn ở 2 nơi (đã ghi chú nối 2 chỗ; web cần nó để cập nhật trực tiếp khi đang tra cứu).
5. API không có đăng nhập: chỉ chạy `127.0.0.1` hoặc sau reverse proxy có xác thực (đã ghi trong README).
6. Không chạy 2 server trên cùng `data/`: mỗi server có hàng đợi riêng và tự tiếp tục tra cứu References dang dở.
7. Không thêm thư mục `lib/` như đề xuất: `issues.ts`, `labels.ts` đã là module thuần, chuyển chỉ đổi đường dẫn.
8. Không thêm Pydantic schema cho response (cố ý, xem Phase 2).
