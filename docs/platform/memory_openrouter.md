# OpenRouter cho AI giải thích Memory

OpenRouter được thêm như provider riêng bên cạnh Gemini và OpenAI. Phần embedding, STS verification, coverage, lưu kho và benchmark local không thay đổi. Không cần chạy lại benchmark retrieval chỉ vì đổi dịch vụ giải thích.

## Cấu hình

Mở `D:\PaperGuard_Final\platform\backend\.env` và chỉnh các dòng sau (thay dòng có sẵn, tránh cấu hình trùng):

```dotenv
PAPERGUARD_MEMORY_LLM_PROVIDER=openrouter
PAPERGUARD_OPENROUTER_API_KEY=YOUR_OPENROUTER_KEY
PAPERGUARD_MEMORY_LLM_MODEL=openai/gpt-4.1-mini
```

Không dùng key OpenRouter trong biến Gemini/OpenAI. Key chỉ nằm backend, không đi qua frontend, không đưa vào Git. Biến môi trường đang được set ở terminal có thể ưu tiên hơn `.env`; nếu sửa file nhưng app vẫn dùng cấu hình cũ, kiểm tra biến môi trường tương ứng mà không in key ra màn hình.

Ví dụ model trên là GPT-4.1 Mini qua OpenRouter, có tính phí; không phải free model. Model ID phải đúng dạng `hãng/model` (có thể có hậu tố như `:free` nếu model thực sự tồn tại và hỗ trợ yêu cầu). Chọn model/endpoint hỗ trợ `response_format` JSON Schema. Không bảo đảm mọi model free chạy được schema hoặc sẵn sàng ổn định. Không cấu hình `openrouter/free` làm mặc định vì cần kiểm soát model và khả năng schema cho tác vụ trích dẫn.

Khởi động lại backend từ root repo:

```powershell
cd D:\PaperGuard_Final
.\.venv\Scripts\python.exe platform\backend\run.py
```

Nếu backend đang chạy thì dừng ở terminal đó trước khi khởi động lại. Tải lại trang, mở Memory và bấm “AI giải thích đoạn này”. Phần Thông tin đối chiếu sẽ ghi OpenRouter. Đổi provider/model tự làm cache giải thích cũ hết hiệu lực; kết quả retrieval giữ nguyên nếu cấu hình và kho không đổi.

## Request và kiểm tra

- Endpoint cố định `https://openrouter.ai/api/v1/chat/completions`, Bearer key riêng `PAPERGUARD_OPENROUTER_API_KEY`.
- Gửi đúng một evidence pair, có system prompt và JSON Schema strict; `provider.require_parameters=true` để loại các endpoint không hỗ trợ tham số cần thiết.
- Giới hạn mặc định `max_tokens=4096` (có thể cấu hình), timeout 90 giây/lần. Giữ retry tối đa hai lần cho timeout/502–504, không retry key/quota/credit hoặc output sai.
- Không có danh sách model fallback trong request. OpenRouter có thể định tuyến tới các nhà cung cấp hosting của cùng model theo cơ chế dịch vụ của họ; đây không phải gọi trực tiếp Google/OpenAI bằng key khác.
- Kiểm tra JSON, evidence ID và trích dẫn nguyên văn trên backend trước khi hiển thị. Không dùng JSON mode không ràng buộc schema làm fallback âm thầm.
- 402: thiếu credit/ngân sách; 429: rate limit/quota; 503: upstream không sẵn sàng; 504: timeout; 502 từ app có thể là model trả JSON/trích dẫn không hợp lệ hoặc provider từ chối request. Kiểm tra model hỗ trợ schema và key/project khi cần.

Nội dung cặp đoạn được gửi qua OpenRouter tới nhà cung cấp hosting model; chính sách dữ liệu tùy dịch vụ/endpoint. Gemini key và OpenAI key không được gửi tới OpenRouter. Không kiểm thử live bằng key của người dùng trong lần tích hợp; các regression tests dùng HTTP giả lập.

## Tài liệu thuyết trình

Nếu demo bằng OpenRouter, mô tả tầng generation là “LLM được gọi qua OpenRouter”, ghi thêm model ID thực tế. OpenRouter là gateway/API routing, không phải tên model. Các docs/result cũ nhắc Gemini mô tả cấu hình trước đây; benchmark local vẫn là cùng thí nghiệm, không được gọi là benchmark model OpenRouter.

Nguồn: [API reference](https://openrouter.ai/docs/api/reference/overview), [Structured outputs](https://openrouter.ai/docs/guides/features/structured-outputs), [Provider routing](https://openrouter.ai/docs/guides/routing/provider-selection), [GPT-4.1 Mini](https://openrouter.ai/openai/gpt-4.1-mini).

## Dùng preset chứa nhiều model free

Ứng dụng hỗ trợ `@preset/slug` trong biến model. Copy đúng API identifier của preset từ OpenRouter; tên hiển thị có thể khác slug. Ví dụ preset có slug `memory-paper`:

```dotenv
PAPERGUARD_MEMORY_LLM_PROVIDER=openrouter
PAPERGUARD_OPENROUTER_API_KEY=YOUR_OPENROUTER_KEY
PAPERGUARD_MEMORY_LLM_MODEL=@preset/memory-paper
```

Mỗi dòng riêng, không thêm dấu backslash cuối dòng. Key có thể đặt trong dấu nháy. Key cần có quyền dùng preset trong đúng tài khoản/workspace. Nếu API identifier thực tế là `@preset/memory-paperguard` thì giữ đúng identifier đó, không suy từ tên hiển thị.

Ba model trong preset được OpenRouter định tuyến/fallback theo cấu hình preset; không có nghĩa app tự gọi cả ba rồi so sánh/bỏ phiếu. Trong preset, chỉ chọn các model free mong muốn và các endpoint hỗ trợ JSON Schema; bật yêu cầu hỗ trợ đầy đủ tham số (`provider.require_parameters=true`). Không thêm paid fallback nếu chỉ muốn free. Preset nên không có system prompt xung đột với schema/giải thích ngắn và không cần thêm tools cho tác vụ này.

Với preset, app không gửi block `provider` riêng để tránh ghi đè hạn chế routing bạn đã lưu; vẫn gửi response_format JSON Schema, max_tokens và prompt PaperGuard. Request parameters có thể ghi đè các trường tương ứng của preset. Nếu không endpoint/model nào hỗ trợ schema hoặc hết quota free, request vẫn có thể lỗi; app không âm thầm bỏ kiểm tra JSON/trích dẫn.

Sau khi sửa .env, restart backend. Khi đổi cấu hình preset trên web nhưng giữ cùng slug, bấm “Quét lại” Memory để tạo báo cáo/bằng chứng mới và bỏ cache giải thích cũ. App không tự phát hiện nội dung preset đã đổi từ xa. Trường model trong kết quả là slug preset đã cấu hình; xem OpenRouter Activity để biết model hosting thực tế được dùng trong từng request.

Tham khảo: [Presets](https://openrouter.ai/docs/guides/features/presets), [Use a preset](https://learn.openrouter.ai/courses/control-routing/use-a-preset).

## Xử lý khi LLM không tạo được giải thích hợp lệ

Sau khi đã có evidence hợp lệ, service không để lỗi LLM làm mất phần đối chiếu: nếu lời giải thích thất bại sau retry, trả JSON HTTP 200 với `mode=evidence_fallback`, `provider=local`, `model=evidence-template-v1`. UI ghi rõ “Bằng chứng dự phòng — chưa có giải thích AI”, hiện nguyên nhân an toàn và trích hai câu/đoạn rút trực tiếp từ evidence. Đây là extractive template, không phải lời phân tích semantic của LLM. Scores và cảnh báo Memory không bị thay đổi.

Phần dự phòng không được ghi vào cache AI thành công; nút “Thử lại với AI” có thể gọi lại. Các model/key chưa cấu hình đúng hoặc evidence ID không hợp lệ vẫn bị validation trước khi sinh giải thích. Không có bảo đảm tuyệt đối API free luôn đáp ứng hoặc toàn ứng dụng luôn không lỗi.

Lỗi transport như RemoteProtocolError được thử lại có giới hạn, tương tự timeout/HTTP 502–504. Không tự thử vô hạn hoặc chuyển sang model trả phí. Nội dung JSON sai/trích dẫn không khớp không được coi là generation thành công; không tắt kiểm tra grounding chỉ để có câu trả lời.

Backend ghi một dòng chẩn đoán dạng `Memory explanation unavailable provider=... model=... cause=... upstream_status=...`. Cause phân biệt invalid_json, ungrounded_quote, unknown_evidence, invalid_or_incomplete_output và lỗi transport. Không log request bodies, snippets, keys hay toàn bộ response upstream. Với OpenRouter có thêm metadata model và finish_reason khi nhận được completion.

Các mã lỗi ở phần Request phía trên mô tả lỗi upstream/phân loại nội bộ; khi service đã có evidence và xử lý dự phòng thành công, HTTP ngoài trả 200 kèm warning/mode, không có nghĩa LLM thành công. Không dùng số HTTP 200 này làm tỷ lệ thành công generation.

Preset fallback do OpenRouter quyết định theo cấu hình và lỗi mà gateway nhận được. Nếu upstream trả completion nhưng backend phát hiện trích dẫn bịa hoặc nội dung sai schema, OpenRouter không tự biết lỗi grounding của PaperGuard để đổi model. Việc nhìn thấy nhiều requests tới một model không chứng minh preset đã lần lượt thử cả ba model.

Đã kiểm tra bằng mock regression các ca lỗi rồi phục hồi và tránh cache dự phòng; 84 tests Memory passed, frontend build thành công. Một probe live dùng hai câu fixture trong môi trường kiểm tra bị ngắt kết nối trước khi có response nên chưa xác định nguyên nhân gốc của các requests người dùng đã gửi. Không suy từ đó rằng Google/OpenRouter chắc chắn là bên gây lỗi.

## Chẩn đoán hết token với preset hiện tại

Probe dùng hai câu fixture (không phải bài người dùng) đã nhận HTTP 200 từ preset `@preset/memory-paperguard`, model thực tế `recursive/flint-v1.0:free`, `finish_reason=length`, `completion_tokens=1800`. Đây là bằng chứng API identifier/preset có thể gọi được nhưng ngân sách 1800 do app đặt quá hạn chế cho lần generation đó. Không suy ra mọi lỗi ConnectError trước đây cùng nguyên nhân: ConnectError xảy ra ở tầng kết nối trước HTTP.

Backend hiện cho phép điều chỉnh:

```dotenv
PAPERGUARD_OPENROUTER_MAX_TOKENS=4096
PAPERGUARD_OPENROUTER_REASONING_EFFORT=low
```

`max_tokens` bao gồm reasoning và output trên nhiều model. `low` là yêu cầu giảm reasoning cho model hỗ trợ; không bảo đảm mọi model sẽ tuân theo giống nhau. Đặt effort=`preset` để không gửi reasoning override và giữ cấu hình thinking trên OpenRouter. Các giá trị chấp nhận: preset/none/minimal/low/medium/high. Không dùng none cho model bắt buộc reasoning. Budget từ 512 đến 16384; tăng budget có thể tăng quota/chi phí/độ trễ, không làm app tự đổi model hoặc mở paid fallback. Không dùng exclude reasoning như cách giảm token budget vì exclude chỉ ẩn reasoning trong response.

Log đã bổ sung root_cause/errno/tls_verify_code để phân biệt DNS, kết nối và SSL mà không in khóa hay nội dung bài. Không tắt SSL verification và không thay DNS/VPN/firewall chỉ dựa trên dòng ConnectError. Các kiểm tra trong sandbox có giới hạn mạng nên lỗi DNS riêng trong sandbox không được dùng để kết luận mạng máy người dùng lỗi.

Tham khảo: [OpenRouter reasoning tokens](https://openrouter.ai/docs/guides/best-practices/reasoning-tokens).

Probe sau sửa, cùng hai câu fixture và cùng preset, đã thành công: model `recursive/flint-v1.0:free`, HTTP 200, finish_reason=stop, completion_tokens=3062, một claim qua kiểm tra JSON/evidence/quotes, thời gian khoảng 57 giây. Cấu hình probe: max_tokens=4096, reasoning effort=low. Timeout OpenRouter tăng từ 60 lên 90 giây để có khoảng đệm cho tốc độ thực tế đã đo. Đây là kiểm tra tích hợp một mẫu, không phải benchmark generation hoặc cam kết SLA cho free API.
