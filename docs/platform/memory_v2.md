# Paper Memory v2 — Semantic retrieval và RAG

## Phạm vi

Memory đối chiếu văn bản đọc được với kho bài đã lập chỉ mục. Hệ thống cung cấp bằng chứng tương đồng cho giảng viên; không xác định ý định tác giả hoặc tự kết luận đạo văn.

Luồng: **PaperIR → đoạn văn → BGE embedding → cosine retrieval → STS Cross-Encoder → lọc ngưỡng → coverage → bằng chứng → RAG giải thích theo yêu cầu**.

Hai tầng AI đầu chạy local, không cần API key. LLM chỉ giải thích bằng chứng đã qua bộ lọc; không sửa điểm, không quyết định cảnh báo. Đây là phần Retrieval-Augmented Generation thực tế của hệ thống.

## Chạy và cấu hình

Từ thư mục repository:

```powershell
python -m pip install -r platform/backend/requirements.txt
cd platform/web
npm ci
npm run build
cd ../..
python platform/backend/scripts/build_memory_index.py --device cpu
python platform/backend/run.py
```

Script index cần `research/layoutnet/outputs/data_v2/train.jsonl.gz` (không có trong Git). Metadata Excel là tùy chọn. Nếu chưa có corpus train, có thể xử lý PDF bằng ứng dụng rồi bấm **Lưu bài vào Memory**, tạo kho bài nộp để đối chiếu các bài tiếp theo.

Lần đầu cần mạng tải hai model từ Hugging Face:

- `BAAI/bge-small-en-v1.5`: embedding 384 chiều, giữ tương thích không gian embedding của sản phẩm.
- `cross-encoder/stsb-roberta-base`: model STS đánh giá trực tiếp một cặp đoạn, đầu ra sigmoid 0–1. STS phù hợp với tương đồng ý nghĩa hơn việc dùng điểm relevance của một model tìm kiếm làm bằng chứng sao chép. Tuy vậy, model được huấn luyện trên câu và cần đánh giá thêm trên đoạn khoa học.

Sau khi đã tải, model có thể dùng cache local. Nếu model không tải được, Memory báo chưa xác minh; không tự chuyển sang cảnh báo chỉ dựa trên trùng từ.

Các giá trị trong `platform/backend/configs/platform.yaml`:

| Cấu hình | Mặc định | Ý nghĩa |
|---|---|---|
| `dir` | `data/memory_v2` | Kho mới; không tự xóa hoặc chuyển kho v1 |
| `device` | `cpu` | Có thể dùng `cuda` khi có PyTorch CUDA và GPU phù hợp |
| `semantic_threshold` | `0.80` | Chỉ giữ cặp đoạn có STS >= ngưỡng; giá trị khởi đầu, chưa hiệu chỉnh trên dữ liệu nhóm |
| `retrieval_floor` | `0.65` | Cosine tối thiểu để đưa vào tầng xác minh |
| `per_chunk_hits` | `25` | Số ứng viên vector lấy cho mỗi đoạn truy vấn |
| `max_pairs_per_chunk` | `8` | Giới hạn số cặp chấm STS mỗi đoạn, tối đa 2 ứng viên/bài nguồn |
| `min_similarity` | `0.50` | Coverage để chia nhóm nhiều đoạn và cục bộ; cả hai nhóm đều qua cùng bộ lọc STS |
| `top_k` | `5` | Tối đa 5 bài mỗi nhóm |
| `numpy_max_vectors` | `100000` | Ngưỡng dùng tìm kiếm NumPy local |

Tăng giới hạn ứng viên có thể tăng recall nhưng làm Cross-Encoder chậm hơn. Không có giá trị tối ưu chung cho mọi corpus. Mỗi lần đổi model hoặc ngưỡng cần đo lại.

## Gemini free tier (mặc định)

1. Tạo Gemini API key tại https://aistudio.google.com/apikey.
2. Trong Google AI Studio, dùng project ở **Free tier**. Key tự nó không quyết định tính phí: nếu project bật billing thì request có thể được tính phí theo gói. Kiểm tra tier/quota trong AI Studio trước khi dùng.
3. Điền vào `platform/backend/.env`:

```dotenv
PAPERGUARD_MEMORY_LLM_PROVIDER=gemini
PAPERGUARD_GEMINI_API_KEY=<Gemini API key của bạn>
PAPERGUARD_MEMORY_LLM_MODEL=gemini-3.1-flash-lite
PAPERGUARD_MEMORY_SEMANTIC_THRESHOLD=0.50
```

4. Khởi động lại backend rồi mở tab Memory, chọn bài có bằng chứng và bấm **AI giải thích**.

Backend dùng Gemini REST `generateContent`, không cần cài thêm Google SDK. Gemini free tier có hạn mức theo project/model; nếu nhận 429 thì chờ hoặc kiểm tra quota. Tự thử lại tối đa hai lần với timeout/lỗi 502–504; không tự chuyển sang OpenAI. Model mặc định được kiểm tra trên bảng giá Google ngày 2026-11-24; tính khả dụng/quota vẫn phụ thuộc tài khoản.

Mỗi lần bấm chỉ gửi đúng một cặp đoạn đã xác minh, có cache riêng từng evidence. Nội dung dùng với free tier có thể được Google sử dụng để cải thiện sản phẩm; nên dùng bài công khai hoặc dữ liệu demo phù hợp. Cache giải thích gồm provider, model và bằng chứng; đổi provider/model không dùng lại giải thích cũ.

## OpenAI thay thế (tùy chọn)

Tạo `platform/backend/.env` từ `.env.example`, cấu hình tại máy chạy backend:

```dotenv
PAPERGUARD_MEMORY_LLM_PROVIDER=openai
PAPERGUARD_MEMORY_LLM_API_KEY=<khóa OpenAI của bạn>
PAPERGUARD_MEMORY_LLM_MODEL=gpt-4.1-mini
PAPERGUARD_MEMORY_DEVICE=cpu
PAPERGUARD_MEMORY_SEMANTIC_THRESHOLD=0.50
```

Không đưa khóa vào frontend, Git, ảnh chụp hoặc báo cáo đồ án. Không cần điền khóa để chạy đối chiếu local.

Lựa chọn OpenAI thay thế: **GPT-4.1 mini** vì hỗ trợ structured outputs và đủ phù hợp cho tác vụ giải thích ngắn có bằng chứng; đây không phải khẳng định là model tốt nhất cho mọi bộ dữ liệu. Có thể thay tên model hỗ trợ Chat Completions + JSON Schema qua biến môi trường và đánh giá lại chất lượng/chi phí.

Khi bấm **AI giải thích**:

1. Backend xác nhận bài nguồn còn nằm trong kết quả đối chiếu hợp lệ.
2. Kiểm tra evidence_id thuộc bài nguồn rồi lấy đúng cặp đoạn được chọn, không gửi toàn bộ PDF.
3. Gửi cặp đoạn đến provider đã chọn. Gemini timeout 60 giây/lần, JSON Schema và tối đa 3.072 token đầu ra; OpenAI timeout 45 giây/lần, `store: false` và tối đa 1.800 token. Timeout/lỗi 502–504 tự thử lại tối đa hai lần với backoff; lỗi quota/key và trích dẫn sai không được retry.
4. Model trả summary, claims và limitations theo JSON Schema.
5. Backend kiểm tra ID của bằng chứng và hai trích dẫn nguyên văn cho mỗi claim. Trích dẫn bịa hoặc ID không hợp lệ làm kết quả bị từ chối.
6. Lưu giải thích trong báo cáo. Request lặp với cùng bằng chứng, prompt version và model dùng cache.

Prompt yêu cầu coi nội dung bài báo là dữ liệu và bỏ qua chỉ dẫn trong bài. Kiểm tra trích dẫn giúp giảm giải thích không có căn cứ, nhưng không đảm bảo mọi diễn giải của LLM đều đúng; giảng viên vẫn cần đọc các đoạn gốc. Nếu API lỗi, báo cáo semantic vẫn giữ nguyên.

## Các bước xử lý và cách hiểu điểm

### Chia đoạn

- Đọc abstract và body text theo block/trang, giữ trang và bbox tương ứng.
- Bỏ references, acknowledgments/disclosure và các loại block không phải văn bản mục tiêu.
- Bỏ block dưới 25 từ. Block dài được chia thành cửa sổ không chồng nhau.
- Giới hạn 220 token mỗi đoạn theo cả tokenizer embedding và verifier; hai đoạn cộng token đặc biệt nằm trong context 512.
- Nếu corpus cũ chứa đoạn dài vượt context, verifier báo lỗi yêu cầu rebuild thay vì âm thầm cắt mất nội dung.
- Bbox kho train không có tọa độ; bằng chứng phía bài nộp dùng bbox block. Bbox chưa phải highlight chính xác từng từ tương đồng.

### Truy xuất và xác minh

BGE dùng CLS pooling + chuẩn hóa L2; cosine phục vụ tìm ứng viên. Giữ nhiều đoạn của cùng bài đến sau khi chấm STS, để một ứng viên có cosine cao hơn không loại sớm một ứng viên có ý nghĩa khớp hơn.

Cross-Encoder đọc cả hai đoạn trong cùng forward pass. Chỉ những cặp có STS >= ngưỡng mới tạo bằng chứng. Lexical overlap và raw cosine được hiển thị để giải thích, không có quyền vượt qua bộ lọc semantic.

Không hiển thị danh sách “related” chỉ vì cùng chủ đề. Schema vẫn giữ mảng `related: []` cho tương thích client.

### Coverage và điểm semantic

```text
coverage = tổng số từ của các đoạn truy vấn có bằng chứng đã xác minh
           / tổng số từ của các đoạn truy vấn được trích xuất

semantic = trung bình STS có trọng số số từ, trên các đoạn đã xác minh
```

Mỗi đoạn truy vấn được tính tối đa một lần cho từng bài nguồn. Các cửa sổ không chồng nhau nên không cộng lặp phần overlap như v1. Coverage tính trên đoạn đã trích xuất, không phải toàn bộ PDF, không phải tỷ lệ sao chép chính xác từng từ.

- Coverage >=50%: nhóm “Tương đồng trên nhiều đoạn”.
- Coverage <50% nhưng có bằng chứng semantic: nhóm “Tương đồng cục bộ”. Không đòi trùng câu chữ, nên có thể hiển thị paraphrase.
- `exact` chỉ dùng khi hai đoạn giống nguyên văn sau chuẩn hóa/casefold; các nhãn khác là mô tả theo heuristic, không phải phân loại ý định tác giả.
- Hiển thị tối đa 10 bằng chứng/bài; `evidence_count` ghi số bằng chứng thực tế.

Điểm STS 90/100 **không có nghĩa 90% xác suất đạo văn**. Cùng chủ đề, phủ định, đổi số liệu hoặc đổi thực thể vẫn có thể đánh lừa model; đây là những ca bắt buộc đưa vào đánh giá.

### Nhận diện bài đã lưu

Chỉ loại `paper_id = job:<id hiện tại>` khỏi truy xuất. Bản sao cùng SHA256 ở job khác vẫn được xét. Trạng thái nút Lưu/Gỡ dựa vào ID của chính job, tránh gỡ nhầm hoặc bỏ qua một bài nộp giống file của người khác.

## Lưu trữ và cache

- SQLite lưu bài/đoạn, metadata model và revision UUID.
- Qdrant lưu vector và payload; NumPy giữ cache vector phục vụ tìm kiếm local.
- Thao tác ghi tạo outbox trong cùng transaction SQLite. Việc đồng bộ Qdrant có tính idempotent; tác vụ bị gián đoạn được thực hiện lại trước truy vấn và khi khởi động.
- Nếu đồng bộ chưa thành công, không phục vụ báo cáo có thể dựa trên kho lệch dữ liệu.
- NumPy cache bị invalidated khi ghi; tìm theo lô tối đa 32 đoạn để giới hạn ma trận điểm tạm.
- Báo cáo chỉ được tái sử dụng khi schema, cấu hình và revision corpus trùng khớp. Nếu corpus đổi trong lúc đối chiếu, kết quả bị từ chối và có thể Quét lại.
- Ghi `memory.json` bằng file tạm rồi replace; thao tác Memory/RAG được serialize theo job.
- Kho chứa embedding hoặc phiên bản chunk không tương thích bị từ chối; không trộn vector của hai model.

Remote Qdrant vẫn cần SQLite metadata tương ứng. Triển khai local được thiết kế cho một backend process quản lý kho; không chạy nhiều worker mở cùng Qdrant local directory. Hỗ trợ nhiều tiến trình/máy cùng ghi cần một dịch vụ quản lý kho và metadata chung riêng.

## Đánh giá và tái lập

### Kiểm tra logic, không cần tải model

```powershell
python -m pytest platform/backend/tests/test_memory.py platform/backend/tests/test_memory_semantic.py platform/backend/tests/test_memory_reports.py -q
```

Các ca này dùng verifier giả lập để kiểm tra hợp đồng của pipeline, API, invalidation cache, tự loại bài hiện tại, phục hồi outbox và grounding. Không dùng kết quả unit test làm precision/recall của AI.

### Đánh giá model trên cặp có nhãn

Chuẩn bị JSONL, mỗi dòng:

```json
{"id":"val-001","category":"same_topic_negative","text_a":"Full first passage...","text_b":"Full second passage...","similar":false}
```

```powershell
python platform/backend/scripts/eval_memory_semantic.py path/to/validation.jsonl --output validation_results.json
python platform/backend/scripts/eval_memory_semantic.py path/to/test.jsonl --threshold 0.85 --output test_results.json
```

`0.85` ở lệnh test chỉ là ví dụ. Chọn ngưỡng từ validation trước, đóng băng, sau đó mới đánh giá test. Script in TP/FP/FN/TN, precision, recall, F1, FPR, phân nhóm và sweep ngưỡng. Chỉ nhận các cặp nằm trong context model; không âm thầm truncate.

Các nhóm cần có: exact copy, paraphrase do người viết/LLM viết và người xác nhận, cùng chủ đề khác đóng góp, phủ định/đổi số liệu, đoạn boilerplate, trùng cục bộ, khác chủ đề. Chia theo bài nguồn để tránh leakage, có ít nhất hai thành viên gán nhãn và xử lý bất đồng. Đánh giá thêm PDF thật qua toàn pipeline vì parsing/layout có thể làm giảm chất lượng.

### Đánh giá truy xuất toàn bài

```powershell
python platform/backend/scripts/build_memory_index.py --device cpu
python platform/backend/scripts/eval_memory.py --device cpu
```

Script viết báo cáo mới `docs/platform/memory_benchmark_v2.md`; không ghi đè kết quả v1. Các phép biến đổi tự động chỉ là kiểm tra có kiểm soát, không thay thế tập kiểm thử thực tế có nhãn. Thời gian đối chiếu warm model không bao gồm đọc PDF, LayoutNet hay API giải thích.

## Trạng thái kiểm chứng khi triển khai thay đổi

- Đã chạy unit/integration test Memory với SQLite + Qdrant local thực, verifier giả lập.
- Đã build TypeScript/Vite và kiểm tra giao diện trên dữ liệu giả lập (bằng chứng, RAG, lưu bài, kho trống, lỗi).
- Chưa có số đo chất lượng model v2 trên corpus thật: bản clone thiếu dữ liệu train/index; môi trường kiểm thử tải PyTorch/Transformers gặp lỗi kết nối.
- Chưa gọi Gemini/OpenAI thật vì chưa cấu hình API key. Request/response và validation của cả hai provider được kiểm tra bằng HTTP giả lập.
- Benchmark v1 không chứng minh chất lượng v2. Không báo cáo “100%” cho phiên bản mới khi chưa chạy đánh giá thực nghiệm.

## Tham khảo model và API

- [BGE small English v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5)
- [STS Cross-Encoder](https://huggingface.co/cross-encoder/stsb-roberta-base)
- [GPT-4.1 mini](https://developers.openai.com/api/docs/models/gpt-4.1-mini)
- [Structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs)

- [Gemini free tier và giá](https://ai.google.dev/gemini-api/docs/pricing)
- [Gemini API key](https://ai.google.dev/gemini-api/docs/api-key)
- [Gemini structured output](https://ai.google.dev/gemini-api/docs/structured-output)


## Rà soát flow và UI (2026-11-24)

Flow được rà soát: PaperIR → chia đoạn theo token → embedding truy xuất ứng viên → STS Cross-Encoder lọc cặp → coverage theo đoạn truy vấn → bằng chứng → Gemini giải thích khi người dùng yêu cầu. Việc lưu bài vào kho vẫn là thao tác riêng, không diễn ra tự động sau upload.

RAG phù hợp với phần giải thích: đoạn nguồn được truy xuất, đi qua bộ lọc, rồi được đưa vào ngữ cảnh để LLM sinh nhận xét có dẫn chứng. Đây là một ứng dụng theo mẫu retrieval-augmented generation, không phải việc tái huấn luyện kiến trúc RAG gốc. Retrieval/reranking vẫn chịu trách nhiệm xác định ứng viên; LLM không sửa điểm hoặc đưa ra phán quyết đạo văn. Đối chiếu lexical/cosine và tên model đã được bỏ khỏi luồng UI chính, thông tin cần để đánh giá kết quả nằm trong mục mở rộng và tài liệu này.

Bản báo cáo hiện tại đủ để thực hiện flow vận hành, nhưng chưa đủ căn cứ khẳng định chất lượng đã hoàn chỉnh. Đặc biệt STS-B là bộ dữ liệu câu tiếng Anh; áp dụng model STS cho đoạn khoa học cần hiệu chỉnh riêng. Ngưỡng 0.50 theo lựa chọn người dùng được giữ nguyên, không tự đổi trong lần rà soát.

Một ảnh chụp kết quả lưu của bốn tài liệu giả lập (kho gồm 2 bài, ngưỡng 0.50) cho thấy:

| Ca giả lập | Kết quả so với bài nguồn LanternVoxel |
|---|---|
| High overlap / LumenGate | Coverage 92.8%, semantic trung bình 76.5/100 |
| Local splice / TraceHarbor | Coverage 36.5%, semantic trung bình 72.1/100 |
| Same-domain negative / CorridorLedger | Vẫn có local alert: coverage 2.5%, semantic 52.6/100 |

Các giá trị là kết quả trong `memory.json` đã lưu, không phải phép đánh giá mới trên corpus độc lập. Ca negative là dấu hiệu cảnh báo nhầm ở ngưỡng thấp. Tỷ lệ trùng thiết kế của bài splice cũng không tương đương coverage của model. Cần dùng thêm negative cùng chủ đề, phủ định, đổi số liệu và paraphrase thực tế; chọn ngưỡng trên validation, sau đó đánh giá test đã đóng băng. Bốn tài liệu giả lập không đủ để công bố precision/recall. Không che dấu false positive bằng UI hoặc dùng LLM để hợp thức hóa kết quả.

UI nay mở được bài nguồn theo hai đường: bài upload còn tồn tại mở trực tiếp PDF ở đúng trang bằng chứng; bài corpus có URL/DOI mở liên kết bên ngoài. Trạng thái PDF local được kiểm tra lại mỗi khi đọc báo cáo, vì metadata Memory có thể còn tồn tại sau khi job nguồn bị xóa. Nếu không còn PDF và không có liên kết ngoài, UI thông báo rõ và vẫn cho xem đoạn văn đã lưu.

Khả năng vận hành còn phụ thuộc dữ liệu và dịch vụ: corpus v1 trong Guild chưa thể dùng trực tiếp làm index v2; cần reindex. Gemini free tier có quota và có thể quá tải; lỗi sinh giải thích được hiển thị cạnh nút, có thể thử lại, và không làm mất kết quả semantic.

Nguồn phương pháp: [Lewis et al., Retrieval-Augmented Generation (2020)](https://arxiv.org/abs/2005.11401); [model card STS Cross-Encoder](https://huggingface.co/cross-encoder/stsb-roberta-base).

## Benchmark retrieval trên 80 bài thật

Xem [hướng dẫn, thiết kế dataset và lệnh chạy](memory_retrieval_benchmark_v2.md). Chạy `platform/backend/scripts/run_memory_benchmark.ps1` để tạo log và kết quả riêng dưới `platform/backend/data/benchmark_runs/memory/`. Lượt pilot của trợ lý đã dừng theo yêu cầu, chưa có kết quả cuối để báo cáo. Phân biệt phép thử truy xuất nguồn nguyên văn/nhiễu từ với paraphrase semantic đã duyệt.
