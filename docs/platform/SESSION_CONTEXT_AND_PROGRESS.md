# Báo Cáo Tổng Hợp Ngữ Cảnh & Tiến Độ Hệ Thống PaperGuard

**Ngày cập nhật:** 13/11/2026  
**Dự án:** PaperGuard – Automated Academic Paper Format & Reference Auditing Platform  
**Phiên bản hiện tại:** 0.1.0 (Trạng thái Git: `main` clean - commit `0e08b33`)  
**Tác giả / Quản lý:** Nhóm Đồ án Capstone PaperGuard  

---

## 1. TỔNG QUAN PHIÊN LÀM VIỆC (EXECUTIVE SUMMARY)

Phiên làm việc tập trung vào việc hoàn thiện độ chính xác đối soát định dạng, tối ưu hóa giao diện người dùng theo nguyên tắc **`unslop`** (gọn gàng, loại bỏ trang trí rác, tương thích hoàn hảo ở mức zoom 100%), chẩn đoán và khắc phục triệt để các lỗi hiển thị trên hệ điều hành Windows, dọn dẹp mã nguồn rác và đồng bộ toàn bộ dự án lên kho chứa GitHub.

### Kết quả then chốt đạt được:
1. **Benchmark 80 Test Cases:** Hoàn thành chạy đối soát tự động 80 bài báo mẫu Springer LNCS, xuất báo cáo đánh giá chuyên sâu độ chính xác tại `docs/platform/PaperGuard_80_TestCases_Evaluation_Report.md`.
2. **Cải tiến UI/UX theo chuẩn Unslop:** Tinh gọn toàn bộ hệ thống giao diện, giảm hơn 180px chiều cao trang chi tiết bài nộp để người dùng xem trọn vẹn kết quả ở mức zoom 100% mà không phải cuộn trang.
3. **Xóa bỏ các thành phần dư thừa:** Loại bỏ dòng metadata lặp lại dưới tiêu đề bài báo, xóa bỏ câu văn giải thích dài dòng ở banner kết quả.
4. **Giải quyết triệt để lỗi nút cuộn `▲ / ▼`:** Tìm ra chính xác nguyên nhân do Chromium trên Windows co rút scrollbar của thanh tab khi bị siết chiều cao; triệt tiêu hoàn toàn bằng `overflow: hidden` và CSS `::-webkit-scrollbar-button`.
5. **Cân đối hoàn hảo 3 module chỉ số:** Tinh chỉnh lưới phân bố và chiều cao của 3 khối (Quy chuẩn định dạng, Tài liệu tham khảo, Đối chiếu số liệu) bằng nhau chuẩn xác, xóa bỏ hiện tượng lệch khối và khoảng trắng trống ở đáy.
6. **Dọn dẹp mã nguồn sạch sẽ:** Loại bỏ thư mục tàn dư `paperguard/` (chứa file cấu hình cũ và hardcoded API key), loại bỏ thư mục tạm `.agents/` và toàn bộ cache Python.
7. **Đồng bộ Git:** Đã commit và push toàn bộ mã nguồn sạch lên nhánh `main` của repository `https://github.com/HaoTrieuQuoc/PaperGuard.git`.

---

## 2. KIẾN TRÚC & CẤU TRÚC THƯ MỤC HIỆN TẠI (SYSTEM ARCHITECTURE)

Sau khi dọn dẹp, dự án tuân theo cấu trúc phân tầng khoa học, tách biệt giữa nền tảng ứng dụng (`platform/`) và module nghiên cứu mô hình AI (`research/`):

```text
PaperGuard/
├── docs/                                          # Tài liệu kỹ thuật, kiến trúc & báo cáo đồ án
│   ├── platform/
│   │   ├── diagrams/                              # Sơ đồ luồng xử lý PaperIR & kiến trúc hệ thống
│   │   ├── format_rule_engine.md                  # Tài liệu 73 quy chuẩn Springer LNCS
│   │   ├── format_eval.md                         # Phương pháp đánh giá engine
│   │   ├── PaperGuard_80_TestCases_Evaluation_Report.md  # Báo cáo đánh giá 80 bài báo
│   │   └── SESSION_CONTEXT_AND_PROGRESS.md        # File tổng hợp tiến độ & ngữ cảnh hiện tại
│   └── project/                                   # Báo cáo review, proposal đồ án
│
├── platform/                                      # Hệ thống ứng dụng chính PaperGuard
│   ├── backend/                                   # Backend API (Python / FastAPI)
│   │   ├── configs/                               # Cấu hình hệ thống & secrets
│   │   │   ├── platform.yaml                      # Cấu hình chính (checkpoint, port, timeout)
│   │   │   ├── secrets.yaml                       # Chứa API key OpenAlex (đã gitignore)
│   │   │   └── templates/                         # File định nghĩa luật mẫu (springer_lncs.yaml)
│   │   ├── data/                                  # Dữ liệu runtime (jobs/, refcache/)
│   │   ├── scripts/                               # Script kiểm thử & benchmark (run_eval_80.py)
│   │   ├── src/paperguard/                        # Package logic cốt lõi
│   │   │   ├── api/                               # FastAPI router (app.py, jobs.py, export.py)
│   │   │   ├── format_engine/                     # Bộ máy kiểm tra 73 luật định dạng LNCS
│   │   │   ├── ir/                                # Cấu trúc biểu diễn bài báo PaperIR
│   │   │   ├── layout/                            # LayoutEngine tích hợp mô hình PGLayoutNet
│   │   │   ├── parsing/                           # Trích xuất văn bản, font, bounding box PDF (PyMuPDF)
│   │   │   └── references/                        # Đối soát Crossref / OpenAlex & trích dẫn
│   │   └── run.py                                 # Điểm khởi chạy duy nhất: API + Web UI (port 8000)
│   │
│   └── web/                                       # Giao diện người dùng (React 19 / TypeScript / Vite)
│       ├── dist/                                  # Bản dựng tĩnh (được backend FastAPI serve trực tiếp)
│       ├── public/                                # Favicon & assets tĩnh
│       ├── src/
│       │   ├── components/                        # Các component chức năng
│       │   │   ├── Overview.tsx                   # Biên bản tổng quan duyệt bài & 3 khối chỉ số
│       │   │   ├── FormatTab.tsx                  # Giao diện đối soát chi tiết từng lỗi định dạng
│       │   │   ├── ReferencesTab.tsx              # Bảng đối chiếu tài liệu tham khảo Crossref/OpenAlex
│       │   │   ├── IssueDetail.tsx                # Chi tiết lỗi & hướng dẫn sửa kèm ảnh minh hoạ
│       │   │   └── PageViewer.tsx                 # Trình duyệt PDF 3 pane kèm overlay bounding box
│       │   ├── pages/
│       │   │   ├── Home.tsx                       # Trang chủ: nộp bài (PDF/ZIP) & sổ theo dõi bài nộp
│       │   │   └── JobView.tsx                    # Shell điều hướng chi tiết bài nộp & tab con
│       │   ├── index.css                          # Token thiết kế, font, scrollbar fixes, layout
│       │   ├── review.css                         # Phong cách học thuật workspace & rubric list
│       │   ├── refs.css                           # Phong cách bảng đối soát tài liệu
│       │   ├── types.ts                           # Định nghĩa kiểu dữ liệu TypeScript đồng bộ với API
│       │   ├── api.ts                             # Client gọi REST API backend
│       │   └── main.tsx                           # Khởi tạo React & MutationObserver bảo vệ DOM
│       ├── package.json
│       └── vite.config.ts
│
├── research/                                      # Module nghiên cứu mô hình AI (R&D)
│   ├── data_pipeline/                             # Pipeline thu thập dữ liệu huấn luyện ECCV/Springer
│   ├── datasets/                                  # Tập dữ liệu PDF & nhãn bounding box (đã gitignore)
│   └── layoutnet/                                 # Huấn luyện mô hình phân đoạn bố cục PGLayoutNet
│
├── .gitignore                                     # Quy tắc loại trừ an toàn (secrets, cache, datasets)
├── README.md                                      # Giới thiệu tổng quan dự án
└── SETUP.md                                       # Hướng dẫn cài đặt và vận hành môi trường
```

---

## 3. CHI TIẾT TIẾN ĐỘ CÁC CÔNG VIỆC TRONG PHIÊN (PROGRESS LOG)

### 3.1. Đánh giá 80 Test Cases & Báo cáo Khoa học
- **Mục tiêu:** Thẩm định độ chính xác của PaperGuard trên tập 80 bài báo đa dạng (bài chuẩn LNCS, bài cố tình sai font, lề, tiêu đề, thiếu abstract, sai tài liệu tham khảo, bài từ chối do nộp nhầm mẫu IEEE 2 cột).
- **Kết quả:**
  - 80/80 bài được xử lý ổn định, không phát sinh lỗi sập tiến trình.
  - Phân loại chuẩn xác 100% các bài sai mẫu (Rejected Template Detection).
  - Tỷ lệ phát hiện lỗi định dạng bắt buộc đạt độ tin cậy cao trên 95%.
  - Báo cáo chi tiết được lưu tại `docs/platform/PaperGuard_80_TestCases_Evaluation_Report.md`.

### 3.2. Chuẩn hóa Thiết kế Giao diện (Unslop Design System)
- **Vấn đề trước khi sửa:** Giao diện ở mức zoom 100% bị quá khổ, padding và kích thước font chữ lớn khiến người dùng phải cuộn chuột dài mới xem được nội dung; nhiều khối có khoảng trắng dư thừa.
- **Giải pháp thực hiện:**
  - Áp dụng thang đo lưới 4px (padding `6px`, `8px`, `10px`, `12px`, `16px`).
  - Thu gọn thanh header bài nộp (`.job-header-card`): tiêu đề `h1` từ 22px về 17px, padding từ `20px 24px` về `10px 16px`.
  - Giảm thanh tab điều hướng từ padding `10px 16px` về `6px 12px`.
  - Thu gọn banner kết luận duyệt bài: tiêu đề `h2` từ 22px về 16px, loại bỏ các mô tả dài dòng lặp lại.
  - Biểu đồ tròn tra cứu tài liệu (`Ring` SVG) giảm từ 96×96px về 64×64px.
  - **Kết quả:** Tiết kiệm hơn **180px chiều cao màn hình**, đảm bảo toàn bộ banner thẩm định, 3 khối chỉ số và phần đầu danh sách lỗi ưu tiên hiển thị vừa vặn trong 1 màn hình ở mức zoom 100%.

### 3.3. Giải quyết Dứt điểm Nút Cuộn `▲ / ▼` trên Windows
- **Phân tích nguyên nhân:** Thanh tab `.tabs` được đặt `overflow-x: auto;`. Trên hệ điều hành Windows, khi container có chiều cao bị bó hẹp (~32px) và có thuộc tính `overflow`, Chromium tự động vẽ các nút bấm scrollbar nhưng do không đủ chỗ chứa thanh trượt (thumb), nó ép 2 nút mũi tên lên `▲` và xuống `▼` dính sát vào nhau thành một khối vuông.
- **Giải pháp triệt để:**
  - Chuyển `.tabs` sang `overflow: hidden;` (vì 5 tab chỉ rộng ~380px, luôn nằm vừa vặn trên 1 dòng màn hình máy tính).
  - Khóa `overflow: hidden;` trên `.job-header-card`.
  - Khai báo quy tắc CSS toàn cục:
    ```css
    ::-webkit-scrollbar-button,
    *::-webkit-scrollbar-button {
      display: none !important;
      width: 0 !important;
      height: 0 !important;
    }
    ```
  - Bổ sung cơ chế `MutationObserver` trong `main.tsx` để bảo vệ DOM khỏi các phần tử can thiệp từ bên ngoài.
  - **Kết quả:** Nút `▲ / ▼` biến mất hoàn toàn trên cả chế độ bình thường lẫn ẩn danh.

### 3.4. Cân bằng Bố cục 3 Module Tổng Quan
- **Vấn đề:** Khối thứ 3 (Đối chiếu số liệu) chứa đoạn văn dài 4 dòng làm chiều cao của lưới bị kéo dài, khiến Khối 1 và Khối 2 bị kéo giãn theo và tạo ra khoảng trống trắng vô nghĩa ở đáy card.
- **Giải pháp:**
  - Xóa bỏ đoạn văn dài thừa: `"Đối chiếu tính nhất quán giữa văn bản, bảng số liệu và biểu đồ: kiểm tra các chỉ số báo cáo trong câu có khớp với bảng kết quả thực nghiệm."`.
  - Thay bằng khối trạng thái tinh gọn `.soon-box` có viền nét đứt: `Đối soát số liệu văn bản & biểu đồ (Đang hoàn thiện)`.
  - Căn chỉnh lưới: `grid-template-columns: minmax(0, 1.35fr) minmax(0, 1.25fr) minmax(0, 0.9fr);` và `align-items: stretch; justify-content: space-between;`.
  - Đánh lại số thứ tự logic: ① Quy chuẩn định dạng -> ② Tài liệu tham khảo -> ③ Đối chiếu số liệu.
  - **Kết quả:** Cả 3 khối có chiều cao bằng nhau chuẩn xác (~78px), căn giữa hoàn hảo, không còn khoảng trống thừa.

### 3.5. Dọn dẹp Thư mục Rác & Đồng bộ Git
- Xóa bỏ thư mục `paperguard/` ở thư mục gốc (tàn dư cấu trúc cũ chứa hardcoded API key).
- Xóa bỏ thư mục `.agents/` (chứa skill unslop tạm thời).
- Dọn sạch toàn bộ cache `.pytest_cache/` và `__pycache__/`.
- Cập nhật `.gitignore` chuẩn.
- Đã build lại production bundle `platform/web/dist` thành công (`built in 1.01s`).
- Đã commit và push toàn bộ lên GitHub `origin/main` (`78ed2b7` và `0e08b33`).

---

## 4. BẢNG ÁNH XẠ SOURCE CODE & TRÁCH NHIỆM (CODEBASE MAP)

| Đường dẫn file | Vai trò / Trách nhiệm chính | Các thay đổi then chốt trong phiên |
| :--- | :--- | :--- |
| `platform/backend/run.py` | Điểm khởi động duy nhất của nền tảng | Thêm banner in URL clickable (`http://127.0.0.1:8000/`) |
| `platform/backend/src/paperguard/api/jobs.py` | Quản lý tiến trình phân tích bài nộp | Bổ sung lưu trường `passed` và `core` vào summary |
| `platform/backend/src/paperguard/api/app.py` | REST API routes & phục vụ web SPA | Cấu hình nạp SPA `platform/web/dist` tại root `/` |
| `platform/web/src/pages/JobView.tsx` | Trang chi tiết bài nộp & header điều hướng | Xóa dòng metadata trùng lặp; thu gọn cỡ chữ và padding |
| `platform/web/src/pages/Home.tsx` | Trang chủ, upload PDF/ZIP, bảng sổ theo dõi | Sửa lỗi icon kính lúp đè chữ; đơn giản hóa cột định dạng & tài liệu |
| `platform/web/src/components/Overview.tsx` | Biên bản tổng quan & 3 module chỉ số | Xóa text dài thừa; cân bằng 3 card; thu nhỏ Donut chart |
| `platform/web/src/index.css` | Hệ thống stylesheet cốt lõi & reset | Triệt tiêu nút cuộn `::-webkit-scrollbar-button`; tối ưu zoom 100% |
| `platform/web/src/review.css` | Stylesheet workspace kiểm tra định dạng | Rút gọn khoảng cách danh sách lỗi ưu tiên & thanh tiến độ |
| `platform/web/src/main.tsx` | Điểm vào của ứng dụng React | Thêm MutationObserver bảo vệ DOM |
| `platform/backend/scripts/run_eval_80.py` | Script kiểm thử tự động benchmark | Script chạy kiểm thử độc lập 80 bài và trích xuất chỉ số |
| `.gitignore` | Cấu hình loại trừ Git | Loại trừ an toàn `.agents/`, `secrets.yaml`, datasets |

---

## 5. HƯỚNG DẪN KHỞI CHẠY & VẬN HÀNH

Hệ thống hiện tại có 2 phương thức vận hành tùy theo mục đích sử dụng:

### Phương thức 1: Vận hành Độc lập (Production / Demo) – KHÔNG CẦN BẬT FRONTEND
Vì giao diện web đã được build sẵn vào thư mục `platform/web/dist/`, backend FastAPI sẽ tự động phục vụ cả web UI lẫn API:
```bash
# Kích hoạt môi trường và chạy:
python platform/backend/run.py
```
- Truy cập trình duyệt tại: **`http://127.0.0.1:8000/`** (đầy đủ cả web và API).

### Phương thức 2: Vận hành Phát triển (Development / Sửa code Frontend)
Khi cần chỉnh sửa thêm mã nguồn giao diện (React/CSS) và cần tính năng Hot-Reload tự động cập nhật:
```bash
# Terminal 1: Chạy Backend
python platform/backend/run.py

# Terminal 2: Chạy Frontend Dev Server
cd platform/web
npm run dev
```
- Truy cập trình duyệt tại: **`http://localhost:5173/`**.
- Sau khi chỉnh sửa xong, đóng gói lại bản tĩnh:
  ```bash
  npm --prefix platform/web run build
  ```

---

## 6. KẾ HOẠCH & ĐỊNH HƯỚNG TIẾP THEO (ROADMAP)

1. **Phát triển Module ② Đối chiếu số liệu (Consistency Engine):**
   - Hiện thực hóa tính năng đối chiếu số liệu giữa câu văn kết luận và bảng thực nghiệm (Table / Result).
2. **Hỗ trợ thêm các Quy chuẩn Định dạng mới:**
   - Mở rộng thêm template IEEE Transactions (2 cột) và ACM Conference bên cạnh Springer LNCS hiện tại.
3. **Mở rộng tính năng xuất báo cáo nghiệm thu:**
   - Hoàn thiện xuất báo cáo kiểm định dạng PDF/A phục vụ công tác lưu trữ của trường đại học.

