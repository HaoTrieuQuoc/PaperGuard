# Header roles pilot: bản đề xuất cần người rà

**Đây là dự đoán của `table_semantics.annotate`, CHƯA phải ground truth.** Rà trong `header_review.csv` (điền `human_role`, `human_dataset`, `human_metric`; `review_status` = approved / corrected / skip).

46 bài, 255 bảng, 1466 cột, 1929 hàng.

Chia theo bài (cố định, seed 7): dev 21 bài, held-out 25 bài. Mẫu rà trước (`review_sample = true`): 60 bảng, 326 cột. Accuracy chỉ đo trên **held-out đã được người duyệt**.

Vai trò cột (dự đoán): unknown 760, metric 594, condition 96, evaluation_dataset 13, training_configuration 2, aggregate_metric 1

Vai trò hàng (dự đoán): model 1409, unknown 463, training_configuration 43, baseline 14

## Độ tin cậy thấp (< 0.7) (860)

| bài | bảng | cột | tiêu đề | vai trò | dataset | metric | tin cậy | lý do |
|---|---|---|---|---|---|---|---|---|
| 978-3-031-26390-3_40 | Table 1 | c0 | can not reach the merchant. / I some bread with a shelf life of a week, and it has been | unknown | unresolved | unresolved | 0.0 | “I some bread with a shelf life of a week, and it has been” is not a known dataset or metric |
| 978-3-031-26390-3_40 | Table 2 | c0 | #Dialogue | unknown | unresolved | unresolved | 0.0 | “#Dialogue” is not a known dataset or metric |
| 978-3-031-26390-3_40 | Table 2 | c1 | #Utterances | unknown | unresolved | unresolved | 0.0 | “#Utterances” is not a known dataset or metric |
| 978-3-031-26390-3_40 | Table 2 | c2 | #Turn | unknown | unresolved | unresolved | 0.0 | “#Turn” is not a known dataset or metric |
| 978-3-031-26390-3_40 | Table 2 | c3 | #Class | unknown | unresolved | unresolved | 0.0 | “#Class” is not a known dataset or metric |
| 978-3-031-26390-3_40 | Table 3 | c1 | Top-3 | unknown | unresolved | unresolved | 0.0 | “Top-3” is not a known dataset or metric |
| 978-3-031-26390-3_40 | Table 4 | c1 | Top-3 | unknown | unresolved | unresolved | 0.0 | “Top-3” is not a known dataset or metric |
| 978-3-031-26390-3_40 | Table 5 | c0 | node Acc(JD) / 61.20(-5.3%) / 65.60(-0.9%) / 61.40(-5.1%) | unknown | unresolved | unresolved | 0.0 | “61.40(-5.1%)” is not a known dataset or metric |
| 978-3-031-26390-3_40 | Table 5 | c1 | Acc(DailyDialog) / 70.26(-3.44%) / 71.60(-2.1%) / 73.60(-0.1%) | unknown | unresolved | unresolved | 0.0 | “73.60(-0.1%)” is not a known dataset or metric |
| 978-3-031-43412-9_9 | Table 1 | c0 | RPR | unknown | unresolved | unresolved | 0.0 | “RPR” is not a known dataset or metric |
| 978-3-031-43412-9_9 | Table 1 | c1 | MRFR | unknown | unresolved | unresolved | 0.0 | “MRFR” is not a known dataset or metric |
| 978-3-031-43412-9_9 | Table 2 | c0 | RPR | unknown | unresolved | unresolved | 0.0 | “RPR” is not a known dataset or metric |
| 978-3-031-43412-9_9 | Table 2 | c1 | MRFR | unknown | unresolved | unresolved | 0.0 | “MRFR” is not a known dataset or metric |
| 978-3-031-43412-9_9 | Table 3 | c0 | RFR | unknown | unresolved | unresolved | 0.0 | “RFR” is not a known dataset or metric |
| 978-3-031-43412-9_9 | Table 3 | c1 | MRFR | unknown | unresolved | unresolved | 0.0 | “MRFR” is not a known dataset or metric |
| 978-3-031-43412-9_9 | Table 4 | c0 | target RPR | unknown | unresolved | unresolved | 0.0 | “target RPR” is not a known dataset or metric |
| 978-3-031-43412-9_9 | Table 4 | c1 | MRFR | unknown | unresolved | unresolved | 0.0 | “MRFR” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 3 | c0 | The / The / ica / was | unknown | unresolved | unresolved | 0.0 | “was” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 3 | c1 | Incon- Coarse Incon- Fine-grained / sistency sistent Entity Inconsistent / Type Type Entity Type / is a reboot of the King Negation enter-tainment brand / franchise and serves as the / film in Legendary’s Mon- / . / stars Danny Glover, Set Based name musician / Hackman, Anjel- / Huston, Bill Murray, / Paltrow, Ben / Luke Wilson, and / Wilson . / began her career as a Simple time age / fashion model when she / three, and was later fea- / the soap opera Another / for a year when she was | unknown | unresolved | unresolved | 0.0 | “for a year when she was” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 4 | c0 | Min | unknown | unresolved | unresolved | 0.0 | “Min” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 4 | c1 | Avg | unknown | unresolved | unresolved | 0.0 | “Avg” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 4 | c2 | Max | unknown | unresolved | unresolved | 0.0 | “Max” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 1 | c0 | #Samples | unknown | unresolved | unresolved | 0.0 | “#Samples” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 1 | c1 | Explanations #Classes Inconsistency localized? | unknown | unresolved | unresolved | 0.0 | “Explanations #Classes Inconsistency localized?” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 5 | c0 | Structure- / ignorant | condition | not_reported | unresolved | 0.5 | one of 6 per-category columns (lower-case class names) |
| 978-3-031-43418-1_25 | Table 5 | c1 | Exact Match / Two- / step | condition | not_reported | unresolved | 0.5 | one of 6 per-category columns (lower-case class names) |
| 978-3-031-43418-1_25 | Table 5 | c2 | Match / Oracle- / structure | condition | not_reported | unresolved | 0.5 | one of 6 per-category columns (lower-case class names) |
| 978-3-031-43418-1_25 | Table 5 | c3 | Structure- / ignorant | condition | not_reported | unresolved | 0.5 | one of 6 per-category columns (lower-case class names) |
| 978-3-031-43418-1_25 | Table 5 | c4 | IoU / Two- / step | condition | not_reported | unresolved | 0.5 | one of 6 per-category columns (lower-case class names) |
| 978-3-031-43418-1_25 | Table 5 | c5 | Oracle- / structure | condition | not_reported | unresolved | 0.5 | one of 6 per-category columns (lower-case class names) |
| 978-3-031-43418-1_25 | Table 6 | c0 | Source | unknown | unresolved | unresolved | 0.0 | “Source” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 6 | c1 | Exact / Relation | unknown | unresolved | unresolved | 0.0 | “Relation” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 6 | c3 | Context Span | unknown | unresolved | unresolved | 0.0 | “Context Span” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 6 | c4 | Span Source | unknown | unresolved | unresolved | 0.0 | “Span Source” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 6 | c5 | Relation | unknown | unresolved | unresolved | 0.0 | “Relation” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 6 | c7 | Context Span | unknown | unresolved | unresolved | 0.0 | “Context Span” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 11 | c0 | Taxonomic Relations | unknown | unresolved | unresolved | 0.0 | “Taxonomic Relations” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 11 | c1 | Predicted / Negation | unknown | unresolved | unresolved | 0.0 | “Negation” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 11 | c2 | Predicted / Set Based | unknown | unresolved | unresolved | 0.0 | “Set Based” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 11 | c3 | Gradable | unknown | unresolved | unresolved | 0.0 | “Gradable” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 11 | c4 | Simple | unknown | unresolved | unresolved | 0.0 | “Simple” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 12 | c0 | Taxonomic Relations | unknown | unresolved | unresolved | 0.0 | “Taxonomic Relations” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 12 | c1 | Predicted / Negation | unknown | unresolved | unresolved | 0.0 | “Negation” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 12 | c2 | Predicted / Set Based | unknown | unresolved | unresolved | 0.0 | “Set Based” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 12 | c3 | Gradable | unknown | unresolved | unresolved | 0.0 | “Gradable” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 12 | c4 | Simple | unknown | unresolved | unresolved | 0.0 | “Simple” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 1 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-43418-1_4 | Table 1 | c1 | Class | unknown | unresolved | unresolved | 0.0 | “Class” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 1 | c2 | Training | unknown | unresolved | unresolved | 0.0 | “Training” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 1 | c3 | Testing | unknown | unresolved | unresolved | 0.0 | “Testing” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 1 | c4 | Total Class | unknown | unresolved | unresolved | 0.0 | “Total Class” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 1 | c5 | Class per image | unknown | unresolved | unresolved | 0.0 | “Class per image” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 3 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-43418-1_4 | Table 3 | c1 | ( | unknown | unresolved | unresolved | 0.0 | “(” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 3 | c2 | S tr , | unknown | unresolved | unresolved | 0.0 | “S tr” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 3 | c3 | S te ) | unknown | unresolved | unresolved | 0.0 | “S te )” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 3 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-43418-1_4 | Table 3 | c5 | Backbone | unknown | unresolved | unresolved | 0.0 | “Backbone” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 3 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-43418-1_4 | Table 3 | c8 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-43418-1_4 | Table 3 | c9 | C-P | unknown | unresolved | unresolved | 0.0 | “C-P” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 3 | c15 | top-3 / C-P | unknown | unresolved | unresolved | 0.0 | “C-P” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 3 | c18 | top-3 | unknown | unresolved | unresolved | 0.0 | “top-3” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 3 | c19 | top-3 | unknown | unresolved | unresolved | 0.0 | “top-3” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 1 | c0 | # Channels | unknown | unresolved | unresolved | 0.0 | “# Channels” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 1 | c1 | # Trials | unknown | unresolved | unresolved | 0.0 | “# Trials” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 2 | c0 | Values / (L1=0.01, | unknown | unresolved | unresolved | 0.0 | “(L1=0.01” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 2 | c1 | (L1=0.01, | unknown | unresolved | unresolved | 0.0 | “(L1=0.01” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 2 | c2 | (L1=0.01, | unknown | unresolved | unresolved | 0.0 | “(L1=0.01” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 2 | c3 | L2=0.01) | unknown | unresolved | unresolved | 0.0 | “L2=0.01)” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 2 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-43427-3_23 | Table 2 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-43427-3_23 | Table 2 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-43427-3_23 | Table 2 | c7 | Selected / M | unknown | unresolved | unresolved | 0.0 | “M” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 2 | c8 | Selected | unknown | unresolved | unresolved | 0.0 | “Selected” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 2 | c9 | Selected / Z | unknown | unresolved | unresolved | 0.0 | “Z” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 2 | c10 | Selected | unknown | unresolved | unresolved | 0.0 | “Selected” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 4 | c0 | Present work | unknown | unresolved | unresolved | 0.0 | “Present work” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 4 | c1 | Schaffelhofer, 2015 | unknown | unresolved | unresolved | 0.0 | “Schaffelhofer, 2015” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 4 | c2 | Fabiani, 2021 | unknown | unresolved | unresolved | 0.0 | “Fabiani, 2021” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 5 | c0 | Training + validation set | unknown | unresolved | unresolved | 0.0 | “Training + validation set” is not a known dataset or metric |
| 978-3-031-70352-2_16 | Table 2 | c1 | Label ratio | unknown | unresolved | unresolved | 0.0 | “Label ratio” is not a known dataset or metric |
| 978-3-031-70352-2_23 | Table 1 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70352-2_23 | Table 2 | c1 | Best 10% | unknown | unresolved | unresolved | 0.0 | “Best 10%” is not a known dataset or metric |
| 978-3-031-70352-2_23 | Table 2 | c2 | Worst 10% | unknown | unresolved | unresolved | 0.0 | “Worst 10%” is not a known dataset or metric |
| 978-3-031-70352-2_23 | Table 2 | c3 | 10% Variance | unknown | unresolved | unresolved | 0.0 | “10% Variance” is not a known dataset or metric |
| 978-3-031-70352-2_23 | Table 3 | c0 | Setting / MNIST(MLP) | unknown | unresolved | unresolved | 0.0 | “MNIST(MLP)” is not a known dataset or metric |
| 978-3-031-70352-2_23 | Table 3 | c1 | MNIST(CNN) | unknown | unresolved | unresolved | 0.0 | “MNIST(CNN)” is not a known dataset or metric |
| 978-3-031-70352-2_23 | Table 3 | c2 | CIFAR-10(MLP) | unknown | unresolved | unresolved | 0.0 | “CIFAR-10(MLP)” is not a known dataset or metric |
| 978-3-031-70352-2_23 | Table 3 | c3 | CIFAR-10(CNN) | unknown | unresolved | unresolved | 0.0 | “CIFAR-10(CNN)” is not a known dataset or metric |
| 978-3-031-70352-2_23 | Table 4 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70352-2_23 | Table 4 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70352-2_23 | Table 4 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70352-2_23 | Table 4 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70352-2_23 | Table 4 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70352-2_24 | Table 1 | c1 | Rank Method | unknown | unresolved | unresolved | 0.0 | “Rank Method” is not a known dataset or metric |
| 978-3-031-70352-2_24 | Table 1 | c3 | Rank Method | unknown | unresolved | unresolved | 0.0 | “Rank Method” is not a known dataset or metric |
| 978-3-031-70352-2_24 | Table 1 | c5 | Rank | unknown | unresolved | unresolved | 0.0 | “Rank” is not a known dataset or metric |
| 978-3-031-70352-2_24 | Table 2 | c1 | Rank Method | unknown | unresolved | unresolved | 0.0 | “Rank Method” is not a known dataset or metric |
| 978-3-031-70352-2_24 | Table 2 | c3 | Rank Method | unknown | unresolved | unresolved | 0.0 | “Rank Method” is not a known dataset or metric |
| 978-3-031-70352-2_24 | Table 2 | c5 | Rank | unknown | unresolved | unresolved | 0.0 | “Rank” is not a known dataset or metric |
| 978-3-031-70352-2_24 | Table 3 | c1 | Rank Method | unknown | unresolved | unresolved | 0.0 | “Rank Method” is not a known dataset or metric |
| 978-3-031-70352-2_24 | Table 3 | c3 | Rank Method | unknown | unresolved | unresolved | 0.0 | “Rank Method” is not a known dataset or metric |
| 978-3-031-70352-2_24 | Table 3 | c5 | Rank | unknown | unresolved | unresolved | 0.0 | “Rank” is not a known dataset or metric |
| 978-3-031-70352-2_24 | Table 4 | c1 | Rank Method | unknown | unresolved | unresolved | 0.0 | “Rank Method” is not a known dataset or metric |
| 978-3-031-70352-2_24 | Table 4 | c3 | Rank Method | unknown | unresolved | unresolved | 0.0 | “Rank Method” is not a known dataset or metric |
| 978-3-031-70352-2_24 | Table 4 | c5 | Rank | unknown | unresolved | unresolved | 0.0 | “Rank” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 1 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70362-1_20 | Table 1 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70362-1_20 | Table 1 | c5 | Robust / Black | unknown | unresolved | unresolved | 0.0 | “Black” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 1 | c6 | accuracy under / Bernoulli | unknown | unresolved | unresolved | 0.0 | “Bernoulli” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 1 | c7 | under patch / Sparse-RS | unknown | unresolved | unresolved | 0.0 | “Sparse-RS” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 1 | c8 | occlusion / IN-Patch | unknown | unresolved | unresolved | 0.0 | “IN-Patch” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 2 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70362-1_20 | Table 2 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70362-1_20 | Table 2 | c4 | Robust / Black | unknown | unresolved | unresolved | 0.0 | “Black” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 2 | c5 | accuracy under / Bernoulli | unknown | unresolved | unresolved | 0.0 | “Bernoulli” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 2 | c6 | under patch / Sparse-RS | unknown | unresolved | unresolved | 0.0 | “Sparse-RS” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 2 | c7 | occlusion / IN-Patch | unknown | unresolved | unresolved | 0.0 | “IN-Patch” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 3 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70362-1_20 | Table 3 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70362-1_20 | Table 3 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70362-1_20 | Table 3 | c6 | Robust / Black | unknown | unresolved | unresolved | 0.0 | “Black” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 3 | c7 | accuracy under / Bernoulli | unknown | unresolved | unresolved | 0.0 | “Bernoulli” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 3 | c8 | under patch / Sparse-RS | unknown | unresolved | unresolved | 0.0 | “Sparse-RS” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 3 | c9 | occlusion / IN-Patch | unknown | unresolved | unresolved | 0.0 | “IN-Patch” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 4 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70362-1_20 | Table 4 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70362-1_20 | Table 4 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70362-1_20 | Table 4 | c7 | Robust / Sparse-RS | unknown | unresolved | unresolved | 0.0 | “Sparse-RS” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 4 | c9 | under / IN-Patch | unknown | unresolved | unresolved | 0.0 | “IN-Patch” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 4 | c10 | UAPs | unknown | unresolved | unresolved | 0.0 | “UAPs” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 5 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70362-1_20 | Table 5 | c1 | Data augmentation / during compression | unknown | unresolved | unresolved | 0.0 | “during compression” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 5 | c2 | Data augmentation / during compression | unknown | unresolved | unresolved | 0.0 | “during compression” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 5 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70362-1_20 | Table 5 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70362-1_20 | Table 5 | c7 | Robust / Sparse-RS | unknown | unresolved | unresolved | 0.0 | “Sparse-RS” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 5 | c9 | under / IN-Patch | unknown | unresolved | unresolved | 0.0 | “IN-Patch” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 5 | c10 | UAPs | unknown | unresolved | unresolved | 0.0 | “UAPs” is not a known dataset or metric |
| 978-3-031-70381-2_19 | Table 1 | c1 | Value | unknown | unresolved | unresolved | 0.0 | “Value” is not a known dataset or metric |
| 978-3-031-70381-2_19 | Table 2 | c0 | Sim. Rate | unknown | unresolved | unresolved | 0.0 | “Sim. Rate” is not a known dataset or metric |
| 978-3-031-70381-2_19 | Table 2 | c2 | Case / GD+ | unknown | unresolved | unresolved | 0.0 | “GD+” is not a known dataset or metric |
| 978-3-031-70381-2_19 | Table 2 | c4 | Sim. Rate | unknown | unresolved | unresolved | 0.0 | “Sim. Rate” is not a known dataset or metric |
| 978-3-031-70381-2_19 | Table 2 | c6 | Case / GD+ | unknown | unresolved | unresolved | 0.0 | “GD+” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 1 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72381-0_10 | Table 1 | c1 | Mitochondrial Dysfunction | unknown | unresolved | unresolved | 0.0 | “Mitochondrial Dysfunction” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 2 | c0 | N | unknown | unresolved | unresolved | 0.0 | “N” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 2 | c1 | Active | unknown | unresolved | unresolved | 0.0 | “Active” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 2 | c2 | Inactive | unknown | unresolved | unresolved | 0.0 | “Inactive” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 2 | c3 | Active % | unknown | unresolved | unresolved | 0.0 | “Active %” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 2 | c4 | Inactive % | unknown | unresolved | unresolved | 0.0 | “Inactive %” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 2 | c5 | N of Assays | unknown | unresolved | unresolved | 0.0 | “N of Assays” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 3 | c0 | All dataset | unknown | unresolved | unresolved | 0.0 | “All dataset” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 3 | c1 | Training | unknown | unresolved | unresolved | 0.0 | “Training” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 3 | c2 | set Validation set | unknown | unresolved | unresolved | 0.0 | “set Validation set” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 3 | c3 | Holdout set | unknown | unresolved | unresolved | 0.0 | “Holdout set” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 4 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72381-0_10 | Table 4 | c1 | Output | unknown | unresolved | unresolved | 0.0 | “Output” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 4 | c2 | Shape | unknown | unresolved | unresolved | 0.0 | “Shape” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 4 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72381-0_10 | Table 5 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72381-0_10 | Table 5 | c1 | BA | unknown | unresolved | unresolved | 0.0 | “BA” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 5 | c3 | Holdout / Sens | unknown | unresolved | unresolved | 0.0 | “Sens” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 5 | c4 | Set / Spec | unknown | unresolved | unresolved | 0.0 | “Spec” is not a known dataset or metric |
| 978-3-031-72624-8_3 | Table 1 | c0 | Image Size | unknown | unresolved | unresolved | 0.0 | “Image Size” is not a known dataset or metric |
| 978-3-031-72624-8_3 | Table 2a | c1 | Instance / Schedule AP b | unknown | unresolved | unresolved | 0.0 | “Schedule AP b” is not a known dataset or metric |
| 978-3-031-72624-8_3 | Table 2b | c1 | Object Detection and / Schedule AP b | unknown | unresolved | unresolved | 0.0 | “Schedule AP b” is not a known dataset or metric |
| 978-3-031-72624-8_3 | Table 2c | c1 | Decoder-Based / Epoch | unknown | unresolved | unresolved | 0.0 | “Epoch” is not a known dataset or metric |
| 978-3-031-72624-8_3 | Table 3a | c3 | mAcc | unknown | unresolved | unresolved | 0.0 | “mAcc” is not a known dataset or metric |
| 978-3-031-72624-8_3 | Table 3b | c0 | Semantic / Iterations | unknown | unresolved | unresolved | 0.0 | “Iterations” is not a known dataset or metric |
| 978-3-031-72624-8_3 | Table 3b | c3 | mAcc | unknown | unresolved | unresolved | 0.0 | “mAcc” is not a known dataset or metric |
| 978-3-031-72624-8_3 | Table 4 | c0 | Epochs | unknown | unresolved | unresolved | 0.0 | “Epochs” is not a known dataset or metric |
| 978-3-031-72624-8_3 | Table 5 | c0 | #Token | unknown | unresolved | unresolved | 0.0 | “#Token” is not a known dataset or metric |
| 978-3-031-72624-8_3 | Table 5 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2a | c0 | LID FE OPT PDF H cw | unknown | unresolved | unresolved | 0.0 | “LID FE OPT PDF H cw” is not a known dataset or metric |
| 978-3-031-72630-9_7 | Table 2a | c2 | H ow | unknown | unresolved | unresolved | 0.0 | “H ow” is not a known dataset or metric |
| 978-3-031-72630-9_7 | Table 2b | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2b | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2b | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2b | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2c | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2c | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2c | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2c | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2d | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2d | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2d | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2d | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2e | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2e | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2e | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2e | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 3 | c1 | y H cw | unknown | unresolved | unresolved | 0.0 | “y H cw” is not a known dataset or metric |
| 978-3-031-72630-9_7 | Table 3 | c3 | H ow | unknown | unresolved | unresolved | 0.0 | “H ow” is not a known dataset or metric |
| 978-3-031-72630-9_7 | Table 4 | c0 | H cw | unknown | unresolved | unresolved | 0.0 | “H cw” is not a known dataset or metric |
| 978-3-031-72630-9_7 | Table 4 | c2 | H ow | unknown | unresolved | unresolved | 0.0 | “H ow” is not a known dataset or metric |
| 978-3-031-72630-9_7 | Table 5 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 5 | c3 | H cw | unknown | unresolved | unresolved | 0.0 | “H cw” is not a known dataset or metric |
| 978-3-031-72630-9_7 | Table 5 | c5 | H ow | unknown | unresolved | unresolved | 0.0 | “H ow” is not a known dataset or metric |
| 978-3-031-72630-9_7 | Table 6 | c4 | H cw | unknown | unresolved | unresolved | 0.0 | “H cw” is not a known dataset or metric |
| 978-3-031-72630-9_7 | Table 6 | c6 | H ow | unknown | unresolved | unresolved | 0.0 | “H ow” is not a known dataset or metric |
| 978-3-031-72633-0_12 | Table 1 | c0 | # / (source) / 24 / 60 / 91 | unknown | unresolved | unresolved | 0.0 | “91” is not a known dataset or metric |
| 978-3-031-72633-0_12 | Table 1 | c1 | Emotion: / Subjects (F)ree / / (N)atural / (S)cripted? / (P)rescribed / (new) (S) (P) / (new) (S) (P) / (new) (S) (P) | unknown | unresolved | unresolved | 0.0 | “(new) (S) (P)” is not a known dataset or metric |
| 978-3-031-72633-0_12 | Table 1 | c2 | (R)eal / / #Face / / (S)elf- / / Reenact. / (C)ross-reenact.? / (R) only N/A / (R) only N/A / (R) only N/A | unknown | unresolved | unresolved | 0.0 | “(R) only N/A” is not a known dataset or metric |
| 978-3-031-72633-0_12 | Table 1 | c3 | Avg. Videos / per Subject / 120 (R) / 720 (R) / 81 (R) | unknown | unresolved | unresolved | 0.0 | “81 (R)” is not a known dataset or metric |
| 978-3-031-72633-0_12 | Table 1 | c4 | # Face- / reenact. / Generators / N/A / N/A / N/A | unknown | unresolved | unresolved | 0.0 | “N/A” is not a known dataset or metric |
| 978-3-031-72633-0_12 | Table 2 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72633-0_12 | Table 2 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72633-0_5 | Table 3 | c0 | # Iters | unknown | unresolved | unresolved | 0.0 | “# Iters” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 1 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72633-0_9 | Table 1 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72633-0_9 | Table 1 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72633-0_9 | Table 3 | c0 | #Img | unknown | unresolved | unresolved | 0.0 | “#Img” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 3 | c1 | C100 | unknown | unresolved | unresolved | 0.0 | “C100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 3 | c2 | IN100 | unknown | unresolved | unresolved | 0.0 | “IN100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 4 | c0 | C100 | unknown | unresolved | unresolved | 0.0 | “C100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 4 | c1 | IN100 | unknown | unresolved | unresolved | 0.0 | “IN100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 2 | c0 | #Img | unknown | unresolved | unresolved | 0.0 | “#Img” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 2 | c1 | C100 | unknown | unresolved | unresolved | 0.0 | “C100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 2 | c2 | IN100 | unknown | unresolved | unresolved | 0.0 | “IN100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 5 | c0 | ∆ | unknown | unresolved | unresolved | 0.0 | “∆” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 5 | c1 | C100 | unknown | unresolved | unresolved | 0.0 | “C100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 5 | c2 | IN100 | unknown | unresolved | unresolved | 0.0 | “IN100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 6 | c0 | σ | unknown | unresolved | unresolved | 0.0 | “σ” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 6 | c1 | C100 | unknown | unresolved | unresolved | 0.0 | “C100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 6 | c2 | IN100 | unknown | unresolved | unresolved | 0.0 | “IN100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 7 | c0 | L | unknown | unresolved | unresolved | 0.0 | “L” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 7 | c1 | C100 | unknown | unresolved | unresolved | 0.0 | “C100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 7 | c2 | IN100 | unknown | unresolved | unresolved | 0.0 | “IN100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 9 | c0 | C100 | unknown | unresolved | unresolved | 0.0 | “C100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 8 | c0 | #Img | unknown | unresolved | unresolved | 0.0 | “#Img” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 8 | c2 | ViT-B | unknown | unresolved | unresolved | 0.0 | “ViT-B” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 10 | c0 | Search | unknown | unresolved | unresolved | 0.0 | “Search” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 10 | c1 | Render | unknown | unresolved | unresolved | 0.0 | “Render” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 10 | c2 | Total | unknown | unresolved | unresolved | 0.0 | “Total” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 13 | c0 | #OrgImg | unknown | unresolved | unresolved | 0.0 | “#OrgImg” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 13 | c2 | C10 | unknown | unresolved | unresolved | 0.0 | “C10” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 13 | c3 | C100 | unknown | unresolved | unresolved | 0.0 | “C100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 13 | c4 | Cars | unknown | unresolved | unresolved | 0.0 | “Cars” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 13 | c5 | Flowers | unknown | unresolved | unresolved | 0.0 | “Flowers” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 13 | c6 | VOC12 | unknown | unresolved | unresolved | 0.0 | “VOC12” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 13 | c7 | P30 | unknown | unresolved | unresolved | 0.0 | “P30” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 13 | c8 | IN100 | unknown | unresolved | unresolved | 0.0 | “IN100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 13 | c9 | Mean | unknown | unresolved | unresolved | 0.0 | “Mean” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 14 | c0 | #OrgImg | unknown | unresolved | unresolved | 0.0 | “#OrgImg” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 14 | c2 | Retino | unknown | unresolved | unresolved | 0.0 | “Retino” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 14 | c3 | Resisc45 | unknown | unresolved | unresolved | 0.0 | “Resisc45” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 14 | c4 | Camelyon | unknown | unresolved | unresolved | 0.0 | “Camelyon” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 14 | c5 | CLEVR-C | unknown | unresolved | unresolved | 0.0 | “CLEVR-C” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 14 | c6 | sNORB-A | unknown | unresolved | unresolved | 0.0 | “sNORB-A” is not a known dataset or metric |
| 978-3-031-72640-8_27 | Table 1 | c3 | Human3.6M / PA-MPJPE | unknown | unresolved | unresolved | 0.0 | “PA-MPJPE” is not a known dataset or metric |
| 978-3-031-72640-8_27 | Table 1 | c4 | Human3.6M / MPJPE | unknown | unresolved | unresolved | 0.0 | “MPJPE” is not a known dataset or metric |
| 978-3-031-72640-8_27 | Table 2 | c6 | PVE | unknown | unresolved | unresolved | 0.0 | “PVE” is not a known dataset or metric |
| 978-3-031-72640-8_27 | Table 3 | c2 | PVE | unknown | unresolved | unresolved | 0.0 | “PVE” is not a known dataset or metric |
| 978-3-031-72640-8_27 | Table 4 | c1 | PA-MPJPE | unknown | unresolved | unresolved | 0.0 | “PA-MPJPE” is not a known dataset or metric |
| 978-3-031-72640-8_27 | Table 4 | c3 | PVE | unknown | unresolved | unresolved | 0.0 | “PVE” is not a known dataset or metric |
| 978-3-031-72640-8_27 | Table 4 | c4 | Human3.6M / PA-MPJPE | unknown | unresolved | unresolved | 0.0 | “PA-MPJPE” is not a known dataset or metric |
| 978-3-031-72640-8_27 | Table 5 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72640-8_27 | Table 5 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72640-8_27 | Table 5 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72640-8_27 | Table 5 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72640-8_27 | Table 5 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72640-8_27 | Table 6 | c0 | PA-MPJPE | unknown | unresolved | unresolved | 0.0 | “PA-MPJPE” is not a known dataset or metric |
| 978-3-031-72640-8_27 | Table 6 | c2 | PVE | unknown | unresolved | unresolved | 0.0 | “PVE” is not a known dataset or metric |
| 978-3-031-72640-8_27 | Table 6 | c3 | Human3.6M / PA-MPJPE | unknown | unresolved | unresolved | 0.0 | “PA-MPJPE” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 2 | c0 | MME | unknown | unresolved | unresolved | 0.0 | “MME” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 2 | c1 | MMBench | unknown | unresolved | unresolved | 0.0 | “MMBench” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 2 | c2 | MM-Vet | unknown | unresolved | unresolved | 0.0 | “MM-Vet” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 4 | c0 | Harmless Rate | unknown | unresolved | unresolved | 0.0 | “Harmless Rate” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 5 | c0 | MME | unknown | unresolved | unresolved | 0.0 | “MME” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 5 | c1 | MM-Vet | unknown | unresolved | unresolved | 0.0 | “MM-Vet” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 5 | c2 | MMBench | unknown | unresolved | unresolved | 0.0 | “MMBench” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 6 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72643-9_23 | Table 6 | c1 | MME-P | unknown | unresolved | unresolved | 0.0 | “MME-P” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 6 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72643-9_23 | Table 6 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72643-9_23 | Table 6 | c4 | MME-C | unknown | unresolved | unresolved | 0.0 | “MME-C” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 6 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72643-9_23 | Table 6 | c6 | MMBench | unknown | unresolved | unresolved | 0.0 | “MMBench” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 6 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72643-9_23 | Table 1 | c0 | Text / only | unknown | unresolved | unresolved | 0.0 | “only” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 1 | c1 | Direct | unknown | unresolved | unresolved | 0.0 | “Direct” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 1 | c2 | SD | unknown | unresolved | unresolved | 0.0 | “SD” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 1 | c3 | ECSO | unknown | unresolved | unresolved | 0.0 | “ECSO” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 1 | c4 | Direct | unknown | unresolved | unresolved | 0.0 | “Direct” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 1 | c5 | OCR | unknown | unresolved | unresolved | 0.0 | “OCR” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 1 | c6 | ECSO | unknown | unresolved | unresolved | 0.0 | “ECSO” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 1 | c7 | Direct | unknown | unresolved | unresolved | 0.0 | “Direct” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 1 | c8 | SD+OCR | training_configuration | not_reported | unresolved | 0.6 | header is a combination of short names (training configuration) |
| 978-3-031-72643-9_23 | Table 1 | c9 | ECSO | unknown | unresolved | unresolved | 0.0 | “ECSO” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 3 | c6 | MMBench | unknown | unresolved | unresolved | 0.0 | “MMBench” is not a known dataset or metric |
| 978-3-031-72646-0_10 | Table 1 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_10 | Table 1 | c1 | Student Teacher / Modality Modality | unknown | unresolved | unresolved | 0.0 | “Modality Modality” is not a known dataset or metric |
| 978-3-031-72646-0_10 | Table 1 | c2 | Backbone Epochs | unknown | unresolved | unresolved | 0.0 | “Backbone Epochs” is not a known dataset or metric |
| 978-3-031-72646-0_10 | Table 4b | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_10 | Table 4b | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_10 | Table 4b | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_10 | Table 4b | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_10 | Table 4c | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_10 | Table 4c | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_10 | Table 4c | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_10 | Table 4c | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_10 | Table 5a | c4 | methods / Method | unknown | unresolved | unresolved | 0.0 | “Method” is not a known dataset or metric |
| 978-3-031-72646-0_10 | Table 5b | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 1 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 1 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 1 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 1 | c3 | 1-shot | unknown | unresolved | unresolved | 0.0 | “1-shot” is not a known dataset or metric |
| 978-3-031-72646-0_24 | Table 1 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 1 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 1 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 1 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 1 | c8 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 1 | c9 | 5-shot | unknown | unresolved | unresolved | 0.0 | “5-shot” is not a known dataset or metric |
| 978-3-031-72646-0_24 | Table 1 | c10 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 1 | c11 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 2 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 2 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 2 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 2 | c3 | 1-shot | unknown | unresolved | unresolved | 0.0 | “1-shot” is not a known dataset or metric |
| 978-3-031-72646-0_24 | Table 2 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 2 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 2 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 2 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 2 | c8 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 2 | c9 | 5-shot | unknown | unresolved | unresolved | 0.0 | “5-shot” is not a known dataset or metric |
| 978-3-031-72646-0_24 | Table 2 | c10 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 2 | c11 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 3 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 3 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 3 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 3 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 3 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 4 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 4 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 4 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 4 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 4 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 4 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 3 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 3 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 3 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 3 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 3 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 3 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 3 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 3 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 3 | c8 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 3 | c9 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 3 | c10 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 3 | c11 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 4 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 4 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 4 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 4 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 4 | c4 | NYUv2 / RMSE / [m] | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 4 | c5 | [32] / REL | unknown | unresolved | unresolved | 0.0 | “REL” is not a known dataset or metric |
| 978-3-031-72646-0_5 | Table 4 | c8 | [45] / RMSE / [mm] | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 4 | c9 | MAE / [mm] | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 5 | c0 | Metrics / Methods | unknown | unresolved | unresolved | 0.0 | “Methods” is not a known dataset or metric |
| 978-3-031-72646-0_5 | Table 5 | c5 | Inference Time / Total | unknown | unresolved | unresolved | 0.0 | “Total” is not a known dataset or metric |
| 978-3-031-72646-0_5 | Table 5 | c6 | Inference Time / Backbone | unknown | unresolved | unresolved | 0.0 | “Backbone” is not a known dataset or metric |
| 978-3-031-72646-0_5 | Table 5 | c7 | Inference Time (ms) / GRU | unknown | unresolved | unresolved | 0.0 | “GRU” is not a known dataset or metric |
| 978-3-031-72646-0_5 | Table 5 | c8 | DDI | unknown | unresolved | unresolved | 0.0 | “DDI” is not a known dataset or metric |
| 978-3-031-72646-0_5 | Table 5 | c9 | Mem / (GB) | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_7 | Table 3 | c0 | Epsilon | unknown | unresolved | unresolved | 0.0 | “Epsilon” is not a known dataset or metric |
| 978-3-031-72646-0_7 | Table 3 | c1 | Scaling | unknown | unresolved | unresolved | 0.0 | “Scaling” is not a known dataset or metric |
| 978-3-031-72646-0_7 | Table 3 | c2 | DDIM | unknown | unresolved | unresolved | 0.0 | “DDIM” is not a known dataset or metric |
| 978-3-031-72646-0_7 | Table 3 | c3 | DDIM | unknown | unresolved | unresolved | 0.0 | “DDIM” is not a known dataset or metric |
| 978-3-031-72646-0_7 | Table 3 | c4 | Respacing | unknown | unresolved | unresolved | 0.0 | “Respacing” is not a known dataset or metric |
| 978-3-031-72646-0_7 | Table 3 | c5 | DPM-Solver | unknown | unresolved | unresolved | 0.0 | “DPM-Solver” is not a known dataset or metric |
| 978-3-031-72646-0_7 | Table 3 | c6 | DPM-Solver | unknown | unresolved | unresolved | 0.0 | “DPM-Solver” is not a known dataset or metric |
| 978-3-031-72646-0_7 | Table 3 | c7 | DPM-Solver | unknown | unresolved | unresolved | 0.0 | “DPM-Solver” is not a known dataset or metric |
| 978-3-031-72646-0_7 | Table 4 | c0 | Beta / α | unknown | unresolved | unresolved | 0.0 | “α” is not a known dataset or metric |
| 978-3-031-72646-0_7 | Table 4 | c1 | Distribution / β | unknown | unresolved | unresolved | 0.0 | “β” is not a known dataset or metric |
| 978-3-031-72646-0_7 | Table 4 | c3 | AFHQ-D / sFID | unknown | unresolved | unresolved | 0.0 | “sFID” is not a known dataset or metric |
| 978-3-031-72646-0_7 | Table 5 | c0 | ScheduleDDPMB-TTDM | unknown | unresolved | unresolved | 0.0 | “ScheduleDDPMB-TTDM” is not a known dataset or metric |
| 978-3-031-72646-0_7 | Table 5 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72649-1_8 | Table 1 | c0 | #Img | unknown | unresolved | unresolved | 0.0 | “#Img” is not a known dataset or metric |
| 978-3-031-72649-1_8 | Table 1 | c1 | #Inst | unknown | unresolved | unresolved | 0.0 | “#Inst” is not a known dataset or metric |
| 978-3-031-72649-1_8 | Table 1 | c2 | #ID | unknown | unresolved | unresolved | 0.0 | “#ID” is not a known dataset or metric |
| 978-3-031-72649-1_8 | Table 4 | c0 | Det. | unknown | unresolved | unresolved | 0.0 | “Det.” is not a known dataset or metric |
| 978-3-031-72649-1_8 | Table 4 | c1 | OCHuman / Seg. | unknown | unresolved | unresolved | 0.0 | “Seg.” is not a known dataset or metric |
| 978-3-031-72649-1_8 | Table 4 | c3 | Det. | unknown | unresolved | unresolved | 0.0 | “Det.” is not a known dataset or metric |
| 978-3-031-72649-1_8 | Table 4 | c4 | OCHuman / Seg. | unknown | unresolved | unresolved | 0.0 | “Seg.” is not a known dataset or metric |
| 978-3-031-72649-1_8 | Table 6 | c1 | IDF1 | unknown | unresolved | unresolved | 0.0 | “IDF1” is not a known dataset or metric |
| 978-3-031-72649-1_8 | Table 6 | c2 | MOTA | unknown | unresolved | unresolved | 0.0 | “MOTA” is not a known dataset or metric |
| 978-3-031-72649-1_8 | Table 7 | c0 | Det. | unknown | unresolved | unresolved | 0.0 | “Det.” is not a known dataset or metric |
| 978-3-031-72649-1_8 | Table 7 | c1 | Kpt. | unknown | unresolved | unresolved | 0.0 | “Kpt.” is not a known dataset or metric |
| 978-3-031-72652-1_13 | Table 1 | c2 | O365 [29] | evaluation_dataset | O365 | AP | 0.6 | cited header among dataset columns |
| 978-3-031-72652-1_13 | Table 1 | c3 | OID [35] | evaluation_dataset | OID | AP | 0.6 | cited header among dataset columns |
| 978-3-031-72652-1_13 | Table 2 | c0 | C | unknown | unresolved | unresolved | 0.0 | “C” is not a known dataset or metric |
| 978-3-031-72652-1_13 | Table 2 | c1 | L | unknown | unresolved | unresolved | 0.0 | “L” is not a known dataset or metric |
| 978-3-031-72652-1_13 | Table 2 | c3 | Dataset(s) C | unknown | unresolved | unresolved | 0.0 | “Dataset C” is not a known dataset or metric |
| 978-3-031-72652-1_13 | Table 2 | c4 | O365 | unknown | unresolved | unresolved | 0.0 | “O365” is not a known dataset or metric |
| 978-3-031-72652-1_13 | Table 3a | c1 | non-RCNN / COCO / epoch | unknown | unresolved | unresolved | 0.0 | “epoch” is not a known dataset or metric |
| 978-3-031-72652-1_13 | Table 3b | c1 | under RCNN / COCO / epoch | unknown | unresolved | unresolved | 0.0 | “epoch” is not a known dataset or metric |
| 978-3-031-72652-1_13 | Table 4 | c0 | #Data | unknown | unresolved | unresolved | 0.0 | “#Data” is not a known dataset or metric |
| 978-3-031-72652-1_13 | Table 4 | c1 | #1 | unknown | unresolved | unresolved | 0.0 | “#1” is not a known dataset or metric |
| 978-3-031-72652-1_13 | Table 4 | c2 | #2 | unknown | unresolved | unresolved | 0.0 | “#2” is not a known dataset or metric |
| 978-3-031-72652-1_13 | Table 4 | c3 | #3 | unknown | unresolved | unresolved | 0.0 | “#3” is not a known dataset or metric |
| 978-3-031-72652-1_13 | Table 4 | c4 | #4 | unknown | unresolved | unresolved | 0.0 | “#4” is not a known dataset or metric |
| 978-3-031-72652-1_13 | Table 4 | c5 | #5 | unknown | unresolved | unresolved | 0.0 | “#5” is not a known dataset or metric |
| 978-3-031-72652-1_14 | Table 1 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 1 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 1 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 1 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 1 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 1 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 1 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 1 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 1 | c8 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 1 | c9 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 2 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 2 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 2 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 2 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 2 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 2 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 2 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 2 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 2 | c8 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 2 | c9 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 3 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 3 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 3 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 3 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 3 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 3 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 3 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 3 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 3 | c8 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 3 | c9 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 4 | c4 | 95HD | unknown | unresolved | unresolved | 0.0 | “95HD” is not a known dataset or metric |
| 978-3-031-72652-1_14 | Table 4 | c6 | 95HD | unknown | unresolved | unresolved | 0.0 | “95HD” is not a known dataset or metric |
| 978-3-031-72652-1_14 | Table 4 | c8 | 95HD | unknown | unresolved | unresolved | 0.0 | “95HD” is not a known dataset or metric |
| 978-3-031-72652-1_14 | Table 5 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 5 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 5 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 5 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 5 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 5 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 6 | c0 | Drop | unknown | unresolved | unresolved | 0.0 | “Drop” is not a known dataset or metric |
| 978-3-031-72652-1_14 | Table 6 | c1 | Avg. | unknown | unresolved | unresolved | 0.0 | “Avg.” is not a known dataset or metric |
| 978-3-031-72652-1_14 | Table 6 | c2 | Ent. | unknown | unresolved | unresolved | 0.0 | “Ent.” is not a known dataset or metric |
| 978-3-031-72652-1_14 | Table 6 | c3 | CCM | unknown | unresolved | unresolved | 0.0 | “CCM” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 1 | c0 | Gloss / Vocab. / 1,000 / 2,000 | unknown | unresolved | unresolved | 0.0 | “2,000” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 1 | c1 | Text / Vocab. / – / – | unknown | unresolved | unresolved | 0.0 | “–” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 1 | c2 | Num. / Videos / 25,513 / 24,000 | unknown | unresolved | unresolved | 0.0 | “24,000” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 1 | c3 | Num. / Signer / 222 / 8 | unknown | unresolved | unresolved | 0.0 | “8” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 2 | c0 | Segments | unknown | unresolved | unresolved | 0.0 | “Segments” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 2 | c1 | Frame | unknown | unresolved | unresolved | 0.0 | “Frame” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 2 | c2 | Duration(h) | unknown | unresolved | unresolved | 0.0 | “Duration(h)” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 2 | c3 | Vocab. | unknown | unresolved | unresolved | 0.0 | “Vocab.” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 2 | c6 | OOVs | unknown | unresolved | unresolved | 0.0 | “OOVs” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 2 | c7 | Singletons | unknown | unresolved | unresolved | 0.0 | “Singletons” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 4 | c0 | R | unknown | unresolved | unresolved | 0.0 | “R” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 4 | c1 | B-1 | unknown | unresolved | unresolved | 0.0 | “B-1” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 4 | c2 | PHOENIX-14T / B-2 | unknown | unresolved | unresolved | 0.0 | “B-2” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 4 | c4 | B-4 | unknown | unresolved | unresolved | 0.0 | “B-4” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 4 | c5 | R | unknown | unresolved | unresolved | 0.0 | “R” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 4 | c6 | B-1 | unknown | unresolved | unresolved | 0.0 | “B-1” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 4 | c7 | PHOENIX-14T / B-2 | unknown | unresolved | unresolved | 0.0 | “B-2” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 4 | c9 | B-4 | unknown | unresolved | unresolved | 0.0 | “B-4” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 5 | c0 | R | unknown | unresolved | unresolved | 0.0 | “R” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 5 | c1 | B-1 | unknown | unresolved | unresolved | 0.0 | “B-1” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 5 | c2 | EvSign / B-2 | unknown | unresolved | unresolved | 0.0 | “B-2” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 5 | c4 | B-4 | unknown | unresolved | unresolved | 0.0 | “B-4” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 5 | c5 | R | unknown | unresolved | unresolved | 0.0 | “R” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 5 | c6 | B-1 | unknown | unresolved | unresolved | 0.0 | “B-1” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 5 | c7 | EvSign / B-2 | unknown | unresolved | unresolved | 0.0 | “B-2” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 5 | c9 | FLOPS / B-4 | unknown | unresolved | unresolved | 0.0 | “B-4” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 7 | c0 | EvSign(EV) / Dev (%) | unknown | unresolved | unresolved | 0.0 | “Dev” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 7 | c1 | EvSign(EV) / Test (%) | unknown | unresolved | unresolved | 0.0 | “Test” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 7 | c2 | EvSign(EV) / Dev (%) | unknown | unresolved | unresolved | 0.0 | “Dev” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 7 | c3 | EvSign(EV) / Test (%) | unknown | unresolved | unresolved | 0.0 | “Test” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 1 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_4 | Table 1 | c1 | Primitive Operations | unknown | unresolved | unresolved | 0.0 | “Primitive Operations” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 1 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_4 | Table 1 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_4 | Table 2 | c0 | ResNet | unknown | unresolved | unresolved | 0.0 | “ResNet” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 2 | c1 | NB-101 | unknown | unresolved | unresolved | 0.0 | “NB-101” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 2 | c2 | NB-201 | unknown | unresolved | unresolved | 0.0 | “NB-201” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 2 | c3 | NB-101-KD | unknown | unresolved | unresolved | 0.0 | “NB-101-KD” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 2 | c4 | NB-201-KD | unknown | unresolved | unresolved | 0.0 | “NB-201-KD” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 3 | c0 | NWOT | unknown | unresolved | unresolved | 0.0 | “NWOT” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 3 | c1 | Synflow | unknown | unresolved | unresolved | 0.0 | “Synflow” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 3 | c2 | DisWOT | unknown | unresolved | unresolved | 0.0 | “DisWOT” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 3 | c3 | Auto-DAS | unknown | unresolved | unresolved | 0.0 | “Auto-DAS” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 4 | c0 | FitNets | unknown | unresolved | unresolved | 0.0 | “FitNets” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 4 | c1 | AT | unknown | unresolved | unresolved | 0.0 | “AT” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 4 | c2 | SP | unknown | unresolved | unresolved | 0.0 | “SP” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 4 | c3 | RKD | unknown | unresolved | unresolved | 0.0 | “RKD” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 4 | c4 | CRD | unknown | unresolved | unresolved | 0.0 | “CRD” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 5 | c0 | Baseline | unknown | unresolved | unresolved | 0.0 | “Baseline” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 5 | c1 | Baseline+WSLD Baseline+DIST | unknown | unresolved | unresolved | 0.0 | “Baseline+WSLD Baseline+DIST” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 5 | c2 | Baseline+WSLD Baseline+DIST | unknown | unresolved | unresolved | 0.0 | “Baseline+WSLD Baseline+DIST” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 5 | c3 | Baseline+WSLD Baseline+DIST Random | unknown | unresolved | unresolved | 0.0 | “Baseline+WSLD Baseline+DIST Random” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 5 | c4 | NAS+KD Zen-NAS+KD | unknown | unresolved | unresolved | 0.0 | “NAS+KD Zen-NAS+KD” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 5 | c5 | NAS+KD Zen-NAS+KD DisWOT | unknown | unresolved | unresolved | 0.0 | “NAS+KD Zen-NAS+KD DisWOT” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 5 | c6 | Auto-DAS | unknown | unresolved | unresolved | 0.0 | “Auto-DAS” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 6 | c0 | Dis. Acc(%) | unknown | unresolved | unresolved | 0.0 | “Dis. Acc” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 9 | c2 | Method Param. | unknown | unresolved | unresolved | 0.0 | “Method Param.” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 10 | c0 | ResNet | unknown | unresolved | unresolved | 0.0 | “ResNet” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 10 | c1 | NB-101 | unknown | unresolved | unresolved | 0.0 | “NB-101” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 10 | c2 | NB-201 | unknown | unresolved | unresolved | 0.0 | “NB-201” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 10 | c3 | NB-101-KD | unknown | unresolved | unresolved | 0.0 | “NB-101-KD” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 10 | c4 | NB-201-KD | unknown | unresolved | unresolved | 0.0 | “NB-201-KD” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 10 | c5 | PiT-CIFAR-100 | unknown | unresolved | unresolved | 0.0 | “PiT-CIFAR-100” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 10 | c6 | PiT-CIFAR-100 PiT-Flowers | unknown | unresolved | unresolved | 0.0 | “PiT-CIFAR-100 PiT-Flowers” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 10 | c7 | PiT-Chaoyang | unknown | unresolved | unresolved | 0.0 | “PiT-Chaoyang” is not a known dataset or metric |
| 978-3-031-72652-1_8 | Table 4 | c0 | Input | unknown | unresolved | unresolved | 0.0 | “Input” is not a known dataset or metric |
| 978-3-031-72652-1_8 | Table 4 | c1 | Input IoU | unknown | unresolved | unresolved | 0.0 | “Input IoU” is not a known dataset or metric |
| 978-3-031-72652-1_8 | Table 4 | c3 | barrier | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 4 | c4 | bicycle | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 4 | c5 | bus | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 4 | c6 | car | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 4 | c7 | constr. veh. | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 4 | c8 | motorcycle | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 4 | c9 | pedestrian | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 4 | c10 | traffic cone | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 4 | c11 | cone trailer | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 4 | c12 | truck | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 4 | c13 | driveable | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 4 | c14 | vegetation | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 5 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_8 | Table 5 | c1 | Input IoU | unknown | unresolved | unresolved | 0.0 | “Input IoU” is not a known dataset or metric |
| 978-3-031-72652-1_8 | Table 5 | c3 | barrier | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 5 | c4 | bicycle | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 5 | c5 | bus | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 5 | c6 | car | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 5 | c7 | constr. veh. | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 5 | c8 | motorcycle | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 5 | c9 | pedestrian | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 5 | c10 | traffic cone | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 5 | c11 | cone trailer | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 5 | c12 | truck | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 5 | c13 | driveable | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 5 | c14 | vegetation | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 7 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_8 | Table 8 | c2 | barrier | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 8 | c3 | bicycle | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 8 | c4 | bus | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 8 | c5 | car | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 8 | c6 | constr. veh. | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 8 | c7 | motorcycle | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 8 | c8 | pedestrian | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 8 | c9 | traffic cone | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 8 | c10 | traffic cone trailer | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 8 | c11 | truck | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 8 | c12 | driveable | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72652-1_8 | Table 8 | c13 | vegetation | condition | not_reported | unresolved | 0.5 | one of 12 per-category columns (lower-case class names) |
| 978-3-031-72655-2_11 | Table 1 | c0 | B-1 | unknown | unresolved | unresolved | 0.0 | “B-1” is not a known dataset or metric |
| 978-3-031-72655-2_11 | Table 1 | c1 | B-4 | unknown | unresolved | unresolved | 0.0 | “B-4” is not a known dataset or metric |
| 978-3-031-72655-2_11 | Table 2 | c0 | B-1 | unknown | unresolved | unresolved | 0.0 | “B-1” is not a known dataset or metric |
| 978-3-031-72655-2_11 | Table 2 | c1 | B-4 | unknown | unresolved | unresolved | 0.0 | “B-4” is not a known dataset or metric |
| 978-3-031-72655-2_11 | Table 4 | c0 | Viewpoints | unknown | unresolved | unresolved | 0.0 | “Viewpoints” is not a known dataset or metric |
| 978-3-031-72655-2_11 | Table 4 | c3 | ROUHE-L | unknown | unresolved | unresolved | 0.0 | “ROUHE-L” is not a known dataset or metric |
| 978-3-031-72655-2_12 | Table 1 | c0 | Image | unknown | unresolved | unresolved | 0.0 | “Image” is not a known dataset or metric |
| 978-3-031-72655-2_12 | Table 1 | c3 | Epoch | unknown | unresolved | unresolved | 0.0 | “Epoch” is not a known dataset or metric |
| 978-3-031-72655-2_12 | Table 2 | c1 | Epoch | unknown | unresolved | unresolved | 0.0 | “Epoch” is not a known dataset or metric |
| 978-3-031-72655-2_12 | Table 3 | c0 | Image | unknown | unresolved | unresolved | 0.0 | “Image” is not a known dataset or metric |
| 978-3-031-72655-2_12 | Table 3 | c3 | Epoch | unknown | unresolved | unresolved | 0.0 | “Epoch” is not a known dataset or metric |
| 978-3-031-72655-2_12 | Table 4 | c1 | Epoch | unknown | unresolved | unresolved | 0.0 | “Epoch” is not a known dataset or metric |
| 978-3-031-72655-2_12 | Table 5 | c0 | Image | unknown | unresolved | unresolved | 0.0 | “Image” is not a known dataset or metric |
| 978-3-031-72655-2_12 | Table 5 | c3 | Epoch | unknown | unresolved | unresolved | 0.0 | “Epoch” is not a known dataset or metric |
| 978-3-031-72655-2_12 | Table 7 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72655-2_12 | Table 7 | c3 | Decay Rate | unknown | unresolved | unresolved | 0.0 | “Decay Rate” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 1 | c0 | Training settings / # / Kp Aux. kp | unknown | unresolved | unresolved | 0.0 | “Kp Aux. kp” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 1 | c1 | 1-shot / Text Aux. text Novel | unknown | unresolved | unresolved | 0.0 | “Text Aux. text Novel” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 2 | c0 | Cat | unknown | unresolved | unresolved | 0.0 | “Cat” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 2 | c1 | Animal / Dog | unknown | unresolved | unresolved | 0.0 | “Dog” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 2 | c2 | Cow | unknown | unresolved | unresolved | 0.0 | “Cow” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 2 | c3 | Pose / Horse | unknown | unresolved | unresolved | 0.0 | “Horse” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 2 | c4 | Dataset / Sheep | unknown | unresolved | unresolved | 0.0 | “Sheep” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 2 | c5 | Avg | unknown | unresolved | unresolved | 0.0 | “Avg” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 2 | c6 | AwA | unknown | unresolved | unresolved | 0.0 | “AwA” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 2 | c8 | NAB | unknown | unresolved | unresolved | 0.0 | “NAB” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 3 | c0 | Cat | unknown | unresolved | unresolved | 0.0 | “Cat” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 3 | c1 | Animal / Dog | unknown | unresolved | unresolved | 0.0 | “Dog” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 3 | c2 | Pose / Cow | unknown | unresolved | unresolved | 0.0 | “Cow” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 3 | c3 | Pose / Horse | unknown | unresolved | unresolved | 0.0 | “Horse” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 3 | c4 | Dataset / Sheep | unknown | unresolved | unresolved | 0.0 | “Sheep” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 3 | c5 | Avg | unknown | unresolved | unresolved | 0.0 | “Avg” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 3 | c6 | AwA | unknown | unresolved | unresolved | 0.0 | “AwA” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 3 | c8 | NAB | unknown | unresolved | unresolved | 0.0 | “NAB” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 5a | c0 | R | unknown | unresolved | unresolved | 0.0 | “R” is not a known dataset or metric |
| 978-3-031-72661-3_16 | Table 1 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_16 | Table 1 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_16 | Table 1 | c2 | ResNet-32 | unknown | unresolved | unresolved | 0.0 | “ResNet-32” is not a known dataset or metric |
| 978-3-031-72661-3_16 | Table 1 | c3 | ResNet-32 | unknown | unresolved | unresolved | 0.0 | “ResNet-32” is not a known dataset or metric |
| 978-3-031-72661-3_16 | Table 1 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_16 | Table 1 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_16 | Table 1 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_16 | Table 1 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_16 | Table 1 | c8 | ResNet-110 | unknown | unresolved | unresolved | 0.0 | “ResNet-110” is not a known dataset or metric |
| 978-3-031-72661-3_16 | Table 1 | c9 | ResNet-110 | unknown | unresolved | unresolved | 0.0 | “ResNet-110” is not a known dataset or metric |
| 978-3-031-72661-3_16 | Table 1 | c10 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_16 | Table 1 | c11 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_16 | Table 2 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_16 | Table 2 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_16 | Table 4a | c2 | Test Error | unknown | unresolved | unresolved | 0.0 | “Test Error” is not a known dataset or metric |
| 978-3-031-72661-3_16 | Table 4a | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_16 | Table 4b | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_16 | Table 4b | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_16 | Table 5a | c2 | Test Error | unknown | unresolved | unresolved | 0.0 | “Test Error” is not a known dataset or metric |
| 978-3-031-72661-3_16 | Table 5a | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_19 | Table 2 | c0 | AwA2 / Sub1 | unknown | unresolved | unresolved | 0.0 | “Sub1” is not a known dataset or metric |
| 978-3-031-72661-3_19 | Table 2 | c3 | AwA2 / Sub1 | unknown | unresolved | unresolved | 0.0 | “Sub1” is not a known dataset or metric |
| 978-3-031-72661-3_19 | Table 2 | c6 | AwA2 / Sub1 | unknown | unresolved | unresolved | 0.0 | “Sub1” is not a known dataset or metric |
| 978-3-031-72661-3_19 | Table 4 | c3 | ε | unknown | unresolved | unresolved | 0.0 | “ε” is not a known dataset or metric |
| 978-3-031-72661-3_19 | Table 4 | c4 | B | unknown | unresolved | unresolved | 0.0 | “B” is not a known dataset or metric |
| 978-3-031-72661-3_19 | Table 4 | c6 | H | unknown | unresolved | unresolved | 0.0 | “H” is not a known dataset or metric |
| 978-3-031-72661-3_19 | Table 4 | c7 | B | unknown | unresolved | unresolved | 0.0 | “B” is not a known dataset or metric |
| 978-3-031-72661-3_19 | Table 4 | c9 | H | unknown | unresolved | unresolved | 0.0 | “H” is not a known dataset or metric |
| 978-3-031-72661-3_19 | Table 3 | c0 | AwA2 / Sub1 | unknown | unresolved | unresolved | 0.0 | “Sub1” is not a known dataset or metric |
| 978-3-031-72661-3_19 | Table 3 | c3 | AwA2 / Sub1 | unknown | unresolved | unresolved | 0.0 | “Sub1” is not a known dataset or metric |
| 978-3-031-72661-3_19 | Table 3 | c6 | AwA2 / Sub1 | unknown | unresolved | unresolved | 0.0 | “Sub1” is not a known dataset or metric |
| 978-3-031-72667-5_13 | Table 1 | c1 | car | condition | not_reported | unresolved | 0.5 | one of 18 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 1 | c2 | bicy | condition | not_reported | unresolved | 0.5 | one of 18 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 1 | c3 | moto | condition | not_reported | unresolved | 0.5 | one of 18 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 1 | c4 | truc | condition | not_reported | unresolved | 0.5 | one of 18 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 1 | c5 | o.veh | condition | not_reported | unresolved | 0.5 | one of 18 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 1 | c6 | ped | condition | not_reported | unresolved | 0.5 | one of 18 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 1 | c7 | b.list | condition | not_reported | unresolved | 0.5 | one of 18 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 1 | c8 | m.list | condition | not_reported | unresolved | 0.5 | one of 18 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 1 | c9 | road | condition | not_reported | unresolved | 0.5 | one of 18 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 1 | c10 | park | condition | not_reported | unresolved | 0.5 | one of 18 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 1 | c11 | walk | condition | not_reported | unresolved | 0.5 | one of 18 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 1 | c12 | o.gro | condition | not_reported | unresolved | 0.5 | one of 18 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 1 | c13 | build | condition | not_reported | unresolved | 0.5 | one of 18 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 1 | c14 | fenc | condition | not_reported | unresolved | 0.5 | one of 18 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 1 | c15 | veg | condition | not_reported | unresolved | 0.5 | one of 18 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 1 | c16 | trun | condition | not_reported | unresolved | 0.5 | one of 18 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 1 | c18 | pole | condition | not_reported | unresolved | 0.5 | one of 18 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 1 | c19 | sign | condition | not_reported | unresolved | 0.5 | one of 18 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 2 | c1 | barr | condition | not_reported | unresolved | 0.5 | one of 15 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 2 | c2 | bicy | condition | not_reported | unresolved | 0.5 | one of 15 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 2 | c3 | bus | condition | not_reported | unresolved | 0.5 | one of 15 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 2 | c4 | car | condition | not_reported | unresolved | 0.5 | one of 15 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 2 | c5 | const | condition | not_reported | unresolved | 0.5 | one of 15 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 2 | c6 | motor | condition | not_reported | unresolved | 0.5 | one of 15 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 2 | c7 | ped | condition | not_reported | unresolved | 0.5 | one of 15 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 2 | c8 | cone | condition | not_reported | unresolved | 0.5 | one of 15 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 2 | c9 | trail | condition | not_reported | unresolved | 0.5 | one of 15 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 2 | c10 | truck | condition | not_reported | unresolved | 0.5 | one of 15 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 2 | c11 | driv | condition | not_reported | unresolved | 0.5 | one of 15 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 2 | c12 | other | condition | not_reported | unresolved | 0.5 | one of 15 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 2 | c13 | walk | condition | not_reported | unresolved | 0.5 | one of 15 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 2 | c15 | made | condition | not_reported | unresolved | 0.5 | one of 15 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 2 | c16 | veg | condition | not_reported | unresolved | 0.5 | one of 15 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 3 | c5 | ∆ | unknown | unresolved | unresolved | 0.0 | “∆” is not a known dataset or metric |
| 978-3-031-72667-5_13 | Table 4 | c1 | truck | condition | not_reported | unresolved | 0.5 | one of 7 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 4 | c2 | o.veh | condition | not_reported | unresolved | 0.5 | one of 7 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 4 | c3 | park | condition | not_reported | unresolved | 0.5 | one of 7 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 4 | c4 | walk | condition | not_reported | unresolved | 0.5 | one of 7 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 4 | c5 | o.gro | condition | not_reported | unresolved | 0.5 | one of 7 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 4 | c6 | build | condition | not_reported | unresolved | 0.5 | one of 7 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 4 | c7 | fence | condition | not_reported | unresolved | 0.5 | one of 7 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 5 | c1 | % | unknown | unresolved | unresolved | 0.0 | “%” is not a known dataset or metric |
| 978-3-031-72667-5_13 | Table 5 | c2 | car | condition | not_reported | unresolved | 0.5 | one of 4 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 5 | c3 | ped | condition | not_reported | unresolved | 0.5 | one of 4 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 5 | c4 | o.gro | condition | not_reported | unresolved | 0.5 | one of 4 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 5 | c5 | pole | condition | not_reported | unresolved | 0.5 | one of 4 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 6 | c0 | k near k | condition | not_reported | unresolved | 0.5 | one of 6 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 6 | c1 | PDD / k mid | condition | not_reported | unresolved | 0.5 | one of 6 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 6 | c2 | PDD / k far | condition | not_reported | unresolved | 0.5 | one of 6 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 6 | c4 | k | unknown | unresolved | unresolved | 0.0 | “k” is not a known dataset or metric |
| 978-3-031-72667-5_13 | Table 6 | c5 | k near k | condition | not_reported | unresolved | 0.5 | one of 6 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 6 | c6 | RAPiD / k mid | condition | not_reported | unresolved | 0.5 | one of 6 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 6 | c7 | RAPiD / k far | condition | not_reported | unresolved | 0.5 | one of 6 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 6 | c9 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72667-5_13 | Table 7 | c1 | % | unknown | unresolved | unresolved | 0.0 | “%” is not a known dataset or metric |
| 978-3-031-72667-5_13 | Table 7 | c2 | car | condition | not_reported | unresolved | 0.5 | one of 4 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 7 | c3 | ped | condition | not_reported | unresolved | 0.5 | one of 4 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 7 | c4 | o.gro | condition | not_reported | unresolved | 0.5 | one of 4 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 7 | c5 | pole | condition | not_reported | unresolved | 0.5 | one of 4 per-category columns (lower-case class names) |
| 978-3-031-72670-5_8 | Table 1 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 1 | c2 | Model ExpRate | unknown | unresolved | unresolved | 0.0 | “Model ExpRate” is not a known dataset or metric |
| 978-3-031-72670-5_8 | Table 1 | c3 | ↑ | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 1 | c4 | ≤ 1 | unknown | unresolved | unresolved | 0.0 | “≤ 1” is not a known dataset or metric |
| 978-3-031-72670-5_8 | Table 2 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 2 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 2 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 2 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 2 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 3 | c0 | ExpRate | unknown | unresolved | unresolved | 0.0 | “ExpRate” is not a known dataset or metric |
| 978-3-031-72670-5_8 | Table 4 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 4 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 4 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 4 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 4 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 4 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 4 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 4 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 4 | c8 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 4 | c9 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 4 | c10 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 4 | c11 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 5 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 5 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 5 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 5 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 5 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 5 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 5 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 5 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 5 | c8 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 5 | c9 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 5 | c10 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 5 | c11 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 6 | c0 | DWAP | unknown | unresolved | unresolved | 0.0 | “DWAP” is not a known dataset or metric |
| 978-3-031-72670-5_8 | Table 6 | c1 | DWAP+RobustScanner | unknown | unresolved | unresolved | 0.0 | “DWAP+RobustScanner” is not a known dataset or metric |
| 978-3-031-72670-5_8 | Table 6 | c2 | DWAP+PF | training_configuration | not_reported | unresolved | 0.6 | header is a combination of short names (training configuration) |
| 978-3-031-72670-5_8 | Table 6 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 6 | c4 | Model RLFN | unknown | unresolved | unresolved | 0.0 | “Model RLFN” is not a known dataset or metric |
| 978-3-031-72670-5_8 | Table 6 | c5 | PosFormer | unknown | unresolved | unresolved | 0.0 | “PosFormer” is not a known dataset or metric |
| 978-3-031-72670-5_8 | Table 6 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72983-6_8 | Table 2 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72983-6_8 | Table 3 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72983-6_8 | Table 5 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72983-6_8 | Table 5 | c3 | IOR | unknown | unresolved | unresolved | 0.0 | “IOR” is not a known dataset or metric |
| 978-3-031-73113-6_11 | Table 2 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73113-6_11 | Table 2 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73113-6_11 | Table 2 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73113-6_11 | Table 2 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73113-6_11 | Table 2 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73113-6_11 | Table 2 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73113-6_11 | Table 3 | c0 | Accuracy of Evaluators / Models/Human Responses | unknown | unresolved | unresolved | 0.0 | “Models/Human Responses” is not a known dataset or metric |
| 978-3-031-73113-6_11 | Table 3 | c1 | GPT-4V Responses | unknown | unresolved | unresolved | 0.0 | “GPT-4V Responses” is not a known dataset or metric |
| 978-3-031-73113-6_11 | Table 6 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73229-4_20 | Table 1 | c0 | Baseline | unknown | unresolved | unresolved | 0.0 | “Baseline” is not a known dataset or metric |
| 978-3-031-73229-4_20 | Table 1 | c1 | Baseline+SBAM | unknown | unresolved | unresolved | 0.0 | “Baseline+SBAM” is not a known dataset or metric |
| 978-3-031-73235-5_25 | Table 1 | c0 | In-Domain / IN1K | unknown | unresolved | unresolved | 0.0 | “IN1K” is not a known dataset or metric |
| 978-3-031-73235-5_25 | Table 1 | c1 | In-Domain / K400 | unknown | unresolved | unresolved | 0.0 | “K400” is not a known dataset or metric |
| 978-3-031-73235-5_25 | Table 1 | c3 | Out-of-Domain / SSv2 | unknown | unresolved | unresolved | 0.0 | “SSv2” is not a known dataset or metric |
| 978-3-031-73235-5_25 | Table 2 | c0 | Food | unknown | unresolved | unresolved | 0.0 | “Food” is not a known dataset or metric |
| 978-3-031-73235-5_25 | Table 2 | c3 | Birdsnap | unknown | unresolved | unresolved | 0.0 | “Birdsnap” is not a known dataset or metric |
| 978-3-031-73235-5_25 | Table 2 | c4 | SUN397 | unknown | unresolved | unresolved | 0.0 | “SUN397” is not a known dataset or metric |
| 978-3-031-73235-5_25 | Table 3 | c0 | separation | unknown | unresolved | unresolved | 0.0 | “separation” is not a known dataset or metric |
| 978-3-031-73235-5_25 | Table 3 | c3 | Pooling type Top-1 | unknown | unresolved | unresolved | 0.0 | “Pooling type Top-1” is not a known dataset or metric |
| 978-3-031-73235-5_25 | Table 3 | c5 | Spatial ImageNet-1K / Augm . Augm. Top-1 | unknown | unresolved | unresolved | 0.0 | “Augm . Augm. Top-1” is not a known dataset or metric |
| 978-3-031-73242-3_18 | Table 1 | c0 | Images | unknown | unresolved | unresolved | 0.0 | “Images” is not a known dataset or metric |
| 978-3-031-73242-3_18 | Table 1 | c1 | Scanpaths | unknown | unresolved | unresolved | 0.0 | “Scanpaths” is not a known dataset or metric |
| 978-3-031-73242-3_18 | Table 1 | c2 | Length of Scanpath | unknown | unresolved | unresolved | 0.0 | “Length of Scanpath” is not a known dataset or metric |
| 978-3-031-73242-3_18 | Table 1 | c3 | Words per Fixation | unknown | unresolved | unresolved | 0.0 | “Words per Fixation” is not a known dataset or metric |
| 978-3-031-73242-3_18 | Table 1 | c4 | Words per Scanpath | unknown | unresolved | unresolved | 0.0 | “Words per Scanpath” is not a known dataset or metric |
| 978-3-031-73242-3_18 | Table 4 | c0 | B-4 | unknown | unresolved | unresolved | 0.0 | “B-4” is not a known dataset or metric |
| 978-3-031-73242-3_18 | Table 4 | c1 | M | unknown | unresolved | unresolved | 0.0 | “M” is not a known dataset or metric |
| 978-3-031-73242-3_18 | Table 4 | c2 | R | unknown | unresolved | unresolved | 0.0 | “R” is not a known dataset or metric |
| 978-3-031-73242-3_18 | Table 4 | c3 | C-R | unknown | unresolved | unresolved | 0.0 | “C-R” is not a known dataset or metric |
| 978-3-031-73242-3_18 | Table 4 | c4 | Voc. | unknown | unresolved | unresolved | 0.0 | “Voc.” is not a known dataset or metric |
| 978-3-031-73242-3_18 | Table 4 | c5 | Len. | unknown | unresolved | unresolved | 0.0 | “Len.” is not a known dataset or metric |
| 978-3-031-73242-3_18 | Table 4 | c6 | UnP% | unknown | unresolved | unresolved | 0.0 | “UnP%” is not a known dataset or metric |
| 978-3-031-73242-3_9 | Table 3 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73242-3_9 | Table 3 | c1 | Spatial | unknown | unresolved | unresolved | 0.0 | “Spatial” is not a known dataset or metric |
| 978-3-031-73242-3_9 | Table 3 | c2 | Functional | unknown | unresolved | unresolved | 0.0 | “Functional” is not a known dataset or metric |
| 978-3-031-73242-3_9 | Table 3 | c3 | Logical | unknown | unresolved | unresolved | 0.0 | “Logical” is not a known dataset or metric |
| 978-3-031-73242-3_9 | Table 3 | c4 | Emotional | unknown | unresolved | unresolved | 0.0 | “Emotional” is not a known dataset or metric |
| 978-3-031-73242-3_9 | Table 3 | c5 | Safety | unknown | unresolved | unresolved | 0.0 | “Safety” is not a known dataset or metric |
| 978-3-031-73242-3_9 | Table 3 | c6 | Overall | unknown | unresolved | unresolved | 0.0 | “Overall” is not a known dataset or metric |
| 978-3-031-73247-8_26 | Table 1 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 1 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 1 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 1 | c5 | #Datapoints | unknown | unresolved | unresolved | 0.0 | “#Datapoints” is not a known dataset or metric |
| 978-3-031-73247-8_26 | Table 1 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 1 | c10 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 2 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 2 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 2 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 2 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 3 | c0 | CFG | unknown | unresolved | unresolved | 0.0 | “CFG” is not a known dataset or metric |
| 978-3-031-73247-8_26 | Table 3 | c1 | Method | unknown | unresolved | unresolved | 0.0 | “Method” is not a known dataset or metric |
| 978-3-031-73247-8_26 | Table 3 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 4 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 4 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 4 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 4 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 5 | c1 | Inference | unknown | unresolved | unresolved | 0.0 | “Inference” is not a known dataset or metric |
| 978-3-031-73247-8_26 | Table 5 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73254-6_10 | Table 1 | c4 | Extra Sensors SR | unknown | unresolved | unresolved | 0.0 | “Extra Sensors SR” is not a known dataset or metric |
| 978-3-031-73254-6_10 | Table 1 | c5 | SPL | unknown | unresolved | unresolved | 0.0 | “SPL” is not a known dataset or metric |
| 978-3-031-73254-6_10 | Table 2 | c3 | Extra Sensors SR | unknown | unresolved | unresolved | 0.0 | “Extra Sensors SR” is not a known dataset or metric |
| 978-3-031-73254-6_10 | Table 2 | c4 | SPL | unknown | unresolved | unresolved | 0.0 | “SPL” is not a known dataset or metric |
| 978-3-031-73254-6_10 | Table 3 | c2 | Pre-training Data SR | unknown | unresolved | unresolved | 0.0 | “Pre-training Data SR” is not a known dataset or metric |
| 978-3-031-73254-6_10 | Table 3 | c3 | SPL | unknown | unresolved | unresolved | 0.0 | “SPL” is not a known dataset or metric |
| 978-3-031-73254-6_10 | Table 5 | c2 | #Supp. Vec. | unknown | unresolved | unresolved | 0.0 | “#Supp. Vec.” is not a known dataset or metric |
| 978-3-031-73254-6_10 | Table 5 | c3 | Vec. SR | unknown | unresolved | unresolved | 0.0 | “Vec. SR” is not a known dataset or metric |
| 978-3-031-73254-6_10 | Table 5 | c4 | SPL | unknown | unresolved | unresolved | 0.0 | “SPL” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 1 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73337-6_9 | Table 1 | c1 | Validation | unknown | unresolved | unresolved | 0.0 | “Validation” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 1 | c2 | Test | unknown | unresolved | unresolved | 0.0 | “Test” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 1 | c3 | Similarity | unknown | unresolved | unresolved | 0.0 | “Similarity” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 1 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73337-6_9 | Table 1 | c5 | Counting | unknown | unresolved | unresolved | 0.0 | “Counting” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 1 | c6 | Depth | unknown | unresolved | unresolved | 0.0 | “Depth” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 1 | c7 | Jigsaw | unknown | unresolved | unresolved | 0.0 | “Jigsaw” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 1 | c8 | Art | unknown | unresolved | unresolved | 0.0 | “Art” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 1 | c9 | Fun.Corr. | unknown | unresolved | unresolved | 0.0 | “Fun.Corr.” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 2 | c0 | Vis.Corr. | unknown | unresolved | unresolved | 0.0 | “Vis.Corr.” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 2 | c1 | Depth | unknown | unresolved | unresolved | 0.0 | “Depth” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 2 | c2 | Multi-view | unknown | unresolved | unresolved | 0.0 | “Multi-view” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 2 | c3 | Sem.Corr. | unknown | unresolved | unresolved | 0.0 | “Sem.Corr.” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 2 | c4 | Forensic | unknown | unresolved | unresolved | 0.0 | “Forensic” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 2 | c5 | Reflect. | unknown | unresolved | unresolved | 0.0 | “Reflect.” is not a known dataset or metric |
| 978-3-031-73650-6_14 | Table 1 | c0 | ε Training Method | unknown | unresolved | unresolved | 0.0 | “ε Training Method” is not a known dataset or metric |
| 978-3-031-73650-6_14 | Table 1 | c1 | Source Std [%] | unknown | unresolved | unresolved | 0.0 | “Source Std” is not a known dataset or metric |
| 978-3-031-73650-6_14 | Table 2 | c0 | ε Training Method | unknown | unresolved | unresolved | 0.0 | “ε Training Method” is not a known dataset or metric |
| 978-3-031-73650-6_14 | Table 2 | c1 | Source Std [%] | unknown | unresolved | unresolved | 0.0 | “Source Std” is not a known dataset or metric |
| 978-3-031-73650-6_14 | Table 3 | c0 | Std [%] | unknown | unresolved | unresolved | 0.0 | “Std” is not a known dataset or metric |
| 978-3-031-73650-6_14 | Table 3 | c1 | UCert [%] | unknown | unresolved | unresolved | 0.0 | “UCert” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 1 | c2 | MParams | unknown | unresolved | unresolved | 0.0 | “MParams” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 1 | c3 | P8 EdgeTPU | unknown | unresolved | unresolved | 0.0 | “P8 EdgeTPU” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 2 | c0 | model | unknown | unresolved | unresolved | 0.0 | “model” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 2 | c2 | MACs / (G) | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 2 | c3 | Params / (M) | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 2 | c4 | EdgeTPU / Pixel 7 | unknown | unresolved | unresolved | 0.0 | “Pixel 7” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 2 | c5 | EdgeTPU / Pixel 8 | unknown | unresolved | unresolved | 0.0 | “Pixel 8” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 4 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 4 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 4 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 4 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 4 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 4 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 4 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 4 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 5 | c2 | (Val/Train) | unknown | unresolved | unresolved | 0.0 | “(Val/Train)” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 5 | c5 | Pixel 4 GPU | unknown | unresolved | unresolved | 0.0 | “Pixel 4 GPU” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 5 | c6 | Pixel 6 CPU | unknown | unresolved | unresolved | 0.0 | “Pixel 6 CPU” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 6 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 6 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 6 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 6 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 6 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 6 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 6 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 6 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 6 | c9 | (ms) | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 6 | c10 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 6 | c11 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 6 | c12 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 6 | c13 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 6 | c14 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 7 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 7 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 7 | c2 | COCO / Val AP | unknown | unresolved | unresolved | 0.0 | “Val AP” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 7 | c3 | MACs / (G) | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 8 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 8 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 8 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 8 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 8 | c4 | Data source | unknown | unresolved | unresolved | 0.0 | “Data source” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 8 | c9 | (Val/Train) | unknown | unresolved | unresolved | 0.0 | “(Val/Train)” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 8 | c11 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 9 | c0 | IN-1k Only / Only | unknown | unresolved | unresolved | 0.0 | “Only” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 9 | c3 | Our / IN-1k | unknown | unresolved | unresolved | 0.0 | “IN-1k” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 9 | c4 | Gain / / | unknown | unresolved | unresolved | 0.0 | “/” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 9 | c5 | Over / SOTA | unknown | unresolved | unresolved | 0.0 | “SOTA” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 3 | c2 | applied at / CPU (ms) | unknown | unresolved | unresolved | 0.0 | “CPU” is not a known dataset or metric |

## Tiêu đề nhiều tầng (471)

| bài | bảng | cột | tiêu đề | vai trò | dataset | metric | tin cậy | lý do |
|---|---|---|---|---|---|---|---|---|
| 978-3-031-26390-3_40 | Table 1 | c0 | can not reach the merchant. / I some bread with a shelf life of a week, and it has been | unknown | unresolved | unresolved | 0.0 | “I some bread with a shelf life of a week, and it has been” is not a known dataset or metric |
| 978-3-031-26390-3_40 | Table 5 | c0 | node Acc(JD) / 61.20(-5.3%) / 65.60(-0.9%) / 61.40(-5.1%) | unknown | unresolved | unresolved | 0.0 | “61.40(-5.1%)” is not a known dataset or metric |
| 978-3-031-26390-3_40 | Table 5 | c1 | Acc(DailyDialog) / 70.26(-3.44%) / 71.60(-2.1%) / 73.60(-0.1%) | unknown | unresolved | unresolved | 0.0 | “73.60(-0.1%)” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 3 | c0 | The / The / ica / was | unknown | unresolved | unresolved | 0.0 | “was” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 3 | c1 | Incon- Coarse Incon- Fine-grained / sistency sistent Entity Inconsistent / Type Type Entity Type / is a reboot of the King Negation enter-tainment brand / franchise and serves as the / film in Legendary’s Mon- / . / stars Danny Glover, Set Based name musician / Hackman, Anjel- / Huston, Bill Murray, / Paltrow, Ben / Luke Wilson, and / Wilson . / began her career as a Simple time age / fashion model when she / three, and was later fea- / the soap opera Another / for a year when she was | unknown | unresolved | unresolved | 0.0 | “for a year when she was” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 5 | c0 | Structure- / ignorant | condition | not_reported | unresolved | 0.5 | one of 6 per-category columns (lower-case class names) |
| 978-3-031-43418-1_25 | Table 5 | c1 | Exact Match / Two- / step | condition | not_reported | unresolved | 0.5 | one of 6 per-category columns (lower-case class names) |
| 978-3-031-43418-1_25 | Table 5 | c2 | Match / Oracle- / structure | condition | not_reported | unresolved | 0.5 | one of 6 per-category columns (lower-case class names) |
| 978-3-031-43418-1_25 | Table 5 | c3 | Structure- / ignorant | condition | not_reported | unresolved | 0.5 | one of 6 per-category columns (lower-case class names) |
| 978-3-031-43418-1_25 | Table 5 | c4 | IoU / Two- / step | condition | not_reported | unresolved | 0.5 | one of 6 per-category columns (lower-case class names) |
| 978-3-031-43418-1_25 | Table 5 | c5 | Oracle- / structure | condition | not_reported | unresolved | 0.5 | one of 6 per-category columns (lower-case class names) |
| 978-3-031-43418-1_25 | Table 6 | c1 | Exact / Relation | unknown | unresolved | unresolved | 0.0 | “Relation” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 6 | c2 | Exact Match / Target | metric | not_reported | Target | 0.7 | “Target” repeats under 2 different parent headers |
| 978-3-031-43418-1_25 | Table 6 | c6 | IoU / Target | metric | not_reported | Target | 0.7 | “Target” repeats under 2 different parent headers |
| 978-3-031-43418-1_25 | Table 8 | c0 | Accuracy / Individual | metric | not_reported | Individual | 0.7 | “Individual” repeats under 2 different parent headers |
| 978-3-031-43418-1_25 | Table 8 | c1 | Accuracy / Multi-task | metric | not_reported | Multi-task | 0.7 | “Multi-task” repeats under 2 different parent headers |
| 978-3-031-43418-1_25 | Table 8 | c2 | Weighted / Individual | metric | not_reported | Individual | 0.7 | “Individual” repeats under 2 different parent headers |
| 978-3-031-43418-1_25 | Table 8 | c3 | Weighted F1 / Multi-task | metric | not_reported | Multi-task | 0.7 | “Multi-task” repeats under 2 different parent headers |
| 978-3-031-43418-1_25 | Table 10 | c0 | Accuracy / Individual | metric | not_reported | Individual | 0.7 | “Individual” repeats under 2 different parent headers |
| 978-3-031-43418-1_25 | Table 10 | c1 | Accuracy / Individual Embedding | metric | not_reported | Individual Embedding | 0.7 | “Individual Embedding” repeats under 2 different parent headers |
| 978-3-031-43418-1_25 | Table 10 | c2 | Weighted F1 / Individual | metric | not_reported | Individual | 0.7 | “Individual” repeats under 2 different parent headers |
| 978-3-031-43418-1_25 | Table 10 | c3 | Weighted F1 / Individual Embedding | metric | not_reported | Individual Embedding | 0.7 | “Individual Embedding” repeats under 2 different parent headers |
| 978-3-031-43418-1_25 | Table 11 | c1 | Predicted / Negation | unknown | unresolved | unresolved | 0.0 | “Negation” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 11 | c2 | Predicted / Set Based | unknown | unresolved | unresolved | 0.0 | “Set Based” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 12 | c1 | Predicted / Negation | unknown | unresolved | unresolved | 0.0 | “Negation” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 12 | c2 | Predicted / Set Based | unknown | unresolved | unresolved | 0.0 | “Set Based” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 3 | c10 | ALL / C-R | metric | not_reported | C-R | 0.7 | “C-R” repeats under 2 different parent headers |
| 978-3-031-43418-1_4 | Table 3 | c11 | ALL / C-F1 | metric | not_reported | F1 | 0.9 | header names the metric F1 |
| 978-3-031-43418-1_4 | Table 3 | c12 | ALL / O-P | metric | not_reported | O-P | 0.7 | “O-P” repeats under 2 different parent headers |
| 978-3-031-43418-1_4 | Table 3 | c13 | ALL / O-R | metric | not_reported | O-R | 0.7 | “O-R” repeats under 2 different parent headers |
| 978-3-031-43418-1_4 | Table 3 | c14 | ALL / O-F1 | metric | not_reported | F1 | 0.9 | header names the metric F1 |
| 978-3-031-43418-1_4 | Table 3 | c15 | top-3 / C-P | unknown | unresolved | unresolved | 0.0 | “C-P” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 3 | c16 | top-3 / C-R | metric | not_reported | C-R | 0.7 | “C-R” repeats under 2 different parent headers |
| 978-3-031-43418-1_4 | Table 3 | c17 | top-3 / C-F1 | metric | not_reported | F1 | 0.9 | header names the metric F1 |
| 978-3-031-43418-1_4 | Table 3 | c20 | top-3 / O-P | metric | not_reported | O-P | 0.7 | “O-P” repeats under 2 different parent headers |
| 978-3-031-43418-1_4 | Table 3 | c21 | top-3 / O-R | metric | not_reported | O-R | 0.7 | “O-R” repeats under 2 different parent headers |
| 978-3-031-43418-1_4 | Table 5 | c5 | ALL / C-F1 | metric | not_reported | F1 | 0.9 | header names the metric F1 |
| 978-3-031-43418-1_4 | Table 5 | c7 | Top-3 / C-F1 | metric | not_reported | F1 | 0.9 | header names the metric F1 |
| 978-3-031-43418-1_4 | Table 4 | c0 | ALL / mAP | metric | not_reported | mAP | 0.9 | header names the metric mAP |
| 978-3-031-43418-1_4 | Table 4 | c1 | ALL / C-F1 | metric | not_reported | F1 | 0.9 | header names the metric F1 |
| 978-3-031-43418-1_4 | Table 4 | c2 | ALL / O-F1 | metric | not_reported | F1 | 0.9 | header names the metric F1 |
| 978-3-031-43418-1_4 | Table 4 | c3 | Top-3 / C-F1 | metric | not_reported | F1 | 0.9 | header names the metric F1 |
| 978-3-031-43418-1_4 | Table 4 | c4 | Top-3 / O-F1 | metric | not_reported | F1 | 0.9 | header names the metric F1 |
| 978-3-031-43418-1_4 | Table 6 | c0 | dataset. / mAP | metric | not_reported | mAP | 0.9 | header names the metric mAP |
| 978-3-031-43418-1_4 | Table 6 | c1 | ALL / C-F1 | metric | not_reported | F1 | 0.9 | header names the metric F1 |
| 978-3-031-43418-1_4 | Table 6 | c2 | ALL / O-F1 | metric | not_reported | F1 | 0.9 | header names the metric F1 |
| 978-3-031-43418-1_4 | Table 6 | c3 | Top-3 / C-F1 | metric | not_reported | F1 | 0.9 | header names the metric F1 |
| 978-3-031-43418-1_4 | Table 6 | c4 | Top-3 / O-F1 | metric | not_reported | F1 | 0.9 | header names the metric F1 |
| 978-3-031-43427-3_23 | Table 2 | c0 | Values / (L1=0.01, | unknown | unresolved | unresolved | 0.0 | “(L1=0.01” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 2 | c7 | Selected / M | unknown | unresolved | unresolved | 0.0 | “M” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 2 | c9 | Selected / Z | unknown | unresolved | unresolved | 0.0 | “Z” is not a known dataset or metric |
| 978-3-031-70352-2_16 | Table 3 | c5 | Transductive / Dice ↑ | metric | not_reported | Dice | 0.9 | header names the metric Dice |
| 978-3-031-70352-2_16 | Table 3 | c6 | Transductive / Jaccard ↑ | metric | not_reported | Jaccard | 0.9 | header names the metric Jaccard |
| 978-3-031-70352-2_16 | Table 3 | c7 | Inductive / Dice ↑ | metric | not_reported | Dice | 0.9 | header names the metric Dice |
| 978-3-031-70352-2_16 | Table 3 | c8 | Inductive / Jaccard ↑ | metric | not_reported | Jaccard | 0.9 | header names the metric Jaccard |
| 978-3-031-70352-2_23 | Table 3 | c0 | Setting / MNIST(MLP) | unknown | unresolved | unresolved | 0.0 | “MNIST(MLP)” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 1 | c3 | Clean / Acc. | metric | unresolved | Acc. | 0.9 | header names the metric Acc. |
| 978-3-031-70362-1_20 | Table 1 | c4 | IN-C / Acc. | metric | unresolved | Acc. | 0.9 | header names the metric Acc. |
| 978-3-031-70362-1_20 | Table 1 | c5 | Robust / Black | unknown | unresolved | unresolved | 0.0 | “Black” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 1 | c6 | accuracy under / Bernoulli | unknown | unresolved | unresolved | 0.0 | “Bernoulli” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 1 | c7 | under patch / Sparse-RS | unknown | unresolved | unresolved | 0.0 | “Sparse-RS” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 1 | c8 | occlusion / IN-Patch | unknown | unresolved | unresolved | 0.0 | “IN-Patch” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 2 | c2 | Clean / Acc. | metric | not_reported | Acc. | 0.9 | header names the metric Acc. |
| 978-3-031-70362-1_20 | Table 2 | c3 | IN-C / Acc. | metric | not_reported | Acc. | 0.9 | header names the metric Acc. |
| 978-3-031-70362-1_20 | Table 2 | c4 | Robust / Black | unknown | unresolved | unresolved | 0.0 | “Black” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 2 | c5 | accuracy under / Bernoulli | unknown | unresolved | unresolved | 0.0 | “Bernoulli” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 2 | c6 | under patch / Sparse-RS | unknown | unresolved | unresolved | 0.0 | “Sparse-RS” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 2 | c7 | occlusion / IN-Patch | unknown | unresolved | unresolved | 0.0 | “IN-Patch” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 3 | c4 | Clean / Acc. | metric | not_reported | Acc. | 0.9 | header names the metric Acc. |
| 978-3-031-70362-1_20 | Table 3 | c5 | IN-C / Acc. | metric | not_reported | Acc. | 0.9 | header names the metric Acc. |
| 978-3-031-70362-1_20 | Table 3 | c6 | Robust / Black | unknown | unresolved | unresolved | 0.0 | “Black” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 3 | c7 | accuracy under / Bernoulli | unknown | unresolved | unresolved | 0.0 | “Bernoulli” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 3 | c8 | under patch / Sparse-RS | unknown | unresolved | unresolved | 0.0 | “Sparse-RS” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 3 | c9 | occlusion / IN-Patch | unknown | unresolved | unresolved | 0.0 | “IN-Patch” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 4 | c3 | Clean / Acc. | metric | not_reported | Acc. | 0.9 | header names the metric Acc. |
| 978-3-031-70362-1_20 | Table 4 | c5 | IN-C / Acc. | metric | not_reported | Acc. | 0.9 | header names the metric Acc. |
| 978-3-031-70362-1_20 | Table 4 | c7 | Robust / Sparse-RS | unknown | unresolved | unresolved | 0.0 | “Sparse-RS” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 4 | c9 | under / IN-Patch | unknown | unresolved | unresolved | 0.0 | “IN-Patch” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 5 | c1 | Data augmentation / during compression | unknown | unresolved | unresolved | 0.0 | “during compression” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 5 | c2 | Data augmentation / during compression | unknown | unresolved | unresolved | 0.0 | “during compression” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 5 | c3 | Clean / Acc. | metric | not_reported | Acc. | 0.9 | header names the metric Acc. |
| 978-3-031-70362-1_20 | Table 5 | c5 | IN-C / Acc. | metric | not_reported | Acc. | 0.9 | header names the metric Acc. |
| 978-3-031-70362-1_20 | Table 5 | c7 | Robust / Sparse-RS | unknown | unresolved | unresolved | 0.0 | “Sparse-RS” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 5 | c9 | under / IN-Patch | unknown | unresolved | unresolved | 0.0 | “IN-Patch” is not a known dataset or metric |
| 978-3-031-70381-2_19 | Table 1 | c0 | Dimension or / Parameter | metric | not_reported | Parameter | 0.8 | cost / efficiency measure (parameters, FLOPs, time, memory) |
| 978-3-031-70381-2_19 | Table 2 | c1 | Motor / GD | metric | not_reported | GD | 0.7 | “GD” repeats under 2 different parent headers |
| 978-3-031-70381-2_19 | Table 2 | c2 | Case / GD+ | unknown | unresolved | unresolved | 0.0 | “GD+” is not a known dataset or metric |
| 978-3-031-70381-2_19 | Table 2 | c5 | U-Bend / GD | metric | not_reported | GD | 0.7 | “GD” repeats under 2 different parent headers |
| 978-3-031-70381-2_19 | Table 2 | c6 | Case / GD+ | unknown | unresolved | unresolved | 0.0 | “GD+” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 5 | c3 | Holdout / Sens | unknown | unresolved | unresolved | 0.0 | “Sens” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 5 | c4 | Set / Spec | unknown | unresolved | unresolved | 0.0 | “Spec” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 5 | c7 | Validation / F1-Score | metric | not_reported | F1-Score | 0.9 | header names the metric F1-Score |
| 978-3-031-72624-8_3 | Table 2a | c0 | Mask-RCNN Object Detection and / Params FLOPs | metric | COCO | Params FLOPs | 0.8 | cost / efficiency measure (parameters, FLOPs, time, memory) |
| 978-3-031-72624-8_3 | Table 2a | c1 | Instance / Schedule AP b | unknown | unresolved | unresolved | 0.0 | “Schedule AP b” is not a known dataset or metric |
| 978-3-031-72624-8_3 | Table 2a | c3 | Segmentation / AP 75 b | metric | COCO | AP 75 b | 0.75 | header starts with the metric AP |
| 978-3-031-72624-8_3 | Table 2b | c0 | Mask-RCNN / Params FLOPs | metric | COCO | Params FLOPs | 0.8 | cost / efficiency measure (parameters, FLOPs, time, memory) |
| 978-3-031-72624-8_3 | Table 2b | c1 | Object Detection and / Schedule AP b | unknown | unresolved | unresolved | 0.0 | “Schedule AP b” is not a known dataset or metric |
| 978-3-031-72624-8_3 | Table 2b | c2 | Instance / AP 50 b | metric | COCO | AP 50 b | 0.75 | header starts with the metric AP |
| 978-3-031-72624-8_3 | Table 2b | c4 | Segmentation / AP m | metric | COCO | AP | 0.9 | header names the metric AP |
| 978-3-031-72624-8_3 | Table 2c | c1 | Decoder-Based / Epoch | unknown | unresolved | unresolved | 0.0 | “Epoch” is not a known dataset or metric |
| 978-3-031-72624-8_3 | Table 2c | c2 | Object / AP b | metric | COCO | AP | 0.9 | header names the metric AP |
| 978-3-031-72624-8_3 | Table 2c | c3 | Detection / AP 50 b | metric | COCO | AP 50 b | 0.75 | header starts with the metric AP |
| 978-3-031-72624-8_3 | Table 3a | c0 | (a) UpperNet Semantic / Params | metric | ADE20K | Params | 0.8 | cost / efficiency measure (parameters, FLOPs, time, memory) |
| 978-3-031-72624-8_3 | Table 3a | c1 | Segmentation / FLOPs mIoU | metric | ADE20K | mIoU | 0.9 | header names the metric mIoU |
| 978-3-031-72624-8_3 | Table 3a | c2 | Segmentation / mIoU (MS) | metric | ADE20K | mIoU | 0.9 | header names the metric mIoU |
| 978-3-031-72624-8_3 | Table 3b | c0 | Semantic / Iterations | unknown | unresolved | unresolved | 0.0 | “Iterations” is not a known dataset or metric |
| 978-3-031-72624-8_3 | Table 3b | c1 | Segmentation / mIoU | metric | ADE20K | mIoU | 0.9 | header names the metric mIoU |
| 978-3-031-72630-9_7 | Table 1 | c0 | MIT-States / S | metric | not_reported | S | 0.7 | “S” repeats under 3 different parent headers |
| 978-3-031-72630-9_7 | Table 1 | c1 | MIT-States / U | metric | not_reported | U | 0.7 | “U” repeats under 3 different parent headers |
| 978-3-031-72630-9_7 | Table 1 | c2 | MIT-States / H | metric | not_reported | H | 0.7 | “H” repeats under 3 different parent headers |
| 978-3-031-72630-9_7 | Table 1 | c3 | MIT-States / AUC | metric | not_reported | AUC | 0.9 | header names the metric AUC |
| 978-3-031-72630-9_7 | Table 1 | c4 | UT-Zappos / S | metric | not_reported | S | 0.7 | “S” repeats under 3 different parent headers |
| 978-3-031-72630-9_7 | Table 1 | c5 | UT-Zappos / U | metric | not_reported | U | 0.7 | “U” repeats under 3 different parent headers |
| 978-3-031-72630-9_7 | Table 1 | c6 | UT-Zappos / H | metric | not_reported | H | 0.7 | “H” repeats under 3 different parent headers |
| 978-3-031-72630-9_7 | Table 1 | c7 | UT-Zappos / AUC | metric | not_reported | AUC | 0.9 | header names the metric AUC |
| 978-3-031-72630-9_7 | Table 1 | c8 | C-GQA / S | metric | not_reported | S | 0.7 | “S” repeats under 3 different parent headers |
| 978-3-031-72630-9_7 | Table 1 | c9 | C-GQA / U | metric | not_reported | U | 0.7 | “U” repeats under 3 different parent headers |
| 978-3-031-72630-9_7 | Table 1 | c10 | C-GQA / H | metric | not_reported | H | 0.7 | “H” repeats under 3 different parent headers |
| 978-3-031-72630-9_7 | Table 1 | c11 | C-GQA / AUC | metric | not_reported | AUC | 0.9 | header names the metric AUC |
| 978-3-031-72633-0_12 | Table 1 | c0 | # / (source) / 24 / 60 / 91 | unknown | unresolved | unresolved | 0.0 | “91” is not a known dataset or metric |
| 978-3-031-72633-0_12 | Table 1 | c1 | Emotion: / Subjects (F)ree / / (N)atural / (S)cripted? / (P)rescribed / (new) (S) (P) / (new) (S) (P) / (new) (S) (P) | unknown | unresolved | unresolved | 0.0 | “(new) (S) (P)” is not a known dataset or metric |
| 978-3-031-72633-0_12 | Table 1 | c2 | (R)eal / / #Face / / (S)elf- / / Reenact. / (C)ross-reenact.? / (R) only N/A / (R) only N/A / (R) only N/A | unknown | unresolved | unresolved | 0.0 | “(R) only N/A” is not a known dataset or metric |
| 978-3-031-72633-0_12 | Table 1 | c3 | Avg. Videos / per Subject / 120 (R) / 720 (R) / 81 (R) | unknown | unresolved | unresolved | 0.0 | “81 (R)” is not a known dataset or metric |
| 978-3-031-72633-0_12 | Table 1 | c4 | # Face- / reenact. / Generators / N/A / N/A / N/A | unknown | unresolved | unresolved | 0.0 | “N/A” is not a known dataset or metric |
| 978-3-031-72633-0_5 | Table 2 | c0 | COCO / PQ ↑ | metric | COCO | PQ | 0.7 | “PQ” repeats under 2 different parent headers |
| 978-3-031-72633-0_5 | Table 2 | c1 | [43] / PQ ↑ | metric | unresolved | PQ | 0.7 | header carries a better-direction arrow (↑/↓): a measure |
| 978-3-031-72633-0_5 | Table 2 | c2 | ADE20k [84] / mIoU ↑ | metric | ADE20k | mIoU | 0.9 | header names the metric mIoU |
| 978-3-031-72633-0_5 | Table 3 | c1 | Semantic Seg. / mIoU ↑ | metric | COCO | mIoU | 0.9 | header names the metric mIoU |
| 978-3-031-72633-0_5 | Table 3 | c2 | Panoptic Seg. / PQ ↑ | metric | COCO | PQ | 0.7 | header carries a better-direction arrow (↑/↓): a measure |
| 978-3-031-72633-0_5 | Table 3 | c3 | Relative Depth / RMSE ↓ | metric | COCO | RMSE | 0.9 | header names the metric RMSE |
| 978-3-031-72640-8_27 | Table 1 | c0 | 3DPW / PA-MPJPE / Model-free Methods | metric | not_reported | Model-free Methods | 0.7 | “Model-free Methods” repeats under 2 different parent headers |
| 978-3-031-72640-8_27 | Table 1 | c1 | 3DPW / MPJPE / Model-free Methods | metric | not_reported | Model-free Methods | 0.7 | “Model-free Methods” repeats under 2 different parent headers |
| 978-3-031-72640-8_27 | Table 1 | c2 | PVE / Model-free Methods | metric | not_reported | Model-free Methods | 0.7 | “Model-free Methods” repeats under 2 different parent headers |
| 978-3-031-72640-8_27 | Table 1 | c3 | Human3.6M / PA-MPJPE | unknown | unresolved | unresolved | 0.0 | “PA-MPJPE” is not a known dataset or metric |
| 978-3-031-72640-8_27 | Table 1 | c4 | Human3.6M / MPJPE | unknown | unresolved | unresolved | 0.0 | “MPJPE” is not a known dataset or metric |
| 978-3-031-72640-8_27 | Table 2 | c4 | 3DPW / PA-MPJPE | metric | not_reported | PA-MPJPE | 0.7 | “PA-MPJPE” repeats under 2 different parent headers |
| 978-3-031-72640-8_27 | Table 2 | c5 | 3DPW / MPJPE | metric | not_reported | MPJPE | 0.7 | “MPJPE” repeats under 2 different parent headers |
| 978-3-031-72640-8_27 | Table 2 | c7 | Human3.6M / PA-MPJPE | metric | not_reported | PA-MPJPE | 0.7 | “PA-MPJPE” repeats under 2 different parent headers |
| 978-3-031-72640-8_27 | Table 2 | c8 | Human3.6M / MPJPE | metric | not_reported | MPJPE | 0.7 | “MPJPE” repeats under 2 different parent headers |
| 978-3-031-72640-8_27 | Table 3 | c0 | 3DPW / PA-MPJPE | metric | not_reported | PA-MPJPE | 0.7 | “PA-MPJPE” repeats under 2 different parent headers |
| 978-3-031-72640-8_27 | Table 3 | c1 | 3DPW / MPJPE | metric | not_reported | MPJPE | 0.7 | “MPJPE” repeats under 2 different parent headers |
| 978-3-031-72640-8_27 | Table 3 | c3 | Human3.6M / PA-MPJPE | metric | not_reported | PA-MPJPE | 0.7 | “PA-MPJPE” repeats under 2 different parent headers |
| 978-3-031-72640-8_27 | Table 3 | c4 | Human3.6M / MPJPE | metric | not_reported | MPJPE | 0.7 | “MPJPE” repeats under 2 different parent headers |
| 978-3-031-72640-8_27 | Table 4 | c2 | 3DPW / MPJPE | metric | not_reported | MPJPE | 0.7 | “MPJPE” repeats under 2 different parent headers |
| 978-3-031-72640-8_27 | Table 4 | c4 | Human3.6M / PA-MPJPE | unknown | unresolved | unresolved | 0.0 | “PA-MPJPE” is not a known dataset or metric |
| 978-3-031-72640-8_27 | Table 4 | c5 | Human3.6M / MPJPE | metric | not_reported | MPJPE | 0.7 | “MPJPE” repeats under 2 different parent headers |
| 978-3-031-72640-8_27 | Table 6 | c1 | 3DPW / MPJPE | metric | not_reported | MPJPE | 0.7 | “MPJPE” repeats under 2 different parent headers |
| 978-3-031-72640-8_27 | Table 6 | c3 | Human3.6M / PA-MPJPE | unknown | unresolved | unresolved | 0.0 | “PA-MPJPE” is not a known dataset or metric |
| 978-3-031-72640-8_27 | Table 6 | c4 | Human3.6M / MPJPE | metric | not_reported | MPJPE | 0.7 | “MPJPE” repeats under 2 different parent headers |
| 978-3-031-72643-9_23 | Table 1 | c0 | Text / only | unknown | unresolved | unresolved | 0.0 | “only” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 3 | c0 | MME-P / Direct | metric | not_reported | Direct | 0.7 | “Direct” repeats under 4 different parent headers |
| 978-3-031-72643-9_23 | Table 3 | c1 | MME-P / ECSO | metric | not_reported | ECSO | 0.7 | “ECSO” repeats under 4 different parent headers |
| 978-3-031-72643-9_23 | Table 3 | c2 | MME-C / Direct | metric | not_reported | Direct | 0.7 | “Direct” repeats under 4 different parent headers |
| 978-3-031-72643-9_23 | Table 3 | c3 | MME-C / ECSO | metric | not_reported | ECSO | 0.7 | “ECSO” repeats under 4 different parent headers |
| 978-3-031-72643-9_23 | Table 3 | c4 | MM-Vet / Direct | metric | not_reported | Direct | 0.7 | “Direct” repeats under 4 different parent headers |
| 978-3-031-72643-9_23 | Table 3 | c5 | MM-Vet / ECSO | metric | not_reported | ECSO | 0.7 | “ECSO” repeats under 4 different parent headers |
| 978-3-031-72643-9_23 | Table 3 | c7 | MMBench / Direct | metric | not_reported | Direct | 0.7 | “Direct” repeats under 4 different parent headers |
| 978-3-031-72643-9_23 | Table 3 | c8 | MMBench / ECSO | metric | not_reported | ECSO | 0.7 | “ECSO” repeats under 4 different parent headers |
| 978-3-031-72646-0_10 | Table 1 | c1 | Student Teacher / Modality Modality | unknown | unresolved | unresolved | 0.0 | “Modality Modality” is not a known dataset or metric |
| 978-3-031-72646-0_10 | Table 3 | c1 | distillation / AP div. | metric | not_reported | AP div. | 0.75 | header starts with the metric AP |
| 978-3-031-72646-0_10 | Table 3 | c2 | loss / AP bou. | metric | not_reported | AP bou. | 0.75 | header starts with the metric AP |
| 978-3-031-72646-0_10 | Table 5a | c1 | construction / AP div. | metric | not_reported | AP div. | 0.75 | header starts with the metric AP |
| 978-3-031-72646-0_10 | Table 5a | c2 | methods / AP bou. | metric | not_reported | AP bou. | 0.75 | header starts with the metric AP |
| 978-3-031-72646-0_10 | Table 5a | c3 | methods / mAP | metric | not_reported | mAP | 0.9 | header names the metric mAP |
| 978-3-031-72646-0_10 | Table 5a | c4 | methods / Method | unknown | unresolved | unresolved | 0.0 | “Method” is not a known dataset or metric |
| 978-3-031-72646-0_10 | Table 5b | c0 | student / AP ped. | metric | not_reported | AP ped. | 0.75 | header starts with the metric AP |
| 978-3-031-72646-0_10 | Table 5b | c1 | models / AP div. | metric | not_reported | AP div. | 0.75 | header starts with the metric AP |
| 978-3-031-72646-0_5 | Table 1 | c0 | NYU / VOID1500 / 1 500/0.5% / RMSE | metric | not_reported | RMSE | 0.9 | header names the metric RMSE |
| 978-3-031-72646-0_5 | Table 1 | c1 | NYU / [47] / 500/0.5% / MAE | metric | not_reported | MAE | 0.9 | header names the metric MAE |
| 978-3-031-72646-0_5 | Table 1 | c2 | NYU / VOID500 / 500/0.15% / RMSE | metric | not_reported | RMSE | 0.9 | header names the metric RMSE |
| 978-3-031-72646-0_5 | Table 1 | c3 | NYU / [47] / 500/0.15% / MAE | metric | not_reported | MAE | 0.9 | header names the metric MAE |
| 978-3-031-72646-0_5 | Table 1 | c4 | KITTI / VOID150 / 150/0.05% / RMSE | metric | KITTI | RMSE | 0.9 | header names the metric RMSE |
| 978-3-031-72646-0_5 | Table 1 | c5 | KITTI / [47] / 150/0.05% / MAE | metric | KITTI | MAE | 0.9 | header names the metric MAE |
| 978-3-031-72646-0_5 | Table 1 | c6 | KITTI / DDAD / 5 000/0.21% / RMSE | metric | KITTI | RMSE | 0.9 | header names the metric RMSE |
| 978-3-031-72646-0_5 | Table 1 | c7 | KITTI / [8] / 000/0.21% / MAE | metric | KITTI | MAE | 0.9 | header names the metric MAE |
| 978-3-031-72646-0_5 | Table 2 | c0 | 64-Lines / RMSE | metric | KITTI | RMSE | 0.9 | header names the metric RMSE |
| 978-3-031-72646-0_5 | Table 2 | c1 | 64-Lines / MAE | metric | KITTI | MAE | 0.9 | header names the metric MAE |
| 978-3-031-72646-0_5 | Table 2 | c2 | 32-Lines / RMSE | metric | KITTI | RMSE | 0.9 | header names the metric RMSE |
| 978-3-031-72646-0_5 | Table 2 | c3 | 32-Lines / MAE | metric | KITTI | MAE | 0.9 | header names the metric MAE |
| 978-3-031-72646-0_5 | Table 2 | c4 | 16-Lines / RMSE | metric | KITTI | RMSE | 0.9 | header names the metric RMSE |
| 978-3-031-72646-0_5 | Table 2 | c5 | 16-Lines / MAE | metric | KITTI | MAE | 0.9 | header names the metric MAE |
| 978-3-031-72646-0_5 | Table 2 | c6 | 8-Lines / RMSE | metric | KITTI | RMSE | 0.9 | header names the metric RMSE |
| 978-3-031-72646-0_5 | Table 2 | c7 | 8-Lines / MAE | metric | KITTI | MAE | 0.9 | header names the metric MAE |
| 978-3-031-72646-0_5 | Table 4 | c4 | NYUv2 / RMSE / [m] | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 4 | c5 | [32] / REL | unknown | unresolved | unresolved | 0.0 | “REL” is not a known dataset or metric |
| 978-3-031-72646-0_5 | Table 4 | c6 | iRMSE / [1/km] | metric | unresolved | /km] | 0.7 | “/km]” repeats under 2 different parent headers |
| 978-3-031-72646-0_5 | Table 4 | c7 | KITTI / iMAE / [1/km] | metric | KITTI | /km] | 0.7 | “/km]” repeats under 2 different parent headers |
| 978-3-031-72646-0_5 | Table 4 | c8 | [45] / RMSE / [mm] | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 4 | c9 | MAE / [mm] | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 5 | c0 | Metrics / Methods | unknown | unresolved | unresolved | 0.0 | “Methods” is not a known dataset or metric |
| 978-3-031-72646-0_5 | Table 5 | c1 | NYUv2 / RMSE | metric | NYUv2 | RMSE | 0.9 | header names the metric RMSE |
| 978-3-031-72646-0_5 | Table 5 | c2 | [32] / MAE | metric | KITTI | MAE | 0.9 | header names the metric MAE |
| 978-3-031-72646-0_5 | Table 5 | c3 | KITTI / RMSE | metric | KITTI | RMSE | 0.9 | header names the metric RMSE |
| 978-3-031-72646-0_5 | Table 5 | c4 | [45] / MAE | metric | KITTI | MAE | 0.9 | header names the metric MAE |
| 978-3-031-72646-0_5 | Table 5 | c5 | Inference Time / Total | unknown | unresolved | unresolved | 0.0 | “Total” is not a known dataset or metric |
| 978-3-031-72646-0_5 | Table 5 | c6 | Inference Time / Backbone | unknown | unresolved | unresolved | 0.0 | “Backbone” is not a known dataset or metric |
| 978-3-031-72646-0_5 | Table 5 | c7 | Inference Time (ms) / GRU | unknown | unresolved | unresolved | 0.0 | “GRU” is not a known dataset or metric |
| 978-3-031-72646-0_5 | Table 5 | c9 | Mem / (GB) | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_7 | Table 1 | c0 | CIFAR / FID | metric | not_reported | FID | 0.9 | header names the metric FID |
| 978-3-031-72646-0_7 | Table 1 | c1 | 32 × 32 / sFID | metric | not_reported | sFID | 0.7 | “sFID” repeats under 3 different parent headers |
| 978-3-031-72646-0_7 | Table 1 | c2 | 32 FFHQ / FID | metric | not_reported | FID | 0.9 | header names the metric FID |
| 978-3-031-72646-0_7 | Table 1 | c3 | 128 × 128 / sFID | metric | not_reported | sFID | 0.7 | “sFID” repeats under 3 different parent headers |
| 978-3-031-72646-0_7 | Table 1 | c4 | AFHQ-D / FID | metric | not_reported | FID | 0.9 | header names the metric FID |
| 978-3-031-72646-0_7 | Table 1 | c5 | 256 × 256 / sFID | metric | not_reported | sFID | 0.7 | “sFID” repeats under 3 different parent headers |
| 978-3-031-72646-0_7 | Table 1 | c6 | 256 CelebAHQ / FID | metric | not_reported | FID | 0.9 | header names the metric FID |
| 978-3-031-72646-0_7 | Table 1 | c7 | 256 × 256 / sFID | metric | not_reported | sFID | 0.7 | “sFID” repeats under 3 different parent headers |
| 978-3-031-72646-0_7 | Table 2 | c1 | CIFAR / sFID | metric | not_reported | sFID | 0.7 | “sFID” repeats under 2 different parent headers |
| 978-3-031-72646-0_7 | Table 2 | c2 | FFHQ / FID | metric | FFHQ | FID | 0.9 | header names the metric FID |
| 978-3-031-72646-0_7 | Table 2 | c3 | FFHQ / sFID | metric | FFHQ | sFID | 0.7 | “sFID” repeats under 2 different parent headers |
| 978-3-031-72646-0_7 | Table 2 | c4 | AFHQ-D / Method / FID | metric | not_reported | FID | 0.9 | header names the metric FID |
| 978-3-031-72646-0_7 | Table 2 | c6 | AFHQ-D / Method / FID | metric | not_reported | FID | 0.9 | header names the metric FID |
| 978-3-031-72646-0_7 | Table 4 | c0 | Beta / α | unknown | unresolved | unresolved | 0.0 | “α” is not a known dataset or metric |
| 978-3-031-72646-0_7 | Table 4 | c1 | Distribution / β | unknown | unresolved | unresolved | 0.0 | “β” is not a known dataset or metric |
| 978-3-031-72646-0_7 | Table 4 | c3 | AFHQ-D / sFID | unknown | unresolved | unresolved | 0.0 | “sFID” is not a known dataset or metric |
| 978-3-031-72646-0_7 | Table 4 | c4 | (256 × / Recall | metric | not_reported | Recall | 0.9 | header names the metric Recall |
| 978-3-031-72646-0_7 | Table 4 | c5 | 256) / Precision | metric | not_reported | Precision | 0.9 | header names the metric Precision |
| 978-3-031-72646-0_7 | Table 6 | c1 | CIFAR / sFID | metric | not_reported | sFID | 0.7 | “sFID” repeats under 2 different parent headers |
| 978-3-031-72646-0_7 | Table 6 | c2 | (32 × 32) / Recall | metric | not_reported | Recall | 0.9 | header names the metric Recall |
| 978-3-031-72646-0_7 | Table 6 | c3 | 32) / Precision | metric | not_reported | Precision | 0.9 | header names the metric Precision |
| 978-3-031-72646-0_7 | Table 6 | c5 | AFHQ / sFID | metric | AFHQ | sFID | 0.7 | “sFID” repeats under 2 different parent headers |
| 978-3-031-72646-0_7 | Table 6 | c6 | (256 × 256) / Recall | metric | not_reported | Recall | 0.9 | header names the metric Recall |
| 978-3-031-72649-1_8 | Table 2 | c1 | Det. / AP M | metric | not_reported | AP | 0.9 | header names the metric AP |
| 978-3-031-72649-1_8 | Table 2 | c4 | Seg. / AP M | metric | not_reported | AP | 0.9 | header names the metric AP |
| 978-3-031-72649-1_8 | Table 2 | c6 | Pose / AP | metric | not_reported | AP | 0.9 | header names the metric AP |
| 978-3-031-72649-1_8 | Table 2 | c7 | (Kpt.) / AP M | metric | not_reported | AP | 0.9 | header names the metric AP |
| 978-3-031-72649-1_8 | Table 2 | c8 | (Kpt.) / AP L | metric | not_reported | AP | 0.9 | header names the metric AP |
| 978-3-031-72649-1_8 | Table 2 | c9 | Cls. (Gender) / AP | metric | not_reported | AP | 0.9 | header names the metric AP |
| 978-3-031-72649-1_8 | Table 2 | c10 | (Gender) / AP M | metric | not_reported | AP | 0.9 | header names the metric AP |
| 978-3-031-72649-1_8 | Table 2 | c11 | (Gender) / AP L | metric | not_reported | AP | 0.9 | header names the metric AP |
| 978-3-031-72649-1_8 | Table 2 | c12 | (Gender) Cls. (Age) / AP | metric | not_reported | AP | 0.9 | header names the metric AP |
| 978-3-031-72649-1_8 | Table 2 | c13 | Cls. (Age) / AP M | metric | not_reported | AP | 0.9 | header names the metric AP |
| 978-3-031-72649-1_8 | Table 2 | c14 | Cls. (Age) / AP L | metric | not_reported | AP | 0.9 | header names the metric AP |
| 978-3-031-72649-1_8 | Table 3 | c1 | Pose (Mesh.) / MPJPE ↓ | metric | not_reported | MPJPE | 0.7 | header carries a better-direction arrow (↑/↓): a measure |
| 978-3-031-72649-1_8 | Table 3 | c2 | Pose (Mesh.) / PA-MPJPE ↓ | metric | not_reported | PA-MPJPE | 0.7 | header carries a better-direction arrow (↑/↓): a measure |
| 978-3-031-72649-1_8 | Table 4 | c1 | OCHuman / Seg. | unknown | unresolved | unresolved | 0.0 | “Seg.” is not a known dataset or metric |
| 978-3-031-72649-1_8 | Table 4 | c2 | Val / Pose (Kpt.) | metric | not_reported | Pose (Kpt.) | 0.7 | “Pose (Kpt.)” repeats under 2 different parent headers |
| 978-3-031-72649-1_8 | Table 4 | c4 | OCHuman / Seg. | unknown | unresolved | unresolved | 0.0 | “Seg.” is not a known dataset or metric |
| 978-3-031-72649-1_8 | Table 4 | c5 | Test / Pose (Kpt.) | metric | not_reported | Pose (Kpt.) | 0.7 | “Pose (Kpt.)” repeats under 2 different parent headers |
| 978-3-031-72649-1_8 | Table 5 | c0 | Face / AP | metric | not_reported | AP | 0.9 | header names the metric AP |
| 978-3-031-72649-1_8 | Table 5 | c1 | detection / AR | metric | not_reported | AR | 0.75 | header starts with the metric AR |
| 978-3-031-72652-1_13 | Table 2 | c2 | Model / mAP | metric | not_reported | mAP | 0.9 | header names the metric mAP |
| 978-3-031-72652-1_13 | Table 3a | c1 | non-RCNN / COCO / epoch | unknown | unresolved | unresolved | 0.0 | “epoch” is not a known dataset or metric |
| 978-3-031-72652-1_13 | Table 3a | c2 | family / COCO / box / AP | metric | COCO | AP | 0.9 | header names the metric AP |
| 978-3-031-72652-1_13 | Table 3b | c1 | under RCNN / COCO / epoch | unknown | unresolved | unresolved | 0.0 | “epoch” is not a known dataset or metric |
| 978-3-031-72652-1_13 | Table 3b | c2 | family / COCO / box / AP | metric | COCO | AP | 0.9 | header names the metric AP |
| 978-3-031-72652-1_14 | Table 4 | c3 | RV / Dice(%) | metric | ACDC | Dice | 0.9 | header names the metric Dice |
| 978-3-031-72652-1_14 | Table 4 | c5 | Myo / Dice(%) | metric | ACDC | Dice | 0.9 | header names the metric Dice |
| 978-3-031-72652-1_14 | Table 4 | c7 | LV / Dice(%) | metric | ACDC | Dice | 0.9 | header names the metric Dice |
| 978-3-031-72652-1_14 | Table 4 | c9 | Mean / Dice(%) ↑ | metric | ACDC | Dice | 0.9 | header names the metric Dice |
| 978-3-031-72652-1_14 | Table 4 | c10 | Mean / 95HD ↓ | metric | ACDC | 95HD | 0.7 | header carries a better-direction arrow (↑/↓): a measure |
| 978-3-031-72652-1_20 | Table 1 | c0 | Gloss / Vocab. / 1,000 / 2,000 | unknown | unresolved | unresolved | 0.0 | “2,000” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 1 | c1 | Text / Vocab. / – / – | unknown | unresolved | unresolved | 0.0 | “–” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 1 | c2 | Num. / Videos / 25,513 / 24,000 | unknown | unresolved | unresolved | 0.0 | “24,000” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 1 | c3 | Num. / Signer / 222 / 8 | unknown | unresolved | unresolved | 0.0 | “8” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 2 | c4 | Avg. / words | metric | not_reported | words | 0.7 | “words” repeats under 2 different parent headers |
| 978-3-031-72652-1_20 | Table 2 | c5 | Tot. / words | metric | not_reported | words | 0.7 | “words” repeats under 2 different parent headers |
| 978-3-031-72652-1_20 | Table 3 | c0 | PHOENIX14T / Dev (%) | metric | not_reported | Dev | 0.7 | “Dev” repeats under 2 different parent headers |
| 978-3-031-72652-1_20 | Table 3 | c1 | PHOENIX14T / Test (%) | metric | not_reported | Test | 0.7 | “Test” repeats under 2 different parent headers |
| 978-3-031-72652-1_20 | Table 3 | c2 | EvSign / Dev (%) | metric | not_reported | Dev | 0.7 | “Dev” repeats under 2 different parent headers |
| 978-3-031-72652-1_20 | Table 3 | c3 | EvSign / FLOPS / Test (%) | metric | not_reported | Test | 0.7 | “Test” repeats under 2 different parent headers |
| 978-3-031-72652-1_20 | Table 4 | c2 | PHOENIX-14T / B-2 | unknown | unresolved | unresolved | 0.0 | “B-2” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 4 | c3 | Dev / B-3 | metric | not_reported | B-3 | 0.7 | “B-3” repeats under 2 different parent headers |
| 978-3-031-72652-1_20 | Table 4 | c7 | PHOENIX-14T / B-2 | unknown | unresolved | unresolved | 0.0 | “B-2” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 4 | c8 | Test / B-3 | metric | not_reported | B-3 | 0.7 | “B-3” repeats under 2 different parent headers |
| 978-3-031-72652-1_20 | Table 5 | c2 | EvSign / B-2 | unknown | unresolved | unresolved | 0.0 | “B-2” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 5 | c3 | Dev / B-3 | metric | not_reported | B-3 | 0.7 | “B-3” repeats under 2 different parent headers |
| 978-3-031-72652-1_20 | Table 5 | c7 | EvSign / B-2 | unknown | unresolved | unresolved | 0.0 | “B-2” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 5 | c8 | Test / B-3 | metric | not_reported | B-3 | 0.7 | “B-3” repeats under 2 different parent headers |
| 978-3-031-72652-1_20 | Table 5 | c9 | FLOPS / B-4 | unknown | unresolved | unresolved | 0.0 | “B-4” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 6 | c0 | PHOENIX14T / Dev (%) | metric | not_reported | Dev | 0.7 | “Dev” repeats under 2 different parent headers |
| 978-3-031-72652-1_20 | Table 6 | c1 | PHOENIX14T / Test (%) | metric | not_reported | Test | 0.7 | “Test” repeats under 2 different parent headers |
| 978-3-031-72652-1_20 | Table 6 | c2 | EvSign / Dev (%) | metric | not_reported | Dev | 0.7 | “Dev” repeats under 2 different parent headers |
| 978-3-031-72652-1_20 | Table 6 | c3 | EvSign / Test (%) | metric | not_reported | Test | 0.7 | “Test” repeats under 2 different parent headers |
| 978-3-031-72652-1_20 | Table 7 | c0 | EvSign(EV) / Dev (%) | unknown | unresolved | unresolved | 0.0 | “Dev” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 7 | c1 | EvSign(EV) / Test (%) | unknown | unresolved | unresolved | 0.0 | “Test” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 7 | c2 | EvSign(EV) / Dev (%) | unknown | unresolved | unresolved | 0.0 | “Dev” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 7 | c3 | EvSign(EV) / Test (%) | unknown | unresolved | unresolved | 0.0 | “Test” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 6 | c1 | CIFAR-10 / Time (s) Speed-up | metric | CIFAR10 | Time Speed-up | 0.8 | cost / efficiency measure (parameters, FLOPs, time, memory) |
| 978-3-031-72652-1_4 | Table 6 | c3 | CIFAR-100 / Time (s) Speed-up Dis. | metric | CIFAR100 | Time Speed-up Dis. | 0.8 | cost / efficiency measure (parameters, FLOPs, time, memory) |
| 978-3-031-72652-1_4 | Table 6 | c4 | ImageNet-16-120 / Speed-up Dis. Acc(%) | metric | unresolved | Speed-up Dis. Acc | 0.8 | cost / efficiency measure (parameters, FLOPs, time, memory) |
| 978-3-031-72652-1_4 | Table 6 | c5 | ImageNet-16-120 / Time (s) Speed-up | metric | unresolved | Time Speed-up | 0.8 | cost / efficiency measure (parameters, FLOPs, time, memory) |
| 978-3-031-72652-1_4 | Table 7 | c0 | CIFAR-100 / Kendall | metric | CIFAR100 | Kendall | 0.7 | “Kendall” repeats under 3 different parent headers |
| 978-3-031-72652-1_4 | Table 7 | c1 | CIFAR-100 / Spearman | metric | CIFAR100 | Spearman | 0.7 | “Spearman” repeats under 3 different parent headers |
| 978-3-031-72652-1_4 | Table 7 | c2 | CIFAR-100 / Pearson | metric | CIFAR100 | Pearson | 0.7 | “Pearson” repeats under 3 different parent headers |
| 978-3-031-72652-1_4 | Table 7 | c3 | Flowers / Kendall | metric | CIFAR-100 | Kendall | 0.7 | “Kendall” repeats under 3 different parent headers |
| 978-3-031-72652-1_4 | Table 7 | c4 | Flowers / Spearman | metric | CIFAR-100 | Spearman | 0.7 | “Spearman” repeats under 3 different parent headers |
| 978-3-031-72652-1_4 | Table 7 | c5 | Flowers / Pearson | metric | CIFAR-100 | Pearson | 0.7 | “Pearson” repeats under 3 different parent headers |
| 978-3-031-72652-1_4 | Table 7 | c6 | Chaoyang / Kendall | metric | CIFAR-100 | Kendall | 0.7 | “Kendall” repeats under 3 different parent headers |
| 978-3-031-72652-1_4 | Table 7 | c7 | Chaoyang / Spearman | metric | CIFAR-100 | Spearman | 0.7 | “Spearman” repeats under 3 different parent headers |
| 978-3-031-72652-1_4 | Table 7 | c8 | Chaoyang / Pearson | metric | CIFAR-100 | Pearson | 0.7 | “Pearson” repeats under 3 different parent headers |
| 978-3-031-72652-1_4 | Table 8 | c0 | CIFAR-100 / Param(M) | metric | CIFAR100 | Param | 0.8 | cost / efficiency measure (parameters, FLOPs, time, memory) |
| 978-3-031-72652-1_4 | Table 8 | c1 | CIFAR-100 / Dis.Acc(%) Search | metric | CIFAR100 | Dis.Acc Search | 0.7 | “Dis.Acc Search” repeats under 3 different parent headers |
| 978-3-031-72652-1_4 | Table 8 | c2 | CIFAR-100 / Search Cost | metric | CIFAR100 | Search Cost | 0.7 | “Search Cost” repeats under 3 different parent headers |
| 978-3-031-72652-1_4 | Table 8 | c3 | Flowers / Param(M) | metric | CIFAR-100 | Param | 0.8 | cost / efficiency measure (parameters, FLOPs, time, memory) |
| 978-3-031-72652-1_4 | Table 8 | c4 | Flowers / Dis.Acc(%) Search | metric | CIFAR-100 | Dis.Acc Search | 0.7 | “Dis.Acc Search” repeats under 3 different parent headers |
| 978-3-031-72652-1_4 | Table 8 | c5 | Flowers / Search Cost | metric | CIFAR-100 | Search Cost | 0.7 | “Search Cost” repeats under 3 different parent headers |
| 978-3-031-72652-1_4 | Table 8 | c6 | Chaoyang / Param(M) | metric | CIFAR-100 | Param | 0.8 | cost / efficiency measure (parameters, FLOPs, time, memory) |
| 978-3-031-72652-1_4 | Table 8 | c7 | Chaoyang / Dis.Acc(%) Search | metric | CIFAR-100 | Dis.Acc Search | 0.7 | “Dis.Acc Search” repeats under 3 different parent headers |
| 978-3-031-72652-1_4 | Table 8 | c8 | Chaoyang / Search Cost | metric | CIFAR-100 | Search Cost | 0.7 | “Search Cost” repeats under 3 different parent headers |
| 978-3-031-72655-2_11 | Table 5 | c0 | BLEU-1 / - | metric | not_reported | - | 0.7 | “-” repeats under 5 different parent headers |
| 978-3-031-72655-2_11 | Table 5 | c1 | METEOR / - | metric | not_reported | - | 0.7 | “-” repeats under 5 different parent headers |
| 978-3-031-72655-2_11 | Table 5 | c2 | ROUGE-L / - | metric | not_reported | - | 0.7 | “-” repeats under 5 different parent headers |
| 978-3-031-72655-2_11 | Table 5 | c3 | CIDEr / - | metric | not_reported | - | 0.7 | “-” repeats under 5 different parent headers |
| 978-3-031-72655-2_11 | Table 5 | c4 | EM / - | metric | not_reported | - | 0.7 | “-” repeats under 5 different parent headers |
| 978-3-031-72655-2_9 | Table 1 | c0 | Training settings / # / Kp Aux. kp | unknown | unresolved | unresolved | 0.0 | “Kp Aux. kp” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 1 | c1 | 1-shot / Text Aux. text Novel | unknown | unresolved | unresolved | 0.0 | “Text Aux. text Novel” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 1 | c2 | testing / Base | metric | not_reported | Base | 0.7 | “Base” repeats under 2 different parent headers |
| 978-3-031-72655-2_9 | Table 1 | c3 | 0-shot / Novel | metric | not_reported | Novel | 0.7 | “Novel” repeats under 2 different parent headers |
| 978-3-031-72655-2_9 | Table 1 | c4 | testing / Base | metric | not_reported | Base | 0.7 | “Base” repeats under 2 different parent headers |
| 978-3-031-72655-2_9 | Table 1 | c5 | 1-shot / Novel | metric | not_reported | Novel | 0.7 | “Novel” repeats under 2 different parent headers |
| 978-3-031-72655-2_9 | Table 1 | c6 | w/ text / Base | metric | not_reported | Base | 0.7 | “Base” repeats under 2 different parent headers |
| 978-3-031-72655-2_9 | Table 2 | c1 | Animal / Dog | unknown | unresolved | unresolved | 0.0 | “Dog” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 2 | c3 | Pose / Horse | unknown | unresolved | unresolved | 0.0 | “Horse” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 2 | c4 | Dataset / Sheep | unknown | unresolved | unresolved | 0.0 | “Sheep” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 3 | c1 | Animal / Dog | unknown | unresolved | unresolved | 0.0 | “Dog” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 3 | c2 | Pose / Cow | unknown | unresolved | unresolved | 0.0 | “Cow” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 3 | c3 | Pose / Horse | unknown | unresolved | unresolved | 0.0 | “Horse” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 3 | c4 | Dataset / Sheep | unknown | unresolved | unresolved | 0.0 | “Sheep” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 4a | c0 | 1-shot / Novel | metric | not_reported | Novel | 0.7 | “Novel” repeats under 2 different parent headers |
| 978-3-031-72655-2_9 | Table 4a | c1 | 1-shot / Base | metric | not_reported | Base | 0.7 | “Base” repeats under 2 different parent headers |
| 978-3-031-72655-2_9 | Table 4a | c2 | 0-shot / Novel | metric | not_reported | Novel | 0.7 | “Novel” repeats under 2 different parent headers |
| 978-3-031-72655-2_9 | Table 4a | c3 | 0-shot / 0-shot testing / Base | metric | not_reported | Base | 0.7 | “Base” repeats under 2 different parent headers |
| 978-3-031-72655-2_9 | Table 4b | c0 | AwA / Novel | metric | not_reported | Novel | 0.7 | “Novel” repeats under 2 different parent headers |
| 978-3-031-72655-2_9 | Table 4b | c1 | AwA / Base | metric | not_reported | Base | 0.7 | “Base” repeats under 2 different parent headers |
| 978-3-031-72655-2_9 | Table 4b | c2 | CUB / Novel | metric | CUB | Novel | 0.7 | “Novel” repeats under 2 different parent headers |
| 978-3-031-72655-2_9 | Table 4b | c3 | CUB / Base | metric | CUB | Base | 0.7 | “Base” repeats under 2 different parent headers |
| 978-3-031-72655-2_9 | Table 5a | c1 | AwA / Novel | metric | not_reported | Novel | 0.7 | “Novel” repeats under 2 different parent headers |
| 978-3-031-72655-2_9 | Table 5a | c2 | AwA / Base | metric | not_reported | Base | 0.7 | “Base” repeats under 2 different parent headers |
| 978-3-031-72655-2_9 | Table 5a | c3 | CUB / Novel | metric | CUB | Novel | 0.7 | “Novel” repeats under 2 different parent headers |
| 978-3-031-72655-2_9 | Table 5a | c4 | CUB / Base | metric | CUB | Base | 0.7 | “Base” repeats under 2 different parent headers |
| 978-3-031-72655-2_9 | Table 5a | c5 | GPT3.5 / Dataset / Acc. kp Acc. | metric | not_reported | Acc. kp Acc. | 0.75 | header starts with the metric Acc |
| 978-3-031-72655-2_9 | Table 5b | c1 | Vicuna / Acc. kp | metric | not_reported | Acc. | 0.9 | header names the metric Acc. |
| 978-3-031-72655-2_9 | Table 5b | c2 | Vicuna / Acc. obj | metric | not_reported | Acc. | 0.9 | header names the metric Acc. |
| 978-3-031-72655-2_9 | Table 6 | c0 | Animal / Novel | metric | not_reported | Novel | 0.7 | “Novel” repeats under 5 different parent headers |
| 978-3-031-72655-2_9 | Table 6 | c1 | Pose / Base | metric | not_reported | Base | 0.7 | “Base” repeats under 5 different parent headers |
| 978-3-031-72655-2_9 | Table 6 | c2 | AwA / Novel | metric | not_reported | Novel | 0.7 | “Novel” repeats under 5 different parent headers |
| 978-3-031-72655-2_9 | Table 6 | c3 | AwA / Base | metric | not_reported | Base | 0.7 | “Base” repeats under 5 different parent headers |
| 978-3-031-72655-2_9 | Table 6 | c4 | CUB / Novel | metric | CUB | Novel | 0.7 | “Novel” repeats under 5 different parent headers |
| 978-3-031-72655-2_9 | Table 6 | c5 | CUB / Base | metric | CUB | Base | 0.7 | “Base” repeats under 5 different parent headers |
| 978-3-031-72655-2_9 | Table 6 | c6 | NAB / Novel | metric | not_reported | Novel | 0.7 | “Novel” repeats under 5 different parent headers |
| 978-3-031-72655-2_9 | Table 6 | c7 | NAB / Base | metric | not_reported | Base | 0.7 | “Base” repeats under 5 different parent headers |
| 978-3-031-72655-2_9 | Table 6 | c8 | Avg / Novel | metric | not_reported | Novel | 0.7 | “Novel” repeats under 5 different parent headers |
| 978-3-031-72655-2_9 | Table 6 | c9 | Drop / Base | metric | not_reported | Base | 0.7 | “Base” repeats under 5 different parent headers |
| 978-3-031-72661-3_16 | Table 3 | c1 | ResNet-101 / Memory(GB) | metric | ImageNet | Memory | 0.8 | cost / efficiency measure (parameters, FLOPs, time, memory) |
| 978-3-031-72661-3_16 | Table 3 | c3 | ResNet-152 / Memory(GB) | metric | ImageNet | Memory | 0.8 | cost / efficiency measure (parameters, FLOPs, time, memory) |
| 978-3-031-72661-3_16 | Table 3 | c4 | ResNeXt-101, / GPU | metric | ImageNet | GPU | 0.8 | cost / efficiency measure (parameters, FLOPs, time, memory) |
| 978-3-031-72661-3_16 | Table 3 | c5 | 32×8d / Memory(GB) | metric | ImageNet | Memory | 0.8 | cost / efficiency measure (parameters, FLOPs, time, memory) |
| 978-3-031-72661-3_19 | Table 1 | c0 | AwA2 / B | metric | not_reported | B | 0.7 | “B” repeats under 3 different parent headers |
| 978-3-031-72661-3_19 | Table 1 | c1 | AwA2 / N | metric | not_reported | N | 0.7 | “N” repeats under 3 different parent headers |
| 978-3-031-72661-3_19 | Table 1 | c2 | AwA2 / H | metric | not_reported | H | 0.7 | “H” repeats under 3 different parent headers |
| 978-3-031-72661-3_19 | Table 1 | c3 | CUB / B | metric | CUB | B | 0.7 | “B” repeats under 3 different parent headers |
| 978-3-031-72661-3_19 | Table 1 | c4 | CUB / N | metric | CUB | N | 0.7 | “N” repeats under 3 different parent headers |
| 978-3-031-72661-3_19 | Table 1 | c5 | CUB / H | metric | CUB | H | 0.7 | “H” repeats under 3 different parent headers |
| 978-3-031-72661-3_19 | Table 1 | c6 | SUN / B | metric | not_reported | B | 0.7 | “B” repeats under 3 different parent headers |
| 978-3-031-72661-3_19 | Table 1 | c7 | SUN / N | metric | not_reported | N | 0.7 | “N” repeats under 3 different parent headers |
| 978-3-031-72661-3_19 | Table 1 | c8 | SUN / H | metric | not_reported | H | 0.7 | “H” repeats under 3 different parent headers |
| 978-3-031-72661-3_19 | Table 2 | c0 | AwA2 / Sub1 | unknown | unresolved | unresolved | 0.0 | “Sub1” is not a known dataset or metric |
| 978-3-031-72661-3_19 | Table 2 | c1 | AwA2 → CUB / Sub2 | metric | not_reported | Sub2 | 0.7 | “Sub2” repeats under 3 different parent headers |
| 978-3-031-72661-3_19 | Table 2 | c2 | CUB / H | metric | CUB | H | 0.7 | “H” repeats under 3 different parent headers |
| 978-3-031-72661-3_19 | Table 2 | c3 | AwA2 / Sub1 | unknown | unresolved | unresolved | 0.0 | “Sub1” is not a known dataset or metric |
| 978-3-031-72661-3_19 | Table 2 | c4 | AwA2 → SUN / Sub2 | metric | not_reported | Sub2 | 0.7 | “Sub2” repeats under 3 different parent headers |
| 978-3-031-72661-3_19 | Table 2 | c5 | SUN / H | metric | not_reported | H | 0.7 | “H” repeats under 3 different parent headers |
| 978-3-031-72661-3_19 | Table 2 | c6 | AwA2 / Sub1 | unknown | unresolved | unresolved | 0.0 | “Sub1” is not a known dataset or metric |
| 978-3-031-72661-3_19 | Table 2 | c7 | AwA2 → FLO / Sub2 | metric | not_reported | Sub2 | 0.7 | “Sub2” repeats under 3 different parent headers |
| 978-3-031-72661-3_19 | Table 2 | c8 | FLO / H | metric | not_reported | H | 0.7 | “H” repeats under 3 different parent headers |
| 978-3-031-72661-3_19 | Table 4 | c5 | AwA2 / N | metric | not_reported | N | 0.7 | “N” repeats under 2 different parent headers |
| 978-3-031-72661-3_19 | Table 4 | c8 | CUB / N | metric | CUB | N | 0.7 | “N” repeats under 2 different parent headers |
| 978-3-031-72661-3_19 | Table 4 | c13 | CUB / FPR ↓ | metric | CUB | FPR | 0.7 | “FPR” repeats under 2 different parent headers |
| 978-3-031-72661-3_19 | Table 4 | c14 | CUB / AUC ↑ | metric | CUB | AUC | 0.9 | header names the metric AUC |
| 978-3-031-72661-3_19 | Table 4 | c15 | SUN / FPR ↓ | metric | not_reported | FPR | 0.7 | header carries a better-direction arrow (↑/↓): a measure |
| 978-3-031-72661-3_19 | Table 4 | c16 | SUN / AUC ↑ | metric | not_reported | AUC | 0.9 | header names the metric AUC |
| 978-3-031-72661-3_19 | Table 3 | c0 | AwA2 / Sub1 | unknown | unresolved | unresolved | 0.0 | “Sub1” is not a known dataset or metric |
| 978-3-031-72661-3_19 | Table 3 | c1 | AwA2 → CUB / Sub2 | metric | not_reported | Sub2 | 0.7 | “Sub2” repeats under 3 different parent headers |
| 978-3-031-72661-3_19 | Table 3 | c2 | CUB / H | metric | CUB | H | 0.7 | “H” repeats under 3 different parent headers |
| 978-3-031-72661-3_19 | Table 3 | c3 | AwA2 / Sub1 | unknown | unresolved | unresolved | 0.0 | “Sub1” is not a known dataset or metric |
| 978-3-031-72661-3_19 | Table 3 | c4 | AwA2 → SUN / Sub2 | metric | not_reported | Sub2 | 0.7 | “Sub2” repeats under 3 different parent headers |
| 978-3-031-72661-3_19 | Table 3 | c5 | SUN / H | metric | not_reported | H | 0.7 | “H” repeats under 3 different parent headers |
| 978-3-031-72661-3_19 | Table 3 | c6 | AwA2 / Sub1 | unknown | unresolved | unresolved | 0.0 | “Sub1” is not a known dataset or metric |
| 978-3-031-72661-3_19 | Table 3 | c7 | AwA2 → FLO / Sub2 | metric | not_reported | Sub2 | 0.7 | “Sub2” repeats under 3 different parent headers |
| 978-3-031-72661-3_19 | Table 3 | c8 | FLO / H | metric | not_reported | H | 0.7 | “H” repeats under 3 different parent headers |
| 978-3-031-72661-3_19 | Table 5 | c0 | AwA2 / B | metric | not_reported | B | 0.7 | “B” repeats under 4 different parent headers |
| 978-3-031-72661-3_19 | Table 5 | c1 | AwA2 / N | metric | not_reported | N | 0.7 | “N” repeats under 4 different parent headers |
| 978-3-031-72661-3_19 | Table 5 | c2 | AwA2 / H | metric | not_reported | H | 0.7 | “H” repeats under 4 different parent headers |
| 978-3-031-72661-3_19 | Table 5 | c3 | CUB / B | metric | CUB | B | 0.7 | “B” repeats under 4 different parent headers |
| 978-3-031-72661-3_19 | Table 5 | c4 | CUB / N | metric | CUB | N | 0.7 | “N” repeats under 4 different parent headers |
| 978-3-031-72661-3_19 | Table 5 | c5 | CUB / H | metric | CUB | H | 0.7 | “H” repeats under 4 different parent headers |
| 978-3-031-72661-3_19 | Table 5 | c6 | SUN / B | metric | not_reported | B | 0.7 | “B” repeats under 4 different parent headers |
| 978-3-031-72661-3_19 | Table 5 | c7 | SUN / N | metric | not_reported | N | 0.7 | “N” repeats under 4 different parent headers |
| 978-3-031-72661-3_19 | Table 5 | c8 | SUN / H | metric | not_reported | H | 0.7 | “H” repeats under 4 different parent headers |
| 978-3-031-72661-3_19 | Table 5 | c9 | FLO / B | metric | not_reported | B | 0.7 | “B” repeats under 4 different parent headers |
| 978-3-031-72661-3_19 | Table 5 | c10 | FLO / N | metric | not_reported | N | 0.7 | “N” repeats under 4 different parent headers |
| 978-3-031-72661-3_19 | Table 5 | c11 | FLO / H | metric | not_reported | H | 0.7 | “H” repeats under 4 different parent headers |
| 978-3-031-72667-5_13 | Table 6 | c1 | PDD / k mid | condition | not_reported | unresolved | 0.5 | one of 6 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 6 | c2 | PDD / k far | condition | not_reported | unresolved | 0.5 | one of 6 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 6 | c3 | PDD [53] / mIoU | metric | not_reported | mIoU | 0.9 | header names the metric mIoU |
| 978-3-031-72667-5_13 | Table 6 | c6 | RAPiD / k mid | condition | not_reported | unresolved | 0.5 | one of 6 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 6 | c7 | RAPiD / k far | condition | not_reported | unresolved | 0.5 | one of 6 per-category columns (lower-case class names) |
| 978-3-031-72667-5_13 | Table 6 | c8 | RAPiD (ours) / mIoU | metric | not_reported | mIoU | 0.9 | header names the metric mIoU |
| 978-3-031-72983-6_8 | Table 2 | c1 | FairMOT / TASR | metric | MOT17 | SR | 0.9 | header names the metric SR |
| 978-3-031-72983-6_8 | Table 2 | c2 | FairMOT / SATSR | metric | MOT17 | SR | 0.9 | header names the metric SR |
| 978-3-031-72983-6_8 | Table 2 | c3 | MOT15 / FairMOT / IOR | metric | MOT17 | IOR | 0.7 | “IOR” repeats under 3 different parent headers |
| 978-3-031-72983-6_8 | Table 2 | c4 | MOT15 / ByteTrack / TASR | metric | MOT17 | SR | 0.9 | header names the metric SR |
| 978-3-031-72983-6_8 | Table 2 | c5 | ByteTrack / SATSR | metric | MOT17 | SR | 0.9 | header names the metric SR |
| 978-3-031-72983-6_8 | Table 2 | c6 | ByteTrack / IOR | metric | MOT17 | IOR | 0.7 | “IOR” repeats under 3 different parent headers |
| 978-3-031-72983-6_8 | Table 2 | c7 | FairMOT / TASR | metric | MOT17 | SR | 0.9 | header names the metric SR |
| 978-3-031-72983-6_8 | Table 2 | c8 | FairMOT / SATSR | metric | MOT17 | SR | 0.9 | header names the metric SR |
| 978-3-031-72983-6_8 | Table 2 | c9 | MOT17 / FairMOT / IOR | metric | MOT17 | IOR | 0.7 | “IOR” repeats under 3 different parent headers |
| 978-3-031-72983-6_8 | Table 2 | c10 | ByteTrack / TASR | metric | MOT17 | SR | 0.9 | header names the metric SR |
| 978-3-031-72983-6_8 | Table 2 | c11 | ByteTrack / SATSR | metric | MOT17 | SR | 0.9 | header names the metric SR |
| 978-3-031-72983-6_8 | Table 2 | c12 | ByteTrack / IOR | metric | MOT17 | IOR | 0.7 | “IOR” repeats under 3 different parent headers |
| 978-3-031-72983-6_8 | Table 3 | c1 | FairMOT / TASR | metric | MOT20 | SR | 0.9 | header names the metric SR |
| 978-3-031-72983-6_8 | Table 3 | c2 | FairMOT / SATSR | metric | MOT20 | SR | 0.9 | header names the metric SR |
| 978-3-031-72983-6_8 | Table 3 | c3 | MOT20 / FairMOT / IOR | metric | MOT20 | IOR | 0.7 | “IOR” repeats under 3 different parent headers |
| 978-3-031-72983-6_8 | Table 3 | c4 | MOT20 / ByteTrack / TASR | metric | MOT20 | SR | 0.9 | header names the metric SR |
| 978-3-031-72983-6_8 | Table 3 | c5 | ByteTrack / SATSR | metric | MOT20 | SR | 0.9 | header names the metric SR |
| 978-3-031-72983-6_8 | Table 3 | c6 | ByteTrack / IOR | metric | MOT20 | IOR | 0.7 | “IOR” repeats under 3 different parent headers |
| 978-3-031-72983-6_8 | Table 3 | c7 | FairMOT / TASR | metric | MOT20 | SR | 0.9 | header names the metric SR |
| 978-3-031-72983-6_8 | Table 3 | c8 | FairMOT / SATSR | metric | MOT20 | SR | 0.9 | header names the metric SR |
| 978-3-031-72983-6_8 | Table 3 | c9 | BDD100K / FairMOT / IOR | metric | MOT20 | IOR | 0.7 | “IOR” repeats under 3 different parent headers |
| 978-3-031-72983-6_8 | Table 3 | c10 | ByteTrack / TASR | metric | MOT20 | SR | 0.9 | header names the metric SR |
| 978-3-031-72983-6_8 | Table 3 | c11 | ByteTrack / SATSR | metric | MOT20 | SR | 0.9 | header names the metric SR |
| 978-3-031-72983-6_8 | Table 3 | c12 | ByteTrack / IOR | metric | MOT20 | IOR | 0.7 | “IOR” repeats under 3 different parent headers |
| 978-3-031-72983-6_8 | Table 5 | c1 | Attacker / TASR | metric | not_reported | SR | 0.9 | header names the metric SR |
| 978-3-031-72983-6_8 | Table 5 | c2 | Metrics / SATSR | metric | not_reported | SR | 0.9 | header names the metric SR |
| 978-3-031-73113-6_11 | Table 3 | c0 | Accuracy of Evaluators / Models/Human Responses | unknown | unresolved | unresolved | 0.0 | “Models/Human Responses” is not a known dataset or metric |
| 978-3-031-73235-5_25 | Table 1 | c0 | In-Domain / IN1K | unknown | unresolved | unresolved | 0.0 | “IN1K” is not a known dataset or metric |
| 978-3-031-73235-5_25 | Table 1 | c1 | In-Domain / K400 | unknown | unresolved | unresolved | 0.0 | “K400” is not a known dataset or metric |
| 978-3-031-73235-5_25 | Table 1 | c2 | Out-of-Domain / Places-365 | evaluation_dataset | Places365 | mae | 0.9 | header names the dataset Places365 |
| 978-3-031-73235-5_25 | Table 1 | c3 | Out-of-Domain / SSv2 | unknown | unresolved | unresolved | 0.0 | “SSv2” is not a known dataset or metric |
| 978-3-031-73235-5_25 | Table 3 | c1 | separation / Top-1 | metric | ImageNet-1K | Top-1 | 0.9 | header names the metric Top-1 |
| 978-3-031-73235-5_25 | Table 3 | c2 | ImageNet-1K / Top-5 | metric | ImageNet-1K | Top-5 | 0.9 | header names the metric Top-5 |
| 978-3-031-73235-5_25 | Table 3 | c5 | Spatial ImageNet-1K / Augm . Augm. Top-1 | unknown | unresolved | unresolved | 0.0 | “Augm . Augm. Top-1” is not a known dataset or metric |
| 978-3-031-73235-5_25 | Table 3 | c6 | Spatial ImageNet-1K / Top-5 | metric | ImageNet-1K | Top-5 | 0.9 | header names the metric Top-5 |
| 978-3-031-73242-3_18 | Table 2 | c0 | Scanpath / SM ↑ | metric | not_reported | SM | 0.7 | header carries a better-direction arrow (↑/↓): a measure |
| 978-3-031-73242-3_18 | Table 2 | c1 | Scanpath / MM ↑ | metric | not_reported | MM | 0.7 | header carries a better-direction arrow (↑/↓): a measure |
| 978-3-031-73242-3_18 | Table 2 | c2 | Scanpath / SED ↓ | metric | not_reported | SED | 0.7 | header carries a better-direction arrow (↑/↓): a measure |
| 978-3-031-73242-3_18 | Table 2 | c3 | Scanpath / SS ↑ | metric | not_reported | SS | 0.7 | header carries a better-direction arrow (↑/↓): a measure |
| 978-3-031-73242-3_18 | Table 2 | c4 | Scanpath / SemSS ↑ | metric | not_reported | SemSS | 0.7 | header carries a better-direction arrow (↑/↓): a measure |
| 978-3-031-73242-3_18 | Table 2 | c5 | Saliency / ↑ CC ↑ | metric | not_reported | CC | 0.7 | header carries a better-direction arrow (↑/↓): a measure |
| 978-3-031-73242-3_18 | Table 2 | c6 | Saliency / NSS ↑ | metric | not_reported | NSS | 0.7 | header carries a better-direction arrow (↑/↓): a measure |
| 978-3-031-73242-3_18 | Table 2 | c7 | Saliency / AUC ↑ | metric | not_reported | AUC | 0.9 | header names the metric AUC |
| 978-3-031-73242-3_18 | Table 2 | c8 | Saliency / sAUC ↑ | metric | not_reported | sAUC | 0.7 | header carries a better-direction arrow (↑/↓): a measure |
| 978-3-031-73242-3_18 | Table 3 | c4 | Scanpath / MM ↑ | metric | not_reported | MM | 0.7 | header carries a better-direction arrow (↑/↓): a measure |
| 978-3-031-73242-3_18 | Table 3 | c5 | Scanpath / SED ↓ | metric | not_reported | SED | 0.7 | header carries a better-direction arrow (↑/↓): a measure |
| 978-3-031-73242-3_18 | Table 3 | c9 | Saliency / AUC ↑ | metric | not_reported | AUC | 0.9 | header names the metric AUC |
| 978-3-031-73254-6_10 | Table 4 | c3 | ZSIN-image / SR | metric | not_reported | SR | 0.9 | header names the metric SR |
| 978-3-031-73254-6_10 | Table 4 | c4 | ZSIN-image / SPL | metric | not_reported | SPL | 0.7 | “SPL” repeats under 3 different parent headers |
| 978-3-031-73254-6_10 | Table 4 | c5 | ZSIN-text / SR | metric | not_reported | SR | 0.9 | header names the metric SR |
| 978-3-031-73254-6_10 | Table 4 | c6 | ZSIN-text / SPL | metric | not_reported | SPL | 0.7 | “SPL” repeats under 3 different parent headers |
| 978-3-031-73254-6_10 | Table 4 | c7 | ZSON / SR | metric | not_reported | SR | 0.9 | header names the metric SR |
| 978-3-031-73254-6_10 | Table 4 | c8 | ZSON / SPL | metric | not_reported | SPL | 0.7 | “SPL” repeats under 3 different parent headers |
| 978-3-031-73661-2_5 | Table 2 | c1 | Top-1 / Acc(%) | metric | not_reported | Acc | 0.9 | header names the metric Acc |
| 978-3-031-73661-2_5 | Table 2 | c2 | MACs / (G) | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 2 | c3 | Params / (M) | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 2 | c4 | EdgeTPU / Pixel 7 | unknown | unresolved | unresolved | 0.0 | “Pixel 7” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 2 | c5 | EdgeTPU / Pixel 8 | unknown | unresolved | unresolved | 0.0 | “Pixel 8” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 2 | c6 | Samsung S23 / GPU | metric | not_reported | GPU | 0.8 | cost / efficiency measure (parameters, FLOPs, time, memory) |
| 978-3-031-73661-2_5 | Table 7 | c2 | COCO / Val AP | unknown | unresolved | unresolved | 0.0 | “Val AP” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 7 | c3 | MACs / (G) | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 7 | c4 | Params Pixel / (M) latency (ms) | metric | not_reported | latency | 0.8 | cost / efficiency measure (parameters, FLOPs, time, memory) |
| 978-3-031-73661-2_5 | Table 7 | c5 | Pixel 6 CPU / latency (ms) | metric | not_reported | latency | 0.8 | cost / efficiency measure (parameters, FLOPs, time, memory) |
| 978-3-031-73661-2_5 | Table 9 | c0 | IN-1k Only / Only | unknown | unresolved | unresolved | 0.0 | “Only” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 9 | c1 | SOTA / Distill [5] | metric | not_reported | Distill | 0.7 | “Distill” repeats under 2 different parent headers |
| 978-3-031-73661-2_5 | Table 9 | c2 | Our / Distill | metric | not_reported | Distill | 0.7 | “Distill” repeats under 2 different parent headers |
| 978-3-031-73661-2_5 | Table 9 | c3 | Our / IN-1k | unknown | unresolved | unresolved | 0.0 | “IN-1k” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 9 | c4 | Gain / / | unknown | unresolved | unresolved | 0.0 | “/” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 9 | c5 | Over / SOTA | unknown | unresolved | unresolved | 0.0 | “SOTA” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 3 | c0 | down-sampling / KV Top-1 Acc | metric | not_reported | Top-1 Acc | 0.9 | header names the metric Top-1 Acc |
| 978-3-031-73661-2_5 | Table 3 | c1 | is applied / MACs (G) | metric | not_reported | MACs | 0.8 | cost / efficiency measure (parameters, FLOPs, time, memory) |
| 978-3-031-73661-2_5 | Table 3 | c2 | applied at / CPU (ms) | unknown | unresolved | unresolved | 0.0 | “CPU” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 3 | c3 | penultimate / GPU (ms) | metric | not_reported | GPU | 0.8 | cost / efficiency measure (parameters, FLOPs, time, memory) |

## Cột tổng hợp (mean / mAP / Avg) (1)

| bài | bảng | cột | tiêu đề | vai trò | dataset | metric | tin cậy | lý do |
|---|---|---|---|---|---|---|---|---|
| 978-3-031-72652-1_13 | Table 1 | c4 | mAP | aggregate_metric | not_applicable | AP | 0.95 | caption defines it: “mAP is the mean AP across datasets” |

## Dataset / metric mơ hồ (unresolved) (17)

| bài | bảng | cột | tiêu đề | vai trò | dataset | metric | tin cậy | lý do |
|---|---|---|---|---|---|---|---|---|
| 978-3-031-70352-2_23 | Table 1 | c0 | MNIST; | evaluation_dataset | MNIST | unresolved | 0.9 | header names the dataset MNIST |
| 978-3-031-70362-1_20 | Table 1 | c1 | #params | metric | unresolved | #params | 0.8 | cost / efficiency measure (parameters, FLOPs, time, memory) |
| 978-3-031-70362-1_20 | Table 1 | c3 | Clean / Acc. | metric | unresolved | Acc. | 0.9 | header names the metric Acc. |
| 978-3-031-70362-1_20 | Table 1 | c4 | IN-C / Acc. | metric | unresolved | Acc. | 0.9 | header names the metric Acc. |
| 978-3-031-72633-0_5 | Table 2 | c1 | [43] / PQ ↑ | metric | unresolved | PQ | 0.7 | header carries a better-direction arrow (↑/↓): a measure |
| 978-3-031-72646-0_5 | Table 4 | c6 | iRMSE / [1/km] | metric | unresolved | /km] | 0.7 | “/km]” repeats under 2 different parent headers |
| 978-3-031-72652-1_4 | Table 6 | c2 | Dis.Acc(%) | metric | unresolved | Acc | 0.9 | header names the metric Acc |
| 978-3-031-72652-1_4 | Table 6 | c4 | ImageNet-16-120 / Speed-up Dis. Acc(%) | metric | unresolved | Speed-up Dis. Acc | 0.8 | cost / efficiency measure (parameters, FLOPs, time, memory) |
| 978-3-031-72652-1_4 | Table 6 | c5 | ImageNet-16-120 / Time (s) Speed-up | metric | unresolved | Time Speed-up | 0.8 | cost / efficiency measure (parameters, FLOPs, time, memory) |
| 978-3-031-72655-2_9 | Table 2 | c7 | CUB | evaluation_dataset | CUB | unresolved | 0.9 | header names the dataset CUB |
| 978-3-031-72655-2_9 | Table 3 | c7 | CUB | evaluation_dataset | CUB | unresolved | 0.9 | header names the dataset CUB |
| 978-3-031-72661-3_16 | Table 4a | c6 | Top1-Error | metric | unresolved | Top1 | 0.9 | header names the metric Top1 |
| 978-3-031-72661-3_16 | Table 4b | c0 | Top1-Error | metric | unresolved | Top1 | 0.9 | header names the metric Top1 |
| 978-3-031-72661-3_16 | Table 4b | c2 | Top5-Error | metric | unresolved | Top5 | 0.9 | header names the metric Top5 |
| 978-3-031-72661-3_16 | Table 5b | c0 | Top1-Error | metric | unresolved | Top1 | 0.9 | header names the metric Top1 |
| 978-3-031-72661-3_16 | Table 5b | c1 | Top5-Error | metric | unresolved | Top5 | 0.9 | header names the metric Top5 |
| 978-3-031-73650-6_14 | Table 1 | c2 | UCert [%] | metric | unresolved | UCert | 0.85 | caption defines “UCert” as “certified average UAP accuracy” |

## Cột cấu hình huấn luyện (2)

| bài | bảng | cột | tiêu đề | vai trò | dataset | metric | tin cậy | lý do |
|---|---|---|---|---|---|---|---|---|
| 978-3-031-72643-9_23 | Table 1 | c8 | SD+OCR | training_configuration | not_reported | unresolved | 0.6 | header is a combination of short names (training configuration) |
| 978-3-031-72670-5_8 | Table 6 | c2 | DWAP+PF | training_configuration | not_reported | unresolved | 0.6 | header is a combination of short names (training configuration) |

## Vai trò chưa biết (760)

| bài | bảng | cột | tiêu đề | vai trò | dataset | metric | tin cậy | lý do |
|---|---|---|---|---|---|---|---|---|
| 978-3-031-26390-3_40 | Table 1 | c0 | can not reach the merchant. / I some bread with a shelf life of a week, and it has been | unknown | unresolved | unresolved | 0.0 | “I some bread with a shelf life of a week, and it has been” is not a known dataset or metric |
| 978-3-031-26390-3_40 | Table 2 | c0 | #Dialogue | unknown | unresolved | unresolved | 0.0 | “#Dialogue” is not a known dataset or metric |
| 978-3-031-26390-3_40 | Table 2 | c1 | #Utterances | unknown | unresolved | unresolved | 0.0 | “#Utterances” is not a known dataset or metric |
| 978-3-031-26390-3_40 | Table 2 | c2 | #Turn | unknown | unresolved | unresolved | 0.0 | “#Turn” is not a known dataset or metric |
| 978-3-031-26390-3_40 | Table 2 | c3 | #Class | unknown | unresolved | unresolved | 0.0 | “#Class” is not a known dataset or metric |
| 978-3-031-26390-3_40 | Table 3 | c1 | Top-3 | unknown | unresolved | unresolved | 0.0 | “Top-3” is not a known dataset or metric |
| 978-3-031-26390-3_40 | Table 4 | c1 | Top-3 | unknown | unresolved | unresolved | 0.0 | “Top-3” is not a known dataset or metric |
| 978-3-031-26390-3_40 | Table 5 | c0 | node Acc(JD) / 61.20(-5.3%) / 65.60(-0.9%) / 61.40(-5.1%) | unknown | unresolved | unresolved | 0.0 | “61.40(-5.1%)” is not a known dataset or metric |
| 978-3-031-26390-3_40 | Table 5 | c1 | Acc(DailyDialog) / 70.26(-3.44%) / 71.60(-2.1%) / 73.60(-0.1%) | unknown | unresolved | unresolved | 0.0 | “73.60(-0.1%)” is not a known dataset or metric |
| 978-3-031-43412-9_9 | Table 1 | c0 | RPR | unknown | unresolved | unresolved | 0.0 | “RPR” is not a known dataset or metric |
| 978-3-031-43412-9_9 | Table 1 | c1 | MRFR | unknown | unresolved | unresolved | 0.0 | “MRFR” is not a known dataset or metric |
| 978-3-031-43412-9_9 | Table 2 | c0 | RPR | unknown | unresolved | unresolved | 0.0 | “RPR” is not a known dataset or metric |
| 978-3-031-43412-9_9 | Table 2 | c1 | MRFR | unknown | unresolved | unresolved | 0.0 | “MRFR” is not a known dataset or metric |
| 978-3-031-43412-9_9 | Table 3 | c0 | RFR | unknown | unresolved | unresolved | 0.0 | “RFR” is not a known dataset or metric |
| 978-3-031-43412-9_9 | Table 3 | c1 | MRFR | unknown | unresolved | unresolved | 0.0 | “MRFR” is not a known dataset or metric |
| 978-3-031-43412-9_9 | Table 4 | c0 | target RPR | unknown | unresolved | unresolved | 0.0 | “target RPR” is not a known dataset or metric |
| 978-3-031-43412-9_9 | Table 4 | c1 | MRFR | unknown | unresolved | unresolved | 0.0 | “MRFR” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 3 | c0 | The / The / ica / was | unknown | unresolved | unresolved | 0.0 | “was” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 3 | c1 | Incon- Coarse Incon- Fine-grained / sistency sistent Entity Inconsistent / Type Type Entity Type / is a reboot of the King Negation enter-tainment brand / franchise and serves as the / film in Legendary’s Mon- / . / stars Danny Glover, Set Based name musician / Hackman, Anjel- / Huston, Bill Murray, / Paltrow, Ben / Luke Wilson, and / Wilson . / began her career as a Simple time age / fashion model when she / three, and was later fea- / the soap opera Another / for a year when she was | unknown | unresolved | unresolved | 0.0 | “for a year when she was” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 4 | c0 | Min | unknown | unresolved | unresolved | 0.0 | “Min” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 4 | c1 | Avg | unknown | unresolved | unresolved | 0.0 | “Avg” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 4 | c2 | Max | unknown | unresolved | unresolved | 0.0 | “Max” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 1 | c0 | #Samples | unknown | unresolved | unresolved | 0.0 | “#Samples” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 1 | c1 | Explanations #Classes Inconsistency localized? | unknown | unresolved | unresolved | 0.0 | “Explanations #Classes Inconsistency localized?” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 6 | c0 | Source | unknown | unresolved | unresolved | 0.0 | “Source” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 6 | c1 | Exact / Relation | unknown | unresolved | unresolved | 0.0 | “Relation” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 6 | c3 | Context Span | unknown | unresolved | unresolved | 0.0 | “Context Span” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 6 | c4 | Span Source | unknown | unresolved | unresolved | 0.0 | “Span Source” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 6 | c5 | Relation | unknown | unresolved | unresolved | 0.0 | “Relation” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 6 | c7 | Context Span | unknown | unresolved | unresolved | 0.0 | “Context Span” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 11 | c0 | Taxonomic Relations | unknown | unresolved | unresolved | 0.0 | “Taxonomic Relations” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 11 | c1 | Predicted / Negation | unknown | unresolved | unresolved | 0.0 | “Negation” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 11 | c2 | Predicted / Set Based | unknown | unresolved | unresolved | 0.0 | “Set Based” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 11 | c3 | Gradable | unknown | unresolved | unresolved | 0.0 | “Gradable” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 11 | c4 | Simple | unknown | unresolved | unresolved | 0.0 | “Simple” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 12 | c0 | Taxonomic Relations | unknown | unresolved | unresolved | 0.0 | “Taxonomic Relations” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 12 | c1 | Predicted / Negation | unknown | unresolved | unresolved | 0.0 | “Negation” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 12 | c2 | Predicted / Set Based | unknown | unresolved | unresolved | 0.0 | “Set Based” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 12 | c3 | Gradable | unknown | unresolved | unresolved | 0.0 | “Gradable” is not a known dataset or metric |
| 978-3-031-43418-1_25 | Table 12 | c4 | Simple | unknown | unresolved | unresolved | 0.0 | “Simple” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 1 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-43418-1_4 | Table 1 | c1 | Class | unknown | unresolved | unresolved | 0.0 | “Class” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 1 | c2 | Training | unknown | unresolved | unresolved | 0.0 | “Training” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 1 | c3 | Testing | unknown | unresolved | unresolved | 0.0 | “Testing” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 1 | c4 | Total Class | unknown | unresolved | unresolved | 0.0 | “Total Class” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 1 | c5 | Class per image | unknown | unresolved | unresolved | 0.0 | “Class per image” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 3 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-43418-1_4 | Table 3 | c1 | ( | unknown | unresolved | unresolved | 0.0 | “(” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 3 | c2 | S tr , | unknown | unresolved | unresolved | 0.0 | “S tr” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 3 | c3 | S te ) | unknown | unresolved | unresolved | 0.0 | “S te )” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 3 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-43418-1_4 | Table 3 | c5 | Backbone | unknown | unresolved | unresolved | 0.0 | “Backbone” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 3 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-43418-1_4 | Table 3 | c8 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-43418-1_4 | Table 3 | c9 | C-P | unknown | unresolved | unresolved | 0.0 | “C-P” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 3 | c15 | top-3 / C-P | unknown | unresolved | unresolved | 0.0 | “C-P” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 3 | c18 | top-3 | unknown | unresolved | unresolved | 0.0 | “top-3” is not a known dataset or metric |
| 978-3-031-43418-1_4 | Table 3 | c19 | top-3 | unknown | unresolved | unresolved | 0.0 | “top-3” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 1 | c0 | # Channels | unknown | unresolved | unresolved | 0.0 | “# Channels” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 1 | c1 | # Trials | unknown | unresolved | unresolved | 0.0 | “# Trials” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 2 | c0 | Values / (L1=0.01, | unknown | unresolved | unresolved | 0.0 | “(L1=0.01” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 2 | c1 | (L1=0.01, | unknown | unresolved | unresolved | 0.0 | “(L1=0.01” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 2 | c2 | (L1=0.01, | unknown | unresolved | unresolved | 0.0 | “(L1=0.01” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 2 | c3 | L2=0.01) | unknown | unresolved | unresolved | 0.0 | “L2=0.01)” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 2 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-43427-3_23 | Table 2 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-43427-3_23 | Table 2 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-43427-3_23 | Table 2 | c7 | Selected / M | unknown | unresolved | unresolved | 0.0 | “M” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 2 | c8 | Selected | unknown | unresolved | unresolved | 0.0 | “Selected” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 2 | c9 | Selected / Z | unknown | unresolved | unresolved | 0.0 | “Z” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 2 | c10 | Selected | unknown | unresolved | unresolved | 0.0 | “Selected” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 4 | c0 | Present work | unknown | unresolved | unresolved | 0.0 | “Present work” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 4 | c1 | Schaffelhofer, 2015 | unknown | unresolved | unresolved | 0.0 | “Schaffelhofer, 2015” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 4 | c2 | Fabiani, 2021 | unknown | unresolved | unresolved | 0.0 | “Fabiani, 2021” is not a known dataset or metric |
| 978-3-031-43427-3_23 | Table 5 | c0 | Training + validation set | unknown | unresolved | unresolved | 0.0 | “Training + validation set” is not a known dataset or metric |
| 978-3-031-70352-2_16 | Table 2 | c1 | Label ratio | unknown | unresolved | unresolved | 0.0 | “Label ratio” is not a known dataset or metric |
| 978-3-031-70352-2_23 | Table 1 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70352-2_23 | Table 2 | c1 | Best 10% | unknown | unresolved | unresolved | 0.0 | “Best 10%” is not a known dataset or metric |
| 978-3-031-70352-2_23 | Table 2 | c2 | Worst 10% | unknown | unresolved | unresolved | 0.0 | “Worst 10%” is not a known dataset or metric |
| 978-3-031-70352-2_23 | Table 2 | c3 | 10% Variance | unknown | unresolved | unresolved | 0.0 | “10% Variance” is not a known dataset or metric |
| 978-3-031-70352-2_23 | Table 3 | c0 | Setting / MNIST(MLP) | unknown | unresolved | unresolved | 0.0 | “MNIST(MLP)” is not a known dataset or metric |
| 978-3-031-70352-2_23 | Table 3 | c1 | MNIST(CNN) | unknown | unresolved | unresolved | 0.0 | “MNIST(CNN)” is not a known dataset or metric |
| 978-3-031-70352-2_23 | Table 3 | c2 | CIFAR-10(MLP) | unknown | unresolved | unresolved | 0.0 | “CIFAR-10(MLP)” is not a known dataset or metric |
| 978-3-031-70352-2_23 | Table 3 | c3 | CIFAR-10(CNN) | unknown | unresolved | unresolved | 0.0 | “CIFAR-10(CNN)” is not a known dataset or metric |
| 978-3-031-70352-2_23 | Table 4 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70352-2_23 | Table 4 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70352-2_23 | Table 4 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70352-2_23 | Table 4 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70352-2_23 | Table 4 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70352-2_24 | Table 1 | c1 | Rank Method | unknown | unresolved | unresolved | 0.0 | “Rank Method” is not a known dataset or metric |
| 978-3-031-70352-2_24 | Table 1 | c3 | Rank Method | unknown | unresolved | unresolved | 0.0 | “Rank Method” is not a known dataset or metric |
| 978-3-031-70352-2_24 | Table 1 | c5 | Rank | unknown | unresolved | unresolved | 0.0 | “Rank” is not a known dataset or metric |
| 978-3-031-70352-2_24 | Table 2 | c1 | Rank Method | unknown | unresolved | unresolved | 0.0 | “Rank Method” is not a known dataset or metric |
| 978-3-031-70352-2_24 | Table 2 | c3 | Rank Method | unknown | unresolved | unresolved | 0.0 | “Rank Method” is not a known dataset or metric |
| 978-3-031-70352-2_24 | Table 2 | c5 | Rank | unknown | unresolved | unresolved | 0.0 | “Rank” is not a known dataset or metric |
| 978-3-031-70352-2_24 | Table 3 | c1 | Rank Method | unknown | unresolved | unresolved | 0.0 | “Rank Method” is not a known dataset or metric |
| 978-3-031-70352-2_24 | Table 3 | c3 | Rank Method | unknown | unresolved | unresolved | 0.0 | “Rank Method” is not a known dataset or metric |
| 978-3-031-70352-2_24 | Table 3 | c5 | Rank | unknown | unresolved | unresolved | 0.0 | “Rank” is not a known dataset or metric |
| 978-3-031-70352-2_24 | Table 4 | c1 | Rank Method | unknown | unresolved | unresolved | 0.0 | “Rank Method” is not a known dataset or metric |
| 978-3-031-70352-2_24 | Table 4 | c3 | Rank Method | unknown | unresolved | unresolved | 0.0 | “Rank Method” is not a known dataset or metric |
| 978-3-031-70352-2_24 | Table 4 | c5 | Rank | unknown | unresolved | unresolved | 0.0 | “Rank” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 1 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70362-1_20 | Table 1 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70362-1_20 | Table 1 | c5 | Robust / Black | unknown | unresolved | unresolved | 0.0 | “Black” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 1 | c6 | accuracy under / Bernoulli | unknown | unresolved | unresolved | 0.0 | “Bernoulli” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 1 | c7 | under patch / Sparse-RS | unknown | unresolved | unresolved | 0.0 | “Sparse-RS” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 1 | c8 | occlusion / IN-Patch | unknown | unresolved | unresolved | 0.0 | “IN-Patch” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 2 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70362-1_20 | Table 2 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70362-1_20 | Table 2 | c4 | Robust / Black | unknown | unresolved | unresolved | 0.0 | “Black” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 2 | c5 | accuracy under / Bernoulli | unknown | unresolved | unresolved | 0.0 | “Bernoulli” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 2 | c6 | under patch / Sparse-RS | unknown | unresolved | unresolved | 0.0 | “Sparse-RS” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 2 | c7 | occlusion / IN-Patch | unknown | unresolved | unresolved | 0.0 | “IN-Patch” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 3 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70362-1_20 | Table 3 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70362-1_20 | Table 3 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70362-1_20 | Table 3 | c6 | Robust / Black | unknown | unresolved | unresolved | 0.0 | “Black” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 3 | c7 | accuracy under / Bernoulli | unknown | unresolved | unresolved | 0.0 | “Bernoulli” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 3 | c8 | under patch / Sparse-RS | unknown | unresolved | unresolved | 0.0 | “Sparse-RS” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 3 | c9 | occlusion / IN-Patch | unknown | unresolved | unresolved | 0.0 | “IN-Patch” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 4 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70362-1_20 | Table 4 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70362-1_20 | Table 4 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70362-1_20 | Table 4 | c7 | Robust / Sparse-RS | unknown | unresolved | unresolved | 0.0 | “Sparse-RS” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 4 | c9 | under / IN-Patch | unknown | unresolved | unresolved | 0.0 | “IN-Patch” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 4 | c10 | UAPs | unknown | unresolved | unresolved | 0.0 | “UAPs” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 5 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70362-1_20 | Table 5 | c1 | Data augmentation / during compression | unknown | unresolved | unresolved | 0.0 | “during compression” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 5 | c2 | Data augmentation / during compression | unknown | unresolved | unresolved | 0.0 | “during compression” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 5 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70362-1_20 | Table 5 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-70362-1_20 | Table 5 | c7 | Robust / Sparse-RS | unknown | unresolved | unresolved | 0.0 | “Sparse-RS” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 5 | c9 | under / IN-Patch | unknown | unresolved | unresolved | 0.0 | “IN-Patch” is not a known dataset or metric |
| 978-3-031-70362-1_20 | Table 5 | c10 | UAPs | unknown | unresolved | unresolved | 0.0 | “UAPs” is not a known dataset or metric |
| 978-3-031-70381-2_19 | Table 1 | c1 | Value | unknown | unresolved | unresolved | 0.0 | “Value” is not a known dataset or metric |
| 978-3-031-70381-2_19 | Table 2 | c0 | Sim. Rate | unknown | unresolved | unresolved | 0.0 | “Sim. Rate” is not a known dataset or metric |
| 978-3-031-70381-2_19 | Table 2 | c2 | Case / GD+ | unknown | unresolved | unresolved | 0.0 | “GD+” is not a known dataset or metric |
| 978-3-031-70381-2_19 | Table 2 | c4 | Sim. Rate | unknown | unresolved | unresolved | 0.0 | “Sim. Rate” is not a known dataset or metric |
| 978-3-031-70381-2_19 | Table 2 | c6 | Case / GD+ | unknown | unresolved | unresolved | 0.0 | “GD+” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 1 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72381-0_10 | Table 1 | c1 | Mitochondrial Dysfunction | unknown | unresolved | unresolved | 0.0 | “Mitochondrial Dysfunction” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 2 | c0 | N | unknown | unresolved | unresolved | 0.0 | “N” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 2 | c1 | Active | unknown | unresolved | unresolved | 0.0 | “Active” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 2 | c2 | Inactive | unknown | unresolved | unresolved | 0.0 | “Inactive” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 2 | c3 | Active % | unknown | unresolved | unresolved | 0.0 | “Active %” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 2 | c4 | Inactive % | unknown | unresolved | unresolved | 0.0 | “Inactive %” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 2 | c5 | N of Assays | unknown | unresolved | unresolved | 0.0 | “N of Assays” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 3 | c0 | All dataset | unknown | unresolved | unresolved | 0.0 | “All dataset” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 3 | c1 | Training | unknown | unresolved | unresolved | 0.0 | “Training” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 3 | c2 | set Validation set | unknown | unresolved | unresolved | 0.0 | “set Validation set” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 3 | c3 | Holdout set | unknown | unresolved | unresolved | 0.0 | “Holdout set” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 4 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72381-0_10 | Table 4 | c1 | Output | unknown | unresolved | unresolved | 0.0 | “Output” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 4 | c2 | Shape | unknown | unresolved | unresolved | 0.0 | “Shape” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 4 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72381-0_10 | Table 5 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72381-0_10 | Table 5 | c1 | BA | unknown | unresolved | unresolved | 0.0 | “BA” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 5 | c3 | Holdout / Sens | unknown | unresolved | unresolved | 0.0 | “Sens” is not a known dataset or metric |
| 978-3-031-72381-0_10 | Table 5 | c4 | Set / Spec | unknown | unresolved | unresolved | 0.0 | “Spec” is not a known dataset or metric |
| 978-3-031-72624-8_3 | Table 1 | c0 | Image Size | unknown | unresolved | unresolved | 0.0 | “Image Size” is not a known dataset or metric |
| 978-3-031-72624-8_3 | Table 2a | c1 | Instance / Schedule AP b | unknown | unresolved | unresolved | 0.0 | “Schedule AP b” is not a known dataset or metric |
| 978-3-031-72624-8_3 | Table 2b | c1 | Object Detection and / Schedule AP b | unknown | unresolved | unresolved | 0.0 | “Schedule AP b” is not a known dataset or metric |
| 978-3-031-72624-8_3 | Table 2c | c1 | Decoder-Based / Epoch | unknown | unresolved | unresolved | 0.0 | “Epoch” is not a known dataset or metric |
| 978-3-031-72624-8_3 | Table 3a | c3 | mAcc | unknown | unresolved | unresolved | 0.0 | “mAcc” is not a known dataset or metric |
| 978-3-031-72624-8_3 | Table 3b | c0 | Semantic / Iterations | unknown | unresolved | unresolved | 0.0 | “Iterations” is not a known dataset or metric |
| 978-3-031-72624-8_3 | Table 3b | c3 | mAcc | unknown | unresolved | unresolved | 0.0 | “mAcc” is not a known dataset or metric |
| 978-3-031-72624-8_3 | Table 4 | c0 | Epochs | unknown | unresolved | unresolved | 0.0 | “Epochs” is not a known dataset or metric |
| 978-3-031-72624-8_3 | Table 5 | c0 | #Token | unknown | unresolved | unresolved | 0.0 | “#Token” is not a known dataset or metric |
| 978-3-031-72624-8_3 | Table 5 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2a | c0 | LID FE OPT PDF H cw | unknown | unresolved | unresolved | 0.0 | “LID FE OPT PDF H cw” is not a known dataset or metric |
| 978-3-031-72630-9_7 | Table 2a | c2 | H ow | unknown | unresolved | unresolved | 0.0 | “H ow” is not a known dataset or metric |
| 978-3-031-72630-9_7 | Table 2b | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2b | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2b | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2b | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2c | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2c | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2c | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2c | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2d | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2d | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2d | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2d | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2e | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2e | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2e | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 2e | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 3 | c1 | y H cw | unknown | unresolved | unresolved | 0.0 | “y H cw” is not a known dataset or metric |
| 978-3-031-72630-9_7 | Table 3 | c3 | H ow | unknown | unresolved | unresolved | 0.0 | “H ow” is not a known dataset or metric |
| 978-3-031-72630-9_7 | Table 4 | c0 | H cw | unknown | unresolved | unresolved | 0.0 | “H cw” is not a known dataset or metric |
| 978-3-031-72630-9_7 | Table 4 | c2 | H ow | unknown | unresolved | unresolved | 0.0 | “H ow” is not a known dataset or metric |
| 978-3-031-72630-9_7 | Table 5 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72630-9_7 | Table 5 | c3 | H cw | unknown | unresolved | unresolved | 0.0 | “H cw” is not a known dataset or metric |
| 978-3-031-72630-9_7 | Table 5 | c5 | H ow | unknown | unresolved | unresolved | 0.0 | “H ow” is not a known dataset or metric |
| 978-3-031-72630-9_7 | Table 6 | c4 | H cw | unknown | unresolved | unresolved | 0.0 | “H cw” is not a known dataset or metric |
| 978-3-031-72630-9_7 | Table 6 | c6 | H ow | unknown | unresolved | unresolved | 0.0 | “H ow” is not a known dataset or metric |
| 978-3-031-72633-0_12 | Table 1 | c0 | # / (source) / 24 / 60 / 91 | unknown | unresolved | unresolved | 0.0 | “91” is not a known dataset or metric |
| 978-3-031-72633-0_12 | Table 1 | c1 | Emotion: / Subjects (F)ree / / (N)atural / (S)cripted? / (P)rescribed / (new) (S) (P) / (new) (S) (P) / (new) (S) (P) | unknown | unresolved | unresolved | 0.0 | “(new) (S) (P)” is not a known dataset or metric |
| 978-3-031-72633-0_12 | Table 1 | c2 | (R)eal / / #Face / / (S)elf- / / Reenact. / (C)ross-reenact.? / (R) only N/A / (R) only N/A / (R) only N/A | unknown | unresolved | unresolved | 0.0 | “(R) only N/A” is not a known dataset or metric |
| 978-3-031-72633-0_12 | Table 1 | c3 | Avg. Videos / per Subject / 120 (R) / 720 (R) / 81 (R) | unknown | unresolved | unresolved | 0.0 | “81 (R)” is not a known dataset or metric |
| 978-3-031-72633-0_12 | Table 1 | c4 | # Face- / reenact. / Generators / N/A / N/A / N/A | unknown | unresolved | unresolved | 0.0 | “N/A” is not a known dataset or metric |
| 978-3-031-72633-0_12 | Table 2 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72633-0_12 | Table 2 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72633-0_5 | Table 3 | c0 | # Iters | unknown | unresolved | unresolved | 0.0 | “# Iters” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 1 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72633-0_9 | Table 1 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72633-0_9 | Table 1 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72633-0_9 | Table 3 | c0 | #Img | unknown | unresolved | unresolved | 0.0 | “#Img” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 3 | c1 | C100 | unknown | unresolved | unresolved | 0.0 | “C100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 3 | c2 | IN100 | unknown | unresolved | unresolved | 0.0 | “IN100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 4 | c0 | C100 | unknown | unresolved | unresolved | 0.0 | “C100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 4 | c1 | IN100 | unknown | unresolved | unresolved | 0.0 | “IN100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 2 | c0 | #Img | unknown | unresolved | unresolved | 0.0 | “#Img” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 2 | c1 | C100 | unknown | unresolved | unresolved | 0.0 | “C100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 2 | c2 | IN100 | unknown | unresolved | unresolved | 0.0 | “IN100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 5 | c0 | ∆ | unknown | unresolved | unresolved | 0.0 | “∆” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 5 | c1 | C100 | unknown | unresolved | unresolved | 0.0 | “C100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 5 | c2 | IN100 | unknown | unresolved | unresolved | 0.0 | “IN100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 6 | c0 | σ | unknown | unresolved | unresolved | 0.0 | “σ” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 6 | c1 | C100 | unknown | unresolved | unresolved | 0.0 | “C100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 6 | c2 | IN100 | unknown | unresolved | unresolved | 0.0 | “IN100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 7 | c0 | L | unknown | unresolved | unresolved | 0.0 | “L” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 7 | c1 | C100 | unknown | unresolved | unresolved | 0.0 | “C100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 7 | c2 | IN100 | unknown | unresolved | unresolved | 0.0 | “IN100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 9 | c0 | C100 | unknown | unresolved | unresolved | 0.0 | “C100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 8 | c0 | #Img | unknown | unresolved | unresolved | 0.0 | “#Img” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 8 | c2 | ViT-B | unknown | unresolved | unresolved | 0.0 | “ViT-B” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 10 | c0 | Search | unknown | unresolved | unresolved | 0.0 | “Search” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 10 | c1 | Render | unknown | unresolved | unresolved | 0.0 | “Render” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 10 | c2 | Total | unknown | unresolved | unresolved | 0.0 | “Total” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 13 | c0 | #OrgImg | unknown | unresolved | unresolved | 0.0 | “#OrgImg” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 13 | c2 | C10 | unknown | unresolved | unresolved | 0.0 | “C10” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 13 | c3 | C100 | unknown | unresolved | unresolved | 0.0 | “C100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 13 | c4 | Cars | unknown | unresolved | unresolved | 0.0 | “Cars” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 13 | c5 | Flowers | unknown | unresolved | unresolved | 0.0 | “Flowers” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 13 | c6 | VOC12 | unknown | unresolved | unresolved | 0.0 | “VOC12” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 13 | c7 | P30 | unknown | unresolved | unresolved | 0.0 | “P30” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 13 | c8 | IN100 | unknown | unresolved | unresolved | 0.0 | “IN100” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 13 | c9 | Mean | unknown | unresolved | unresolved | 0.0 | “Mean” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 14 | c0 | #OrgImg | unknown | unresolved | unresolved | 0.0 | “#OrgImg” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 14 | c2 | Retino | unknown | unresolved | unresolved | 0.0 | “Retino” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 14 | c3 | Resisc45 | unknown | unresolved | unresolved | 0.0 | “Resisc45” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 14 | c4 | Camelyon | unknown | unresolved | unresolved | 0.0 | “Camelyon” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 14 | c5 | CLEVR-C | unknown | unresolved | unresolved | 0.0 | “CLEVR-C” is not a known dataset or metric |
| 978-3-031-72633-0_9 | Table 14 | c6 | sNORB-A | unknown | unresolved | unresolved | 0.0 | “sNORB-A” is not a known dataset or metric |
| 978-3-031-72640-8_27 | Table 1 | c3 | Human3.6M / PA-MPJPE | unknown | unresolved | unresolved | 0.0 | “PA-MPJPE” is not a known dataset or metric |
| 978-3-031-72640-8_27 | Table 1 | c4 | Human3.6M / MPJPE | unknown | unresolved | unresolved | 0.0 | “MPJPE” is not a known dataset or metric |
| 978-3-031-72640-8_27 | Table 2 | c6 | PVE | unknown | unresolved | unresolved | 0.0 | “PVE” is not a known dataset or metric |
| 978-3-031-72640-8_27 | Table 3 | c2 | PVE | unknown | unresolved | unresolved | 0.0 | “PVE” is not a known dataset or metric |
| 978-3-031-72640-8_27 | Table 4 | c1 | PA-MPJPE | unknown | unresolved | unresolved | 0.0 | “PA-MPJPE” is not a known dataset or metric |
| 978-3-031-72640-8_27 | Table 4 | c3 | PVE | unknown | unresolved | unresolved | 0.0 | “PVE” is not a known dataset or metric |
| 978-3-031-72640-8_27 | Table 4 | c4 | Human3.6M / PA-MPJPE | unknown | unresolved | unresolved | 0.0 | “PA-MPJPE” is not a known dataset or metric |
| 978-3-031-72640-8_27 | Table 5 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72640-8_27 | Table 5 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72640-8_27 | Table 5 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72640-8_27 | Table 5 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72640-8_27 | Table 5 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72640-8_27 | Table 6 | c0 | PA-MPJPE | unknown | unresolved | unresolved | 0.0 | “PA-MPJPE” is not a known dataset or metric |
| 978-3-031-72640-8_27 | Table 6 | c2 | PVE | unknown | unresolved | unresolved | 0.0 | “PVE” is not a known dataset or metric |
| 978-3-031-72640-8_27 | Table 6 | c3 | Human3.6M / PA-MPJPE | unknown | unresolved | unresolved | 0.0 | “PA-MPJPE” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 2 | c0 | MME | unknown | unresolved | unresolved | 0.0 | “MME” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 2 | c1 | MMBench | unknown | unresolved | unresolved | 0.0 | “MMBench” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 2 | c2 | MM-Vet | unknown | unresolved | unresolved | 0.0 | “MM-Vet” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 4 | c0 | Harmless Rate | unknown | unresolved | unresolved | 0.0 | “Harmless Rate” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 5 | c0 | MME | unknown | unresolved | unresolved | 0.0 | “MME” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 5 | c1 | MM-Vet | unknown | unresolved | unresolved | 0.0 | “MM-Vet” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 5 | c2 | MMBench | unknown | unresolved | unresolved | 0.0 | “MMBench” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 6 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72643-9_23 | Table 6 | c1 | MME-P | unknown | unresolved | unresolved | 0.0 | “MME-P” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 6 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72643-9_23 | Table 6 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72643-9_23 | Table 6 | c4 | MME-C | unknown | unresolved | unresolved | 0.0 | “MME-C” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 6 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72643-9_23 | Table 6 | c6 | MMBench | unknown | unresolved | unresolved | 0.0 | “MMBench” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 6 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72643-9_23 | Table 1 | c0 | Text / only | unknown | unresolved | unresolved | 0.0 | “only” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 1 | c1 | Direct | unknown | unresolved | unresolved | 0.0 | “Direct” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 1 | c2 | SD | unknown | unresolved | unresolved | 0.0 | “SD” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 1 | c3 | ECSO | unknown | unresolved | unresolved | 0.0 | “ECSO” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 1 | c4 | Direct | unknown | unresolved | unresolved | 0.0 | “Direct” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 1 | c5 | OCR | unknown | unresolved | unresolved | 0.0 | “OCR” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 1 | c6 | ECSO | unknown | unresolved | unresolved | 0.0 | “ECSO” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 1 | c7 | Direct | unknown | unresolved | unresolved | 0.0 | “Direct” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 1 | c9 | ECSO | unknown | unresolved | unresolved | 0.0 | “ECSO” is not a known dataset or metric |
| 978-3-031-72643-9_23 | Table 3 | c6 | MMBench | unknown | unresolved | unresolved | 0.0 | “MMBench” is not a known dataset or metric |
| 978-3-031-72646-0_10 | Table 1 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_10 | Table 1 | c1 | Student Teacher / Modality Modality | unknown | unresolved | unresolved | 0.0 | “Modality Modality” is not a known dataset or metric |
| 978-3-031-72646-0_10 | Table 1 | c2 | Backbone Epochs | unknown | unresolved | unresolved | 0.0 | “Backbone Epochs” is not a known dataset or metric |
| 978-3-031-72646-0_10 | Table 4b | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_10 | Table 4b | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_10 | Table 4b | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_10 | Table 4b | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_10 | Table 4c | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_10 | Table 4c | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_10 | Table 4c | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_10 | Table 4c | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_10 | Table 5a | c4 | methods / Method | unknown | unresolved | unresolved | 0.0 | “Method” is not a known dataset or metric |
| 978-3-031-72646-0_10 | Table 5b | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 1 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 1 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 1 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 1 | c3 | 1-shot | unknown | unresolved | unresolved | 0.0 | “1-shot” is not a known dataset or metric |
| 978-3-031-72646-0_24 | Table 1 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 1 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 1 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 1 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 1 | c8 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 1 | c9 | 5-shot | unknown | unresolved | unresolved | 0.0 | “5-shot” is not a known dataset or metric |
| 978-3-031-72646-0_24 | Table 1 | c10 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 1 | c11 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 2 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 2 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 2 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 2 | c3 | 1-shot | unknown | unresolved | unresolved | 0.0 | “1-shot” is not a known dataset or metric |
| 978-3-031-72646-0_24 | Table 2 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 2 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 2 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 2 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 2 | c8 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 2 | c9 | 5-shot | unknown | unresolved | unresolved | 0.0 | “5-shot” is not a known dataset or metric |
| 978-3-031-72646-0_24 | Table 2 | c10 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 2 | c11 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 3 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 3 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 3 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 3 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 3 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 4 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 4 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 4 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 4 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 4 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_24 | Table 4 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 3 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 3 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 3 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 3 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 3 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 3 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 3 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 3 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 3 | c8 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 3 | c9 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 3 | c10 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 3 | c11 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 4 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 4 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 4 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 4 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 4 | c4 | NYUv2 / RMSE / [m] | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 4 | c5 | [32] / REL | unknown | unresolved | unresolved | 0.0 | “REL” is not a known dataset or metric |
| 978-3-031-72646-0_5 | Table 4 | c8 | [45] / RMSE / [mm] | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 4 | c9 | MAE / [mm] | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_5 | Table 5 | c0 | Metrics / Methods | unknown | unresolved | unresolved | 0.0 | “Methods” is not a known dataset or metric |
| 978-3-031-72646-0_5 | Table 5 | c5 | Inference Time / Total | unknown | unresolved | unresolved | 0.0 | “Total” is not a known dataset or metric |
| 978-3-031-72646-0_5 | Table 5 | c6 | Inference Time / Backbone | unknown | unresolved | unresolved | 0.0 | “Backbone” is not a known dataset or metric |
| 978-3-031-72646-0_5 | Table 5 | c7 | Inference Time (ms) / GRU | unknown | unresolved | unresolved | 0.0 | “GRU” is not a known dataset or metric |
| 978-3-031-72646-0_5 | Table 5 | c8 | DDI | unknown | unresolved | unresolved | 0.0 | “DDI” is not a known dataset or metric |
| 978-3-031-72646-0_5 | Table 5 | c9 | Mem / (GB) | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72646-0_7 | Table 3 | c0 | Epsilon | unknown | unresolved | unresolved | 0.0 | “Epsilon” is not a known dataset or metric |
| 978-3-031-72646-0_7 | Table 3 | c1 | Scaling | unknown | unresolved | unresolved | 0.0 | “Scaling” is not a known dataset or metric |
| 978-3-031-72646-0_7 | Table 3 | c2 | DDIM | unknown | unresolved | unresolved | 0.0 | “DDIM” is not a known dataset or metric |
| 978-3-031-72646-0_7 | Table 3 | c3 | DDIM | unknown | unresolved | unresolved | 0.0 | “DDIM” is not a known dataset or metric |
| 978-3-031-72646-0_7 | Table 3 | c4 | Respacing | unknown | unresolved | unresolved | 0.0 | “Respacing” is not a known dataset or metric |
| 978-3-031-72646-0_7 | Table 3 | c5 | DPM-Solver | unknown | unresolved | unresolved | 0.0 | “DPM-Solver” is not a known dataset or metric |
| 978-3-031-72646-0_7 | Table 3 | c6 | DPM-Solver | unknown | unresolved | unresolved | 0.0 | “DPM-Solver” is not a known dataset or metric |
| 978-3-031-72646-0_7 | Table 3 | c7 | DPM-Solver | unknown | unresolved | unresolved | 0.0 | “DPM-Solver” is not a known dataset or metric |
| 978-3-031-72646-0_7 | Table 4 | c0 | Beta / α | unknown | unresolved | unresolved | 0.0 | “α” is not a known dataset or metric |
| 978-3-031-72646-0_7 | Table 4 | c1 | Distribution / β | unknown | unresolved | unresolved | 0.0 | “β” is not a known dataset or metric |
| 978-3-031-72646-0_7 | Table 4 | c3 | AFHQ-D / sFID | unknown | unresolved | unresolved | 0.0 | “sFID” is not a known dataset or metric |
| 978-3-031-72646-0_7 | Table 5 | c0 | ScheduleDDPMB-TTDM | unknown | unresolved | unresolved | 0.0 | “ScheduleDDPMB-TTDM” is not a known dataset or metric |
| 978-3-031-72646-0_7 | Table 5 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72649-1_8 | Table 1 | c0 | #Img | unknown | unresolved | unresolved | 0.0 | “#Img” is not a known dataset or metric |
| 978-3-031-72649-1_8 | Table 1 | c1 | #Inst | unknown | unresolved | unresolved | 0.0 | “#Inst” is not a known dataset or metric |
| 978-3-031-72649-1_8 | Table 1 | c2 | #ID | unknown | unresolved | unresolved | 0.0 | “#ID” is not a known dataset or metric |
| 978-3-031-72649-1_8 | Table 4 | c0 | Det. | unknown | unresolved | unresolved | 0.0 | “Det.” is not a known dataset or metric |
| 978-3-031-72649-1_8 | Table 4 | c1 | OCHuman / Seg. | unknown | unresolved | unresolved | 0.0 | “Seg.” is not a known dataset or metric |
| 978-3-031-72649-1_8 | Table 4 | c3 | Det. | unknown | unresolved | unresolved | 0.0 | “Det.” is not a known dataset or metric |
| 978-3-031-72649-1_8 | Table 4 | c4 | OCHuman / Seg. | unknown | unresolved | unresolved | 0.0 | “Seg.” is not a known dataset or metric |
| 978-3-031-72649-1_8 | Table 6 | c1 | IDF1 | unknown | unresolved | unresolved | 0.0 | “IDF1” is not a known dataset or metric |
| 978-3-031-72649-1_8 | Table 6 | c2 | MOTA | unknown | unresolved | unresolved | 0.0 | “MOTA” is not a known dataset or metric |
| 978-3-031-72649-1_8 | Table 7 | c0 | Det. | unknown | unresolved | unresolved | 0.0 | “Det.” is not a known dataset or metric |
| 978-3-031-72649-1_8 | Table 7 | c1 | Kpt. | unknown | unresolved | unresolved | 0.0 | “Kpt.” is not a known dataset or metric |
| 978-3-031-72652-1_13 | Table 2 | c0 | C | unknown | unresolved | unresolved | 0.0 | “C” is not a known dataset or metric |
| 978-3-031-72652-1_13 | Table 2 | c1 | L | unknown | unresolved | unresolved | 0.0 | “L” is not a known dataset or metric |
| 978-3-031-72652-1_13 | Table 2 | c3 | Dataset(s) C | unknown | unresolved | unresolved | 0.0 | “Dataset C” is not a known dataset or metric |
| 978-3-031-72652-1_13 | Table 2 | c4 | O365 | unknown | unresolved | unresolved | 0.0 | “O365” is not a known dataset or metric |
| 978-3-031-72652-1_13 | Table 3a | c1 | non-RCNN / COCO / epoch | unknown | unresolved | unresolved | 0.0 | “epoch” is not a known dataset or metric |
| 978-3-031-72652-1_13 | Table 3b | c1 | under RCNN / COCO / epoch | unknown | unresolved | unresolved | 0.0 | “epoch” is not a known dataset or metric |
| 978-3-031-72652-1_13 | Table 4 | c0 | #Data | unknown | unresolved | unresolved | 0.0 | “#Data” is not a known dataset or metric |
| 978-3-031-72652-1_13 | Table 4 | c1 | #1 | unknown | unresolved | unresolved | 0.0 | “#1” is not a known dataset or metric |
| 978-3-031-72652-1_13 | Table 4 | c2 | #2 | unknown | unresolved | unresolved | 0.0 | “#2” is not a known dataset or metric |
| 978-3-031-72652-1_13 | Table 4 | c3 | #3 | unknown | unresolved | unresolved | 0.0 | “#3” is not a known dataset or metric |
| 978-3-031-72652-1_13 | Table 4 | c4 | #4 | unknown | unresolved | unresolved | 0.0 | “#4” is not a known dataset or metric |
| 978-3-031-72652-1_13 | Table 4 | c5 | #5 | unknown | unresolved | unresolved | 0.0 | “#5” is not a known dataset or metric |
| 978-3-031-72652-1_14 | Table 1 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 1 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 1 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 1 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 1 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 1 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 1 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 1 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 1 | c8 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 1 | c9 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 2 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 2 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 2 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 2 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 2 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 2 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 2 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 2 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 2 | c8 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 2 | c9 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 3 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 3 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 3 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 3 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 3 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 3 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 3 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 3 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 3 | c8 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 3 | c9 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 4 | c4 | 95HD | unknown | unresolved | unresolved | 0.0 | “95HD” is not a known dataset or metric |
| 978-3-031-72652-1_14 | Table 4 | c6 | 95HD | unknown | unresolved | unresolved | 0.0 | “95HD” is not a known dataset or metric |
| 978-3-031-72652-1_14 | Table 4 | c8 | 95HD | unknown | unresolved | unresolved | 0.0 | “95HD” is not a known dataset or metric |
| 978-3-031-72652-1_14 | Table 5 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 5 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 5 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 5 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 5 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 5 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_14 | Table 6 | c0 | Drop | unknown | unresolved | unresolved | 0.0 | “Drop” is not a known dataset or metric |
| 978-3-031-72652-1_14 | Table 6 | c1 | Avg. | unknown | unresolved | unresolved | 0.0 | “Avg.” is not a known dataset or metric |
| 978-3-031-72652-1_14 | Table 6 | c2 | Ent. | unknown | unresolved | unresolved | 0.0 | “Ent.” is not a known dataset or metric |
| 978-3-031-72652-1_14 | Table 6 | c3 | CCM | unknown | unresolved | unresolved | 0.0 | “CCM” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 1 | c0 | Gloss / Vocab. / 1,000 / 2,000 | unknown | unresolved | unresolved | 0.0 | “2,000” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 1 | c1 | Text / Vocab. / – / – | unknown | unresolved | unresolved | 0.0 | “–” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 1 | c2 | Num. / Videos / 25,513 / 24,000 | unknown | unresolved | unresolved | 0.0 | “24,000” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 1 | c3 | Num. / Signer / 222 / 8 | unknown | unresolved | unresolved | 0.0 | “8” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 2 | c0 | Segments | unknown | unresolved | unresolved | 0.0 | “Segments” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 2 | c1 | Frame | unknown | unresolved | unresolved | 0.0 | “Frame” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 2 | c2 | Duration(h) | unknown | unresolved | unresolved | 0.0 | “Duration(h)” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 2 | c3 | Vocab. | unknown | unresolved | unresolved | 0.0 | “Vocab.” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 2 | c6 | OOVs | unknown | unresolved | unresolved | 0.0 | “OOVs” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 2 | c7 | Singletons | unknown | unresolved | unresolved | 0.0 | “Singletons” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 4 | c0 | R | unknown | unresolved | unresolved | 0.0 | “R” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 4 | c1 | B-1 | unknown | unresolved | unresolved | 0.0 | “B-1” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 4 | c2 | PHOENIX-14T / B-2 | unknown | unresolved | unresolved | 0.0 | “B-2” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 4 | c4 | B-4 | unknown | unresolved | unresolved | 0.0 | “B-4” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 4 | c5 | R | unknown | unresolved | unresolved | 0.0 | “R” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 4 | c6 | B-1 | unknown | unresolved | unresolved | 0.0 | “B-1” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 4 | c7 | PHOENIX-14T / B-2 | unknown | unresolved | unresolved | 0.0 | “B-2” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 4 | c9 | B-4 | unknown | unresolved | unresolved | 0.0 | “B-4” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 5 | c0 | R | unknown | unresolved | unresolved | 0.0 | “R” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 5 | c1 | B-1 | unknown | unresolved | unresolved | 0.0 | “B-1” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 5 | c2 | EvSign / B-2 | unknown | unresolved | unresolved | 0.0 | “B-2” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 5 | c4 | B-4 | unknown | unresolved | unresolved | 0.0 | “B-4” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 5 | c5 | R | unknown | unresolved | unresolved | 0.0 | “R” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 5 | c6 | B-1 | unknown | unresolved | unresolved | 0.0 | “B-1” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 5 | c7 | EvSign / B-2 | unknown | unresolved | unresolved | 0.0 | “B-2” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 5 | c9 | FLOPS / B-4 | unknown | unresolved | unresolved | 0.0 | “B-4” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 7 | c0 | EvSign(EV) / Dev (%) | unknown | unresolved | unresolved | 0.0 | “Dev” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 7 | c1 | EvSign(EV) / Test (%) | unknown | unresolved | unresolved | 0.0 | “Test” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 7 | c2 | EvSign(EV) / Dev (%) | unknown | unresolved | unresolved | 0.0 | “Dev” is not a known dataset or metric |
| 978-3-031-72652-1_20 | Table 7 | c3 | EvSign(EV) / Test (%) | unknown | unresolved | unresolved | 0.0 | “Test” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 1 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_4 | Table 1 | c1 | Primitive Operations | unknown | unresolved | unresolved | 0.0 | “Primitive Operations” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 1 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_4 | Table 1 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_4 | Table 2 | c0 | ResNet | unknown | unresolved | unresolved | 0.0 | “ResNet” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 2 | c1 | NB-101 | unknown | unresolved | unresolved | 0.0 | “NB-101” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 2 | c2 | NB-201 | unknown | unresolved | unresolved | 0.0 | “NB-201” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 2 | c3 | NB-101-KD | unknown | unresolved | unresolved | 0.0 | “NB-101-KD” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 2 | c4 | NB-201-KD | unknown | unresolved | unresolved | 0.0 | “NB-201-KD” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 3 | c0 | NWOT | unknown | unresolved | unresolved | 0.0 | “NWOT” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 3 | c1 | Synflow | unknown | unresolved | unresolved | 0.0 | “Synflow” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 3 | c2 | DisWOT | unknown | unresolved | unresolved | 0.0 | “DisWOT” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 3 | c3 | Auto-DAS | unknown | unresolved | unresolved | 0.0 | “Auto-DAS” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 4 | c0 | FitNets | unknown | unresolved | unresolved | 0.0 | “FitNets” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 4 | c1 | AT | unknown | unresolved | unresolved | 0.0 | “AT” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 4 | c2 | SP | unknown | unresolved | unresolved | 0.0 | “SP” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 4 | c3 | RKD | unknown | unresolved | unresolved | 0.0 | “RKD” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 4 | c4 | CRD | unknown | unresolved | unresolved | 0.0 | “CRD” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 5 | c0 | Baseline | unknown | unresolved | unresolved | 0.0 | “Baseline” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 5 | c1 | Baseline+WSLD Baseline+DIST | unknown | unresolved | unresolved | 0.0 | “Baseline+WSLD Baseline+DIST” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 5 | c2 | Baseline+WSLD Baseline+DIST | unknown | unresolved | unresolved | 0.0 | “Baseline+WSLD Baseline+DIST” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 5 | c3 | Baseline+WSLD Baseline+DIST Random | unknown | unresolved | unresolved | 0.0 | “Baseline+WSLD Baseline+DIST Random” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 5 | c4 | NAS+KD Zen-NAS+KD | unknown | unresolved | unresolved | 0.0 | “NAS+KD Zen-NAS+KD” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 5 | c5 | NAS+KD Zen-NAS+KD DisWOT | unknown | unresolved | unresolved | 0.0 | “NAS+KD Zen-NAS+KD DisWOT” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 5 | c6 | Auto-DAS | unknown | unresolved | unresolved | 0.0 | “Auto-DAS” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 6 | c0 | Dis. Acc(%) | unknown | unresolved | unresolved | 0.0 | “Dis. Acc” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 9 | c2 | Method Param. | unknown | unresolved | unresolved | 0.0 | “Method Param.” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 10 | c0 | ResNet | unknown | unresolved | unresolved | 0.0 | “ResNet” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 10 | c1 | NB-101 | unknown | unresolved | unresolved | 0.0 | “NB-101” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 10 | c2 | NB-201 | unknown | unresolved | unresolved | 0.0 | “NB-201” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 10 | c3 | NB-101-KD | unknown | unresolved | unresolved | 0.0 | “NB-101-KD” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 10 | c4 | NB-201-KD | unknown | unresolved | unresolved | 0.0 | “NB-201-KD” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 10 | c5 | PiT-CIFAR-100 | unknown | unresolved | unresolved | 0.0 | “PiT-CIFAR-100” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 10 | c6 | PiT-CIFAR-100 PiT-Flowers | unknown | unresolved | unresolved | 0.0 | “PiT-CIFAR-100 PiT-Flowers” is not a known dataset or metric |
| 978-3-031-72652-1_4 | Table 10 | c7 | PiT-Chaoyang | unknown | unresolved | unresolved | 0.0 | “PiT-Chaoyang” is not a known dataset or metric |
| 978-3-031-72652-1_8 | Table 4 | c0 | Input | unknown | unresolved | unresolved | 0.0 | “Input” is not a known dataset or metric |
| 978-3-031-72652-1_8 | Table 4 | c1 | Input IoU | unknown | unresolved | unresolved | 0.0 | “Input IoU” is not a known dataset or metric |
| 978-3-031-72652-1_8 | Table 5 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72652-1_8 | Table 5 | c1 | Input IoU | unknown | unresolved | unresolved | 0.0 | “Input IoU” is not a known dataset or metric |
| 978-3-031-72652-1_8 | Table 7 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72655-2_11 | Table 1 | c0 | B-1 | unknown | unresolved | unresolved | 0.0 | “B-1” is not a known dataset or metric |
| 978-3-031-72655-2_11 | Table 1 | c1 | B-4 | unknown | unresolved | unresolved | 0.0 | “B-4” is not a known dataset or metric |
| 978-3-031-72655-2_11 | Table 2 | c0 | B-1 | unknown | unresolved | unresolved | 0.0 | “B-1” is not a known dataset or metric |
| 978-3-031-72655-2_11 | Table 2 | c1 | B-4 | unknown | unresolved | unresolved | 0.0 | “B-4” is not a known dataset or metric |
| 978-3-031-72655-2_11 | Table 4 | c0 | Viewpoints | unknown | unresolved | unresolved | 0.0 | “Viewpoints” is not a known dataset or metric |
| 978-3-031-72655-2_11 | Table 4 | c3 | ROUHE-L | unknown | unresolved | unresolved | 0.0 | “ROUHE-L” is not a known dataset or metric |
| 978-3-031-72655-2_12 | Table 1 | c0 | Image | unknown | unresolved | unresolved | 0.0 | “Image” is not a known dataset or metric |
| 978-3-031-72655-2_12 | Table 1 | c3 | Epoch | unknown | unresolved | unresolved | 0.0 | “Epoch” is not a known dataset or metric |
| 978-3-031-72655-2_12 | Table 2 | c1 | Epoch | unknown | unresolved | unresolved | 0.0 | “Epoch” is not a known dataset or metric |
| 978-3-031-72655-2_12 | Table 3 | c0 | Image | unknown | unresolved | unresolved | 0.0 | “Image” is not a known dataset or metric |
| 978-3-031-72655-2_12 | Table 3 | c3 | Epoch | unknown | unresolved | unresolved | 0.0 | “Epoch” is not a known dataset or metric |
| 978-3-031-72655-2_12 | Table 4 | c1 | Epoch | unknown | unresolved | unresolved | 0.0 | “Epoch” is not a known dataset or metric |
| 978-3-031-72655-2_12 | Table 5 | c0 | Image | unknown | unresolved | unresolved | 0.0 | “Image” is not a known dataset or metric |
| 978-3-031-72655-2_12 | Table 5 | c3 | Epoch | unknown | unresolved | unresolved | 0.0 | “Epoch” is not a known dataset or metric |
| 978-3-031-72655-2_12 | Table 7 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72655-2_12 | Table 7 | c3 | Decay Rate | unknown | unresolved | unresolved | 0.0 | “Decay Rate” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 1 | c0 | Training settings / # / Kp Aux. kp | unknown | unresolved | unresolved | 0.0 | “Kp Aux. kp” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 1 | c1 | 1-shot / Text Aux. text Novel | unknown | unresolved | unresolved | 0.0 | “Text Aux. text Novel” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 2 | c0 | Cat | unknown | unresolved | unresolved | 0.0 | “Cat” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 2 | c1 | Animal / Dog | unknown | unresolved | unresolved | 0.0 | “Dog” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 2 | c2 | Cow | unknown | unresolved | unresolved | 0.0 | “Cow” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 2 | c3 | Pose / Horse | unknown | unresolved | unresolved | 0.0 | “Horse” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 2 | c4 | Dataset / Sheep | unknown | unresolved | unresolved | 0.0 | “Sheep” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 2 | c5 | Avg | unknown | unresolved | unresolved | 0.0 | “Avg” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 2 | c6 | AwA | unknown | unresolved | unresolved | 0.0 | “AwA” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 2 | c8 | NAB | unknown | unresolved | unresolved | 0.0 | “NAB” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 3 | c0 | Cat | unknown | unresolved | unresolved | 0.0 | “Cat” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 3 | c1 | Animal / Dog | unknown | unresolved | unresolved | 0.0 | “Dog” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 3 | c2 | Pose / Cow | unknown | unresolved | unresolved | 0.0 | “Cow” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 3 | c3 | Pose / Horse | unknown | unresolved | unresolved | 0.0 | “Horse” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 3 | c4 | Dataset / Sheep | unknown | unresolved | unresolved | 0.0 | “Sheep” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 3 | c5 | Avg | unknown | unresolved | unresolved | 0.0 | “Avg” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 3 | c6 | AwA | unknown | unresolved | unresolved | 0.0 | “AwA” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 3 | c8 | NAB | unknown | unresolved | unresolved | 0.0 | “NAB” is not a known dataset or metric |
| 978-3-031-72655-2_9 | Table 5a | c0 | R | unknown | unresolved | unresolved | 0.0 | “R” is not a known dataset or metric |
| 978-3-031-72661-3_16 | Table 1 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_16 | Table 1 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_16 | Table 1 | c2 | ResNet-32 | unknown | unresolved | unresolved | 0.0 | “ResNet-32” is not a known dataset or metric |
| 978-3-031-72661-3_16 | Table 1 | c3 | ResNet-32 | unknown | unresolved | unresolved | 0.0 | “ResNet-32” is not a known dataset or metric |
| 978-3-031-72661-3_16 | Table 1 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_16 | Table 1 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_16 | Table 1 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_16 | Table 1 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_16 | Table 1 | c8 | ResNet-110 | unknown | unresolved | unresolved | 0.0 | “ResNet-110” is not a known dataset or metric |
| 978-3-031-72661-3_16 | Table 1 | c9 | ResNet-110 | unknown | unresolved | unresolved | 0.0 | “ResNet-110” is not a known dataset or metric |
| 978-3-031-72661-3_16 | Table 1 | c10 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_16 | Table 1 | c11 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_16 | Table 2 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_16 | Table 2 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_16 | Table 4a | c2 | Test Error | unknown | unresolved | unresolved | 0.0 | “Test Error” is not a known dataset or metric |
| 978-3-031-72661-3_16 | Table 4a | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_16 | Table 4b | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_16 | Table 4b | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_16 | Table 5a | c2 | Test Error | unknown | unresolved | unresolved | 0.0 | “Test Error” is not a known dataset or metric |
| 978-3-031-72661-3_16 | Table 5a | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72661-3_19 | Table 2 | c0 | AwA2 / Sub1 | unknown | unresolved | unresolved | 0.0 | “Sub1” is not a known dataset or metric |
| 978-3-031-72661-3_19 | Table 2 | c3 | AwA2 / Sub1 | unknown | unresolved | unresolved | 0.0 | “Sub1” is not a known dataset or metric |
| 978-3-031-72661-3_19 | Table 2 | c6 | AwA2 / Sub1 | unknown | unresolved | unresolved | 0.0 | “Sub1” is not a known dataset or metric |
| 978-3-031-72661-3_19 | Table 4 | c3 | ε | unknown | unresolved | unresolved | 0.0 | “ε” is not a known dataset or metric |
| 978-3-031-72661-3_19 | Table 4 | c4 | B | unknown | unresolved | unresolved | 0.0 | “B” is not a known dataset or metric |
| 978-3-031-72661-3_19 | Table 4 | c6 | H | unknown | unresolved | unresolved | 0.0 | “H” is not a known dataset or metric |
| 978-3-031-72661-3_19 | Table 4 | c7 | B | unknown | unresolved | unresolved | 0.0 | “B” is not a known dataset or metric |
| 978-3-031-72661-3_19 | Table 4 | c9 | H | unknown | unresolved | unresolved | 0.0 | “H” is not a known dataset or metric |
| 978-3-031-72661-3_19 | Table 3 | c0 | AwA2 / Sub1 | unknown | unresolved | unresolved | 0.0 | “Sub1” is not a known dataset or metric |
| 978-3-031-72661-3_19 | Table 3 | c3 | AwA2 / Sub1 | unknown | unresolved | unresolved | 0.0 | “Sub1” is not a known dataset or metric |
| 978-3-031-72661-3_19 | Table 3 | c6 | AwA2 / Sub1 | unknown | unresolved | unresolved | 0.0 | “Sub1” is not a known dataset or metric |
| 978-3-031-72667-5_13 | Table 3 | c5 | ∆ | unknown | unresolved | unresolved | 0.0 | “∆” is not a known dataset or metric |
| 978-3-031-72667-5_13 | Table 5 | c1 | % | unknown | unresolved | unresolved | 0.0 | “%” is not a known dataset or metric |
| 978-3-031-72667-5_13 | Table 6 | c4 | k | unknown | unresolved | unresolved | 0.0 | “k” is not a known dataset or metric |
| 978-3-031-72667-5_13 | Table 6 | c9 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72667-5_13 | Table 7 | c1 | % | unknown | unresolved | unresolved | 0.0 | “%” is not a known dataset or metric |
| 978-3-031-72670-5_8 | Table 1 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 1 | c2 | Model ExpRate | unknown | unresolved | unresolved | 0.0 | “Model ExpRate” is not a known dataset or metric |
| 978-3-031-72670-5_8 | Table 1 | c3 | ↑ | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 1 | c4 | ≤ 1 | unknown | unresolved | unresolved | 0.0 | “≤ 1” is not a known dataset or metric |
| 978-3-031-72670-5_8 | Table 2 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 2 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 2 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 2 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 2 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 3 | c0 | ExpRate | unknown | unresolved | unresolved | 0.0 | “ExpRate” is not a known dataset or metric |
| 978-3-031-72670-5_8 | Table 4 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 4 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 4 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 4 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 4 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 4 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 4 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 4 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 4 | c8 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 4 | c9 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 4 | c10 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 4 | c11 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 5 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 5 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 5 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 5 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 5 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 5 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 5 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 5 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 5 | c8 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 5 | c9 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 5 | c10 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 5 | c11 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 6 | c0 | DWAP | unknown | unresolved | unresolved | 0.0 | “DWAP” is not a known dataset or metric |
| 978-3-031-72670-5_8 | Table 6 | c1 | DWAP+RobustScanner | unknown | unresolved | unresolved | 0.0 | “DWAP+RobustScanner” is not a known dataset or metric |
| 978-3-031-72670-5_8 | Table 6 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72670-5_8 | Table 6 | c4 | Model RLFN | unknown | unresolved | unresolved | 0.0 | “Model RLFN” is not a known dataset or metric |
| 978-3-031-72670-5_8 | Table 6 | c5 | PosFormer | unknown | unresolved | unresolved | 0.0 | “PosFormer” is not a known dataset or metric |
| 978-3-031-72670-5_8 | Table 6 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72983-6_8 | Table 2 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72983-6_8 | Table 3 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72983-6_8 | Table 5 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-72983-6_8 | Table 5 | c3 | IOR | unknown | unresolved | unresolved | 0.0 | “IOR” is not a known dataset or metric |
| 978-3-031-73113-6_11 | Table 2 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73113-6_11 | Table 2 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73113-6_11 | Table 2 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73113-6_11 | Table 2 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73113-6_11 | Table 2 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73113-6_11 | Table 2 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73113-6_11 | Table 3 | c0 | Accuracy of Evaluators / Models/Human Responses | unknown | unresolved | unresolved | 0.0 | “Models/Human Responses” is not a known dataset or metric |
| 978-3-031-73113-6_11 | Table 3 | c1 | GPT-4V Responses | unknown | unresolved | unresolved | 0.0 | “GPT-4V Responses” is not a known dataset or metric |
| 978-3-031-73113-6_11 | Table 6 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73229-4_20 | Table 1 | c0 | Baseline | unknown | unresolved | unresolved | 0.0 | “Baseline” is not a known dataset or metric |
| 978-3-031-73229-4_20 | Table 1 | c1 | Baseline+SBAM | unknown | unresolved | unresolved | 0.0 | “Baseline+SBAM” is not a known dataset or metric |
| 978-3-031-73235-5_25 | Table 1 | c0 | In-Domain / IN1K | unknown | unresolved | unresolved | 0.0 | “IN1K” is not a known dataset or metric |
| 978-3-031-73235-5_25 | Table 1 | c1 | In-Domain / K400 | unknown | unresolved | unresolved | 0.0 | “K400” is not a known dataset or metric |
| 978-3-031-73235-5_25 | Table 1 | c3 | Out-of-Domain / SSv2 | unknown | unresolved | unresolved | 0.0 | “SSv2” is not a known dataset or metric |
| 978-3-031-73235-5_25 | Table 2 | c0 | Food | unknown | unresolved | unresolved | 0.0 | “Food” is not a known dataset or metric |
| 978-3-031-73235-5_25 | Table 2 | c3 | Birdsnap | unknown | unresolved | unresolved | 0.0 | “Birdsnap” is not a known dataset or metric |
| 978-3-031-73235-5_25 | Table 2 | c4 | SUN397 | unknown | unresolved | unresolved | 0.0 | “SUN397” is not a known dataset or metric |
| 978-3-031-73235-5_25 | Table 3 | c0 | separation | unknown | unresolved | unresolved | 0.0 | “separation” is not a known dataset or metric |
| 978-3-031-73235-5_25 | Table 3 | c3 | Pooling type Top-1 | unknown | unresolved | unresolved | 0.0 | “Pooling type Top-1” is not a known dataset or metric |
| 978-3-031-73235-5_25 | Table 3 | c5 | Spatial ImageNet-1K / Augm . Augm. Top-1 | unknown | unresolved | unresolved | 0.0 | “Augm . Augm. Top-1” is not a known dataset or metric |
| 978-3-031-73242-3_18 | Table 1 | c0 | Images | unknown | unresolved | unresolved | 0.0 | “Images” is not a known dataset or metric |
| 978-3-031-73242-3_18 | Table 1 | c1 | Scanpaths | unknown | unresolved | unresolved | 0.0 | “Scanpaths” is not a known dataset or metric |
| 978-3-031-73242-3_18 | Table 1 | c2 | Length of Scanpath | unknown | unresolved | unresolved | 0.0 | “Length of Scanpath” is not a known dataset or metric |
| 978-3-031-73242-3_18 | Table 1 | c3 | Words per Fixation | unknown | unresolved | unresolved | 0.0 | “Words per Fixation” is not a known dataset or metric |
| 978-3-031-73242-3_18 | Table 1 | c4 | Words per Scanpath | unknown | unresolved | unresolved | 0.0 | “Words per Scanpath” is not a known dataset or metric |
| 978-3-031-73242-3_18 | Table 4 | c0 | B-4 | unknown | unresolved | unresolved | 0.0 | “B-4” is not a known dataset or metric |
| 978-3-031-73242-3_18 | Table 4 | c1 | M | unknown | unresolved | unresolved | 0.0 | “M” is not a known dataset or metric |
| 978-3-031-73242-3_18 | Table 4 | c2 | R | unknown | unresolved | unresolved | 0.0 | “R” is not a known dataset or metric |
| 978-3-031-73242-3_18 | Table 4 | c3 | C-R | unknown | unresolved | unresolved | 0.0 | “C-R” is not a known dataset or metric |
| 978-3-031-73242-3_18 | Table 4 | c4 | Voc. | unknown | unresolved | unresolved | 0.0 | “Voc.” is not a known dataset or metric |
| 978-3-031-73242-3_18 | Table 4 | c5 | Len. | unknown | unresolved | unresolved | 0.0 | “Len.” is not a known dataset or metric |
| 978-3-031-73242-3_18 | Table 4 | c6 | UnP% | unknown | unresolved | unresolved | 0.0 | “UnP%” is not a known dataset or metric |
| 978-3-031-73242-3_9 | Table 3 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73242-3_9 | Table 3 | c1 | Spatial | unknown | unresolved | unresolved | 0.0 | “Spatial” is not a known dataset or metric |
| 978-3-031-73242-3_9 | Table 3 | c2 | Functional | unknown | unresolved | unresolved | 0.0 | “Functional” is not a known dataset or metric |
| 978-3-031-73242-3_9 | Table 3 | c3 | Logical | unknown | unresolved | unresolved | 0.0 | “Logical” is not a known dataset or metric |
| 978-3-031-73242-3_9 | Table 3 | c4 | Emotional | unknown | unresolved | unresolved | 0.0 | “Emotional” is not a known dataset or metric |
| 978-3-031-73242-3_9 | Table 3 | c5 | Safety | unknown | unresolved | unresolved | 0.0 | “Safety” is not a known dataset or metric |
| 978-3-031-73242-3_9 | Table 3 | c6 | Overall | unknown | unresolved | unresolved | 0.0 | “Overall” is not a known dataset or metric |
| 978-3-031-73247-8_26 | Table 1 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 1 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 1 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 1 | c5 | #Datapoints | unknown | unresolved | unresolved | 0.0 | “#Datapoints” is not a known dataset or metric |
| 978-3-031-73247-8_26 | Table 1 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 1 | c10 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 2 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 2 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 2 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 2 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 3 | c0 | CFG | unknown | unresolved | unresolved | 0.0 | “CFG” is not a known dataset or metric |
| 978-3-031-73247-8_26 | Table 3 | c1 | Method | unknown | unresolved | unresolved | 0.0 | “Method” is not a known dataset or metric |
| 978-3-031-73247-8_26 | Table 3 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 4 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 4 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 4 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 4 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73247-8_26 | Table 5 | c1 | Inference | unknown | unresolved | unresolved | 0.0 | “Inference” is not a known dataset or metric |
| 978-3-031-73247-8_26 | Table 5 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73254-6_10 | Table 1 | c4 | Extra Sensors SR | unknown | unresolved | unresolved | 0.0 | “Extra Sensors SR” is not a known dataset or metric |
| 978-3-031-73254-6_10 | Table 1 | c5 | SPL | unknown | unresolved | unresolved | 0.0 | “SPL” is not a known dataset or metric |
| 978-3-031-73254-6_10 | Table 2 | c3 | Extra Sensors SR | unknown | unresolved | unresolved | 0.0 | “Extra Sensors SR” is not a known dataset or metric |
| 978-3-031-73254-6_10 | Table 2 | c4 | SPL | unknown | unresolved | unresolved | 0.0 | “SPL” is not a known dataset or metric |
| 978-3-031-73254-6_10 | Table 3 | c2 | Pre-training Data SR | unknown | unresolved | unresolved | 0.0 | “Pre-training Data SR” is not a known dataset or metric |
| 978-3-031-73254-6_10 | Table 3 | c3 | SPL | unknown | unresolved | unresolved | 0.0 | “SPL” is not a known dataset or metric |
| 978-3-031-73254-6_10 | Table 5 | c2 | #Supp. Vec. | unknown | unresolved | unresolved | 0.0 | “#Supp. Vec.” is not a known dataset or metric |
| 978-3-031-73254-6_10 | Table 5 | c3 | Vec. SR | unknown | unresolved | unresolved | 0.0 | “Vec. SR” is not a known dataset or metric |
| 978-3-031-73254-6_10 | Table 5 | c4 | SPL | unknown | unresolved | unresolved | 0.0 | “SPL” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 1 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73337-6_9 | Table 1 | c1 | Validation | unknown | unresolved | unresolved | 0.0 | “Validation” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 1 | c2 | Test | unknown | unresolved | unresolved | 0.0 | “Test” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 1 | c3 | Similarity | unknown | unresolved | unresolved | 0.0 | “Similarity” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 1 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73337-6_9 | Table 1 | c5 | Counting | unknown | unresolved | unresolved | 0.0 | “Counting” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 1 | c6 | Depth | unknown | unresolved | unresolved | 0.0 | “Depth” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 1 | c7 | Jigsaw | unknown | unresolved | unresolved | 0.0 | “Jigsaw” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 1 | c8 | Art | unknown | unresolved | unresolved | 0.0 | “Art” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 1 | c9 | Fun.Corr. | unknown | unresolved | unresolved | 0.0 | “Fun.Corr.” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 2 | c0 | Vis.Corr. | unknown | unresolved | unresolved | 0.0 | “Vis.Corr.” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 2 | c1 | Depth | unknown | unresolved | unresolved | 0.0 | “Depth” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 2 | c2 | Multi-view | unknown | unresolved | unresolved | 0.0 | “Multi-view” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 2 | c3 | Sem.Corr. | unknown | unresolved | unresolved | 0.0 | “Sem.Corr.” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 2 | c4 | Forensic | unknown | unresolved | unresolved | 0.0 | “Forensic” is not a known dataset or metric |
| 978-3-031-73337-6_9 | Table 2 | c5 | Reflect. | unknown | unresolved | unresolved | 0.0 | “Reflect.” is not a known dataset or metric |
| 978-3-031-73650-6_14 | Table 1 | c0 | ε Training Method | unknown | unresolved | unresolved | 0.0 | “ε Training Method” is not a known dataset or metric |
| 978-3-031-73650-6_14 | Table 1 | c1 | Source Std [%] | unknown | unresolved | unresolved | 0.0 | “Source Std” is not a known dataset or metric |
| 978-3-031-73650-6_14 | Table 2 | c0 | ε Training Method | unknown | unresolved | unresolved | 0.0 | “ε Training Method” is not a known dataset or metric |
| 978-3-031-73650-6_14 | Table 2 | c1 | Source Std [%] | unknown | unresolved | unresolved | 0.0 | “Source Std” is not a known dataset or metric |
| 978-3-031-73650-6_14 | Table 3 | c0 | Std [%] | unknown | unresolved | unresolved | 0.0 | “Std” is not a known dataset or metric |
| 978-3-031-73650-6_14 | Table 3 | c1 | UCert [%] | unknown | unresolved | unresolved | 0.0 | “UCert” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 1 | c2 | MParams | unknown | unresolved | unresolved | 0.0 | “MParams” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 1 | c3 | P8 EdgeTPU | unknown | unresolved | unresolved | 0.0 | “P8 EdgeTPU” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 2 | c0 | model | unknown | unresolved | unresolved | 0.0 | “model” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 2 | c2 | MACs / (G) | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 2 | c3 | Params / (M) | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 2 | c4 | EdgeTPU / Pixel 7 | unknown | unresolved | unresolved | 0.0 | “Pixel 7” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 2 | c5 | EdgeTPU / Pixel 8 | unknown | unresolved | unresolved | 0.0 | “Pixel 8” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 4 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 4 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 4 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 4 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 4 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 4 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 4 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 4 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 5 | c2 | (Val/Train) | unknown | unresolved | unresolved | 0.0 | “(Val/Train)” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 5 | c5 | Pixel 4 GPU | unknown | unresolved | unresolved | 0.0 | “Pixel 4 GPU” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 5 | c6 | Pixel 6 CPU | unknown | unresolved | unresolved | 0.0 | “Pixel 6 CPU” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 6 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 6 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 6 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 6 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 6 | c4 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 6 | c5 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 6 | c6 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 6 | c7 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 6 | c9 | (ms) | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 6 | c10 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 6 | c11 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 6 | c12 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 6 | c13 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 6 | c14 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 7 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 7 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 7 | c2 | COCO / Val AP | unknown | unresolved | unresolved | 0.0 | “Val AP” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 7 | c3 | MACs / (G) | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 8 | c0 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 8 | c1 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 8 | c2 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 8 | c3 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 8 | c4 | Data source | unknown | unresolved | unresolved | 0.0 | “Data source” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 8 | c9 | (Val/Train) | unknown | unresolved | unresolved | 0.0 | “(Val/Train)” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 8 | c11 |  | unknown | unresolved | unresolved | 0.0 | no header text |
| 978-3-031-73661-2_5 | Table 9 | c0 | IN-1k Only / Only | unknown | unresolved | unresolved | 0.0 | “Only” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 9 | c3 | Our / IN-1k | unknown | unresolved | unresolved | 0.0 | “IN-1k” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 9 | c4 | Gain / / | unknown | unresolved | unresolved | 0.0 | “/” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 9 | c5 | Over / SOTA | unknown | unresolved | unresolved | 0.0 | “SOTA” is not a known dataset or metric |
| 978-3-031-73661-2_5 | Table 3 | c2 | applied at / CPU (ms) | unknown | unresolved | unresolved | 0.0 | “CPU” is not a known dataset or metric |
