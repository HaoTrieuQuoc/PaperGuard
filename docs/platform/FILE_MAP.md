# Bản đồ file và thư mục PaperGuard

Tài liệu này dành cho thành viên nhóm cần **hiểu repo** và **viết báo cáo**. Nó giải thích từng thư mục, kể cả các thư mục
bị `.gitignore` nên **không có trên GitHub** (bạn clone về sẽ thiếu, hoặc thấy trên máy trưởng nhóm mà không thấy trên máy mình).

Cập nhật: 15/11/2026. Mọi đường dẫn tính từ thư mục gốc `PaperGuard/`.

---

## 0. Đọc nhanh

PaperGuard giúp giảng viên kiểm tra bài báo sinh viên theo mẫu **Springer LNCS**. Hệ thống chỉ ra lỗi, **không chấm điểm**.

```
PDF ─► parsing (PyMuPDF) ─► layout (PGLayoutNet, Model 1) ─► ir (PaperIR) ─┬► Module 1 Format       (format_engine, luật YAML)
                                                                            ├► Module 2 Consistency  (consistency, luật + FactTagger/Model 2)
                                                                            └► Module 3 References   (references, OpenAlex + Crossref)
                                                                                         │
                                                                         api (FastAPI) ◄─┴─► web (React)  ──► báo cáo cho giảng viên
```

| Khái niệm | Nghĩa | Nằm ở đâu |
|---|---|---|
| **Model 1 = PGLayoutNet** | Nhận diện bố cục: gán nhãn cho từng từ/khối (title, abstract, caption, table…). Biến thể: LiLT (B1), LayoutLMv3 (B2), PGLayoutNet v1 (P1), PGLayoutNet v2 (P2, bản đang dùng) | `research/layoutnet/` (huấn luyện), `platform/backend/src/paperguard/layout/` (chạy thật) |
| **Model 2 = FactTagger** | LUKE-large: NER + RE + FACT, đọc số liệu trong câu văn (MODEL, DATASET, METRIC, VALUE, SPLIT) | `research/facttagger/` |
| **Model 3 = Consistency** | Không phải mạng nơ-ron. Lớp so sánh số liệu có kiểm soát, ăn fact từ luật và từ Model 2 | `platform/backend/src/paperguard/consistency/` |
| **PaperIR** | Biểu diễn có cấu trúc của bài (tên bài, đề mục, caption, hình/bảng, công thức, tài liệu). Mọi module kiểm tra đọc PaperIR thay vì đọc lại PDF | `platform/backend/src/paperguard/ir/builder.py` |
| **Module 4 Memory** | Lưu đánh giá của giảng viên ("đúng là lỗi" / "báo nhầm"), có chỗ trên giao diện nhưng **chưa có code** trong `src/paperguard/` | chưa có |

---

## 1. Cái gì có trên Git, cái gì không

Ký hiệu dùng xuyên suốt: ✅ có trên GitHub · 🚫 bị ignore (chỉ có trên máy trưởng nhóm / Drive) · ⚠️ chưa commit hoặc đang sửa dở.

| Đường dẫn | Git | Kích thước ước tính | Vì sao ignore | Lấy ở đâu |
|---|---|---|---|---|
| `research/datasets/` | 🚫 | **11 GB** (Dataset_800 6,8 GB; LNCS_Springer 2,9 GB; Test_Dataset 240 MB; Test_Matcher_v2) | quá lớn | xin trưởng nhóm; bản gốc ảnh/nhãn trên Kaggle `mainhatthong/paper-guard-dataset` |
| `research/layoutnet/outputs/` | 🚫 | **2,7 GB** | checkpoint, dự đoán, dữ liệu đã tiền xử lý | xin trưởng nhóm (bắt buộc cần `.../p2_pglayoutnet/final/` để chạy app) |
| `research/facttagger/outputs/` | 🚫 | **1,8 GB** (mỗi `model.safetensors` ~870 MB, GitHub từ chối >100 MB) | quá lớn | xin trưởng nhóm; chỉ cần nếu chạy Consistency kèm FactTagger |
| `platform/backend/data/` | 🚫 | **1,1 GB**, 292 job | dữ liệu chạy thật (PDF sinh viên tải lên, kết quả, cache) | tự sinh khi chạy app |
| `platform/backend/configs/secrets.yaml` | 🚫 | vài dòng | chứa API key | copy từ `secrets.example.yaml`, điền key |
| `platform/web/node_modules/`, `platform/web/dist/` | 🚫 | — | sinh ra bằng `npm install` / `npm run build` | tự sinh (xem `SETUP.md`) |
| `docs/project/` | 🚫 | 6 file | tài liệu riêng của nhóm (proposal, review) | xin trưởng nhóm |
| `.claude/` | 🚫 | nhỏ | cấu hình và dữ liệu thử của công cụ AI cục bộ | không cần |
| `.venv/`, `__pycache__/`, `.pytest_cache/`, `.ipynb_checkpoints/` | 🚫 | — | cache/môi trường cục bộ | tự sinh |
| `apply_consistency.py`, `apply_consitency.py` (ở gốc) | 🚫 | — | script tạm, nằm trong `.gitignore` | không cần |

> Lưu ý: `README.md` và `SETUP.md` ở gốc có sơ đồ cũ hơn. Bản này đầy đủ hơn vì thêm `research/facttagger/`, `consistency/`,
> các thư mục ignore và hướng dẫn viết báo cáo.

---

## 2. Cây thư mục tổng thể

```
PaperGuard/
├── README.md, SETUP.md             ✅ giới thiệu, cài đặt từng bước
├── .gitignore                      ✅ quy tắc ignore (đọc bảng mục 1)
├── .claude/                        🚫 công cụ AI cục bộ (launch.json, ảnh chụp giao diện, test matcher)
│
├── platform/                       ✅ SẢN PHẨM chạy được
│   ├── backend/                    API FastAPI + 3 module kiểm tra (Python)
│   └── web/                        giao diện React 19 + Vite + TypeScript
│
├── research/                       ✅ (trừ phần ignore) LÀM MODEL VÀ DỮ LIỆU
│   ├── data_pipeline/              crawl PDF/metadata, EDA
│   ├── layoutnet/                  Model 1: huấn luyện, đánh giá, tài liệu
│   ├── facttagger/                 Model 2: huấn luyện LUKE, dataset v3     ⚠️ chưa commit
│   └── datasets/                   🚫 PDF gốc + nhãn + bộ test
│
└── docs/
    ├── platform/                   ✅ tài liệu kỹ thuật, kết quả đánh giá, sơ đồ
    │   └── model2/v2.2/            ⚠️ METRICS.md, REPORT.md, figures/ của Model 2 (chưa commit)
    └── project/                    🚫 proposal, review, đáp án test
```

---

## 3. `platform/` – sản phẩm

### 3.1 `platform/backend/`

| Đường dẫn | Vai trò |
|---|---|
| `run.py` | điểm chạy duy nhất: API + giao diện tại http://127.0.0.1:8000 |
| `requirements.txt` | thư viện Python (torch, transformers 4.x, PyMuPDF, FastAPI…). Cài torch CUDA/CPU trước |
| `README.md` | mô tả backend, cách chạy, bảng tối ưu tốc độ, danh sách rule theo nhóm |
| `configs/platform.yaml` | thiết bị, đường dẫn checkpoint, số tiến trình, cổng, khối `references:` và `consistency:` |
| `configs/secrets.example.yaml` | ✅ mẫu khoá. Bản thật `secrets.yaml` là 🚫 |
| `configs/templates/springer_lncs.yaml` | **toàn bộ ngưỡng của rule** (cỡ chữ, vùng chữ 122×193 mm, giới hạn trang…), tách khỏi code. Có các khối `core`, `reject_on`, `elsewhere`, `disabled`, `rules` |
| `scripts/` | script chạy ngoài app: `evaluate_format.py` (đánh giá 80 bài LNCS thật), `run_eval_80.py` (80 test case lỗi cài sẵn), `run_testset.py` (40 test cũ), `build_rubric_page.py` (sinh `rubric_format.html`), `build_diagram_page.py` (sinh `diagrams/index.html`) |
| `tests/` | pytest: `test_format_rules.py` (rule trên PaperIR dựng tay), `test_layout_engine.py` (engine nhanh khớp code lúc train), `test_pipeline.py` (PDF thật + lỗi sửa thẳng), `test_references.py` (nguồn giả, không cần mạng), `test_export.py`, `test_consistency.py`. Thiếu checkpoint/PDF mẫu thì test **skipped**, không phải lỗi |
| `data/` | 🚫 xem 3.1.1 |

**`src/paperguard/` (package lõi)**

| Thư mục / file | Vai trò |
|---|---|
| `pipeline.py` | điều phối: PDF → parse → LayoutNet → PaperIR → Format → (References, Consistency), có thời gian từng bước |
| `config.py` | đọc `platform.yaml`, cho phép ghi đè bằng biến môi trường `PAPERGUARD_*` |
| `parsing/` | `pdf_parser.py` đọc PDF bằng PyMuPDF (từ, bbox, font, cỡ chữ, vùng đồ hoạ). **Phải giống hệt** `research/layoutnet/pglayoutnet/pdf_parser.py` để đặc trưng khớp lúc train. `document.py` parse cả file, song song 4 tiến trình |
| `layout/` | chạy PGLayoutNet v2: `features.py` (đặc trưng đầu vào), `model.py` (kiến trúc, phần suy luận), `engine.py` (suy luận tối ưu độ trễ, cả bài), `fast_attention.py` (attention SDPA nhanh hơn ~1,7×, cho nhãn trùng 100%) |
| `ir/builder.py` | dựng PaperIR từ nhãn layout. Mỗi block có `pdf_block` (thêm cho Consistency) |
| `format_engine/` | **Module 1 Format**. `core.py` (registry rule, runner), `rules/` (7 nhóm: `page`, `front`, `sections`, `captions`, `equations`, `typography`, `references`; `_numbering.py` kiểm tra đánh số dùng chung), `guides.py` và `guides_plain.py` (hướng dẫn sửa lỗi hiển thị trong giao diện) |
| `references/` | **Module 3 References**. `parser.py` tách mục tài liệu, `citations.py` nối trích dẫn trong bài với danh mục, `ligatures.py` sửa chữ bị vỡ do ligature ("di erentiable"), `sources.py` OpenAlex + Crossref có cache, `matcher.py` so khớp bản ghi, `checker.py` điều phối |
| `consistency/` | **Module 2 Consistency (Model 3)** ⚠️ chưa commit hết. `document.py`, `tables.py`, `vocab.py`, `numbers.py`, `extract.py`, `anchor.py` (bắt đầu từ ô bảng, tìm câu nhắc tới), `arith.py` (tính lại số), `checker.py` (so sánh, Tier A/B, sinh finding), `facttagger.py` + `facttagger_engine.py` (cầu nối Model 2). Có `README.md` riêng đầy đủ |
| `api/` | `app.py` (routes + phục vụ web `dist/`), `jobs.py` (hàng đợi job, một worker/một GPU), `export.py` (xuất danh sách lớp ra Excel, **không có điểm số, có chủ ý**) |

> ⚠️ README của `consistency/` nhắc `memory/` và `pages/Home.tsx` đã sửa. Thư mục `memory/` **không tồn tại** trong code hiện tại.

#### 3.1.1 `platform/backend/data/` (🚫, tự sinh khi chạy)

```
data/
├── jobs/<YYYYMMDD-HHMMSS-xxxxxx>/    mỗi bài tải lên là một job (hiện hơn 290 job)
│   ├── input.pdf                      PDF sinh viên tải lên
│   ├── job.json                       trạng thái, tên bài, tóm tắt
│   ├── result.json                    PaperIR + kết quả Format
│   ├── references.json                kết quả tra cứu tài liệu tham khảo
│   ├── consistency.json               kết quả Consistency (schema pg-model3-consistency-1.0)
│   ├── pages/                         ảnh từng trang đã render (để hiển thị khung lỗi)
│   └── facttagger/{input,output}/     word table đưa vào / fact.json lấy ra từ FactTagger
├── refcache/{openalex,crossref}/      cache phản hồi tra cứu tài liệu, giữ 30 ngày
└── eval_80_results.json               kết quả thô của `scripts/run_eval_80.py`
```

Xoá `data/` không làm hỏng code, chỉ mất lịch sử bài đã chạy.

### 3.2 `platform/web/`

| File | Vai trò |
|---|---|
| `package.json`, `vite.config.ts`, `tsconfig*.json`, `eslint.config.js`, `index.html` | cấu hình dự án. Dev server proxy `/api` sang :8000 |
| `src/main.tsx`, `App.tsx` | khởi tạo React, định tuyến |
| `src/api.ts`, `types.ts` | gọi REST API, kiểu dữ liệu **phải khớp JSON backend** |
| `src/pages/Home.tsx` | trang chủ: tải PDF/ZIP, sổ theo dõi bài nộp |
| `src/pages/JobView.tsx` | khung chi tiết một bài, các tab |
| `src/components/Overview.tsx` | tổng quan 3 khối: Format, References, Consistency |
| `src/components/FormatTab.tsx`, `ReferencesTab.tsx`, `ConsistencyTab.tsx` | ba tab kiểm tra |
| `src/components/IssueDetail.tsx`, `PageViewer.tsx` | chi tiết lỗi kèm hướng dẫn sửa; xem trang PDF với khung lỗi |
| `src/issues.ts`, `labels.ts` | gom lỗi theo mức ưu tiên; nhãn hiển thị tiếng Việt |
| `src/index.css`, `review.css`, `refs.css` | design system, bố cục workspace, bảng tài liệu tham khảo. ⚠️ `review.css` đang có xung đột merge (`UU`) cần xử lý trước khi commit |
| `dist/` | 🚫 bản build, backend phục vụ trực tiếp. Tạo bằng `npm run build` |
| `node_modules/` | 🚫 `npm install` |

---

## 4. `research/` – làm model và dữ liệu

### 4.1 `research/datasets/` (🚫)

| Thư mục | Nội dung | Dùng để |
|---|---|---|
| `LNCS_Springer/` | **800 PDF** bài LNCS gốc, tên `<ISBN>_<chương>.pdf` | nguồn PDF để căn nhãn, huấn luyện Model 1 |
| `Dataset_800/` | ảnh trang và nhãn dạng YOLO (xuất từ Roboflow). `images/{train,val,test}`, `labels/{...}` (khoảng 11,4 nghìn ảnh train), `data.yaml`, `class_mapping.csv`, `split_manifest.csv`, `_meta/` | nhãn vùng chuẩn, **12 lớp** (nhãn final, không đổi). Chia 640/80/80 bài **theo paper_id** để không rò rỉ |
| `Test_Dataset/` + `Test_Dataset.zip` | **80 PDF** `..._TC001..TC080.pdf`, được cài lỗi Format/References có chủ đích | chạy `run_eval_80.py`, báo cáo 80 test case. Đáp án: `docs/project/PaperGuard_80_TestCases.md` |
| `Test_Matcher_v2/` | `gt.jsonl` + `pdfs/` + `README.md` (49 case: text↔bảng và text↔text, có cả nhất quán và không nhất quán) | kiểm tra Consistency; dựng bằng `research/consistency_bench/build_testset.py`, chấm bằng `eval_testset.py` |

12 lớp nhãn: `abstract_block, author_block, body_text, caption, equation, figure, ignore, keywords_block, references_block,
section_heading, table, title`. `class_mapping.csv` có lớp `PaperGuard-LNCS-10` (id 0, rỗng) bị bỏ khi tiền xử lý.

### 4.2 `research/layoutnet/` – Model 1

| Đường dẫn | Git | Nội dung |
|---|---|---|
| `README.md`, `requirements.txt` | ✅ | cách audit, chuẩn bị dữ liệu, đánh giá |
| `configs/train_protocol.json` | ✅ | giao thức huấn luyện **chung** cho mọi model (batch 16, 20 epoch, AdamW, cosine, fp16, seed 42, 2×T4) |
| `pglayoutnet/` | ✅ | thư viện: `pdf_parser.py`, `align.py` (chiếu nhãn YOLO lên từ PDF, từ lấy nhãn của hộp phủ ≥50%), `evaluation.py` (chấm chung, F1 mức block) |
| `scripts/` | ✅ | `audit_dataset.py`, `prepare_data.py`, `visualize_alignment.py`, `evaluate.py`, `infer_p2_demo.py`, `export_p2_page_images.py`, `build_p2_output_page.py` |
| `kaggle/{b1_lilt,b2_layoutlmv3,p1_pglayoutnet,p2_pglayoutnet}/` | ✅ | notebook + script train trên Kaggle, `kernel-metadata.json`, log train |
| `notebooks/` | ✅ | `compare_4_models`, `compare_b1_b2`, `compare_b1_b2_insights` (`.ipynb` và `.py`) |
| `docs/` | ✅ | tài liệu giải thích và slide: `bang_so_sanh_layoutnet.md` (so sánh từng thành phần LayoutLMv3 → v1 → v2), `model_architectures.md/.html`, `kien_truc_layoutnet_v1_v2.html`, `p1_explained.html`, `p2_explained.html`, `script_thuyet_trinh_layoutnet.md`, `slides_review2/{vi,en}/` (slide review 2), `_src/` và `_parts/` (nguồn sinh trang HTML) |
| `outputs/` | 🚫 2,7 GB | xem bên dưới |

**`outputs/` (🚫)**

| Thư mục | Nội dung |
|---|---|
| `data_v1/`, `data_v2/` | dữ liệu đã căn nhãn `{train,val,test}.jsonl.gz` (mỗi dòng một trang: từ, bbox, cỡ chữ, đậm, nghiêng, font, nhãn từ, block, vùng đồ hoạ), `labels.json`, `prepare_summary.json`. `data_v1/alignment_check/` là ảnh kiểm tra căn nhãn |
| `audit/audit_report.json` | báo cáo audit dataset (đếm lớp, hộp lỗi, rò rỉ giữa các split) |
| `kaggle_runs/` | kết quả tải về từ Kaggle: `v1_pg-b1-lilt`, `v2_pg-b2-layoutlmv3`, `v2_pg-p1-pglayoutnet`, `v1_pg-p2-pglayoutnet`. Mỗi thư mục có `*_metrics.json`, `*_config.json`, dự đoán `.jsonl.gz`, log. **Checkpoint đang dùng:** `v1_pg-p2-pglayoutnet/p2_pglayoutnet/final/` (~515 MB: `model.safetensors`, `config.json`, tokenizer…) |
| `eval/` | kết quả `evaluate.py`: `comparison.md` (bảng so sánh), `B1_lilt/`, `B2_layoutlmv3/`, `sanity_gt/` (phải ra 1,000), mỗi nơi có `report.json` và ma trận nhầm lẫn |
| `demo_p2/predictions.json` | đầu ra mẫu của P2 trên vài trang test |

### 4.3 `research/facttagger/` – Model 2 ⚠️ chưa commit

| Đường dẫn | Git | Nội dung |
|---|---|---|
| `README.md`, `MODEL2_CONTRACT.md`, `requirements.txt`, `run_all.py` | ✅ (khi commit) | luồng train/đánh giá/đóng gói; **hợp đồng** schema `ner.json`, `re.json`, `fact.json` mà Model 3 đọc |
| `pg_m2/` | ✅ | package: `train_ner.py`, `train_re.py`, `modeling.py`, `trainer.py`, `data.py`, `dic.py` (từ điển), `evaluate.py`, `evaluate_all.py`, `infer.py`, `predict.py`, `report.py`, `package.py`… |
| `configs/kaggle.yaml` | ✅ | cấu hình chạy trên Kaggle 2×T4 |
| `notebooks/PG_Model2_LUKE_Kaggle.ipynb` | ✅ | notebook chạy trên Kaggle |
| `docs/MODEL2.md`, `PG_m2_luke.md` | ✅ | mô tả thiết kế |
| `dataset_v3/` | ✅ | **bộ dữ liệu train lại v3**: `README.md` (vì sao v2 sai, v3 sửa gì), `build_v3.py`, `build_distant.py`, `make_candidates.py`, `convert_hand_labels.py`, `compare_with_hand.py`, `labels/hand.jsonl` (nhãn tay 30 bài), `labels_raw/b00..b10.txt`, `gold_papers.txt`, `candidates_v3.jsonl` |
| `outputs/kaggle_runs/v2.2_luke-large/` | 🚫 1,8 GB | gói model đã train: `ner/`, `re/` (mỗi nơi có `model.safetensors`, `head_config.json` chứa ngưỡng; `ner/tok_hf4/` là tokenizer chuyển cho transformers 4.x, **bắt buộc** nếu dùng chung môi trường với LayoutNet), `dic/`, `code/`, `metrics/`, `samples/`, `logs/`, `pipeline_config.json`, `MODEL2_CONTRACT.md`, `README.md` |

Số liệu và biểu đồ của Model 2 đã được copy ra `docs/platform/model2/v2.2/` ✅ để dùng khi viết báo cáo mà không cần file model.

### 4.4 `research/data_pipeline/`

| Đường dẫn | Nội dung |
|---|---|
| `crawl/` | crawl bài ECCV 2024: `crawl_eccv2024_metadata.py`, `rename_pdfs_by_doi.py`, `build_eccv2024_sheet.mjs`, `run_eccv2024_pipeline.ps1`, `README.md`. Thư mục `crawl/output/` (PDF tải về, JSON, Excel) là 🚫 |
| `metadata/` | `Dataset_metadata.xlsx` (metadata sạch), `Dataset_Metadata_Reduce_Final_800.xlsx` (bản 800 bài cuối), `Deleted_PDFs_Not_In_Final_800.csv` (bài bị loại), 4 notebook EDA (`PaperGuard_EDA*.ipynb`, bản EN/VI, bản đầy đủ và bản 800 bài) |

---

## 5. `docs/platform/` – tài liệu kỹ thuật (✅)

| File | Nội dung | Dùng cho chương báo cáo |
|---|---|---|
| `format_rule_engine.md` | luồng kỹ thuật Format, cách thêm/sửa rule | thiết kế Module 1 |
| `format_rules.md`, `rubric_format.html`, `rubric_100.html` | danh sách rule theo mức (lỗi/cảnh báo/gợi ý), cơ sở, hướng dẫn sửa. HTML có tìm kiếm | phụ lục danh sách rule |
| `format_eval.md` | đánh giá Format trên 80 bài LNCS thật: tốc độ, tỉ lệ rule kích hoạt | đánh giá Module 1 |
| `PaperGuard_80_TestCases_Evaluation_Report.md` | kết quả 80 test case lỗi cài sẵn (120 lỗi mục tiêu), GPU RTX 3050, ngày chạy 12/11/2026 | đánh giá hệ thống |
| `testset_report.md` | bản đánh giá cũ trên 40 PDF (39/40 lỗi được bắt) | lịch sử, không nên trích số mới |
| `consistency.md` | thiết kế Module 2 | thiết kế Module 2 |
| `model2/v2.2/METRICS.md`, `REPORT.md`, `figures/*.png` | số liệu, báo cáo, biểu đồ Model 2 (training curves, F1 theo loại, confusion role…) ⚠️ chưa commit | đánh giá Model 2 |
| `camera_ready_rules.md` | rule đề xuất từ góp ý camera-ready, chia Format / đã có / module khác | mở rộng rule |
| `plan_latex_input.md` | kế hoạch hỗ trợ đầu vào LaTeX, **mới là đề xuất** | hướng phát triển |
| `ux_feedback_giang_vien.md` | góp ý giả lập từ góc nhìn giảng viên (phiên 01/11/2026) | đánh giá UX |
| `SESSION_CONTEXT_AND_PROGRESS.md` | nhật ký phiên làm việc 13/11/2026. **Đã cũ** ở mục Consistency (nói "đang hoàn thiện"; thực tế đã có code) | tham khảo tiến độ |
| `diagrams/` | 4 sơ đồ (`01_format_pipeline`, `02_system_architecture`, `03_paperir_builder`, `04_rule_engine`) dạng `.svg` + `.png`, `index.html` gộp sẵn | **hình minh hoạ cho báo cáo** |

`docs/project/` (🚫): `Proposal.docx`, `PaperGuard_Proposal_2_Vietnamese_Current_Architecture.docx`, `current_context_1.docx`,
`AI_Capstone_Review1_GFA26AI01.pdf`, `Layoutlmv3.pdf` (bài báo gốc LayoutLMv3), `PaperGuard_80_TestCases.md` (đáp án 80 test case).

---

## 6. Dữ liệu chảy qua hệ thống như thế nào

| Bước | Vào | Ra | File sinh ra (trong `data/jobs/<id>/`) |
|---|---|---|---|
| 1. Parse | `input.pdf` | từ, bbox, font, cỡ chữ, vùng đồ hoạ | (bộ nhớ) |
| 2. Layout | bản ghi từng trang + ảnh 224×224 | nhãn 12 lớp cho từng từ và block | (bộ nhớ) |
| 3. PaperIR | nhãn layout | tên bài, đề mục, caption, hình/bảng, công thức, tài liệu | `result.json` |
| 4. Format | PaperIR + `springer_lncs.yaml` | danh sách lỗi (rule, mức, trang, bbox) | `result.json` |
| 5. References | mục tài liệu trong PaperIR | trạng thái từng mục (khớp/không thấy/…) | `references.json` |
| 6. Consistency | PaperIR + PDF (+ fact của FactTagger) | cặp số không khớp kèm bằng chứng | `consistency.json`, `facttagger/` |

---

## 7. Gợi ý nguồn khi viết báo cáo

| Cần viết | Nguồn chính |
|---|---|
| Tổng quan, kiến trúc, luồng xử lý | mục 0 và 6 ở đây; `docs/platform/diagrams/`; `platform/backend/README.md` |
| Bài toán, dữ liệu | `research/data_pipeline/` (crawl, metadata, EDA); `research/datasets/Dataset_800/`; mục 4.1 |
| Model 1 PGLayoutNet: thiết kế, so sánh B1/B2/P1/P2 | `research/layoutnet/docs/bang_so_sanh_layoutnet.md`, `model_architectures.md`, `research/layoutnet/outputs/eval/comparison.md`, `kaggle_runs/*/*_metrics.json`, `configs/train_protocol.json` |
| Model 2 FactTagger | `research/facttagger/README.md`, `dataset_v3/README.md`, `docs/platform/model2/v2.2/` |
| Module 1 Format | `format_rule_engine.md`, `format_rules.md`, `rubric_format.html`, `springer_lncs.yaml`, `format_eval.md` |
| Module 2 Consistency | `docs/platform/consistency.md`, `platform/backend/src/paperguard/consistency/README.md`, `research/datasets/Test_Matcher_v2/README.md` |
| Module 3 References | `platform/backend/src/paperguard/references/`, `platform/backend/tests/test_references.py`, khối `references:` trong `platform.yaml` |
| Đánh giá hệ thống | `PaperGuard_80_TestCases_Evaluation_Report.md`, `format_eval.md`, `platform/backend/tests/` |
| Giao diện, UX | `ux_feedback_giang_vien.md`, `platform/web/src/` |
| Cài đặt, vận hành | `SETUP.md` |

**Số liệu có thể trích** (kèm nguồn, hãy mở file nguồn kiểm tra lại trước khi đưa vào báo cáo):

| Số liệu | Nguồn |
|---|---|
| Tốc độ ~2 s/bài, 116 ms/trang trên RTX 3050 4 GB (parse 46, LayoutNet 56, PaperIR 12, rule 3 ms) | `platform/backend/README.md`, `format_eval.md` |
| Block macro-F1 trên test: LiLT 0,981; LayoutLMv3 0,978; chuẩn kiểm tra `sanity_gt` = 1,000 | `research/layoutnet/outputs/eval/comparison.md` |
| LayoutNet v1 nâng macro-F1 từ 0,9829 lên 0,9860 (cao nhất trong 4 model) | `bang_so_sanh_layoutnet.md` |
| Model 2 trên test (72 bài): NER strict F1 0,854; RE end-to-end F1 0,397; FACT exact end-to-end F1 0,134 | `docs/platform/model2/v2.2/METRICS.md` |
| Test Consistency: 49 case (Test_Matcher v2) | `research/datasets/Test_Matcher_v2/README.md` |

---

## 8. Chỗ dễ viết sai (đọc trước khi trích)

1. **Số rule không thống nhất giữa các file.** `backend/README.md` ghi 56 rule (7 nhóm), `README.md` và `format_rule_engine.md` ghi 73,
   còn code hiện có khoảng 78 hàm `@rule` trong `format_engine/rules/`. Hãy lấy số từ `rubric_format.html` hoặc `GET /api/rules` khi app đang chạy.
2. **Nhãn Model 2 là nhãn máy**, không phải nhãn người. `METRICS.md` ghi rõ F1 đo mức khớp với "teacher" (DIC + luật + GLiNER + Qwen).
   Chỉ `gold_test` (nhãn tay) mới phản ánh độ chính xác thật. Trên bài thử, FactTagger gần như không gắn được MODEL/DATASET
   (FACT end-to-end F1 ≈ 0,13), nên **mọi phát hiện Consistency hiện nay đến từ luật**. Báo cáo cần nói thẳng và nên có ablation `source: rules` so với `source: auto`.
3. **Consistency không kết luận "sai"**, chỉ báo "mâu thuẫn" hoặc "cần xem lại" kèm bằng chứng. Giảng viên quyết định.
4. **Không có điểm số.** Có chủ ý, kể cả khi xuất Excel (`api/export.py`).
5. **Test_Dataset và Test_Matcher_v2 là hai bộ khác nhau**: bộ đầu cài lỗi định dạng/tài liệu (120 lỗi), bộ sau kiểm tra so khớp số liệu (49 case).
6. **`SESSION_CONTEXT_AND_PROGRESS.md` và `README.md` đã cũ** ở phần Consistency và Memory.
7. **Module 4 Memory chưa có code.** Chỉ có chỗ trên giao diện và ý tưởng `fingerprint` trong `consistency.json`.
8. Model 1 chạy được trên CPU nhưng chậm hơn; số 2 s/bài là trên GPU RTX 3050.
9. Đừng đưa các thứ sau lên Git: `secrets.yaml`, `*.safetensors`, `data/`, `research/datasets/`, `outputs/`. `.gitignore` đã chặn, nhưng đừng dùng `git add -f`.
