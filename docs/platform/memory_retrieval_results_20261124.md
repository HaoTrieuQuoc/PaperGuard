# Kết quả kiểm tra benchmark Memory — 24/11/2026

## Kết luận

Lần chạy `20261124_145318_6ca830` hoàn tất và số liệu khớp với dự đoán gốc. Bộ hiện tại chứng minh khả năng tìm lại bài nguồn từ đoạn nguyên văn/lược từ trong kho 64 bài. Chưa đủ chứng minh chất lượng semantic paraphrase hoặc khả năng từ chối kết quả không liên quan. Chưa nên chốt đây là bản Memory đã được xác nhận chất lượng đầy đủ.

BM25 và BGE tìm đúng nguồn đứng đầu trên toàn bộ positives test; STS reranker không cải thiện phép thử này, còn làm sai thứ hạng ở hai queries test. Ngưỡng 0.5 chấp nhận khá rộng khi nguồn vắng mặt. Không thay cấu hình ứng dụng hoặc lựa chọn ngưỡng mới dựa trên test trong lần kiểm tra này.

## Kiểm tra tính toàn vẹn

- Bắt đầu 14:53:18, kết thúc 15:14:01 ngày 24/11/2026 theo Asia/Saigon; khoảng 20 phút 43 giây. Metadata gốc lưu UTC.
- `status=completed`, `exit_code=0`, log có `QUERY 320/320` và `COMPLETE`.
- 320 queries, 960 dòng predictions, không trùng khóa query–method; mỗi query có đủ ba phương pháp.
- 80 bài gốc, 64 bài index, 16 bài giữ ngoài; 4.250 chunks. Không có paper ID nguồn xuất hiện ở cả validation và test.
- SHA-256 của năm file dataset và script benchmark đều khớp metadata của lần chạy.
- Tính lại độc lập 116 trường metric/count/latency từ predictions: khớp `metrics.json`. Kiểm tra accepted papers khớp ngưỡng 0.5, score hữu hạn và paper IDs thuộc corpus.
- Không có manual paraphrase đã duyệt trong lần chạy này. Đây là evaluation của model pretrained, không phải training/fine-tuning.

File gốc nằm ở `platform/backend/data/benchmark_runs/memory/20261124_145318_6ca830/`. `verification.json` lưu kết quả audit; code audit được lưu cùng thư mục đó để truy vết phép kiểm tra.

## Kết quả test

Mỗi biến thể test gồm 96 queries có nguồn trong kho và 24 queries có nguồn ngoài kho. Hit/MRR tính trên 96 positives; latency tính trên cả 120 queries của mỗi biến thể. Các queries từ cùng bài không phải mẫu tài liệu độc lập.

| Phương pháp | Biến thể | Hit@1 | Hit@5 | MRR@10 | p50 | p95 |
|---|---|---:|---:|---:|---:|---:|
| BM25 | Nguyên văn | 100% | 100% | 1.0000 | 25.6 ms | 30.5 ms |
| BM25 | Lược từ | 100% | 100% | 1.0000 | 22.5 ms | 27.1 ms |
| BGE | Nguyên văn | 100% | 100% | 1.0000 | 64.9 ms | 75.2 ms |
| BGE | Lược từ | 100% | 100% | 1.0000 | 51.9 ms | 60.4 ms |
| BGE + STS reranker | Nguyên văn | 100% | 100% | 1.0000 | 3,077.4 ms | 4,009.4 ms |
| BGE + STS reranker | Lược từ | 97.92% | 100% | 0.9878 | 2,847.9 ms | 3,594.0 ms |

Hai ca reranker làm nguồn đúng tụt hạng:

- `978-3-031-70371-3_19:q1:word_deletion`: nguồn đúng hạng 2, score 0.6823; bài hạng 1 `978-3-031-43421-1_22` score 0.7506.
- `978-3-031-72633-0_21:q1:word_deletion`: nguồn đúng hạng 3, score 0.5388; bài hạng 1 `978-3-031-70362-1_20` score 0.5462.

Validation còn một ca nguyên văn bị reranker xếp nguồn đúng xuống hạng 2: `978-3-031-73254-6_3:q1:verbatim` (score nguồn 0.7041, bài hạng 1 là `978-3-031-73254-6_14`, score 0.7352). Các ca này thể hiện khác biệt giữa STS similarity và xếp hạng đúng bài provenance; chưa phải kết luận bài đứng đầu không liên quan về semantic.

## Chấp nhận ở ngưỡng 0.5

Nguồn đúng vượt ngưỡng trong toàn bộ 192 positives test. Tuy nhiên, trong 48 queries test không có bài nguồn trong corpus, có 47 queries vẫn nhận ít nhất một bài vượt ngưỡng (97.92%). Validation là 16/16.

Đây là **source-absent acceptance**, chưa phải semantic false-positive rate: các bài khác có thể thực sự liên quan mà chưa được con người gán nhãn. Không báo cáo precision/specificity semantic từ bộ nhãn provenance này. Cần đọc `review_cases.csv` để xác nhận những cặp được chấp nhận có thực sự giống ý nghĩa hay chỉ cùng chủ đề.

## Chẩn đoán ngưỡng trên validation

Tính lại từ cùng scores validation, không gọi model thêm và không dùng test để chọn ngưỡng:

| Ngưỡng STS | Nguồn đúng được chấp nhận / 64 | Queries nguồn ngoài vẫn được chấp nhận / 16 |
|---|---:|---:|
| 0.50 | 64 (100%) | 16 (100%) |
| 0.60 | 63 (98.44%) | 8 (50%) |
| 0.70 | 53 (82.81%) | 0 (0%) |
| 0.80 | 25 (39.06%) | 0 (0%) |

Ngưỡng cao hơn có trade-off mất nguồn đúng. Validation source-absent chỉ đến từ bốn bài, nên không xem 0/16 tại 0.7 là bằng chứng tỷ lệ báo sai ngoài thực tế bằng 0. Không tự đổi ngưỡng 0.5 của người dùng. Cần nhãn semantic thật trước khi chọn operating threshold phù hợp.

## Giới hạn và bước tiếp theo

1. Nguyên văn và bỏ mỗi từ thứ tư vẫn giữ nhiều tín hiệu lexical; không tuyên bố AI tốt hơn BM25 từ kết quả này.
2. Hoàn thành `manual_paraphrase_review.csv` bằng các bản diễn đạt lại giữ nguyên ý nghĩa, có người trong nhóm duyệt; giữ split theo bài. Chấm riêng nhóm này.
3. Duyệt cặp cùng chủ đề nhưng khác nội dung và các source-absent hits, bổ sung relevance judgments trước khi tính semantic precision/false-positive rate.
4. Xem STS verifier như bộ lọc cần kiểm chứng; chưa quyết định thay model/xếp hạng chỉ từ ba ca sai. Chỉ chọn cấu hình trên validation và đánh giá cuối trên test sau khi khóa cấu hình. Nếu nhiều lần sửa dựa vào test này, cần một tập xác nhận mới.
5. Latency là benchmark thành phần trên CPU bốn threads, không bao gồm PDF parsing, dựng index, load model hay Gemini. Không suy ra thời gian upload cả bài hoặc chất lượng giải thích RAG.

## Lỗi lưu evidence và cách xử lý

Lần chạy dùng Windows PowerShell 5.1 gặp hai lỗi wrapper:

- Truyền Python code chứa dấu nháy qua `-c` làm mất dấu nháy, gây `NameError: name 'python' is not defined` ở bước ghi phiên bản. Thực nghiệm benchmark vẫn chạy xong, nhưng `execution_*.json` chứa `versions={}`. `metrics.json` còn Python/Torch; không bổ sung giả các phiên bản lịch sử bị thiếu từ môi trường hiện tại.
- Header/footer log là UTF-8, còn `Tee-Object` trên PowerShell 5.1 ghi body UTF-16LE. Log gốc được giữ nguyên. File `console_20261124_145318.readable.log` là bản chuyển mã dẫn xuất, không sửa nội dung hoặc thêm kết quả.

Wrapper đã được sửa: truyền code phiên bản qua stdin, dừng sớm nếu metadata thiếu; ghi mọi dòng log bằng UTF-8 rõ ràng. Đã tái hiện lỗi cũ và kiểm tra bản sửa trên PowerShell 5.1, gồm text tiếng Việt. Không cần đo lại 320 queries chỉ để kiểm tra số liệu; có thể chạy lại sau khi nhóm bổ sung nhãn paraphrase để thu evidence đầy đủ hơn.

## Trạng thái phát hành

Chưa push bản này như một phiên bản Memory đã chốt chất lượng. Điều kiện “kết quả ổn rồi đưa lên Git” chưa đạt ở mặt đánh giá semantic: còn nhãn cần duyệt, source-absent acceptance cao và reranker chưa chứng minh ích lợi trên bộ hiện tại. Các file báo cáo được lưu local; API key và dữ liệu riêng không được đưa lên Git trong lần kiểm tra này.
