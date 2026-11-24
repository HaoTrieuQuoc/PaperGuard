# PaperGuard

Nền tảng giúp giảng viên AI kiểm tra nhanh bài báo khoa học của sinh viên theo mẫu Springer LNCS.
PaperGuard chỉ ra lỗi sai trong bài, không chấm điểm.

## Bản đồ project

```
PaperGuard/
├── platform/                  CHẠY SẢN PHẨM
│   ├── backend/               API FastAPI + các module kiểm tra (Python)
│   │   ├── src/paperguard/
│   │   │   ├── parsing/        đọc PDF (PyMuPDF)
│   │   │   ├── layout/         chạy model PGLayoutNet
│   │   │   ├── ir/             dựng PaperIR (tên bài, đề mục, caption, tài liệu…)
│   │   │   ├── format_engine/  Module 1 · Format (78 rule, theo template YAML)
│   │   │   ├── consistency/    Module 2 · Consistency (fields/: Model 1 Field Tagger + Model 2 Compatibility)
│   │   │   ├── references/     Module 3 · References (tra Crossref / OpenAlex)
│   │   │   ├── services/       hàng đợi job, render trang, xuất Excel
│   │   │   ├── api/            app FastAPI + routes/ (system, jobs, reports, media)
│   │   │   └── config.py       nạp cấu hình: env > .env > secrets.yaml > platform.yaml
│   │   ├── configs/            platform.yaml, templates/springer_lncs.yaml
│   │   ├── models/             weight Model 1, Model 2 của Consistency (không lên git)
│   │   ├── tests/  scripts/
│   │   ├── data/               bài đã tải lên, cache (không lên git)
│   │   ├── .env.example        mọi biến môi trường; copy thành .env (không lên git)
│   │   └── run.py
│   └── web/                   giao diện React + Vite (src/: pages, components, hooks, styles/tokens.css; DESIGN.md)
├── research/                  LÀM MODEL & DỮ LIỆU
│   ├── layoutnet/             train, đánh giá, notebook Kaggle, checkpoint (outputs/)
│   ├── data_pipeline/
│   │   ├── crawl/             crawl metadata + PDF ECCV 2024
│   │   └── metadata/          workbook metadata + notebook EDA
│   └── datasets/              PDF gốc (LNCS_Springer) + nhãn 800 bài (Dataset_800), không lên git
├── docs/
│   ├── platform/              sơ đồ kiến trúc, rubric Format, kết quả đánh giá
│   └── project/               proposal, review (không lên git)
└── README.md
```

Module 4 (Memory) dùng embedding truy xuất + Cross-Encoder xác minh ngữ nghĩa; giải thích RAG qua LLM là tùy chọn. Xem [hướng dẫn Memory v2](docs/platform/memory_v2.md).

## Chạy nền tảng

Thành viên mới clone repo: làm theo **[SETUP.md](SETUP.md)** (cài đặt từng bước, file cần xin, lỗi thường gặp).

Cần Python 3.11, Node 20+ và checkpoint PGLayoutNet tại
`research/layoutnet/outputs/kaggle_runs/v1_pg-p2-pglayoutnet/p2_pglayoutnet/final`.

```bash
pip install -r platform/backend/requirements.txt
cd platform/web && npm install && npm run build && cd ../..
python platform/backend/run.py          # http://127.0.0.1:8000
```

Sửa giao diện: chạy server như trên và `cd platform/web && npm run dev` (http://localhost:5173).
Test: `cd platform/backend && python -m pytest`. Chi tiết: [platform/backend/README.md](platform/backend/README.md).

## Model và dữ liệu

Xem [research/layoutnet/README.md](research/layoutnet/README.md). Các lệnh chạy từ thư mục gốc, ví dụ
`python research/layoutnet/scripts/evaluate.py --compare`.
