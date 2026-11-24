# PaperGuard — Module 4: Paper Memory (tài liệu chi tiết cho báo cáo)

> Phạm vi tài liệu: toàn bộ mô-đun Memory (lưu kho, truy xuất, xác minh, bằng chứng, AI giải thích) và kết quả benchmark chính thức ngày 24/11/2026.
> Lần chạy benchmark: `20261124_145318_6ca830`. File kết quả gốc đi kèm repo ở `docs/platform/results/memory_20261124_145318_6ca830/`.
> Các tài liệu liên quan: `memory_presenter_handoff.md` (thuyết trình + câu hỏi bảo vệ), `memory_retrieval_benchmark_v2.md` (giao thức + lệnh tái lập), `memory_retrieval_results_20261124.md` (kiểm tra kết quả), `memory_openrouter.md` (cấu hình LLM).

---

## 1. Mục tiêu và phạm vi

**Bài toán.** Khi giảng viên kiểm tra một bài báo sinh viên, cần biết bài đó có những đoạn tương đồng với các bài đã từng nộp/đã lưu trong hệ thống hay không, và nếu có thì ở đâu (trang, vị trí), giống bài nào, giống đến mức nào.

**Memory làm gì.** Đối chiếu nội dung bài đang xét với kho bài đã lưu, trả về các cặp đoạn tương đồng có thể truy vết (trang + bounding box ở cả hai phía), gom theo bài nguồn, tính độ phủ, và (tùy chọn) để một LLM giải thích từng cặp bằng tiếng Việt có trích dẫn được kiểm tra.

**Memory KHÔNG làm:**
- Không kết luận đạo văn, không đánh giá ý định tác giả hay tính mới.
- Không tìm trên Internet; chỉ tìm trong kho nội bộ. Bài nguồn không có trong kho thì không thể phát hiện.
- "Memory" là kho truy xuất lâu dài (vector store), **không** phải trí nhớ hội thoại của LLM. Thêm bài vào kho là *indexing*, không phải *training*.
- Không fine-tune model nào; mọi model là pretrained.

---

## 2. Kiến trúc tổng thể

```
                ┌─────────────── LƯU KHO (khi người dùng bấm "Lưu bài vào Memory") ───────────────┐
PDF → pipeline PaperGuard → PaperIR ─► chunker (block-token-v2) ─► BGE-small (384-d, L2-norm) ─► SQLite (text+metadata)
                                                                                                └► Qdrant / NumPy RAM (vector)

                ┌─────────────── ĐỐI CHIẾU (bài đang xem) ───────────────┐
PaperIR bài mới → chunker → BGE → cosine top-25 / chunk ─► lọc cosine ≥ 0.65, ≤2 chunk/bài, ≤8 cặp/chunk
             ─► STS cross-encoder chấm từng cặp ─► giữ STS ≥ 0.50 ─► gom theo bài nguồn, tính coverage
             ─► nhóm "tương đồng cao" (coverage ≥ 50%) / "cục bộ" (< 50%) ─► UI bằng chứng
             ─► [người dùng bấm] LLM giải thích 1 cặp ─► kiểm tra JSON + trích dẫn ─► hiển thị / fallback
```

Đây là cấu trúc **retrieve → verify → (generate)**. Phần generate dùng bằng chứng đã truy xuất làm ngữ cảnh cho LLM, nên tầng giải thích là một ứng dụng của RAG (retrieval-augmented generation).

### 2.1 Thành phần và công nghệ

| Thành phần | Công nghệ / model | Vai trò |
|---|---|---|
| Đầu vào | PaperIR (kết quả parse PDF của pipeline chính: text, nhãn block, section, trang, bbox) | Memory không tự parse PDF |
| Chunker | `block-token-v2` (`memory/chunker.py`) | Chia nội dung thành cửa sổ ≤ 220 token |
| Bi-encoder | `BAAI/bge-small-en-v1.5`, 384 chiều, chuẩn hóa L2, chạy CPU | Truy xuất ứng viên theo cosine |
| Vector store | Qdrant (local hoặc remote) + ma trận NumPy trong RAM khi kho ≤ 100.000 vector (~4.000 bài) | Tìm kiếm nhanh |
| Metadata store | SQLite (`data/memory_v2`) | Lưu text chunk, trang, bbox, job_id, năm |
| Verifier | `cross-encoder/stsb-roberta-base` (STS cross-encoder) | Chấm điểm tương đồng từng cặp đoạn (0–1) |
| Explainer | LLM qua OpenRouter (preset free `@preset/memory-paperguard`), hỗ trợ cả Gemini/OpenAI | Giải thích một cặp đoạn, có trích dẫn |
| API | FastAPI (`api/routes/reports.py`) | 5 endpoint Memory |
| UI | React (`web/src/components/MemoryTab.tsx`, `memory.css`) | Hiển thị nhóm, bằng chứng, nút AI giải thích |

### 2.2 File mã nguồn chính

| File | Nội dung |
|---|---|
| `platform/backend/src/paperguard/memory/chunker.py` | Chia chunk theo block/trang, giữ trang + bbox |
| `memory/embedder.py` | Nạp BGE, encode có khóa luồng (serialized inference) |
| `memory/store.py` | SQLite + Qdrant/NumPy, thêm/gỡ bài |
| `memory/matcher.py` | Truy xuất, lọc, gom bằng chứng, coverage, phân nhóm |
| `memory/reranker.py` | STS cross-encoder |
| `memory/explainer.py` | Gọi LLM, kiểm tra schema + trích dẫn, cache key, fallback |
| `services/memory.py` | Điều phối job, khóa theo job, cache giải thích, log chẩn đoán |
| `api/routes/reports.py` | `GET /api/jobs/{jid}/memory`, `POST .../memory/rerun`, `POST/DELETE .../memory/save`, `POST .../memory/explain` |
| `configs/platform.yaml` (mục `memory:`) | Toàn bộ tham số |
| `scripts/benchmark_memory_retrieval_real.py`, `scripts/run_memory_benchmark.ps1` | Benchmark và wrapper ghi bằng chứng |
| `tests/test_memory*.py` | Regression tests (HTTP LLM giả lập) |

---

## 3. Luồng A — Lưu bài vào kho (indexing)

1. Nhận PaperIR của job. Chỉ lấy block thuộc abstract/body; bỏ references và các phần không dùng. Chuẩn hóa khoảng trắng và từ bị ngắt dòng.
2. Chia theo block/trang thành các cửa sổ **không chồng lặp**, tối đa **220 content tokens** (tính theo cả tokenizer của BGE lẫn cross-encoder để không bị cắt ở bước sau). Block dưới **25 từ** không tạo chunk độc lập. Mỗi chunk giữ số trang và bbox.
3. BGE encode mỗi chunk thành vector 384 chiều đã chuẩn hóa (cosine = tích vô hướng).
4. Ghi text + metadata vào SQLite, vector + payload vào Qdrant. Kho nhỏ (≤ `numpy_max_vectors` = 100.000) dùng thêm ma trận NumPy trong RAM để tìm cosine bằng một phép nhân ma trận; vượt ngưỡng hoặc dùng `backend: remote` thì truy vấn Qdrant.
5. Chỉ thêm khi người dùng bấm "Lưu bài vào Memory" (upload ≠ lưu kho). Có thể gỡ bài (`DELETE .../memory/save`).

## 4. Luồng B — Đối chiếu bài đang xem

1. Chia bài đang xét theo cùng quy tắc, encode bằng BGE.
2. Với mỗi query chunk: lấy **top 25** source chunks theo cosine (`per_chunk_hits`), loại chính paper ID của job hiện tại (file giống hệt nộp ở job khác vẫn là ứng viên hợp lệ).
3. Giữ ứng viên **cosine ≥ 0.65** (`retrieval_floor`), tối đa **2 chunk mỗi bài nguồn** và **8 cặp mỗi query chunk** (`max_pairs_per_chunk`) để giới hạn chi phí cross-encoder.
4. Cross-encoder đọc đồng thời hai đoạn trong một forward pass và cho điểm STS 0–1. (Khác bi-encoder BGE vốn encode riêng từng đoạn.)
5. Giữ cặp **STS ≥ 0.50** (`semantic_threshold`). Với cùng query chunk và bài nguồn, giữ cặp điểm cao nhất.
6. Gom theo bài nguồn, tính:
   - **coverage(S)** = tổng số từ của các query chunk có ≥ 1 cặp đạt ngưỡng với S / tổng số từ của mọi query chunk được kiểm tra.
   - **semantic_pct** = trung bình STS có trọng số theo số từ của các chunk khớp.
   - **lexical_pct** = trung bình lexical overlap (4-gram containment + Jaccard từ nội dung), chỉ để mô tả.
7. Phân nhóm: coverage ≥ 50% (`min_similarity`) → **matches** (tương đồng cao); < 50% → **local_alerts** (tương đồng cục bộ). Mỗi nhóm tối đa `top_k` = 5 bài; mỗi bài hiển thị tối đa 10 bằng chứng mạnh nhất (`evidence_count` cho biết tổng).
8. Nhãn từng bằng chứng (heuristic, sau khi đã qua STS): `exact` (text trùng không phân biệt hoa thường), `high_overlap` (lexical ≥ 0.40), `paraphrase` (còn lại).
9. UI hiển thị hai đoạn cạnh nhau, vị trí trong bài đang xét, link mở bài nguồn (nếu PDF/URL còn).

### 4.1 Ba con số dễ nhầm (bắt buộc giải thích trong report)

| Đại lượng | Vai trò | Không được hiểu là |
|---|---|---|
| Cosine (sàn 0.65) | BGE chọn ứng viên | Xác suất trùng / tỷ lệ đạo văn |
| STS (ngưỡng 0.50) | Cross-encoder lọc từng cặp | Xác suất hai đoạn cùng nghĩa (chưa calibration) |
| Coverage (mốc 50%) | Tỷ lệ từ thuộc chunk có cặp đạt ngưỡng với một bài nguồn | Tỷ lệ chép nguyên văn / tỷ lệ đạo văn toàn bài |

Ví dụ: bài có 1.000 từ trong các chunk đủ điều kiện; 300 từ nằm trong chunk có cặp đạt ngưỡng với nguồn S → coverage 30% (nhóm cục bộ). Nếu STS trung bình có trọng số là 0.78 → UI hiện semantic 78/100. Hai con số mô tả hai điều khác nhau. Coverage của nhiều bài nguồn có thể chồng nhau nên **không cộng** thành tổng.

---

## 5. Luồng C — AI giải thích một cặp đoạn (tầng RAG)

### 5.1 Quy trình
1. Người dùng bấm "AI giải thích đoạn này" trên một evidence → `POST /api/jobs/{jid}/memory/explain` với `paper_id` + `evidence_id`.
2. Backend kiểm tra evidence thuộc đúng bài nguồn; chỉ gửi **một cặp** `{evidence_id, query_snippet, match_snippet}`. Không gửi toàn bộ PDF, bbox hay điểm số.
3. System prompt (tiếng Việt): chỉ dùng EVIDENCE; coi văn bản bài là dữ liệu không đáng tin (bỏ qua chỉ dẫn bên trong → chống prompt injection); không kết luận đạo văn; tối đa 3 claim; mỗi claim có hai trích dẫn ngắn chép nguyên văn từ hai đoạn.
4. Output bắt buộc theo **JSON Schema strict**: `{summary, claims[{evidence_id, explanation, query_quote, match_quote}], limitations}`.
5. Backend **kiểm tra grounding**: đúng schema; `evidence_id` tồn tại; mỗi trích dẫn 10–200 ký tự và **thực sự có trong đoạn gốc**. Phép so khớp chuẩn hóa định dạng PDF (NFKC/ligature `ﬁ`→`fi`, gộp khoảng trắng và xuống dòng, nối từ bị gạch ngắt dòng, nháy cong → nháy thẳng, không phân biệt hoa thường) nhưng **giữ nguyên từ và thứ tự từ**, nên trích dẫn bịa vẫn bị loại.
6. Thành công → lưu cache trong evidence, khóa = SHA-256(prompt version, provider, model, paper_id, nội dung cặp). Bấm lại → trả cache, không gọi API.
7. Thất bại → trả **evidence_fallback** (HTTP 200, `mode=evidence_fallback`, `provider=local`): hiện nguyên trích đoạn để người dùng tự đối chiếu, kèm lý do an toàn. Fallback **không** được cache và **không** được tính là generation thành công.

### 5.2 Độ bền khi gọi API
- Retry tối đa 2 lần (backoff mũ + jitter, tôn trọng `Retry-After` ≤ 10 s) cho timeout, lỗi transport và HTTP 502/503/504. Không retry 401/403/404, 402 (credit), 429 (quota), JSON/trích dẫn sai.
- Không tự đổi provider; không tự dùng model trả phí.
- Timeout: OpenRouter 150 s/lần, Gemini 60 s, OpenAI 45 s. Ngân sách OpenRouter `max_tokens = 8192` (gồm cả reasoning), `reasoning_effort` cấu hình được (`preset/none/minimal/low/medium/high`).
- Log chẩn đoán một dòng: `Memory explanation unavailable provider=... model=... cause=... upstream_status=... root_cause=...` (không log key, nội dung bài hay response thô). Cause gồm: `output_token_limit`, `invalid_json`, `ungrounded_quote`, `unknown_evidence`, `invalid_or_incomplete_output`, `ConnectError`, `RemoteProtocolError`.

### 5.3 Vì sao trước đây "lúc được lúc không" và đã sửa gì (24/11/2026)
| Nguyên nhân | Biểu hiện | Sửa |
|---|---|---|
| So khớp trích dẫn từng ký tự, trong khi text PDF có xuống dòng, ngắt từ, ligature; LLM chép lại đã chuẩn hóa | `ungrounded_quote` trên đoạn "bẩn", đoạn "sạch" thì qua | So khớp sau chuẩn hóa định dạng (mục 5.1 bước 5); thêm 2 test (chấp nhận định dạng PDF, vẫn từ chối câu bịa) |
| Model free reasoning nhiều; đoạn thật ~600–1.900 ký tự, max_tokens 4096 không đủ | `output_token_limit` (`finish_reason=length`) | max_tokens 8192; prompt giới hạn ≤ 3 claim, trích dẫn ngắn |
| Model free chậm (~60 s một mẫu ngắn) | Timeout | Timeout OpenRouter 90 → 150 s |
| Rate limit API free | HTTP 429 | Giữ nguyên (không retry quota); hướng dẫn chờ hoặc thêm model vào preset |

PROMPT_VERSION đổi sang `memory-explanation-single-evidence-4` nên cache cũ tự hết hiệu lực.

**Giới hạn:** tầng giải thích **chưa được benchmark** (không có tỷ lệ thành công/độ chính xác giải thích). Kiểm tra trích dẫn đúng không bảo đảm lập luận của LLM luôn đúng. API free không có cam kết sẵn sàng.

---

## 6. Cấu hình hiện tại (`configs/platform.yaml`, mục `memory`)

| Tham số | Giá trị | Ý nghĩa |
|---|---|---|
| `model` | `BAAI/bge-small-en-v1.5` | Bi-encoder |
| `device` | `cpu` | Nhường GPU cho LayoutNet + Consistency |
| `reranker_model` | `cross-encoder/stsb-roberta-base` | Verifier |
| `retrieval_floor` | 0.65 | Sàn cosine |
| `per_chunk_hits` | 25 | Ứng viên/query chunk |
| `max_pairs_per_chunk` | 8 | Cặp cross-encoder tối đa/query chunk |
| `semantic_threshold` | 0.50 | Ngưỡng STS |
| `min_similarity` | 0.50 | Mốc coverage phân nhóm |
| `top_k` | 5 | Số bài nguồn mỗi nhóm |
| `numpy_max_vectors` | 100.000 | Ngưỡng chuyển NumPy → Qdrant |
| `llm_provider` / `llm_model` | `.env`: `openrouter` / `@preset/memory-paperguard` | Explainer (free) |
| `openrouter_max_tokens` | 8192 | Ngân sách token |
| `openrouter_reasoning_effort` | `.env`: `low` | Mức reasoning |

Key API chỉ nằm trong `platform/backend/.env` (đã gitignore), không qua frontend.

---

## 7. Thực nghiệm: benchmark truy xuất bài nguồn

### 7.1 Câu hỏi thực nghiệm
Từ một đoạn văn lấy ra từ một bài, Memory có tìm lại đúng bài nguồn trong kho không, nhanh cỡ nào, và STS reranker có cải thiện thứ hạng không? Khi bài nguồn không có trong kho, hệ thống còn chấp nhận kết quả nào ở ngưỡng 0.5 không?

### 7.2 Dữ liệu
- **80 bài báo thật** của bộ dữ liệu nội bộ PaperGuard (TC001–TC080, Springer LNCS, đã kiểm tra SHA-256 và loại trùng). Dùng PaperIR đã parse sẵn; không chạy lại parser.
- Seed 42. **64 bài index** (kho, 4.250 chunks); **16 bài giữ ngoài kho** (để thử trường hợp nguồn vắng mặt).
- Mỗi bài lấy 2 đoạn (đoạn đủ dài đầu tiên và đoạn ở giữa), ≤ 80 từ.
- 2 biến thể truy vấn:
  - `verbatim`: nguyên văn (chuẩn hóa khoảng trắng).
  - `word_deletion`: bỏ mỗi từ thứ 4 (chỉ số 2, 6, 10, …) — nhiễu từ vựng có kiểm soát, **không phải paraphrase do người duyệt**.
- Tổng **320 truy vấn** = 80 bài × 2 đoạn × 2 biến thể.
- Chia **theo bài** (mọi biến thể của cùng bài cùng split):

| Split | Bài có nguồn trong kho | Bài nguồn ngoài kho | Truy vấn positive | Truy vấn source-absent | Tổng |
|---|---:|---:|---:|---:|---:|
| Validation | 16 | 4 | 64 | 16 | 80 |
| Test | 48 | 12 | 192 | 48 | 240 |

Nhãn là **provenance** (bài nguồn biết trước), không phải nhãn relevance đầy đủ do người gán.

### 7.3 Phương pháp so sánh
1. **BM25** (baseline lexical): k1 = 1.5, b = 0.75; điểm bài = chunk cao nhất.
2. **Dense (BGE)**: cosine; điểm bài = chunk cao nhất.
3. **Dense + STS reranker** (cấu hình production): top 25, cosine ≥ 0.65, ≤ 2 chunk/bài, ≤ 8 cặp; điểm bài = cặp STS cao nhất; chấp nhận nếu ≥ 0.5.

### 7.4 Chỉ số
- **Hit@k** (k = 1, 5, 10): tỷ lệ truy vấn positive có bài nguồn trong top k (= Recall@k vì mỗi truy vấn có đúng 1 nguồn).
- **MRR@10**: trung bình nghịch đảo hạng của bài nguồn trong top 10.
- **Correct-source acceptance**: tỷ lệ positive mà bài nguồn đạt ngưỡng STS.
- **Source-absent acceptance**: tỷ lệ truy vấn có nguồn ngoài kho mà vẫn có ≥ 1 bài đạt ngưỡng (chỉ báo chẩn đoán, **không** phải false-positive rate semantic).
- **Latency p50/p95** mỗi truy vấn (encode + search + rerank), không gồm load model, dựng index, parse PDF hay LLM.

### 7.5 Môi trường chạy
- Windows, CPU Intel 12th-gen (20 logical processors), dùng **4 threads**, không GPU (`torch 2.15.0+cpu`), Python 3.12.0.
- Chạy offline (cache Hugging Face), không gọi API LLM.
- Bắt đầu 14:53:18, kết thúc 15:14:01 ngày 24/11/2026 (Asia/Saigon), ~20 phút 43 giây; dựng/nạp index 4.250 chunks ~351 giây. Exit code 0, `status=completed`.

---

## 8. Kết quả

### 8.1 Bảng chính — tập test

| Phương pháp | Biến thể | N+ | Hit@1 | Hit@5 | MRR@10 | p50 (ms) | p95 (ms) |
|---|---|---:|---:|---:|---:|---:|---:|
| BM25 | Nguyên văn | 96 | 100% | 100% | 1.0000 | 25.6 | 30.5 |
| BM25 | Lược từ | 96 | 100% | 100% | 1.0000 | 22.5 | 27.1 |
| BGE | Nguyên văn | 96 | 100% | 100% | 1.0000 | 64.9 | 75.2 |
| BGE | Lược từ | 96 | 100% | 100% | 1.0000 | 51.9 | 60.4 |
| BGE + STS | Nguyên văn | 96 | 100% | 100% | 1.0000 | 3,077.4 | 4,009.4 |
| BGE + STS | Lược từ | 96 | **97.92%** | 100% | 0.9878 | 2,847.9 | 3,594.0 |

### 8.2 Bảng phụ — tập validation

| Phương pháp | Biến thể | N+ | Hit@1 | Hit@5 | MRR@10 | p50 (ms) | p95 (ms) |
|---|---|---:|---:|---:|---:|---:|---:|
| BM25 | Nguyên văn | 32 | 100% | 100% | 1.0000 | 26.0 | 29.5 |
| BM25 | Lược từ | 32 | 100% | 100% | 1.0000 | 22.3 | 27.0 |
| BGE | Nguyên văn | 32 | 100% | 100% | 1.0000 | 64.3 | 73.8 |
| BGE | Lược từ | 32 | 100% | 100% | 1.0000 | 51.6 | 61.2 |
| BGE + STS | Nguyên văn | 32 | **96.88%** | 100% | 0.9844 | 2,950.4 | 3,926.4 |
| BGE + STS | Lược từ | 32 | 100% | 100% | 1.0000 | 2,825.9 | 3,656.6 |

### 8.3 Chấp nhận ở ngưỡng STS 0.5

| Split / biến thể | Correct-source acceptance | Source-absent acceptance |
|---|---:|---:|
| Validation / nguyên văn | 100% | 100% (8/8) |
| Validation / lược từ | 100% | 100% (8/8) |
| Test / nguyên văn | 100% | 100% (24/24) |
| Test / lược từ | 100% | 95.83% (23/24) |
| **Test tổng** | **100% (192/192)** | **97.92% (47/48)** |

### 8.4 Khảo sát ngưỡng (chỉ trên validation, không dùng test để chọn)

| Ngưỡng STS | Nguồn đúng được chấp nhận (/64) | Source-absent vẫn được chấp nhận (/16) |
|---:|---:|---:|
| 0.50 | 64 (100%) | 16 (100%) |
| 0.60 | 63 (98.44%) | 8 (50%) |
| 0.70 | 53 (82.81%) | 0 (0%) |
| 0.80 | 25 (39.06%) | 0 (0%) |
| 0.85 | 14 (21.88%) | 0 (0%) |
| 0.90 | 8 (12.50%) | 0 (0%) |
| 0.95 | 3 (4.69%) | 0 (0%) |

(Gợi ý vẽ: đường "correct-source acceptance" và "source-absent acceptance" theo ngưỡng — thấy rõ trade-off; vùng 0.6–0.7 cân bằng nhất trên validation.)

### 8.5 Phân tích lỗi (các ca reranker làm tụt hạng)

| Query | Split | Hạng nguồn đúng | STS nguồn đúng | Bài hạng 1 | STS hạng 1 |
|---|---|---:|---:|---|---:|
| `978-3-031-70371-3_19:q1:word_deletion` | test | 2 | 0.6823 | `978-3-031-43421-1_22` | 0.7506 |
| `978-3-031-72633-0_21:q1:word_deletion` | test | 3 | 0.5388 | `978-3-031-70362-1_20` | 0.5462 |
| `978-3-031-73254-6_3:q1:verbatim` | validation | 2 | 0.7041 | `978-3-031-73254-6_14` | 0.7352 |

Nhận xét: STS cross-encoder đo "cùng ý" chứ không đo "cùng nguồn gốc"; trong cùng chủ đề hẹp, một đoạn bài khác có thể được chấm cao hơn đoạn nguồn bị lược từ. Ca validation là hai chương cùng tuyển tập (`73254-6_3` vs `73254-6_14`). Ba ca chưa đủ để kết luận nguyên nhân duy nhất.

### 8.6 Kiểm tra tính toàn vẹn của kết quả
- 320/320 truy vấn, 960 predictions (320 × 3 phương pháp), không trùng khóa.
- Không có bài nguồn xuất hiện ở cả validation và test.
- SHA-256 của dataset (5 file) và script benchmark khớp metadata lần chạy.
- 116 trường metric/count/latency được tính lại độc lập từ `predictions.jsonl` → khớp `metrics.json` (`verification.json: verified=true`).
- Hạn chế bằng chứng: `execution_*.json` có `versions={}` do lỗi wrapper PowerShell 5.1 (đã sửa); `metrics.json` vẫn ghi Python/Torch. Log gốc trộn UTF-8/UTF-16LE; file `.readable.log` là bản chuyển mã, log gốc giữ nguyên.

---

## 9. Thảo luận

1. **Truy xuất nguồn hoạt động tốt trên bộ hiện tại.** BGE đạt Hit@1 = 100% trên mọi positive test, latency ~50–65 ms/truy vấn trên CPU.
2. **Bộ test còn dễ.** BM25 cũng đạt 100% vì nguyên văn và lược từ giữ nhiều tín hiệu từ vựng. Không thể kết luận "AI tốt hơn BM25" từ kết quả này; lợi thế của embedding chỉ có thể chứng minh với paraphrase thật.
3. **Reranker chưa có lợi trên phép thử này**: không tăng Hit@1, có 3 ca làm tụt hạng, và chậm hơn ~45–55 lần (~3 s so với ~60 ms). Vai trò thực của nó trong app là **bộ lọc chấp nhận** (cổng STS) chứ không phải xếp hạng; giá trị của bộ lọc này cần nhãn semantic để đánh giá.
4. **Ngưỡng 0.5 quá lỏng khi nguồn vắng mặt** (47/48). Có thể nhiều bài được chấp nhận thực sự cùng chủ đề (bộ dữ liệu cùng lĩnh vực AI), nên đây chưa phải false-positive rate. Validation gợi ý vùng 0.6–0.7, nhưng 16 truy vấn source-absent chỉ từ 4 bài là quá ít để chốt.
5. **Thiết kế có tính truy vết**: mọi kết quả đi kèm cặp đoạn, trang, bbox; LLM chỉ giải thích và bị kiểm tra trích dẫn; lỗi LLM không làm mất kết quả đối chiếu.

## 10. Hạn chế

- Chưa có paraphrase do con người viết và duyệt (`manual_paraphrase_review.csv` đã chuẩn bị 160 đoạn nhưng chưa điền).
- Chưa có nhãn relevance semantic → không báo precision/false-positive rate semantic.
- 320 truy vấn đến từ 80 bài, không phải 320 mẫu độc lập.
- Benchmark là thành phần (NumPy, max-chunk aggregation), không phải end-to-end upload PDF → `query_paper` → coverage nhiều đoạn.
- Latency đo trên một máy CPU 4 threads, không phải tải nhiều người dùng.
- Tầng LLM giải thích chưa được đánh giá định lượng; API free không ổn định về thời gian/quota.
- Kho benchmark (64 bài/4.250 chunks) độc lập với kho Memory live của app.

## 11. Hướng phát triển

1. Điền và duyệt `manual_paraphrase_review.csv` (người viết ≠ người duyệt), chạy lại với `-ManualReviewed`; báo riêng nhóm `manual_paraphrase`.
2. Gán nhãn relevance cho `review_cases.csv` (source-absent hits, ca cùng chủ đề) → tính semantic precision/FPR, chọn ngưỡng trên validation rồi khóa trước khi đo test.
3. Thử thay STS model bằng verifier chuyên văn bản khoa học hoặc kết hợp điểm BGE + STS; chỉ quyết định dựa trên validation.
4. Đánh giá tầng giải thích: tỷ lệ generation hợp lệ, tỷ lệ fallback theo cause, và chấm thủ công độ đúng của giải thích trên một mẫu cặp đoạn.

---

## 12. Gửi gì để ghi vào phần Result

Gửi người viết report thư mục **`docs/platform/results/memory_20261124_145318_6ca830/`** cùng tài liệu này. Trong đó:

| Dùng cho phần nào của report | File |
|---|---|
| Bảng kết quả chính (8.1–8.3) | `RESULTS.md`, `metrics.json` |
| Biểu đồ ngưỡng (8.4) | `threshold_sweep_validation.csv` |
| Phân tích lỗi (8.5), Discussion | `predictions.jsonl`, `review_cases.csv` |
| Mô tả dataset/thiết lập (7.2–7.5) | `dataset_config.json`, `run_config.json`, `manifest.jsonl`, `qrels.tsv`, `execution_20261124_145318.json` |
| Chứng minh tính toàn vẹn (8.6) | `verification.json`, `audit_completed_run.py`, `console_20261124_145318.log` (+ `.readable.log`) |

Không đưa vào repo/report: `corpus.jsonl`, `queries.jsonl`, `embeddings-*.npy`, `manual_paraphrase_review.csv` (chứa nguyên văn các bài báo, dung lượng lớn; vẫn nằm trong `platform/backend/data/benchmark_runs/...` trên máy để tái lập) và `.env`.

### 12.1 Đoạn Result mẫu (có thể dùng nguyên)

> Mô-đun Memory được đánh giá bằng bài toán truy xuất bài nguồn trên 80 bài báo của bộ dữ liệu nội bộ, trong đó 64 bài được đưa vào kho (4.250 chunks) và 16 bài được giữ ngoài kho. Từ mỗi bài, hai đoạn được chọn để tạo truy vấn nguyên văn và truy vấn lược từ, tổng cộng 320 truy vấn, chia theo bài thành validation (80) và test (240). Trên 192 truy vấn test có nguồn trong kho, BM25 và BGE-small đều đạt Hit@1 = 100%; cấu hình BGE kết hợp STS cross-encoder đạt Hit@1 = 100% với nguyên văn và 97,92% với lược từ, Hit@5 = 100% ở mọi biến thể. Độ trễ trung vị mỗi truy vấn trên CPU 4 luồng là 22–26 ms (BM25), 52–65 ms (BGE) và 2,85–3,08 s (BGE + STS). Ở ngưỡng STS 0,5, bài nguồn đúng được chấp nhận trên toàn bộ positive test, nhưng 47/48 truy vấn có nguồn ngoài kho vẫn có ít nhất một bài được chấp nhận. Khảo sát trên validation cho thấy nâng ngưỡng lên 0,7 loại toàn bộ trường hợp nguồn vắng mặt nhưng giảm tỷ lệ chấp nhận nguồn đúng còn 82,81%. Kết quả xác nhận khả năng tìm lại nguồn từ đoạn nguyên văn và nhiễu từ vựng; chưa đủ để kết luận về khả năng phát hiện diễn đạt lại (paraphrase) hay về chất lượng tầng giải thích bằng LLM.

### 12.2 Câu nên tránh trong report
- "Memory được train trên 80 bài" → "được **đánh giá** trên 80 bài; model pretrained".
- "Độ chính xác 100%" → nêu rõ Hit@1 trên positive test, biến thể nào.
- "AI vượt trội BM25" → chưa chứng minh trên bộ này.
- "47/48 là false positive" → "source-absent acceptance".
- "Coverage 30% = đạo văn 30%" → "30% nội dung được kiểm tra có đoạn tương đồng đạt ngưỡng".
- "LLM chấm điểm trùng lặp" → LLM chỉ giải thích từng cặp theo yêu cầu.

## 13. Tái lập

```powershell
cd D:\PaperGuard_Final
.\platform\backend\scripts\run_memory_benchmark.ps1 -CheckOnly
.\platform\backend\scripts\run_memory_benchmark.ps1            # tạo folder run mới, ~20 phút trên CPU
.\platform\backend\scripts\run_memory_benchmark.ps1 -ManualReviewed 'D:\...\manual_paraphrase_review.csv'
```

Chạy app để demo AI giải thích:
```powershell
cd D:\PaperGuard_Final
.\.venv\Scripts\python.exe platform\backend\run.py
```
Chi tiết tham số/lệnh: `memory_retrieval_benchmark_v2.md`; cấu hình LLM: `memory_openrouter.md`.

## 14. Tài liệu tham khảo
- Xiao et al., *C-Pack: Packaged Resources To Advance General Chinese Embedding* (BGE), 2023.
- Reimers & Gurevych, *Sentence-BERT*, EMNLP 2019 (cross-encoder STS).
- Robertson & Zaragoza, *The Probabilistic Relevance Framework: BM25 and Beyond*, 2009.
- Lewis et al., *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*, NeurIPS 2020.
- Thakur et al., *BEIR*, NeurIPS 2021 (giao thức đánh giá retrieval).
- Potthast et al., PAN Text Alignment (dữ liệu tái sử dụng văn bản có nguồn biết trước).
