# Hướng dẫn gán nhãn ClaimFrame (Level 2–3, pg-consistency-2.0)

File: `context_annotations.jsonl`. Mỗi dòng là một `schema.ClaimFrame` do **người** gán (ví dụ một dòng hoàn chỉnh:
`context_annotations.example.json`). Kiểm tra định dạng bằng `schema.from_dict(line).validate()`.

Chia dữ liệu theo **bài**, dùng đúng cách chia của `header_roles.jsonl` (`split` = dev / heldout). Rule chỉ được chỉnh trên
dev; held-out chỉ dùng để đo lần cuối.

## 1. Chọn câu

Câu thuộc phần thân bài (không lấy related work, references), có ít nhất một kết quả số. Ưu tiên câu có từ 2 số trở lên.

## 2. Gán `claim_type` theo quan hệ giữa các số, không theo số lượng số

| claim_type | Khi nào | Ví dụ |
|---|---|---|
| `single_result` | Một số kết quả | "X reaches 45.3 AP." |
| `from_to_comparison` | Từ A đến B (2 số) | "from 37.2% to 46.0%" |
| `performance_progression` | Từ A đến B, C, D | "from 37.2% to 46.0%, 51.8%, and 51.9%" |
| `ordered_list` | Danh sách số, câu không gắn tên cho từng số | "The results were 37.2, 46.0 and 51.8." |
| `explicit_model_comparison` | Mỗi số gắn với một phương pháp | "A achieves 45.2%, while B achieves 47.1%"; "(47.0 vs. 41.2)" |
| `numerical_range` | Khoảng giá trị | "ranged from 37.2% to 51.9%" (không ghép với ô) |
| `multi_dataset_result` | Mỗi số gắn với một dataset / metric / điều kiện | "x on COCO and y on LVIS"; "x, y on A, B respectively" |
| `aggregate_result` | Số trung bình / tổng hợp | "a mean AP of 41.7 across datasets" |
| `unknown` | Không xác định được | |

## 3. Observation: mỗi số một observation

- `text` ghi đúng như in trong câu. `provenance.span` là vị trí ký tự trong `text` của frame.
- `context` chỉ chứa các trường **riêng** của số đó: model của chính nó, dataset của chính nó…
- Ngữ cảnh dùng chung đặt ở `frame.context`.

## 4. Trường ngữ cảnh và trạng thái

Các trường: `model`, `model_variant`, `training_configuration`, `training_datasets`, `evaluation_dataset`, `split`,
`metric`, `aggregation`, `condition`.

| status | Khi nào | Bắt buộc |
|---|---|---|
| `extracted` | Câu nêu trực tiếp | `value` + `source.kind = sentence` |
| `inherited` | Lấy từ caption, chú thích, câu trước **cùng đoạn**, hoặc ô bảng đã ghép | `value` + `source` (kind: caption, legend, previous_sentence, table_cell) |
| `not_reported` | Bài không nói | không có value |
| `not_applicable` | Trường không có nghĩa ở đây | không có value |
| `unresolved` | Có bằng chứng nhưng mơ hồ | không có value; ghi các lựa chọn vào `candidates` |

Quy tắc:

- **Không suy diễn split.** Một kết quả đánh giá không có nghĩa là "test". Không nói thì ghi `not_reported`.
- **Dataset huấn luyện khác dataset đánh giá.** "training on LVIS, the performance on COCO" cho
  `training_datasets = LVIS` và `evaluation_dataset = COCO`.
- **Cấu hình huấn luyện (L+C, w/o X) không phải là model.**
- **mAP tổng hợp khác AP của một dataset.** Bài gọi AP của COCO là "mAP" thì ghi đúng AP của COCO, kèm `note`.
- **Ranh giới ngữ cảnh**: chỉ lấy từ câu trước trong cùng đoạn, từ caption hoặc chú thích của bảng mà câu nói tới. Không
  lấy model từ đoạn khác hay mục khác.

## 5. Level 3: ghép với bảng và kết luận

Mỗi observation có:

- `provenance.evidence`: ô bảng `table-N:rRcC`, hoặc `none` nếu bảng không có ô tương ứng.
- `provenance.verdict`, một trong:
  - `SUPPORTED`: ô cùng ngữ cảnh, số khớp (sau khi làm tròn).
  - `CONTRADICTED`: ô cùng ngữ cảnh, số khác.
  - `NOT_COMPARABLE`: ô gần đúng nhưng ngữ cảnh đã biết là khác (dataset khác, metric khác, hàng là biến thể).
  - `UNRESOLVED`: không đủ ngữ cảnh để chọn một ô.

Dãy số chỉ ghép theo thứ tự các hàng khi câu là `performance_progression` hoặc `ordered_list`, cột tương thích về
dataset/metric, các hàng liên tiếp và cùng nhóm. Nếu không thỏa các điều kiện này thì ghi `UNRESOLVED`.

## 6. Kiểm tra chéo

Gán đôi 10% số câu, chọn theo bài. Ghi độ đồng thuận ở hai mức: `claim_type`, và từng cặp (trường, giá trị) của
observation.
