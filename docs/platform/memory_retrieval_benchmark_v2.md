# Benchmark truy xuất bài nguồn của Memory

## Tự chạy và lưu bằng chứng thực nghiệm (khuyến nghị)

Lượt chạy hỗ trợ của trợ lý đã được dừng ở 229/320 queries theo yêu cầu người dùng. Đó là pilot chưa hoàn tất, không phải kết quả cuối và không được trộn vào lần đo mới của bạn. Dataset bàn giao không chứa predictions hoặc số liệu hoàn chỉnh của pilot.

Đây là **evaluation/benchmark model pretrained**, không phải train hoặc fine-tune. Console log, cấu hình, hash và kết quả giúp tái lập thực nghiệm; không chứng minh đã huấn luyện model, cũng không tự xác minh danh tính người thực hiện. Nếu chưa có training thì viết “triển khai và đánh giá mô-đun truy xuất dùng BGE và STS Cross-Encoder pretrained”. Muốn báo cáo training cần có pipeline tối ưu trọng số thật, split train/validation/test, hyperparameters, loss/validation curves và checkpoint. Benchmark này không tạo bằng chứng training giả.

Chạy trong PowerShell:

```powershell
cd D:\PaperGuard_Final
.\platform\backend\scripts\run_memory_benchmark.ps1 -CheckOnly
.\platform\backend\scripts\run_memory_benchmark.ps1
```

Nếu PowerShell chặn thực thi script, cho phép tạm trong đúng cửa sổ hiện tại rồi chạy lại:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Mỗi lần chạy mới tạo folder `platform\backend\data\benchmark_runs\memory\yyyyMMdd_HHmmss_xxxxxx` và in đường dẫn ngay đầu terminal. Script sao chép dataset sạch, **không lấy predictions hay embeddings của pilot**. Console hiển thị `INDEX .../4250`, `QUERY .../320` rồi `COMPLETE ...`. Lần mới tự encode corpus nên sẽ mất thêm thời gian.

Bằng chứng cần giữ nguyên trong folder run:

- `console_*.log`: stdout/stderr Python, tiến độ, cảnh báo và lỗi thực tế.
- `execution_*.json`: thời gian UTC bắt đầu/kết thúc, completed/interrupted_or_failed, exit code, command, threshold, threads, CPU, phiên bản Python/thư viện, SHA-256 script và các file dataset. Metadata không thu thập env/API key.
- `run_config.json`: fingerprint để kiểm tra việc resume cùng dữ liệu/cấu hình.
- `manifest.jsonl`, `queries.jsonl`, `qrels.tsv`, `dataset_config.json`: nguồn dữ liệu, nhãn và giao thức.
- `metrics.json`, `RESULTS.md`, `predictions.jsonl`: số liệu và dự đoán cuối khi hoàn tất.
- `review_cases.csv`, `threshold_sweep_validation.csv`: ca cần con người xem lại và khảo sát ngưỡng validation.

Chỉ xem lần chạy là hoàn tất khi terminal báo `COMPLETE`, process exit code 0, metadata ghi `completed` và có đủ 960 dòng predictions (320 queries × 3 phương pháp). Log text có thể bị sửa; hãy giữ bản gốc, lưu cả code/dataset có hash và có thể quay màn hình từ lúc chạy lệnh đến khi hiện kết quả nếu giảng viên yêu cầu. Không dùng log của người khác hoặc log chạy dở để nhận là kết quả tự đo hoàn chỉnh.

Nếu model chưa có cache, cho phép tải công khai từ Hugging Face bằng `-AllowModelDownload`; phần benchmark vẫn không gọi Gemini. Trên máy hiện tại hai model đã nạp được từ cache.

```powershell
.\platform\backend\scripts\run_memory_benchmark.ps1 -AllowModelDownload
```

Muốn chạy lại từ đầu, chạy lệnh mặc định: luôn có folder mới. Muốn tiếp tục một lần bị ngắt, dùng đúng đường dẫn folder run đã được in, cùng threshold/threads và cùng CSV manual nếu có:

```powershell
.\platform\backend\scripts\run_memory_benchmark.ps1 -ResumeRun 'D:\PaperGuard_Final\platform\backend\data\benchmark_runs\memory\TEN_FOLDER_RUN'
```

Để thêm paraphrase đã được nhóm duyệt vào một lần đo mới:

```powershell
.\platform\backend\scripts\run_memory_benchmark.ps1 -ManualReviewed 'D:\DUONG_DAN\manual_paraphrase_review.csv'
```

Không cần API key cho các lệnh này. Không nhầm thời gian dựng chỉ mục/load model với latency mỗi truy vấn.

## Phạm vi

Thí nghiệm này đánh giá thành phần retrieval của RAG: từ một đoạn đầu vào, tìm lại bài nguồn trong kho. Không gọi Gemini, không đánh giá chất lượng giải thích, không đo độ chính xác toàn bộ ứng dụng và không dùng nhãn Consistency làm nhãn Memory.

Script dùng trực tiếp model embedding `BAAI/bge-small-en-v1.5`, verifier `cross-encoder/stsb-roberta-base` và chunker `block-token-v2` của ứng dụng. Tìm kiếm cosine được thực hiện trên ma trận NumPy riêng; không ghi vào SQLite/Qdrant của app. Đây là benchmark thành phần, không phải kiểm thử toàn bộ `query_paper`, cách xếp hạng nhiều đoạn của cả bài, hay API upload PDF.

## Dữ liệu và đáp án

- 80 PDF có thật của nhóm, TC001–TC080; kiểm tra SHA-256 và loại trùng theo tài liệu. Không dùng bốn PDF demo do AI tạo ở `memory_test`.
- Dùng PaperIR đã parse từ các job cũ; không chạy lại LayoutNet và không sửa PDF.
- Seed 42, sắp xếp paper ID trước khi xáo trộn. 64 bài được index, 16 bài giữ ngoài kho.
- 20 bài dùng validation: 16 có nguồn trong kho, 4 có nguồn ngoài kho. Test gồm 60 bài: 48 có nguồn, 12 ngoài kho.
- Mọi biến thể của cùng một bài luôn cùng split. Bài nguồn của positive có mặt trong kho là điều kiện đúng của bài toán truy xuất, không phải dữ liệu huấn luyện model.
- Mỗi bài lấy hai passage ở hai vị trí cách nhau: đoạn đủ dài đầu tiên và đoạn ở giữa danh sách đủ dài. Mỗi đoạn lấy tối đa 80 từ.
- Hai biến thể: `verbatim` (trích nguyên văn sau chuẩn hóa khoảng trắng) và `word_deletion` (bỏ từ có chỉ số 2, 6, 10, ... theo chỉ số từ bắt đầu từ 0). Tổng 320 queries: validation 80, test 240.
- `word_deletion` là nhiễu từ vựng có kiểm soát, **không phải paraphrase ngữ nghĩa đã được con người duyệt**. Không có bài/đoạn mới do LLM sáng tác trong kết quả tự động này.
- Qrels xác định bài nguồn theo provenance. Một bài khác có thể cùng nội dung nhưng chưa được gán relevance. Do đó kết quả đo tìm lại nguồn đã biết, không phải complete relevance judgments.
- 16 bài ngoài kho cung cấp phép thử nguồn vắng mặt. Tỷ lệ vẫn chấp nhận kết quả là chỉ báo chẩn đoán; chưa gọi là semantic false-positive rate nếu chưa có người xác nhận những bài được trả về thực sự không liên quan.
- Một PDF TC010 có cờ bị từ chối format nhưng có PaperIR: vẫn dùng trong đánh giá retrieval thành phần; không coi đó là một lần upload vượt qua toàn bộ pipeline.

## Các phương pháp so sánh

1. BM25 trên chunks, `k1=1.5`, `b=0.75`, tokenize bằng chữ/số ASCII viết thường; điểm một bài bằng chunk có điểm cao nhất.
2. BGE cosine; điểm một bài bằng chunk có điểm cao nhất.
3. BGE + STS cross-encoder: lấy top 25 chunks, cosine >= 0.65, tối đa 2 chunks/bài và 8 cặp/query. Verifier cho điểm từng cặp; điểm bài là điểm cặp cao nhất. Ngưỡng nhận 0.5 giữ đúng cấu hình hiện tại.

Model được dùng pretrained; benchmark không fine-tune. Không chọn ngưỡng theo kết quả test. Để so sánh ngưỡng khác, chỉ dùng validation rồi khóa cấu hình trước khi báo cáo test. Điểm verifier không phải xác suất đạo văn.

## Chỉ số

- Hit@1/5/10: tỷ lệ query positive có bài nguồn trong top k. Với đúng một bài nguồn có nhãn, giá trị bằng Recall@k trên nhãn provenance đó.
- MRR@10: trung bình nghịch đảo vị trí bài nguồn trong top 10, bằng 0 nếu không có.
- Correct-source acceptance: positive có bài nguồn được verifier chấp nhận tại ngưỡng đã chọn.
- Source-absent acceptance: query không có bài nguồn trong kho nhưng vẫn có ít nhất một kết quả qua ngưỡng; cần review trước khi diễn giải như false positive.
- p50/p95 latency đo từng query, gồm encode query/search và rerank tùy phương pháp; không gồm load model, index corpus, parse PDF, network hay generation. Các phép đo đơn máy này không tương đương benchmark tải nhiều người dùng.

## Chạy lại trên PowerShell

Chạy từ `D:\PaperGuard_Final`. Dataset portable được lưu trong `platform\backend\data\benchmarks\memory_retrieval_real_v2`. Không cần API key; script mặc định dùng cache Hugging Face offline.

```powershell
cd D:\PaperGuard_Final
$env:HF_HUB_OFFLINE = '1'
.\.venv\Scripts\python.exe platform\backend\scripts\benchmark_memory_retrieval_real.py --output platform\backend\data\benchmarks\memory_retrieval_real_v2 --threshold 0.5 --threads 4
```

Reranker chạy CPU có thể cần khoảng 15–25 phút cho 320 queries tùy tải máy; chỉ mục lần đầu cũng mất thêm thời gian. Lần đầu encode 4.250 chunks; các lần sau dùng file `embeddings-*.npy` có fingerprint của corpus và model. Dự đoán được tính lại và ghi đè mỗi lần; sao chép kết quả sang thư mục khác trước khi thử cấu hình mới. Model chưa có trong cache: tải model trước, hoặc đặt `$env:HF_HUB_OFFLINE = '0'` để cho phép Hugging Face tải; không cần Gemini.

Để tự dựng lại dataset từ chính bộ job hiện có trên máy này:

```powershell
.\.venv\Scripts\python.exe platform\backend\scripts\benchmark_memory_retrieval_real.py --prepare --inventory platform\backend\data\benchmarks\memory_retrieval_real_v2\source_inventory.json --output platform\backend\data\benchmarks\memory_retrieval_real_v2 --threshold 0.5 --threads 4
```

`--prepare` cần các đường dẫn PDF/result.json gốc trong inventory vẫn tồn tại. Chạy lại trên máy khác chỉ từ JSONL không cần các đường dẫn đó. Không dùng `--prepare` lên bản review CSV đã sửa vì script tạo lại template.

## File đầu ra

- `manifest.jsonl`: paper ID, tên file, SHA-256 PDF/PaperIR, vai trò, split và số chunks.
- `corpus.jsonl`: chunks của 64 bài nguồn.
- `queries.jsonl`: truy vấn, bài nguồn, trang, chunk, biến thể và split.
- `qrels.tsv`: query–paper relevance cho positives; source-absent queries có danh sách nguồn liên quan rỗng trong queries.jsonl.
- `predictions.jsonl`: top papers, scores/acceptance của reranker, timing từng query/phương pháp.
- `metrics.json`: thông số chạy và số liệu validation/test riêng từng biến thể.
- `RESULTS.md`: bảng kết quả có thể đưa vào báo cáo sau khi đọc giới hạn.
- `review_cases.csv`: các ca cần rà soát, gồm nguồn bị xếp sai/loại bởi ngưỡng và truy vấn có nguồn ngoài kho. Các cột nhãn người duyệt để trống, không tự coi đó là ground truth semantic.
- `threshold_sweep_validation.csv`: khảo sát ngưỡng trên validation, không tự thay ngưỡng test.
- `manual_paraphrase_review.csv`: 160 đoạn gốc để nhóm tự viết lại và duyệt; các dòng chưa duyệt không tham gia chấm điểm.

## Bổ sung benchmark semantic do người duyệt

Mở CSV, nhập bản viết lại tiếng Anh vào `paraphrase`, tên người kiểm tra vào `reviewer`, và `true` vào `approved` khi đã xác nhận giữ nguyên ý nghĩa. Người viết và người duyệt nên khác nhau. Không thêm tên bài, DOI hay paper ID vào nội dung query. Giữ nguyên query_id. Cần duyệt cả positive và source-absent, chia bài giữ nguyên như sẵn có. Bản viết lại phải vừa ngân sách token; script từ chối đoạn quá dài thay vì âm thầm cắt.

```powershell
.\.venv\Scripts\python.exe platform\backend\scripts\benchmark_memory_retrieval_real.py --output platform\backend\data\benchmarks\memory_retrieval_real_v2 --manual-reviewed platform\backend\data\benchmarks\memory_retrieval_real_v2\manual_paraphrase_review.csv --threshold 0.5 --threads 4
```

Chỉ các dòng approved có reviewer và nội dung mới được chấm riêng dưới tên `manual_paraphrase`. Không ghi kết quả semantic paraphrase khi nhóm chưa thực sự hoàn thành review.

## Trình bày trong đồ án

Tên phù hợp: “Đánh giá truy xuất bài nguồn trên bộ dữ liệu nội bộ PaperGuard”. Báo cáo rõ số bài nguồn, số truy vấn, biến thể, split, model, tham số, baseline, bảng test và ví dụ sai. Không trình bày 320 biến thể như 320 bài độc lập. Không xem kết quả nguyên văn cao là chứng minh khả năng hiểu mọi cách diễn đạt lại. Để claim semantic mạnh hơn, hoàn thành bộ manual paraphrase và review các source-absent hits. Chấp nhận học thuật do giảng viên/khoa quyết định.

Tham khảo phương pháp: [BEIR](https://github.com/beir-cellar/beir) cho đánh giá retrieval; [PAN Text Alignment](https://pan.webis.de/clef14/pan14-web/text-alignment.html) cho dữ liệu tái sử dụng có nguồn và vị trí biết trước. Đây là benchmark nội bộ theo các nguyên tắc đó, không phải một lần chạy chính thức trên dataset BEIR/PAN.

## AI giải thích từng cặp đoạn

UI đặt nút “AI giải thích đoạn này” ở từng evidence. Request `/api/jobs/{jid}/memory/explain` bắt buộc cả `paper_id` và `evidence_id`. Backend kiểm tra evidence thuộc match, gửi đúng một cặp snippet và không gửi bbox/điểm/metadata thừa. Cache lưu ngay trong evidence, khóa theo provider/model/prompt/nội dung; đổi model hoặc nội dung làm cache hết hạn. Bấm lại cùng evidence lấy cache; các evidence khác độc lập.

HTTP 502/503/504 hoặc timeout được tự thử lại tối đa hai lần sau khoảng nghỉ tăng dần có jitter, có xét Retry-After ngắn. Retry-After dài trả lại lỗi để tránh gọi sớm. Không thử lại lỗi API key, quota 429, JSON/citation sai. Gemini timeout mỗi lần là 60 giây; một yêu cầu có thể mất khoảng ba phút nếu cả ba lần đều timeout. Không tự gọi tất cả evidence và không tự chuyển nhà cung cấp. Bộ regression tests dùng HTTP giả lập, không tiêu quota; độ sẵn sàng của Google thực tế vẫn phụ thuộc dịch vụ.

## Tiếp tục nếu lần chạy sau bị ngắt

Script lưu từng query và ghi `run_config.json`. Thêm `--resume` vào lệnh bình thường để bỏ qua các query đã hoàn tất đủ ba phương pháp. Fingerprint kiểm tra corpus, queries, model, threshold và số threads; thay cấu hình thì phải chạy mới, không trộn kết quả. Dòng JSON cuối bị ghi dở do ngắt sẽ được tính lại. Mỗi lần chạy mới tạo run_config; chỉ resume folder run của chính bạn để giữ nguồn gốc thực nghiệm rõ ràng.

```powershell
.\.venv\Scripts\python.exe platform\backend\scripts\benchmark_memory_retrieval_real.py --output platform\backend\data\benchmarks\memory_retrieval_real_v2 --threshold 0.5 --threads 4 --resume
```
