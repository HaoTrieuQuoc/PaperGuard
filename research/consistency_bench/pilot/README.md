# Pilot annotations (pg-consistency-2.0)

Dữ liệu gán nhãn mới cho tầng ngữ nghĩa và ngữ cảnh. **Không sửa** `research/datasets/Test_Matcher_v2/gt.jsonl`: nhãn
nhất quán / không nhất quán của v2 vẫn dùng cho benchmark phát hiện; các trường fact tự trích trong đó có nhiễu và không
được dùng làm chuẩn ngữ cảnh.

## 1. Header roles (Level 1)

| File | Nội dung |
|---|---|
| `make_header_roles.py` | Sinh bản đề xuất từ `table_semantics.annotate` cho các bảng của 49 case v2 (46 bài có bảng) |
| `header_roles.jsonl` | Một dòng / cột: `predicted_role`, `predicted_dataset`, `predicted_metric`, `inheritance_source`, `confidence`, `explanation`, `flags`, `split`, `review_sample`, `review_status = pending` |
| `row_roles.jsonl` | Một dòng / hàng: vai trò hàng, model, cấu hình huấn luyện (đề xuất) |
| `header_review.csv` | Bảng để rà: điền `review_status`, `human_role`, `human_dataset`, `human_metric`, `review_note` |
| `header_review.md` | Các cột nhóm theo: độ tin cậy thấp, nhiều tầng, cột tổng hợp, dataset/metric mơ hồ, cấu hình huấn luyện, chưa biết |
| `eval_header_roles.py` | Accuracy vai trò trên các dòng **người đã duyệt** của tập held-out |

**Các dòng `pending` là dự đoán của máy, không phải ground truth.**

Quy ước rà:
- `approved`: dự đoán đúng (vai trò, dataset, metric).
- `corrected`: sai; ghi đáp án vào `human_role` (một trong `evaluation_dataset, metric, aggregate_metric,
  training_configuration, model, condition, unknown`), `human_dataset`, `human_metric`.
- `skip`: tiêu đề hỏng do đọc bảng (không đánh giá vai trò được) — ghi lý do ở `review_note`.
- Không biết chắc thì để `unknown` (không ép vào vai trò).

Chia dữ liệu theo **bài** (sha1 cố định, seed 7): `dev` dùng khi viết luật, `heldout` chỉ dùng để đo. Rà trước các dòng
`review_sample = true` (khoảng 60 bảng, nửa dev nửa held-out).

Đo: `python eval_header_roles.py header_review.csv --split heldout` (mục tiêu ≥ 85%).

## 1b. Quy trình duyệt (Phase 4)

| Bước | Lệnh / file | Ghi chú |
|---|---|---|
| 1. Sinh đề xuất vai trò cột | `make_header_roles.py` | → `header_roles.jsonl`, `header_review.csv` (`pending`) |
| 2. Sinh đề xuất claim frame | `make_claim_review.py <testset> <ir> <pdf>` | → `claim_review.jsonl`: câu có ≥ 2 số, kèm frame, ngữ cảnh (status + source), các ô đã ghép, `split`, `review_status = pending` |
| 3. Người duyệt | `header_review.csv`; chép dòng đã sửa của `claim_review.jsonl` sang `context_annotations.jsonl` | Theo `CLAIMFRAME_GUIDELINE.md`. Duyệt dev và held-out như nhau, nhưng **không xem held-out khi sửa luật** |
| 4. Kiểm tra | `validate_annotations.py` | Lỗi định dạng, sai split, span lệch, evidence sai dạng. In ra các đánh giá đang bị chặn |
| 5. Đo | `eval_header_roles.py --split heldout`, `eval_claims.py --split heldout` | In **BLOCKED** khi chưa có nhãn người đã duyệt |

## 2. Context annotations (Level 2)

`context_annotations.jsonl` — mỗi dòng một câu có kết quả số, do người gán, theo `schema.ClaimFrame`
(pg-consistency-2.0). Ví dụ một dòng: `context_annotations.example.json`. Chưa có dòng nào: phần này thuộc Phase 3.
