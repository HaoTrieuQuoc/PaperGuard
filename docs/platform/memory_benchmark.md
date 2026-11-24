# Báo cáo Benchmark Module 4 — Paper Memory

> Kết quả lịch sử của schema `pg-memory-1.0` (hybrid lexical). Không áp dụng cho pipeline semantic `pg-memory-2.0`. Chạy lại đánh giá v2 trước khi báo cáo chất lượng mới.

- **Ngày chạy:** 2026-11-24 00:36:34
- **Kho Memory:** 639 bài train (`AI01_K15`), 16,627 đoạn văn, model `BAAI/bge-small-en-v1.5` (cuda)
- **Chế độ tìm kiếm:** tự động chuyển đổi `numpy_ram` (≤ 100,000 vector) ↔ `qdrant` (khi kho vượt ngưỡng hoặc `backend: remote`)
- **Ngưỡng:** toàn bài `≥ 50%` (Match) · cục bộ `lexical > 40%` (Local Alert) · `sem_floor = 0.65`

## 1. Tổng hợp chỉ số phát hiện (140 test cases, seed=42)

| Chỉ số | Giá trị |
|---|---|
| **Precision** | **100.0%** (80/80) |
| **Recall (đúng bài gốc Top-1)** | **100.0%** (80/80) |
| **F1-Score** | **100.0%** |
| **False Positive Rate (trên 60 bài test thật)** | **0.0%** (0/60) |
| **Thời gian quét trung bình (end-to-end, cuda)** | **0.55 s / bài** |
| **Tốc độ tầng vector search (NumPy RAM vs Qdrant Local)** | **11.5 ms** vs **1072.2 ms** (**93.4× nhanh hơn**) |

## 2. Kết quả chi tiết theo từng nhóm test

| Nhóm test | Số bài | Đúng kỳ vọng | Sim TB (%) | Max Lexical TB (%) | Thời gian TB (s) |
|---|---:|---:|---:|---:|---:|
| 1. Exact Copy (chép toàn bài) | 20 | **20/20 (100%)** | 100.0% | 100.0% | 0.52 s |
| 2. Partial Splice (~65% bài cũ + 35% bài mới) | 20 | **20/20 (100%)** | 64.7% | 100.0% | 0.54 s |
| 3. Local Copy (chép cục bộ 1–2 mục vào bài mới) | 20 | **20/20 (100%)** | 8.3% | 100.0% | 0.63 s |
| 4. Paraphrase / Rewrite (thay từ đồng nghĩa + đảo câu) | 20 | **20/20 (100%)** | 81.5% | 74.2% | 0.48 s |
| 5. Hard Negative (60 bài test LNCS chưa từng thấy) | 60 | **60/60 (100%)** | 30.3% | 6.2% | 0.57 s |

## 3. Phân bố điểm trên 60 bài Hard Negative (tập `test` LNCS chưa thấy)

- **Điểm giống lớn nhất (Max Similarity):** `49.8%` (ngưỡng cảnh báo: `50.0%`)
- **Điểm giống trung bình (Mean Similarity):** `30.3%`
- **Max Lexical lớn nhất trên từng mục:** `29.8%` (ngưỡng trùng cục bộ: `40.0%`)

## 4. Tái lập kết quả

```bash
python platform/backend/scripts/eval_memory.py
```

- Tập manifest 140 test case: `platform/backend/data/memory_benchmark_dataset.jsonl`
- Kết quả chi tiết từng case: `platform/backend/data/memory_benchmark_results.json`
