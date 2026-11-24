# Paper Memory — bàn giao Result và hướng dẫn thuyết trình

## 1. Gửi người viết docs những gì?

Gói bàn giao gồm các file sau, không cần `.env`, API key, `.venv` hoặc toàn bộ PDF:

| File | Cách sử dụng |
|---|---|
| `memory_retrieval_results_20261124.md` | Báo cáo đã kiểm tra; dùng làm nền cho phần Result/Discussion |
| `memory_retrieval_benchmark_v2.md` | Dataset, phương pháp, tham số, chỉ số và lệnh tái lập |
| `memory_presenter_handoff.md` | Tài liệu này: flow code, giải thích điểm số và câu hỏi bảo vệ |
| `RESULTS.md`, `metrics.json` | Bảng và số liệu chính thức của lần chạy |
| `predictions.jsonl` | Kiểm tra từng query và các ca sai |
| `threshold_sweep_validation.csv`, `review_cases.csv` | Discussion về ngưỡng và những ca cần người duyệt |
| `dataset_config.json`, `run_config.json` | Cấu hình dữ liệu và cấu hình lần chạy |
| `execution_20261124_145318.json`, `verification.json` | Thời gian, trạng thái và kiểm tra tính toàn vẹn |
| `console_20261124_145318.log` | Log nguyên gốc; có lỗi trộn encoding nhưng được giữ nguyên |
| `console_20261124_145318.readable.log` | Bản chuyển mã để đọc; không thay thế log gốc |

Lần chạy: `20261124_145318_6ca830`, ngày 24/11/2026, 14:53–15:14 Asia/Saigon. Kết quả hoàn tất đủ 320 queries và 960 predictions. Không tự điền các phiên bản thư viện bị thiếu trong metadata của lần chạy; xem phần lỗi evidence trong báo cáo kết quả.

Nếu người viết docs cần chạy lại, cung cấp thêm dataset trong `platform/backend/data/benchmarks/memory_retrieval_real_v2/`, script Python `benchmark_memory_retrieval_real.py` và wrapper `run_memory_benchmark.ps1`. Gói Result không thay thế gói tái lập đầy đủ này.

## 2. Đoạn Result có thể sử dụng

Thí nghiệm đánh giá truy xuất bài nguồn của mô-đun Memory trên 80 bài báo thuộc bộ dữ liệu nội bộ. Trong đó, 64 bài được đưa vào kho truy xuất và 16 bài được giữ ngoài kho. Từ mỗi bài, hai đoạn được chọn để tạo truy vấn nguyên văn và truy vấn lược từ theo quy tắc, tạo thành 320 truy vấn. Dữ liệu được chia theo bài thành validation và test; mọi biến thể của cùng bài thuộc cùng split. Tập test gồm 192 truy vấn có bài nguồn trong kho và 48 truy vấn có bài nguồn ngoài kho.

BM25 và BGE đạt Hit@1 bằng 100% trên các truy vấn positive test ở cả hai biến thể. BGE kết hợp STS cross-encoder đạt Hit@1 bằng 100% trên nguyên văn và 97,92% trên lược từ; Hit@5 đều đạt 100%. Độ trễ trung vị lần lượt khoảng 22–26 ms với BM25, 52–65 ms với BGE và 2,85–3,08 giây với BGE kết hợp cross-encoder. Kết quả cho thấy reranker chưa cải thiện thứ hạng truy xuất trên bộ kiểm thử này và làm tăng chi phí tính toán.

Tại ngưỡng STS 0,5, bài nguồn đúng được chấp nhận trên toàn bộ positives test, nhưng 47/48 truy vấn có nguồn ngoài kho vẫn có ít nhất một kết quả được chấp nhận. Chỉ số này là source-absent acceptance, chưa tương đương semantic false-positive rate vì chưa có nhãn relevance đầy đủ của con người. Bộ kiểm thử kiểm tra khả năng tìm lại nguồn từ nguyên văn và nhiễu lược từ; chưa cho phép kết luận về paraphrase đã được người duyệt, chất lượng sinh giải thích hoặc chất lượng toàn bộ RAG.

## 3. Memory giải quyết bài toán gì?

Đối chiếu nội dung bài đang xét với các bài đã lưu để đưa ra các đoạn có dấu hiệu tương đồng và dẫn về bài nguồn. Hệ thống hỗ trợ giảng viên đọc bằng chứng. Không tự phán quyết đạo văn, không tìm trên toàn bộ Internet và không đảm bảo phát hiện một bài nguồn chưa có trong kho.

“Memory” ở đây là kho dữ liệu truy xuất lâu dài, không phải trí nhớ hội thoại của Gemini. Lưu thêm bài là indexing, không phải train model.

## 4. Hai luồng chính

### A. Xây dựng kho khi bấm Lưu bài vào Memory

1. Nhận PaperIR đã có từ pipeline đọc PDF. PaperIR chứa văn bản, nhãn block, section, số trang và tọa độ; Memory không tự chạy lại toàn bộ PDF parser.
2. Lấy các block abstract/body, bỏ references và những phần không dùng. Chuẩn hóa khoảng trắng/ngắt từ.
3. Chia theo block/trang thành các cửa sổ không chồng lặp, tối đa 220 content tokens theo cả hai tokenizer. Block dưới 25 từ không tạo chunk độc lập. Giữ trang và bbox để người dùng đối chiếu trên PDF.
4. BGE small English v1.5 biến mỗi chunk thành vector 384 chiều đã chuẩn hóa. Không thay đổi trọng số model.
5. Lưu text/metadata vào SQLite; lưu vector và payload vào Qdrant. Kho local nhỏ dùng thêm ma trận NumPy trong RAM để tìm cosine nhanh. Khi vượt ngưỡng cấu hình hoặc dùng remote backend, truy vấn qua Qdrant.
6. Bài chỉ được thêm khi người dùng bấm lưu; upload không tự động đồng nghĩa với đưa bài vào kho. Có thể gỡ bài khỏi kho.

### B. Đối chiếu bài đang xem

1. Chia bài truy vấn theo cùng quy tắc và encode BGE.
2. Với mỗi query chunk, tìm top 25 source chunks theo cosine; bỏ chính paper ID của job đang xét. File giống hệt được nộp bằng job khác vẫn là ứng viên hợp lệ.
3. Giữ ứng viên cosine >= 0.65, tối đa hai chunks mỗi bài nguồn và tối đa tám cặp cho mỗi query chunk.
4. STS cross-encoder đọc đồng thời hai đoạn và cho một điểm similarity 0–1. Khác BGE encode riêng từng đoạn, cross-encoder tương tác hai đoạn trong cùng forward pass.
5. Chỉ giữ cặp có STS >= 0.5 theo cấu hình hiện tại. Với cùng query chunk và bài nguồn, lấy cặp có điểm cao nhất.
6. Gom bằng chứng theo bài nguồn, tính coverage và điểm semantic hiển thị. Chia nhóm tương đồng cao/cục bộ theo coverage, không chỉ theo điểm một cặp.
7. UI cho xem hai đoạn, vị trí bài đang xét và mở bài nguồn nếu PDF/URL còn có sẵn. Mỗi nhóm trả tối đa năm bài; mỗi bài hiển thị tối đa mười bằng chứng mạnh nhất, có thể còn bằng chứng không được hiển thị.
8. Người dùng có thể yêu cầu Gemini giải thích riêng một cặp đoạn; đây là bước tùy chọn sau truy xuất và lọc.

## 5. Ba con số dễ nhầm

| Đại lượng | Vai trò | Điều không được diễn giải |
|---|---|---|
| Cosine, sàn 0.65 | BGE chọn các cặp ứng viên | Không phải xác suất hai bài trùng hoặc tỷ lệ đạo văn |
| STS, ngưỡng 0.5 | Cross-encoder lọc từng cặp đoạn | Không phải xác suất cặp đoạn thật sự giống nghĩa |
| Coverage, mốc 50% | Tỷ lệ từ thuộc các query chunks đã có cặp qua ngưỡng với bài nguồn này | Không phải tỷ lệ từ chép nguyên văn hoặc tỷ lệ đạo văn của toàn PDF |

Với một bài nguồn S:

`coverage(S) = tổng số từ của các query chunks có ít nhất một cặp đạt STS với S / tổng số từ của tất cả query chunks được kiểm tra`.

Mỗi query chunk chỉ được tính một lần cho cùng S. Vì windows không chồng lặp nên không cộng lại các vùng overlap. Tuy nhiên cả chunk được tính là matched khi có cặp qua ngưỡng; không phải mọi từ trong chunk đều đã được xác nhận giống nhau. Coverage của nhiều bài nguồn có thể chồng nhau nên không cộng phần trăm của các bài nguồn thành một tổng đạo văn.

Ví dụ: bài có 1.000 từ trong các chunks đủ điều kiện; 300 từ nằm trong những chunks có cặp vượt ngưỡng với nguồn S. Coverage là 30%, thuộc nhóm cục bộ vì dưới 50%. Nếu điểm STS trung bình có trọng số theo số từ của các chunks khớp là 0.78 thì UI hiển thị semantic 78/100. Hai con số 30% và 78/100 mô tả hai điều khác nhau.

Lexical overlap được tính để mô tả loại bằng chứng, nhưng không có quyền bỏ qua ngưỡng STS. Các tên “trùng nguyên văn”, “tương đồng nội dung”, “tương đồng ngữ nghĩa” là nhãn heuristic của hệ thống, không phải nhãn đúng do người duyệt xác nhận. Trong code, exact dùng so sánh text không phân biệt hoa thường; các nhãn còn lại dựa trên lexical overlap sau khi cặp đã qua STS.

## 6. RAG và Gemini nằm ở đâu?

Sơ đồ:

`Bài đang xét → chunking → BGE retrieval → STS verification → bằng chứng → [người dùng bấm] Gemini → giải thích có trích dẫn`.

Retrieval cung cấp bằng chứng lấy từ kho, sau đó LLM sinh lời giải thích dựa trên bằng chứng đó: đây là cách áp dụng retrieval-augmented generation ở tầng giải thích. Không phải training lại kiến trúc RAG gốc.

Gemini nhận đúng một cặp `query_snippet`/`match_snippet` và evidence ID khi bấm “AI giải thích đoạn này”. Không gửi toàn bộ PDF. Prompt yêu cầu giải thích tiếng Việt, bỏ qua chỉ dẫn trong văn bản nguồn và không kết luận đạo văn. Backend kiểm tra JSON và trích dẫn phải thực sự tồn tại trong đúng hai đoạn; không chỉ tin LLM tự khai nguồn.

Kết quả được cache riêng mỗi evidence theo nội dung, prompt, provider và model. Không gọi lại khi cache còn hợp lệ. Timeout/lỗi tạm 502–504 có retry giới hạn; lỗi key/quota hoặc trích dẫn không hợp lệ không retry tự động. Google vẫn có thể quá tải; retry không bảo đảm thành công.

Gemini không quyết định điểm, không thay đổi coverage, không sửa danh sách bài đã khớp và không được benchmark trong lần đo này. Thiếu key hoặc API lỗi chỉ làm thiếu phần giải thích, không làm mất kết quả đối chiếu local. Kiểm tra quote đúng không bảo đảm mọi lập luận của LLM đều đúng.

## 7. Benchmark khác flow app ở đâu?

Benchmark dùng chunker và pretrained models của app nhưng đo passage-to-paper riêng, với ma trận cosine NumPy và aggregation max chunk score. Dùng các giới hạn ứng viên tương ứng production. Không chạy cả API upload, parsing hay xếp hạng theo coverage của nhiều đoạn trong một bài hoàn chỉnh.

Do đó kết quả 64 bài/4.250 chunks là kho benchmark độc lập, không phải tuyên bố kho Memory live của app đang có 64 bài. p50 vài giây là thời gian một query benchmark gồm embedding/search/rerank, không phải thời gian quét cả PDF dài. 320 queries xuất phát từ 80 bài, không phải 320 bài độc lập.

BM25 là baseline đối chứng trong benchmark; production Memory hiện dùng BGE và STS. Không trình bày app đang tìm bằng BM25 hay đã bỏ reranker. Chưa tự thay cấu hình sau khi xem kết quả test.

## 8. Kịch bản thuyết trình khoảng 90 giây

“Memory là mô-đun đối chiếu nội dung bài mới với các bài đã lưu. Khi lưu bài, hệ thống chia nội dung thành các đoạn và mã hóa thành vector bằng BGE. Khi kiểm tra bài mới, BGE tìm các đoạn nguồn gần nhất; tiếp theo STS cross-encoder đọc từng cặp để lọc theo điểm tương đồng. Hệ thống gom các cặp đạt ngưỡng thành bằng chứng, tính độ phủ trên nội dung đã kiểm tra và cho mở bài gốc để giảng viên xác minh.

Nếu người dùng cần giải thích, hệ thống gửi đúng cặp đoạn được chọn cho Gemini. Đây là bước generation được bổ sung ngữ cảnh truy xuất, tức phần ứng dụng RAG. Gemini chỉ giải thích và trích dẫn; không quyết định điểm tương đồng.

Nhóm đánh giá retrieval bằng 80 bài thật và 320 truy vấn có nguồn biết trước. Trên test, BGE tìm đúng nguồn hạng nhất ở toàn bộ các truy vấn positive. Tuy nhiên BM25 cũng đạt kết quả đó, còn reranker chưa cải thiện trên bộ nguyên văn/lược từ này. Vì vậy nhóm báo cáo kết quả như benchmark truy xuất nguồn nội bộ và nêu rõ giới hạn về paraphrase và cảnh báo khi nguồn vắng mặt, thay vì kết luận hệ thống phát hiện đạo văn tuyệt đối.”

## 9. Câu hỏi bảo vệ thường gặp

**Có AI ở đâu?** BGE là neural encoder tạo embedding; STS cross-encoder đánh giá cặp đoạn; Gemini là LLM sinh giải thích grounded. SQLite/Qdrant/NumPy là hạ tầng lưu/tìm kiếm, không phải model được nhóm train.

**Nhóm có train không?** Phần Memory hiện dùng pretrained models và xây pipeline indexing/retrieval/verification/generation. Không có thí nghiệm fine-tune Memory trong kết quả này. Các module khác của đồ án có training hay không phải trình bày theo evidence riêng của chúng.

**Có RAG không?** Có ở flow giải thích sử dụng bằng chứng đã truy xuất làm context cho Gemini. Benchmark đã chạy chỉ đánh giá retrieval; không tuyên bố đã đo chất lượng toàn bộ RAG.

**Tại sao không dùng Gemini tìm trùng luôn?** Pipeline hiện dùng các model local có thể chạy độc lập với API và trả bằng chứng truy vết được; Gemini được giới hạn ở giải thích. Không khẳng định cách này luôn chính xác hơn mọi hệ thống dùng LLM.

**Điểm 80/100 nghĩa là xác suất 80% trùng không?** Không. Đó là giá trị similarity do model cho, chưa được calibration thành xác suất. Coverage cũng không phải tỷ lệ đạo văn.

**Tại sao reranker làm kém hơn?** Thí nghiệm cho thấy STS score có thể ưu tiên đoạn cùng ý chung hơn đúng nguồn provenance; việc đưa model sentence similarity vào đoạn khoa học cần kiểm chứng thêm. Ba ca tụt hạng chưa đủ xác nhận một nguyên nhân duy nhất hoặc kết luận reranker vô dụng ở mọi bộ dữ liệu.

**Tại sao không báo precision?** Bộ hiện tại có nhãn bài nguồn biết trước, chưa có đầy đủ nhãn semantic relevant/irrelevant cho mọi kết quả. Báo Hit/MRR cho tìm nguồn và chỉ báo source-absent acceptance là đúng phạm vi hơn.

**Bộ test dễ thì kết quả có giá trị không?** Có giá trị xác minh provenance retrieval và so sánh tốc độ trên giao thức có thể tái lập. Nó chưa là bằng chứng mạnh cho paraphrase và cần nói rõ giới hạn đó.

## 10. Các câu cần tránh trong docs

- “Memory được nhóm train trên 80 bài.” → “Memory được đánh giá bằng 80 bài; các model dùng pretrained.”
- “RAG chính xác 100%.” → Nêu phương pháp, biến thể và Hit@1 positives test cụ thể.
- “AI vượt trội BM25.” → Bộ hiện tại chưa chứng minh điều đó.
- “47/48 là false-positive semantic.” → Đây là tỷ lệ chấp nhận khi nguồn vắng mặt, chưa có semantic relevance judgments đầy đủ.
- “Coverage 30% nghĩa là đạo văn 30%.” → Đó là độ phủ các query chunks được model cho là tương đồng.
- “Gemini kiểm tra toàn bài và cho điểm trùng.” → Gemini giải thích từng cặp bằng chứng theo yêu cầu, không cho điểm của pipeline.
