# Báo cáo Kỹ thuật Toàn diện: Module Paper Memory — Từ Kho Dữ liệu, Xác minh Ngữ nghĩa Cross-Encoder đến Tích hợp Web (PaperGuard)

> **Cập nhật:** 24/11/2026 · **Nhánh:** `main` · **Schema hiện hành:** `pg-memory-2.0` (`chunk_version: block-token-v2`)  
> **Mục đích tài liệu:** Trình bày chi tiết toàn bộ kiến trúc **Paper Memory v2** (Module ④ của **PaperGuard**): xây dựng kho chỉ mục không chồng lấn theo ngân sách token (`data/memory_v2`), lưu trữ kép Qdrant + SQLite kèm tự động tăng tốc NumPy RAM (nhanh hơn 93,4×), tầng xác minh ngữ nghĩa bằng Cross-Encoder (`cross-encoder/stsb-roberta-base`), tính năng giải thích có trích dẫn nguyên văn theo yêu cầu (**Ask AI** qua Gemini / OpenAI / OpenRouter), kết quả benchmark 140 test case, tích hợp Backend FastAPI và Giao diện Web v3.

---

## 1. Tổng quan & Mục tiêu

**Paper Memory** (Module ④ của PaperGuard) thực hiện nhiệm vụ **đối chiếu nội dung bài báo mới nộp với kho bài đã lưu** (gồm kho bài LNCS chuẩn và các bài sinh viên/giảng viên đã lưu vào bộ nhớ) để phát hiện:
- **Tương đồng mức toàn bài (`matches`, độ phủ từ đã xác minh `≥ 25%`):** sao chép toàn bài, ghép đoạn lớn hoặc diễn đạt lại diện rộng;
- **Cảnh báo tương đồng cục bộ (`local_alerts`, độ phủ `< 25%` nhưng có đoạn vượt ngưỡng xác minh ngữ nghĩa):** chép cục bộ 1–2 mục (ví dụ Abstract/Method) ghép vào bài mới;
- **Giải thích chi tiết có dẫn chứng nguyên văn (tuỳ chọn theo yêu cầu):** giúp giảng viên nhanh chóng đối chiếu điểm giống và điểm khác giữa từng cặp đoạn văn.

### Nguyên tắc thiết kế cốt lõi (Paper Memory v2)
1. **Kiến trúc 2 tầng Truy hồi → Xác minh (Retrieve → Verify):** tách biệt rõ tầng lọc nhanh bằng Bi-encoder (`BAAI/bge-small-en-v1.5`) và tầng xác minh ngữ nghĩa sâu bằng Cross-Encoder (`cross-encoder/stsb-roberta-base`). **So khớp từ vựng (`lexical_overlap`) chỉ phục vụ hiển thị/gắn nhãn phụ, không bao giờ qua mặt bước xác minh ngữ nghĩa.**
2. **Tự động chọn thiết bị (`device: auto`):** tự dùng `cuda` nếu máy có GPU và tự lùi về `cpu` khi triển khai trên server không GPU (như AWS EC2 `c7i.xlarge`).
3. **Chấm độ phủ từ không đếm đúp (`verified_word_coverage`):** chia đoạn không chồng lấn (`non-overlapping`) để tỷ lệ `%` phản ánh đúng tỷ lệ số từ của bài nộp thực sự có đoạn khớp đã được xác minh, **không kết luận "đạo văn"** mà chỉ cung cấp bằng chứng trực quan kèm số trang và `query_bbox` trên PDF.
4. **Phát hiện trùng chéo giữa các bài nộp khác job:** chỉ loại trừ chính `paper_id = job:<id>` đang xét (không loại theo `sha256`), nên nếu 2 sinh viên nộp 2 file giống hệt nhau ở 2 job khác nhau, hệ thống vẫn bắt trúng 100%.
5. **LLM giải thích tách rời hoàn toàn khỏi điểm số:** tính năng **Hỏi AI giải thích** chỉ chạy khi giảng viên chủ động bấm nút trên một cặp dẫn chứng cụ thể, bắt buộc trích dẫn nguyên văn có kiểm chứng tự động (`validate_explanation`), không bao giờ làm thay đổi điểm truy hồi.

---

## 2. Kiến trúc tổng thể & Luồng xử lý (v2)

```mermaid
flowchart LR
    subgraph OFFLINE["1. Xây kho v2 (build_memory_index.py -> data/memory_v2)"]
        TRAIN["640 bài LNCS train\n(data_v2/train.jsonl.gz)"] --> CV2["chunk_v2_pages()\nblock-token-v2\n(<=220 tok, không gối)"]
        XLSX["Metadata Excel\n(800 bài: DOI, Year, Field)"] --> META["Gộp metadata\n(title, DOI, URL)"]
        CV2 --> EMB1["Embedder (device: auto)\nBAAI/bge-small-en-v1.5\n(384-d L2-norm)"]
        EMB1 --> STORE["MemoryStore\nQdrant + SQLite\n+ NumPy RAM cache"]
        META --> STORE
    end

    subgraph ONLINE["2. Đối chiếu bài mới (pg-memory-2.0)"]
        IR["PaperIR\n(từ Model 1 LayoutNet)"] --> CIR["chunk_paper_ir()\n(Abstract + Body,\n<=220 tok, >=25 từ)"]
        CIR --> EMB2["Bi-encoder BGE-small\n(encode query chunks)"]
        EMB2 --> VEC["Auto-Switch Search\nNumPy RAM (<=100k vec)\n<-> Qdrant (>100k/remote)"]
        VEC --> CAND["Lọc retrieval_floor>=0.65\n<=2 đoạn/bài nguồn\n<=8 cặp/đoạn truy vấn"]
        CAND --> XENC["Cross-Encoder Verifier\nstsb-roberta-base\n(gate semantic_threshold)"]
        XENC --> AGG["Tính verified_word_coverage\nmatches (>=25%)\nlocal_alerts (<25%)"]
        AGG --> REP["memory.json (pg-memory-2.0)\n+ config_fingerprint + revision"]
        REP --> UI["Web UI v3 (MemoryTab)\n+ PageViewer + Lưu/Xoá kho"]
        UI -. "Bấm 'Hỏi AI giải thích'\n(on-demand)" .-> LLM["explainer.py\nGemini / OpenAI / OpenRouter\n+ validate_explanation()"]
    end
```

### Cấu trúc mã nguồn
```text
platform/backend/
├── configs/platform.yaml                      # cấu hình memory v2: dir (data/memory_v2), device: auto, reranker, LLM provider
├── .env.example                               # mẫu biến môi trường cho GEMINI / OPENROUTER / OPENAI API key
├── scripts/
│   ├── build_memory_index.py                  # nạp 640 bài LNCS train + metadata Excel vào kho v2
│   ├── eval_memory.py                         # benchmark 140 test case (5 nhóm: Exact, Splice, Local, Paraphrase, Hard Neg)
│   └── eval_memory_semantic.py                # đánh giá ngưỡng STS Cross-Encoder theo tập gắn nhãn tay (threshold sweep)
├── data/memory_v2/
│   ├── memory.db                              # SQLite: papers, chunks, memory_meta (revision/chunk_version/embedding), vector_outbox
│   └── qdrant/                                # Qdrant local embedded: collection "paper_sections" (384-d COSINE)
├── src/paperguard/
│   ├── services/memory.py                     # MemoryJobsMixin: cache theo revision + config_fingerprint, save/remove, explain
│   └── memory/
│       ├── __init__.py                        # public API, get_store(), config_fingerprint(), check_paper_memory(), save/remove
│       ├── chunker.py                         # chunker v2 (block-token-v2): không chồng lấn, giới hạn 220 token trên cả 2 tokenizer
│       ├── embedder.py                        # BAAI/bge-small-en-v1.5 (device: auto, 384-d L2-norm CLS pooling)
│       ├── reranker.py                        # SemanticVerifier: cross-encoder/stsb-roberta-base (device: auto, sigmoid [0,1])
│       ├── store.py                           # MemoryStore thread-safe: Qdrant + SQLite + tự chuyển đổi NumPy RAM (<=100k vector)
│       ├── matcher.py                         # truy hồi -> xác minh cross-encoder -> gom verified_word_coverage (pg-memory-2.0)
│       └── explainer.py                       # giải thích theo yêu cầu (Gemini/OpenAI/OpenRouter) + kiểm chứng trích dẫn nguyên văn
└── tests/
    ├── test_memory.py                         # 8 test: chunker, store, auto-switch NumPy/Qdrant, local alerts
    ├── test_memory_semantic.py                # 18 test: cross-encoder pipeline, coverage, revision, guardrails
    ├── test_memory_openrouter.py              # 14 test: OpenRouter provider, preset, error handling
    ├── test_memory_gemini.py                  # 10 test: Gemini provider, schema, retry/rate limit
    ├── test_memory_reports.py                 # 8 test: report cache invalidation, source_pdf_available, export
    └── test_memory_single_evidence.py         # 5 test: giải thích từng cặp evidence, cache_key, quote normalization

platform/web/src/components/MemoryTab.tsx      # giao diện 2 cột (Warm Slate): PageViewer + matches/local_alerts + Ask AI
```

---

## 3. Bước 1 — Nguồn dữ liệu & Chiến lược Chia đoạn v2 (`chunker.py`)

### 3.1. Kho dữ liệu & Kỷ luật tập Train
- **Kho văn bản:** `research/layoutnet/outputs/data_v2/train.jsonl.gz` — **640 bài báo LNCS** thuộc tập train của Model 1 (hoàn toàn tách biệt với tập test).
- **Siêu dữ liệu bổ sung:** `research/data_pipeline/metadata/Dataset_Metadata_Reduce_Final_800.xlsx` — đối chiếu theo mã DOI (`10.1007/<paper_id>`) để lấy `title`, `year`, `field`, `doi`, `source_url`.
- **Quy mô kho chuẩn:** **639 bài báo** (`source = "train_corpus"`, 1 bài rỗng bỏ qua; bản v1 có 16.627 đoạn, bản v2 chia lại theo ngân sách 220 token trong `data/memory_v2`).
- **Mở rộng động (Dynamic Memory):** giảng viên có thể lưu thêm bài nộp bất kỳ (`source = "submission"`, `paper_id = job:<id>`, kèm `batch`) và xoá khỏi kho bất kỳ lúc nào; mọi thay đổi cập nhật `revision` UUID trong `memory_meta` để tự làm mới cache báo cáo.

### 3.2. Chia đoạn theo ngân sách token không chồng lấn (`CHUNK_VERSION = "block-token-v2"`)
Nâng cấp lớn từ bản v1 (cửa sổ trượt 300 từ gối 50 từ) sang bản v2:
- **Lọc khối sạch từ PaperIR:** chỉ giữ `abstract_block`, `section_heading`, `body_text`; loại bỏ `references_block`, `acknowledgments`, `disclosure`, `funding`, `ignore`, `equation`, `table`, `figure`, `caption`.
- **Làm sạch văn bản (`clean_text`):** tự nối từ bị gạch nối xuống dòng (`"segmen- tation"` → `"segmentation"`) và chuẩn hoá khoảng trắng.
- **Không chồng lấn (`Non-overlapping`) & Khớp ngân sách 512 token của Cross-Encoder:**
  - `MIN_CHUNK_WORDS = 25`, **`MAX_TOKENS = 220`** — tính đồng thời trên **cả 2 tokenizer** (Bi-encoder `BGE-small` và Cross-Encoder `stsb-roberta-base`) bằng `offset_mapping`, bảo đảm mọi cặp `(query_chunk, match_chunk)` + special tokens luôn nằm gọn trong giới hạn 512 token của RoBERTa mà không bị cắt cụt âm thầm.
  - **Cân bằng đoạn đuôi (Tail Rebalancing):** nếu phần dư cuối đoạn dài có `< 25` từ, tự động dịch ranh giới với đoạn trước đó (khi vẫn thoả `≤ 220` token) để không bỏ sót nội dung cuối mục và không tạo cảnh báo rác từ đoạn quá ngắn.
  - Làm việc theo từng khối/trang để mỗi `query_bbox` khoanh trên PDF thuộc chính xác đoạn văn hiển thị.

---

## 4. Bước 2 — Lưu trữ Kép & Tự động Tăng tốc NumPy RAM (`store.py`)

### 4.1. Kiến trúc `MemoryStore` (Qdrant + SQLite + NumPy RAM Cache)
1. **SQLite (`memory.db`, `PRAGMA foreign_keys = ON`):**
   - Bảng `papers` và `chunks` (`ON DELETE CASCADE`).
   - Bảng `memory_meta`: lưu `chunk_version` (`block-token-v2`), `embedding` (`BAAI/bge-small-en-v1.5:384`), và `revision` (UUID). Tự động chặn nếu phát hiện lẫn index cũ hoặc đổi model embedding.
   - Bảng `vector_outbox`: đảm bảo tính toàn vẹn đồng bộ giữa SQLite và Qdrant.
2. **Qdrant (`data/memory_v2/qdrant/` hoặc `remote` server):**
   - Collection `paper_sections` (384 chiều, `Distance.COSINE`), `point_id` tất định bằng `uuid5(NAMESPACE_URL, f"paperguard:{paper_id}:{chunk_idx}")`.
3. **Tự động chuyển đổi NumPy RAM ↔ Qdrant (`numpy_max_vectors = 100.000`):**
   - Khi `backend == "local"` và tổng số vector `≤ 100.000` (~4.000 bài báo), `MemoryStore` tự nạp ma trận vector đã chuẩn hoá L2 vào RAM và tìm kiếm bằng phép nhân ma trận NumPy (`search_batch`). Cache tự đánh dấu bẩn (`_np_dirty = True`) khi có `upsert_paper` hoặc `delete_paper`.
   - Khi kho vượt `100.000` vector hoặc chạy `backend: remote`, hệ thống tự chuyển mượt sang Qdrant batched search mà không cần đổi code gọi.
   - **Hiệu năng đo thực tế:** tầng vector search giảm từ **1.072,2 ms** (Qdrant local) xuống còn **11,5 ms** (NumPy RAM) — **nhanh hơn 93,4 lần**.

---

## 5. Bước 3 — Thuật toán Truy hồi, Xác minh Cross-Encoder & Giải thích Có Dẫn Chứng

### 5.1. Tầng 1 — Bi-encoder Retrieval (`embedder.py` + `matcher.py`)
- **Mô hình:** `BAAI/bge-small-en-v1.5` (384-d, CLS pooling + L2-norm, `device: auto`).
- Với từng đoạn `q_i` (`≥ 25` từ), truy vấn `per_chunk_hits = 25` đoạn gần nhất (loại trừ `exclude_paper_id = job:<id>`).
- Lọc ứng viên có `raw_cosine ≥ retrieval_floor (0,65)`, giữ tối đa **2 đoạn/bài nguồn** và tối đa **`max_pairs_per_chunk = 8`** cặp cho mỗi đoạn truy vấn để giới hạn chặt chi phí chạy Cross-Encoder.

### 5.2. Tầng 2 — Cross-Encoder Semantic Verification (`reranker.py` + `matcher.py`)
- **Mô hình:** **`cross-encoder/stsb-roberta-base`** (`SemanticVerifier`, `device: auto`, `batch_size = 16`, `num_labels = 1`, đầu ra qua `sigmoid` ∈ `[0, 1]`).
- Kiểm tra nghiêm ngặt độ dài ngữ cảnh (`≤ 512` token) và tính hữu hạn của điểm số (`0 ≤ score ≤ 1`).
- Chỉ giữ lại các cặp đạt `semantic ≥ semantic_threshold` (cấu hình trong `platform.yaml`: `0,75`; hoặc độ trùng từ vựng `> 0,40`; tối đa 15 ứng viên và 4 cặp mỗi đoạn; có thể hiệu chuẩn theo tập held-out bằng `eval_memory_semantic.py`).
- Với mỗi bài ứng viên `pid` và mỗi đoạn truy vấn `q_i`, giữ cặp có điểm `semantic` cao nhất; tính thêm `lexical_overlap` (0,65 × 4-gram shingle containment + 0,35 × content-word Jaccard) để gắn nhãn hiển thị:

| Mã `kind` | Nhãn trên UI | Điều kiện (sau khi đã qua cổng `semantic_threshold`) |
|---|---|---|
| `exact` | **Trùng câu chữ** | Nội dung đoạn khớp nguyên văn (`casefold` bằng nhau) |
| `high_overlap` | **Trùng nội dung cao** | `lexical ≥ 0,40` |
| `paraphrase` | **Diễn đạt lại** | `lexical < 0,40` (diễn đạt lại cùng ý nghĩa, ít trùng từ vựng) |

- **Gom điểm cấp bài báo (`verified_word_coverage`):**
  $$\text{coverage} = \frac{\sum_{i \in \text{verified}} w_i}{\sum_{\text{all } j} w_j}$$
  - **`matches`** (`coverage ≥ min_similarity = 0,25`, top `5`): nhóm tương đồng mức toàn bài.
  - **`local_alerts`** (`coverage < 0,25` và có ≥ 1 đoạn được xác minh, top `5`): nhóm cảnh báo **tương đồng cục bộ**.
  - Mỗi bài trả tối đa **10 dẫn chứng (`evidence`)** kèm `evidence_id`, `query_page`, `query_bbox`, `query_snippet`, `match_heading`, `match_page`, `match_snippet`, `semantic`, `raw_cosine`, `lexical`.
  - Trước khi trả báo cáo, kiểm tra lại `store.stats()["revision"]` — nếu kho bị thay đổi giữa lúc đang quét, báo lỗi để quét lại, tránh kết quả không nhất quán.

### 5.3. Tầng 3 — Giải thích có dẫn chứng theo yêu cầu (`explainer.py` — "Ask AI")
- **Cơ chế hoạt động:** chỉ kích hoạt khi giảng viên bấm **"Hỏi AI giải thích"** trên một cặp `(paper_id, evidence_id)` cụ thể (`POST /api/jobs/{jid}/memory/explain`).
- **Hỗ trợ 3 nhà cung cấp độc lập** (cấu hình qua `platform.yaml` + `.env`, không tự fallback chéo):
  - **`gemini`** (mặc định: `gemini-3.1-flash-lite`, biến `PAPERGUARD_GEMINI_API_KEY`);
  - **`openai`** (`gpt-4.1-mini`, biến `PAPERGUARD_MEMORY_LLM_API_KEY`);
  - **`openrouter`** (hỗ trợ `provider/model` hoặc `@preset/<slug>`, biến `PAPERGUARD_OPENROUTER_API_KEY`, tuỳ chọn `openrouter_max_tokens`, `openrouter_reasoning_effort`).
- **Phòng vệ & Kiểm chứng trích dẫn (`validate_explanation`):**
  - System prompt chống prompt injection từ văn bản PDF, cấm kết luận đạo văn hay suy diễn ý định tác giả.
  - Bắt buộc JSON đầu ra đúng schema `{summary, claims, limitations}` (tối đa 3–5 claims).
  - Mọi `query_quote` và `match_quote` (10–200 ký tự) đều được kiểm tra bắt buộc phải **tồn tại nguyên văn** trong `query_snippet` / `match_snippet` tương ứng (`quote_in_source` có chuẩn hoá định dạng PDF như xuống dòng, dấu gạch nối, dấu ngoặc kép thông minh). Nếu LLM bịa trích dẫn → từ chối ngay (`Ungrounded quotation`).
  - **Cache theo `explanation_key`** (SHA-256 của `PROMPT_VERSION`, `provider`, `model`, `paper_id`, `evidence`): bấm lại không gọi lại API; đổi model/provider tự làm mới cache.

---

## 6. Kết quả Benchmark & Đánh giá hiệu năng

### 6.1. Benchmark 140 Test Cases (`docs/platform/memory_benchmark.md` — chạy ngày 24/11/2026)
Chạy trên kho **639 bài LNCS train** (`eval_memory.py`, `seed = 42`, `BAAI/bge-small-en-v1.5`, chế độ tự động `numpy_ram`):

| Chỉ số tổng hợp (140 ca kiểm thử) | Kết quả |
|---|---|
| **Precision** | **100,0%** (80/80) |
| **Recall (đúng bài gốc Top-1)** | **100,0%** (80/80) |
| **F1-Score** | **100,0%** |
| **False Positive Rate (trên 60 bài test LNCS chưa thấy)** | **0,0%** (0/60) |
| **Thời gian quét trung bình (end-to-end, CUDA)** | **0,55 s / bài** |
| **Tốc độ tầng vector search (NumPy RAM vs Qdrant Local)** | **11,5 ms** vs **1.072,2 ms** (**nhanh hơn 93,4×**) |

| Nhóm kiểm thử | Số bài | Đúng kỳ vọng | Sim TB (%) | Max Lexical TB (%) | Thời gian TB |
|---|---:|---:|---:|---:|---:|
| 1. Exact Copy (chép toàn bài) | 20 | **20/20 (100%)** | 100,0% | 100,0% | 0,52 s |
| 2. Partial Splice (~65% bài cũ + 35% bài mới) | 20 | **20/20 (100%)** | 64,7% | 100,0% | 0,54 s |
| 3. Local Copy (chép cục bộ 1–2 mục vào bài mới) | 20 | **20/20 (100%)** | 8,3% | 100,0% | 0,63 s |
| 4. Paraphrase / Rewrite (thay từ đồng nghĩa + đảo câu) | 20 | **20/20 (100%)** | 81,5% | 74,2% | 0,48 s |
| 5. Hard Negative (60 bài test LNCS chưa từng thấy) | 60 | **60/60 (100%)** | 30,3% | 6,2% | 0,57 s |

*Trên 60 bài Hard Negative: điểm tương đồng lớn nhất đạt `49,8%` (< ngưỡng `50,0%`), trung bình `30,3%`, max lexical lớn nhất `29,8%` (< ngưỡng `40,0%`). Đây là ngưỡng lúc chạy benchmark này; config hiện tại dùng `min_similarity = 0,25` và `semantic_threshold = 0,75`.*

### 6.2. Công cụ đánh giá ngưỡng Cross-Encoder (`eval_memory_semantic.py`)
Cho phép chạy đánh giá trên tập cặp đoạn văn học thuật gán nhãn tay (`{"id", "category", "text_a", "text_b", "similar"}`), xuất bảng quét ngưỡng (`threshold_sweep` từ `0,65` đến `0,95` bước `0,05`) và phân tích Precision / Recall / F1 / FPR theo từng nhóm lỗi (`same_topic_negative`, paraphrase, copy…) để cố định ngưỡng trên tập validation trước khi đo test.

---

## 7. Tích hợp Backend FastAPI & Giao diện Web v3

### 7.1. API Endpoints (`api/routes/reports.py`, `services/memory.py`, `services/export.py`)
- `GET /api/jobs/{jid}/memory`: trả báo cáo `pg-memory-2.0` (`Cache-Control: no-store`); chỉ tái sử dụng cache `memory.json` khi khớp đồng thời `schema`, `config_fingerprint` và `corpus.revision`; tự cập nhật `source_pdf_available` trên mỗi lần đọc.
- `POST /api/jobs/{jid}/memory/rerun`: đối chiếu lại từ đầu.
- `POST /api/jobs/{jid}/memory/save` & `DELETE /api/jobs/{jid}/memory/save`: lưu hoặc gỡ bài nộp khỏi `MemoryStore` (tự invalidate `config_fingerprint` của báo cáo cũ).
- `POST /api/jobs/{jid}/memory/explain`: gọi `explainer.py` giải thích có trích dẫn cho một cặp `(paper_id, evidence_id)` cụ thể, trả mã lỗi rõ ràng (`400`, `429` kèm `Retry-After`, `502`) không làm lộ API key.
- `GET /api/health`: báo thống kê kho (`backend`, `search_mode: numpy_ram | qdrant`, `numpy_max_vectors`, `papers`, `by_source`, `chunks`, `revision`).
- `GET /api/export?format=xlsx|csv`: xuất thêm 2 cột **`Paper Memory`** (`Văn bản khớp X%` / `Tương đồng cục bộ (AI Y/100)` / `Chưa tìm thấy tương đồng vượt ngưỡng`) và **`Lớp trùng (Memory)`**.

### 7.2. Giao diện Web v3 (`MemoryTab.tsx`, `SubmissionLedger.tsx`, `Overview.tsx`)
- **Bố cục 2 cột (Warm Slate):** bên trái là `PageViewer` khoanh vùng các đoạn trùng (`error` đỏ khi `score ≥ 0,50`, `warning` vàng khi `0,30 ≤ score < 0,50`, `info` xanh khi `< 0,30`); bên phải là bảng kết quả gọn sạch.
- **Phân tách rõ 2 nhóm kết quả:** nhóm **Tương đồng toàn bài (`matches`)** và nhóm **Cảnh báo cục bộ (`local_alerts`)**, kèm link mở trực tiếp PDF bài nộp cũ tại đúng số trang (`/api/jobs/{job_id}/pdf#page=N`) hoặc link DOI đối với bài trong kho LNCS.
- **Tích hợp "Hỏi AI giải thích":** ngay trên từng cặp dẫn chứng song song (*Bài nộp* ↔ *Bài trong kho*), giảng viên có thể bấm để nhận bản phân tích tiếng Việt kèm trích dẫn nguyên văn và tuyên bố giới hạn.
- **Sổ theo dõi (`SubmissionLedger.tsx`):** hiển thị trạng thái Paper Memory và lớp trùng trực tiếp trên bảng danh sách bài nộp.

---

## 8. Kiểm thử tự động, Hạn chế & Hướng phát triển

- **Kiểm thử tự động — 63 test riêng cho Module Paper Memory (6 file test đều pass, trong tổng số 209+ pytest backend):**
  - `test_memory.py` (8 test), `test_memory_semantic.py` (18 test), `test_memory_openrouter.py` (14 test), `test_memory_gemini.py` (10 test), `test_memory_reports.py` (8 test), `test_memory_single_evidence.py` (5 test).
- **Hạn chế hiện tại:**
  - Chủ đích bỏ qua nội dung bên trong bảng, hình vẽ và công thức toán học để giảm nhiễu; chưa phát hiện trường hợp chép lại hình/bảng dạng ảnh.
  - Mô hình `BAAI/bge-small-en-v1.5` và `cross-encoder/stsb-roberta-base` tối ưu cho bài báo tiếng Anh; với tài liệu tiếng Việt cần chuyển sang bộ embedding/cross-encoder đa ngôn ngữ.
  - Ngưỡng `semantic_threshold` (`0,75` trong `platform.yaml`; thí nghiệm truy xuất dùng `0,70`) cần tiếp tục hiệu chuẩn trên tập cặp văn bản khoa học do người gán nhãn thật (giảng viên/nhà nghiên cứu).
- **Hướng phát triển:**
  - Xây dựng tập validation cặp đoạn văn học thuật gán nhãn tay (paraphrase thật vs cùng chủ đề khác phương pháp) để chốt ngưỡng `semantic_threshold` tối ưu bằng `eval_memory_semantic.py`.
  - Hỗ trợ tự động nạp bài nộp đạt chuẩn theo từng lớp/học kỳ vào kho và triển khai chế độ `Qdrant remote` khi mở rộng quy mô toàn khoa/trường.
