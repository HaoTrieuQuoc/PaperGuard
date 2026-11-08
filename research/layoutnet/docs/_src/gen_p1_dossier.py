from dossier_lib import diff, Refs, fill, REFDB

HF_FWD = [
    "# transformers: LayoutLMv3ForTokenClassification.forward (B2 dùng nguyên hàm này, rút gọn)",
    "outputs = self.layoutlmv3(input_ids, bbox=bbox, attention_mask=attention_mask, pixel_values=pixel_values)",
    "sequence_output = outputs[0][:, :seq_length]",
    "sequence_output = self.dropout(sequence_output)",
    "logits = self.classifier(sequence_output)",
    "loss = CrossEntropyLoss()(logits.view(-1, self.num_labels), labels.view(-1))",
]
T = "b2_layoutlmv3.py  →  p1_pglayoutnet.py"
D = {
    "hook": diff(T, [
        ("h", "@@ tạo model: lớp con thay cho lớp gốc @@"),
        ("d", "B2", 177, 180), ("a", "P1", 369, 373),
        ("h", "@@ định nghĩa lớp con (B2 không có, dùng thẳng lớp của thư viện) @@"),
        ("a", "P1", 318, 323), ("e",),
        ("h", "@@ forward: tự viết lại để chèn embedding trước encoder và head sau encoder @@"),
        ("dl", HF_FWD),
        ("a", "P1", 338, 342),
        ("n", "↓ chỗ ①②③ cộng thêm embedding (xem từng mục bên dưới)"), ("e",),
        ("a", "P1", 351, 355),
        ("n", "↓ chỗ ④ Block Head và ⑤ focal loss"), ("e",),
        ("a", "P1", 366, 366),
    ]),
    "style": diff(T, [
        ("h", "@@ hằng số: ngăn cỡ chữ, nhóm font, regex đậm/nghiêng @@"),
        ("a", "P1", 78, 79), ("e",), ("a", "P1", 85, 92), ("e",),
        ("a", "P1", 95, 104),
        ("h", "@@ word_features(): biến thông tin font trong PDF thành 4 mã số nguyên @@"),
        ("a", "P1", 116, 127),
        ("h", "@@ load_split(): lưu thêm feats cho mỗi trang @@"),
        ("d", "B2", 75, 76), ("a", "P1", 164, 167),
        ("h", "@@ PageChunks.__getitem__(): ghi mã vào tensor style_ids (512 × 6) @@"),
        ("a", "P1", 225, 225), ("e",), ("a", "P1", 233, 233), ("e",), ("a", "P1", 252, 252),
        ("h", "@@ PGLayoutNet.__init__(): 4 bảng embedding mới @@"),
        ("a", "P1", 324, 327),
        ("h", "@@ forward(): cộng vào word embedding, TRƯỚC encoder @@"),
        ("c", "P1", 342, 342), ("a", "P1", 343, 346),
    ]),
    "graphic": diff(T, [
        ("h", "@@ hằng số: ngăn diện tích vùng @@"),
        ("a", "P1", 80, 81),
        ("h", "@@ word_features(): vùng đồ họa nhỏ nhất chứa tâm của từ @@"),
        ("a", "P1", 128, 140),
        ("h", "@@ __init__ + forward @@"),
        ("a", "P1", 328, 328), ("e",), ("a", "P1", 347, 348),
    ]),
    "docpos": diff(T, [
        ("h", "@@ hằng số + hàm docpos_id() @@"),
        ("a", "P1", 82, 83), ("e",), ("a", "P1", 107, 113),
        ("h", "@@ load_split(): số trang của bài → vị trí của trang @@"),
        ("a", "P1", 168, 173),
        ("h", "@@ __getitem__(): mọi token của trang nhận cùng một mã (cột 5) @@"),
        ("a", "P1", 234, 234),
        ("h", "@@ __init__ + forward @@"),
        ("a", "P1", 329, 329), ("e",), ("a", "P1", 349, 350),
    ]),
    "block": diff(T, [
        ("h", "@@ hằng số @@"),
        ("a", "P1", 84, 84),
        ("h", "@@ __getitem__(): token → ô block, bbox của block, nhãn đa số của block @@"),
        ("a", "P1", 226, 229), ("e",), ("a", "P1", 235, 246), ("e",), ("a", "P1", 253, 255),
        ("h", "@@ lớp BlockContextHead (hoàn toàn mới) @@"),
        ("a", "P1", 266, 268), ("e",), ("a", "P1", 282, 315),
        ("h", "@@ __init__ + forward: chạy SAU encoder, cộng residual vào logits token @@"),
        ("a", "P1", 330, 330), ("e",), ("c", "P1", 355, 355), ("a", "P1", 356, 359),
    ]),
    "focal": diff(T, [
        ("h", "@@ hàm loss mới @@"),
        ("a", "P1", 271, 279),
        ("h", "@@ forward(): thay cross-entropy của thư viện, thêm loss cho block @@"),
        ("dl", ["loss = CrossEntropyLoss()(logits.view(-1, self.num_labels), labels.view(-1))   # thư viện (B2)"]),
        ("a", "P1", 360, 365),
    ]),
    "zero": diff(T, [
        ("h", "@@ đặt các phần mới về 0 ngay sau khi nạp trọng số pre-train @@"),
        ("a", "P1", 332, 336), ("e",),
        ("c", "P1", 369, 372), ("a", "P1", 373, 373),
    ]),
    "vote": diff(T, [
        ("h", "@@ hậu xử lý (không phải kiến trúc): từ trong một block lấy nhãn đa số @@"),
        ("a", "P1", 491, 497),
    ]),
}

TPL = r"""
<section id="sF">
<h2>F. Hồ sơ từng thay đổi: diff code, nó là gì, vì sao chọn nó</h2>
<p>Mục này đi qua <b>từng thứ P1 thêm vào LayoutLMv3</b> theo cùng một khuôn 6 phần:</p>
<div class="count-grid" style="grid-template-columns:repeat(auto-fit,minmax(150px,1fr))">
  <div class="count keep"><b style="font-size:20px">1</b><span>Nó là gì? (khái niệm, công thức)</span></div>
  <div class="count new"><b style="font-size:20px">2</b><span>Diff: thêm vào dòng nào của code</span></div>
  <div class="count bad"><b style="font-size:20px">3</b><span>Vì sao cần: lỗi nào của B2</span></div>
  <div class="count chg"><b style="font-size:20px">4</b><span>Vì sao chọn cách này, không chọn cách khác</span></div>
  <div class="count new"><b style="font-size:20px">5</b><span>Hơn cái cũ ở điểm nào</span></div>
  <div class="count keep"><b style="font-size:20px">6</b><span>Bài báo liên quan và kết quả thật</span></div>
</div>
<div class="note"><b>Cách đọc diff.</b> Mỗi khung là một đoạn so sánh <code>b2_layoutlmv3.py → p1_pglayoutnet.py</code>. Dòng <span style="background:var(--new-soft);padding:0 4px">xanh +</span> là dòng P1 thêm (số dòng <code>p1:…</code> là số dòng thật trong file). Dòng <span style="background:var(--bad-soft);padding:0 4px">đỏ −</span> là dòng của B2 bị thay. Dòng không có số là code của thư viện <code>transformers</code> mà B2 dùng gián tiếp. Dòng nền vàng là ghi chú, không phải code. Code được lấy tự động từ file nên khớp từng ký tự.</div>
<div class="tw"><table>
<tr><th>#</th><th>Thay đổi</th><th>Gắn vào đâu</th><th>Ý tưởng mượn từ</th><th>Thay thế cái gì của B2</th></tr>
<tr><td>⓪</td><td><a href="#fHook">Cách cắm (lớp con)</a></td><td>Toàn model</td><td>Kế thừa lớp của HuggingFace</td><td>Hàm <code>forward</code> của thư viện</td></tr>
<tr><td>①</td><td><a href="#fStyle">Style embedding</a></td><td>Tầng embedding</td><td>Embedding cộng dồn của BERT / LayoutLM {{R:bert,lmv1}}; đặc trưng font của GROBID, CERMINE {{R:grobid,cermine}}</td><td>Không thay, thêm mới</td></tr>
<tr><td>②</td><td><a href="#fGraphic">Graphic embedding</a></td><td>Tầng embedding</td><td>Đọc thao tác vẽ trong PDF như PDFFigures 2.0 {{R:pdffig}}</td><td>Không thay, thêm mới</td></tr>
<tr><td>③</td><td><a href="#fDocpos">DocPos embedding</a></td><td>Tầng embedding</td><td>Vị trí tương đối trong tài liệu của GROBID {{R:grobid}}</td><td>Không thay, thêm mới</td></tr>
<tr><td>④</td><td><a href="#fBlock">Block Context Head</a></td><td>Sau encoder</td><td>Mô hình phân cấp theo nhóm của VILA {{R:vila}}; bias khoảng cách kiểu ALiBi {{R:alibi}}</td><td>Token head vẫn giữ, thêm nhánh song song</td></tr>
<tr><td>⑤</td><td><a href="#fFocal">Focal loss</a></td><td>Hàm mục tiêu</td><td>RetinaNet {{R:focal}}</td><td><b>Thay</b> cross-entropy</td></tr>
<tr><td>⓪</td><td><a href="#fZero">Khởi tạo bằng 0</a></td><td>Lúc tạo model</td><td>Zero-init residual, ControlNet {{R:goyal,controlnet}}</td><td>Khởi tạo ngẫu nhiên mặc định</td></tr>
</table></div>

<!-- ============ F0 ============ -->
<article class="dossier" id="fHook">
<header><span class="dn">⓪</span><h3>Cách cắm vào LayoutLMv3 mà không sửa thư viện</h3><span class="tag chg">kỹ thuật</span><span class="where">0 dòng sửa trong <code>transformers</code></span></header>
<h4>1. Nó là gì?</h4>
<p>B2 dùng thẳng lớp <code>LayoutLMv3ForTokenClassification</code> của HuggingFace. P1 tạo một <b>lớp con</b> <code>PGLayoutNet</code> kế thừa lớp đó: mọi trọng số và lớp con bên trong (embedding, 12 lớp encoder, token head) giữ nguyên tên, nên <code>from_pretrained("microsoft/layoutlmv3-base")</code> vẫn nạp đúng trọng số pre-train vào chúng. P1 chỉ <b>viết lại hàm <code>forward</code></b> để có 2 điểm can thiệp:</p>
<ul>
  <li><b>Trước encoder:</b> tự tra <code>word_embeddings</code> rồi cộng thêm embedding mới, đưa vào encoder qua tham số <code>inputs_embeds</code> (thay vì <code>input_ids</code>). Lớp embedding của LayoutLMv3 sẽ tự cộng tiếp vị trí 1D, layout 2D, LayerNorm như cũ.</li>
  <li><b>Sau encoder:</b> lấy 512 vector chữ (bỏ 197 vector ảnh), chạy token head gốc, rồi cộng thêm kết quả của Block Head.</li>
</ul>
<h4>2. Diff</h4>
{{D:hook}}
<p>Một chi tiết dễ sót: khi truyền <code>inputs_embeds</code>, LayoutLMv3 không còn <code>input_ids</code> để tự tính vị trí 1D, nên P1 phải tự gọi <code>create_position_ids_from_input_ids</code> (p1:351) để vị trí giống hệt B2. Thiếu dòng này thì mọi token sẽ nhận vị trí sai và model khởi đầu khác B2.</p>
<h4>4. Vì sao chọn cách này?</h4>
<div class="tw"><table class="alt">
<tr><th>Phương án</th><th>Làm thế nào</th><th>Vì sao không chọn / vì sao chọn</th></tr>
<tr><td>Sửa mã nguồn thư viện</td><td>Chỉnh <code>modeling_layoutlmv3.py</code></td><td>Kaggle cài lại thư viện mỗi phiên; khó tái lập, khó review.</td></tr>
<tr><td>Viết lại LayoutLMv3 từ đầu</td><td>Tự cài encoder, rồi nạp trọng số</td><td>Hàng trăm dòng, dễ lệch một chi tiết (LayerNorm, bias tương đối) làm hỏng trọng số pre-train.</td></tr>
<tr><td>Bọc ngoài (wrapper)</td><td>Một <code>nn.Module</code> chứa LayoutLMv3 bên trong</td><td>Dùng được, nhưng mất <code>from_pretrained</code>/<code>save_pretrained</code> của lớp gốc và tên trọng số đổi tiền tố.</td></tr>
<tr class="pick"><td>✔ Lớp con + <code>inputs_embeds</code></td><td>Kế thừa, chỉ viết lại <code>forward</code></td><td>Giữ nguyên tên trọng số và API của HuggingFace; mọi thay đổi gom trong một file; tắt từng module bằng cờ <code>pg_use_*</code> để làm ablation.</td></tr>
</table></div>
</article>

<!-- ============ F1 ============ -->
<article class="dossier" id="fStyle">
<header><span class="dn">①</span><h3>Style embedding: cỡ chữ, đậm, nghiêng, nhóm font</h3><span class="tag new">thêm</span><span class="where">Tầng embedding · 4 bảng (9 + 3 + 3 + 6) × 768 = 16.128 tham số</span></header>
<h4>1. Nó là gì?</h4>
<p><b>Embedding</b> là một bảng tra: mỗi mã số nguyên ứng với một vector 768 chiều học được. "Cộng embedding" nghĩa là lấy vector của từ, cộng thêm vector ứng với mã đặc trưng. Đây chính là cách BERT đưa thông tin vị trí và đoạn vào model (cộng 3 embedding) {{R:bert}}, và cách LayoutLM v1 đưa toạ độ 2D vào BERT {{R:lmv1}}. P1 dùng lại đúng cơ chế đó cho 4 thuộc tính font đọc từ PDF.</p>
<div class="formula">e<sub>token</sub> = word[w] + pos1D[i] + layout2D[box] &nbsp;<span style="color:var(--new)">+ size[s] + bold[b] + italic[t] + font[f]</span></div>
<p>Phần đen là của LayoutLMv3 (B2), phần xanh là P1 thêm. Số chiều vẫn là 768, nên 12 lớp encoder phía sau không cần đổi gì.</p>
<h4>2. Diff</h4>
{{D:style}}
<h4>3. Vì sao cần?</h4>
<p>Phân tích lỗi của B2 trên test: <code>equation → body_text</code> 62 block, <code>section_heading → body_text</code> 19 block. Cả hai đều là trường hợp <b>nội dung chữ giống nhau nhưng kiểu chữ khác nhau</b>: công thức dùng font toán (CMMI, CMSY), tiêu đề mục in đậm và to hơn thân bài. Thông tin này có sẵn, chính xác 100% trong PDF, nhưng B2 không dùng tới.</p>
<p>B2 chỉ có thể đoán kiểu chữ qua <b>nhánh ảnh</b>: trang được thu nhỏ về 224 × 224 rồi chia thành 196 ô 16 × 16. Một trang A4 rộng 595 pt, nên mỗi ô phủ khoảng 42 pt × 60 pt, tức vài từ cùng lúc. Ở độ phân giải đó, chữ đậm và chữ thường gần như không phân biệt được.</p>
<div class="svg-wrap">
<svg viewBox="0 0 900 250" role="img" aria-label="Ba cách đưa thông tin font vào model">
  <g font-size="12.5" fill="var(--ink)">
    <text x="150" y="22" text-anchor="middle" font-weight="700">(a) Chèn token đánh dấu</text>
    <text x="450" y="22" text-anchor="middle" font-weight="700">(b) Nối vector (concat)</text>
    <text x="750" y="22" text-anchor="middle" font-weight="700" fill="var(--new)">(c) Cộng embedding ✔ P1</text>
    <g transform="translate(20,40)">
      <rect x="0" y="0" width="56" height="30" rx="5" fill="var(--bad-soft)" stroke="var(--bad)"/><text x="28" y="20" text-anchor="middle">[B]</text>
      <rect x="62" y="0" width="120" height="30" rx="5" fill="var(--panel)" stroke="var(--line)"/><text x="122" y="20" text-anchor="middle">Introduction</text>
      <rect x="188" y="0" width="56" height="30" rx="5" fill="var(--bad-soft)" stroke="var(--bad)"/><text x="216" y="20" text-anchor="middle">[/B]</text>
      <text x="0" y="62" font-size="12">Thêm token vào chuỗi.</text>
      <text x="0" y="80" font-size="12" fill="var(--bad)">− tốn chỗ trong giới hạn 512 token</text>
      <text x="0" y="98" font-size="12" fill="var(--bad)">− token lạ, không có lúc pre-train</text>
      <text x="0" y="116" font-size="12" fill="var(--bad)">− khó mã hoá cỡ chữ liên tục</text>
    </g>
    <g transform="translate(330,40)">
      <rect x="0" y="0" width="150" height="30" rx="5" fill="var(--code)" stroke="var(--muted)"/><text x="75" y="20" text-anchor="middle">word 768</text>
      <rect x="150" y="0" width="70" height="30" rx="5" fill="var(--new-soft)" stroke="var(--new)"/><text x="185" y="20" text-anchor="middle">font 64</text>
      <text x="0" y="62" font-size="12">Vector dài 832 chiều.</text>
      <text x="0" y="80" font-size="12" fill="var(--bad)">− encoder chờ 768 chiều: phải thêm</text>
      <text x="8" y="98" font-size="12" fill="var(--bad)">lớp chiếu 832→768 ngẫu nhiên</text>
      <text x="0" y="116" font-size="12" fill="var(--bad)">− bước 0 đã khác B2</text>
    </g>
    <g transform="translate(630,40)">
      <rect x="0" y="0" width="150" height="30" rx="5" fill="var(--code)" stroke="var(--muted)"/><text x="75" y="20" text-anchor="middle">word 768</text>
      <text x="160" y="21" font-weight="700">+</text>
      <rect x="175" y="0" width="70" height="30" rx="5" fill="var(--new-soft)" stroke="var(--new)"/><text x="210" y="20" text-anchor="middle">font 768</text>
      <text x="0" y="62" font-size="12">Vẫn 768 chiều, vẫn 1 token/từ.</text>
      <text x="0" y="80" font-size="12" fill="var(--new)">+ không tốn chỗ, không đổi encoder</text>
      <text x="0" y="98" font-size="12" fill="var(--new)">+ khởi tạo 0 → bước 0 = B2</text>
      <text x="0" y="116" font-size="12" fill="var(--new)">+ cùng cơ chế với pos1D, layout2D</text>
    </g>
    <text x="450" y="200" text-anchor="middle" font-size="12" fill="var(--muted)">Mẹo toán học: cộng nhiều bảng embedding = nối các vector one-hot rồi nhân với một ma trận. Vậy (c) chính là (b) với lớp chiếu</text>
    <text x="450" y="218" text-anchor="middle" font-size="12" fill="var(--muted)">được "gộp sẵn" vào 768 chiều, nên không cần lớp chiếu mới và không làm lệch đầu vào của encoder.</text>
  </g>
</svg>
</div>
<h4>4. Vì sao chọn cách này, không chọn cách khác?</h4>
<div class="tw"><table class="alt">
<tr><th>Phương án</th><th>Ưu</th><th>Nhược / lý do loại</th></tr>
<tr><td>Chỉ dựa vào ảnh (giữ B2)</td><td>Không cần parser</td><td>Ảnh 224 px quá thô để thấy đậm/nghiêng; đây chính là lỗi đang gặp.</td></tr>
<tr><td>Token đánh dấu như <code>[B]…[/B]</code> (giống ý I-VILA {{R:vila}})</td><td>Không thêm tham số</td><td>Tốn chỗ trong 512 token; token không có trong pre-train; cỡ chữ là đại lượng liên tục, khó biểu diễn bằng vài token.</td></tr>
<tr><td>Đưa đặc trưng vào <b>head</b> (sau encoder)</td><td>Đơn giản</td><td>12 lớp encoder không biết font, nên không thể suy luận kiểu "từ đậm đứng đầu dòng, theo sau là đoạn văn thường".</td></tr>
<tr><td>Cỡ chữ là 1 số thực qua lớp Linear</td><td>Ít tham số hơn</td><td>Ép quan hệ tuyến tính. Thực tế không đơn điệu: chữ nhỏ (chú thích, chỉ số) và chữ to (tiêu đề) đều "khác thân bài" theo hai hướng.</td></tr>
<tr class="pick"><td>✔ Chia ngăn rồi tra embedding, cộng trước encoder</td><td>Học được hàm tuỳ ý theo từng ngăn; 0 chi phí độ dài; khởi tạo 0</td><td>Phụ thuộc chất lượng parser (font Type3 tên <code>T3</code> thì vào nhóm "không rõ").</td></tr>
</table></div>
<p><b>Vì sao dùng tỉ lệ so với cỡ thân bài?</b> Các hệ trích xuất bài báo cổ điển như GROBID dùng đặc trưng cỡ chữ <b>tương đối</b> (to hơn / nhỏ hơn / bằng chữ xung quanh) cùng cờ đậm, nghiêng {{R:grobid}}; CERMINE cũng dùng đặc trưng font khi phân loại vùng chữ trong bài báo {{R:cermine}}. Tỉ lệ bất biến với cỡ chữ của từng bài, nên "to hơn thân bài 20%" có cùng ý nghĩa ở mọi bài.</p>
<h4>5. Hơn cái cũ ở điểm nào?</h4>
<div class="vs"><div><b>B2</b><br>Biết font chỉ qua ảnh 224 px. Hai từ "Introduction" (in đậm, cỡ 12) và "introduction" (thường, cỡ 10) có embedding đầu vào gần như giống nhau.</div><div class="win"><b>P1</b><br>Hai từ đó khác nhau ở 2 trong 4 bảng (<code>size_emb[6]</code> và <code>bold_emb[2]</code>). Encoder thấy sự khác biệt ngay từ lớp 1, với độ chính xác của dữ liệu PDF.</div></div>
<h4>6. Kết quả thật</h4>
<p><code>section_heading → body_text</code> giảm <b>19 → 6</b>, <code>equation → body_text</code> giảm 62 → 57 (B2 → P1, test). Lưu ý: P1 bật cả 5 thay đổi cùng lúc và chưa chạy ablation, nên không tách được phần cải thiện riêng của style embedding.</p>
</article>

<!-- ============ F2 ============ -->
<article class="dossier" id="fGraphic">
<header><span class="dn">②</span><h3>Graphic embedding: chữ có nằm trên hình vẽ không</h3><span class="tag new">thêm</span><span class="where">Tầng embedding · 7 × 768 = 5.376 tham số</span></header>
<h4>1. Nó là gì?</h4>
<p>Một PDF không chỉ chứa chữ mà còn chứa <b>lệnh vẽ</b>: vẽ đường, tô hình, đặt ảnh. Parser gom các lệnh vẽ gần nhau thành <b>vùng đồ họa</b>. Mỗi từ được gán mã: 1 nếu không nằm trên vùng nào, 2…6 theo diện tích vùng nhỏ nhất chứa tâm của từ. Mã này đi qua một bảng embedding và cộng vào đầu vào như ①.</p>
<h4>2. Diff</h4>
{{D:graphic}}
<h4>3. Vì sao cần?</h4>
<p>B2 nhầm <b>77 block chữ nằm trong hình</b> (nhãn trục, chú giải, chữ trong sơ đồ) thành thân bài, công thức hay bảng. Chữ "Accuracy" trong biểu đồ và trong đoạn văn giống hệt nhau về nội dung; khác biệt nằm ở <b>nền</b> bên dưới.</p>
<h4>4. Vì sao chọn cách này?</h4>
<div class="tw"><table class="alt">
<tr><th>Phương án</th><th>Nhược / lý do loại</th></tr>
<tr><td>Để nhánh ảnh của LayoutLMv3 tự thấy</td><td>Ảnh 224 px; một ô 16 × 16 phủ vài chục pt nên nét mảnh và nhãn nhỏ bị nhoè. Đó là hiện trạng của B2.</td></tr>
<tr><td>Thêm một mô hình phát hiện hình/bảng (detector)</td><td>Thêm một mô hình phải huấn luyện, chạy riêng, tăng thời gian suy luận; lỗi của detector lại chồng lên lỗi của LayoutNet.</td></tr>
<tr class="pick"><td>✔ Đọc lệnh vẽ trong PDF</td><td>Miễn phí (PyMuPDF đã mở file), chính xác tuyệt đối về vị trí. PDFFigures 2.0 cũng dựa vào các phần tử đồ họa trích từ PDF để định vị hình trong bài báo khoa học {{R:pdffig}}.</td></tr>
</table></div>
<h4>5. Hơn cái cũ ở điểm nào? Và hạn chế</h4>
<p>B2 không có tín hiệu "nền" nào ngoài ảnh. P1 có tín hiệu chính xác "từ này nằm trên một vùng đồ họa chiếm X% trang". Nhưng mã chỉ nói vùng <b>to cỡ nào</b>, không nói vùng <b>làm bằng gì</b>, nên bảng (cũng là vùng vẽ: đường kẻ) và hình có thể nhận cùng mã.</p>
<div class="warn"><b>Kết quả thật:</b> <code>figure → table</code> giảm 15 → 3, nhưng <code>table → figure</code> <b>tăng 8 → 49</b>. Model học "chữ trên vùng đồ họa thì là hình" quá mạnh. Đây là lý do P2 làm lại thành Graphic v2 (thêm loại vùng và mật độ chữ).</div>
</article>

<!-- ============ F3 ============ -->
<article class="dossier" id="fDocpos">
<header><span class="dn">③</span><h3>DocPos embedding: trang nằm ở đâu trong bài</h3><span class="tag new">thêm</span><span class="where">Tầng embedding · 6 × 768 = 4.608 tham số</span></header>
<h4>1. Nó là gì?</h4>
<p>Một mã cho cả trang: 1 = trang đầu, 2/3/4 = một phần ba đầu/giữa/cuối, 5 = trang cuối. Giống <b>embedding vị trí</b> của Transformer {{R:vaswani}}, nhưng ở cấp tài liệu: thay vì "token thứ mấy trong câu", nó cho biết "trang thứ mấy trong bài".</p>
<h4>2. Diff</h4>
{{D:docpos}}
<h4>3. Vì sao cần?</h4>
<p>LayoutLMv3 xử lý từng trang độc lập, không biết trang đang xem là trang 1 hay trang 14. Trong khi đó title, author, abstract, keywords chỉ có ở trang 1, còn references dồn về cuối bài. B2 hay nhầm phần đầu trang 2 thành abstract và nhầm references thành thân bài.</p>
<h4>4. Vì sao chọn cách này?</h4>
<div class="tw"><table class="alt">
<tr><th>Phương án</th><th>Nhược / lý do loại</th></tr>
<tr><td>Đưa cả bài vào model một lần</td><td>Một bài LNCS 12–20 trang có hàng nghìn token; LayoutLMv3 chỉ có 512 vị trí 1D pre-train. Chi phí attention tăng theo bình phương độ dài.</td></tr>
<tr><td>Dùng số trang tuyệt đối</td><td>Bài dài ngắn khác nhau: trang 10 có thể là giữa bài hoặc trang cuối.</td></tr>
<tr><td>Tỉ lệ trang (0–1) qua Linear</td><td>Không biểu diễn được "trang đầu và trang cuối là đặc biệt" (bước nhảy, không tuyến tính).</td></tr>
<tr class="pick"><td>✔ 5 ngăn, đầu và cuối riêng</td><td>Rẻ, đúng với cấu trúc LNCS. GROBID cũng dùng vị trí tương đối trong tài liệu làm đặc trưng khi chia bài thành header / body / references {{R:grobid}}.</td></tr>
</table></div>
<div class="warn"><b>Sai lầm thiết kế của P1:</b> cộng mã này vào <b>mọi token</b> trước encoder, nên cả trang cuối bị đẩy về <code>references_block</code> qua cả 12 lớp. Trên val, <code>body_text → references</code> tăng 0 → 5; trên test P1 có 8 lỗi loại này. P2 chuyển DocPos xuống mức block (xem trang P2).</div>
</article>

<!-- ============ F4 ============ -->
<article class="dossier" id="fBlock">
<header><span class="dn">④</span><h3>Block Context Head: suy luận ở cấp khối chữ</h3><span class="tag new">thêm</span><span class="where">Sau encoder · 7.894.804 tham số (99,7% phần mới)</span></header>
<h4>1. Nó là gì?</h4>
<p>Một <b>Transformer nhỏ thứ hai</b> chạy trên các <b>block</b> (khối chữ do PDF chia sẵn: đoạn văn, caption, tiêu đề) thay vì trên token. Quy trình 4 bước:</p>
<ol>
  <li><b>Gộp</b> (mean pooling): vector block = trung bình vector các token của nó, cộng hình chiếu bbox block.</li>
  <li><b>Cho các block nhìn nhau</b>: 2 lớp Transformer, 8 head, pre-LayerNorm {{R:preln}}, với bias attention <code>−softplus(k<sub>h</sub>)·khoảng cách</code>.</li>
  <li><b>Phân loại block</b>: LayerNorm + Linear(768 → 12).</li>
  <li><b>Rải ngược</b>: cộng logits của block vào logits của từng token trong block (residual).</li>
</ol>
<h4>2. Diff</h4>
{{D:block}}
<h4>3. Vì sao cần?</h4>
<ul>
  <li><b>Nhãn lẫn trong một block:</b> ở B2, những block có các từ bị dự đoán lẫn nhiều nhãn khác nhau có tỉ lệ sai khoảng 17%, cao gấp nhiều lần mức chung, dù trong dữ liệu một block gần như luôn chỉ có một nhãn.</li>
  <li><b>Quan hệ giữa các khối:</b> caption cạnh bảng hay hình, tiêu đề ngắn trước đoạn văn. Token head của B2 quyết định từng token riêng lẻ.</li>
  <li><b>Đầu ra cấp block</b> cho Format Engine của PaperGuard, vốn kiểm tra định dạng theo khối.</li>
</ul>
<h4>4. Vì sao chọn Transformer trên block, không chọn cách khác?</h4>
<div class="svg-wrap">
<svg viewBox="0 0 900 230" role="img" aria-label="So sánh CRF, GNN và Transformer trên block">
  <g font-size="12.5" fill="var(--ink)" text-anchor="middle">
    <text x="150" y="20" font-weight="700">CRF theo chuỗi</text>
    <text x="450" y="20" font-weight="700">GNN trên đồ thị k-láng-giềng</text>
    <text x="750" y="20" font-weight="700" fill="var(--new)">Transformer + bias khoảng cách ✔</text>
    <g stroke="var(--muted)" stroke-width="1.6">
      <line x1="70" y1="80" x2="120" y2="80"/><line x1="120" y1="80" x2="170" y2="80"/><line x1="170" y1="80" x2="220" y2="80"/>
      <line x1="390" y1="60" x2="450" y2="95"/><line x1="450" y1="95" x2="510" y2="60"/><line x1="450" y1="95" x2="420" y2="145"/><line x1="420" y1="145" x2="490" y2="145"/>
    </g>
    <g fill="var(--panel)" stroke="var(--ink)">
      <circle cx="70" cy="80" r="13"/><circle cx="120" cy="80" r="13"/><circle cx="170" cy="80" r="13"/><circle cx="220" cy="80" r="13"/>
      <circle cx="390" cy="60" r="13"/><circle cx="510" cy="60" r="13"/><circle cx="450" cy="95" r="13"/><circle cx="420" cy="145" r="13"/><circle cx="490" cy="145" r="13"/>
    </g>
    <g id="fcTx"></g>
    <text x="150" y="128" font-size="12">chỉ nối với hàng xóm trước/sau</text>
    <text x="150" y="146" font-size="12" fill="var(--bad)">− thứ tự đọc 1D, mất quan hệ 2D</text>
    <text x="150" y="164" font-size="12" fill="var(--bad)">− khó gắn vào backbone, train chậm</text>
    <text x="450" y="182" font-size="12">nối k block gần nhất (luật cố định)</text>
    <text x="450" y="200" font-size="12" fill="var(--bad)">− phải chọn k, dễ bỏ sót cạnh xa</text>
    <text x="450" y="218" font-size="12" fill="var(--bad)">− cần thư viện đồ thị riêng</text>
    <text x="750" y="182" font-size="12">mọi cặp đều nối, độ mạnh cạnh = attention</text>
    <text x="750" y="200" font-size="12" fill="var(--new)">+ bias khoảng cách = "đồ thị mềm" học được</text>
    <text x="750" y="218" font-size="12" fill="var(--new)">+ có sẵn trong PyTorch, cùng họ với backbone</text>
  </g>
</svg>
</div>
<div class="tw"><table class="alt">
<tr><th>Phương án</th><th>Nhược / lý do loại</th></tr>
<tr><td>Chỉ hậu xử lý bằng bỏ phiếu đa số trong block</td><td>Không học gì: nếu đa số token sai thì cả block sai. P1 vẫn giữ bỏ phiếu như bước cuối (xem dưới), nhưng không thay được việc học.</td></tr>
<tr><td>CRF trên chuỗi token {{R:crf}}</td><td>Chỉ mô hình hoá quan hệ giữa các nhãn liền nhau trong thứ tự đọc 1D; caption và bảng có thể cách nhau nhiều block trong thứ tự đó.</td></tr>
<tr><td>Mạng đồ thị (GNN) trên block {{R:gcn}}</td><td>Phải tự xây cạnh (k láng giềng, ngưỡng khoảng cách). Transformer có thể xem là GNN trên đồ thị đầy đủ, trong đó trọng số cạnh do attention học.</td></tr>
<tr><td>Tăng độ dài chuỗi của LayoutLMv3</td><td>Vị trí 1D pre-train chỉ tới 512; chi phí attention bậc hai. Block Head chỉ xử lý ≤ 128 vector nên rất rẻ.</td></tr>
<tr><td>Thay hẳn token head bằng block head (như H-VILA {{R:vila}})</td><td>Nếu PDF gộp nhầm 2 khối khác nhãn vào một block (ví dụ caption dính đoạn văn), mất khả năng gán nhãn từng từ. P1 giữ token head và <b>cộng</b> thêm block head.</td></tr>
<tr class="pick"><td>✔ Transformer 2 lớp trên block, cộng residual</td><td>Thấy toàn bộ block của đoạn cùng lúc; học quan hệ 2D; thêm 1 loss phụ ở cấp block (giám sát trung gian, ý tưởng giống Deeply-Supervised Nets {{R:dsn}}).</td></tr>
</table></div>
<p><b>Từng lựa chọn nhỏ bên trong:</b></p>
<ul>
  <li><b>Mean pooling</b>, không dùng token đầu hay attention pooling: không thêm tham số, ổn định với khởi tạo 0. Sentence-BERT cũng ghi nhận lấy trung bình cho vector câu tốt hơn dùng token CLS hay max {{R:sbert}}.</li>
  <li><b>Bias −softplus(k)·khoảng cách</b> giống ALiBi {{R:alibi}}: ALiBi trừ vào điểm attention một lượng tỉ lệ với khoảng cách giữa hai token, với độ dốc cố định khác nhau cho từng head. P1 khác ở 3 điểm: khoảng cách <b>2D</b> giữa tâm block thay vì khoảng cách 1D; độ dốc <b>học được</b>; dùng softplus để độ dốc luôn dương.</li>
  <li><b>2 lớp, 8 head, FFN 1024</b>: chọn theo ngân sách (7,88M tham số, thời gian suy luận tăng từ 91 lên 101 ms/trang so với B2, và phần này gồm cả các embedding). Chưa dò tham số này.</li>
</ul>
<h4>5. Hơn cái cũ ở điểm nào?</h4>
<div class="vs"><div><b>B2</b><br>Mỗi token quyết định riêng, chỉ nhìn ngữ cảnh qua attention của encoder trong 512 token. Không có khái niệm block, không có đầu ra cấp block.</div><div class="win"><b>P1</b><br>Mỗi block là một đơn vị suy luận, thấy mọi block khác của đoạn, ưu tiên block gần. Mọi token trong block nhận cùng phần cộng thêm nên được kéo về cùng nhãn. Có thêm đầu ra cấp block.</div></div>
<h4>6. Kết quả thật</h4>
<p>Macro F1 test: B2 0,9829 → P1 <b>0,9860</b> (cao nhất trong 4 model); số bài đúng hoàn toàn 0,400 → 0,463. Số block sai trên test gần như không đổi (244 → 252) vì lỗi <code>table → figure</code> của ② tăng mạnh, che mất phần cải thiện.</p>
</article>

<!-- ============ F5 ============ -->
<article class="dossier" id="fFocal">
<header><span class="dn">⑤</span><h3>Focal loss thay cross-entropy</h3><span class="tag chg">thay</span><span class="where">Hàm mục tiêu · 0 tham số · γ = 2</span></header>
<h4>1. Nó là gì?</h4>
<p>Focal loss do Lin và cộng sự đề xuất năm 2017 cho bộ phát hiện vật thể một giai đoạn RetinaNet {{R:focal}}. Ở bài toán đó, mỗi ảnh có hàng chục nghìn ô ứng viên mà phần lớn là nền, dễ đoán. Tổng loss của vô số mẫu dễ, dù mỗi mẫu rất nhỏ, vẫn lấn át tín hiệu từ số ít mẫu khó. Bài báo thêm một <b>hệ số điều biến</b> vào cross-entropy:</p>
<div class="formula">CE(p<sub>t</sub>) = − log p<sub>t</sub> &nbsp;&nbsp;⟶&nbsp;&nbsp; FL(p<sub>t</sub>) = − (1 − p<sub>t</sub>)<sup>γ</sup> log p<sub>t</sub></div>
<p>với p<sub>t</sub> là xác suất model gán cho <b>nhãn đúng</b>. Khi γ = 0, FL trùng CE. Khi γ = 2:</p>
<ul>
  <li>Mẫu <b>dễ</b> (p<sub>t</sub> = 0,9): loss nhân với 0,01, tức nhỏ hơn CE <b>100 lần</b>. Với p<sub>t</sub> ≈ 0,968 nhỏ hơn khoảng 1.000 lần (con số do chính bài báo nêu).</li>
  <li>Mẫu <b>khó</b> (p<sub>t</sub> = 0,3): nhân 0,49, gần như giữ nguyên.</li>
</ul>
<p>Bài báo thử γ từ 0 đến 5 và chọn γ = 2 (kèm hệ số cân bằng α = 0,25) là cấu hình tốt nhất trên COCO. P1 dùng đúng γ = 2 này, không dò lại.</p>
<h4>2. Diff</h4>
{{D:focal}}
<p>Hai thành phần: focal trên <b>logits token</b> (đã cộng Block Head) và focal trên <b>logits block</b> với trọng số 1,0. <code>p_t</code> lấy bằng <code>log_softmax</code> rồi <code>exp</code> để ổn định số học trong fp16; ép <code>.float()</code> trước khi tính.</p>
<h4>3. Vì sao cần?</h4>
<p>Dữ liệu lệch mạnh: <code>body_text</code> có 28.515 box, gấp khoảng 35 lần <code>title</code> (809) và 44 lần <code>keywords</code> (648). Hơn nữa phần lớn token thân bài được B2 đoán đúng với độ tin cậy trên 99% chỉ sau vài epoch. Với CE, hàng chục nghìn token "đã biết" này vẫn góp một phần đáng kể vào gradient mỗi bước.</p>
<div class="card" id="fwDemo">
  <h4 style="margin-top:0;color:var(--ink)">Thử tay: ai chiếm phần lớn loss trong một batch?</h4>
  <p class="muted" style="margin:0 0 8px">Batch giả định 1.000 token: 900 token thân bài dễ, 80 token caption vừa (p = 0,7), 20 token công thức khó (p = 0,3). Kéo thanh để đổi độ tự tin của nhóm dễ.</p>
  <label>p của token dễ = <input type="range" id="fwP" min="80" max="999" value="990"> <span id="fwPV" class="mono"></span></label>
  <div id="fwOut" style="margin-top:10px"></div>
</div>
<h4>4. Vì sao chọn focal loss, không chọn hàm khác?</h4>
<div class="tw"><table class="alt">
<tr><th>Hàm / kỹ thuật</th><th>Ý tưởng</th><th>Vì sao không chọn</th></tr>
<tr><td>Cross-entropy (B2)</td><td>Phạt −log p<sub>t</sub> như nhau cho mọi mẫu</td><td>Mẫu dễ chiếm số đông vẫn góp đáng kể vào loss (xem thử tay ở trên).</td></tr>
<tr><td>CE có trọng số lớp</td><td>Nhân loss với trọng số tỉ lệ nghịch tần suất lớp</td><td><b>Tĩnh và theo lớp</b>: một caption đã đoán đúng 99% vẫn bị nhân ×4; một token thân bài khó (dòng văn ngắn bị nhầm thành công thức) vẫn chỉ ×1. Trọng số lớn cho lớp hiếm còn khuếch đại nhãn nhiễu.</td></tr>
<tr><td>Class-balanced loss {{R:cbloss}}</td><td>Trọng số theo "số mẫu hiệu dụng" (1 − β<sup>n</sup>) / (1 − β)</td><td>Tinh tế hơn trọng số lớp nhưng vẫn là trọng số <b>theo lớp</b>, thêm siêu tham số β.</td></tr>
<tr><td>Lấy mẫu lại (oversampling)</td><td>Lặp lại mẫu của lớp hiếm</td><td>Đơn vị huấn luyện là trang, không phải token: lặp trang có title thì cũng lặp hàng trăm token thân bài trên trang đó.</td></tr>
<tr><td>Dice loss {{R:dice}}</td><td>Tối ưu trực tiếp xấp xỉ F1</td><td>Dao động mạnh khi batch ít mẫu dương của một lớp; với 12 lớp và batch 16 trang thì nhiều lớp vắng mặt trong batch.</td></tr>
<tr><td>Label smoothing {{R:ls}}</td><td>Làm mềm nhãn đúng (0,9 thay vì 1)</td><td>Là kỹ thuật chống quá tự tin, không giải quyết mất cân bằng hay mẫu khó.</td></tr>
<tr class="pick"><td>✔ Focal loss, γ = 2</td><td>Trọng số <b>động, theo từng mẫu</b>: (1 − p<sub>t</sub>)²</td><td>Không cần biết tần suất lớp; tự giảm dần khi mẫu đã học xong; chỉ một siêu tham số, lấy giá trị bài báo khuyến nghị.</td></tr>
</table></div>
<p><b>Vì sao không dùng α như bài gốc?</b> Trong RetinaNet, α cân bằng 2 lớp (vật thể / nền). Với 12 lớp, α phải thành một vector trọng số lớp, tức quay lại nhược điểm của CE có trọng số. P1 chỉ dùng phần (1 − p<sub>t</sub>)<sup>γ</sup>.</p>
<h4>5. Hơn cross-entropy ở điểm nào?</h4>
<div class="vs">
<div><b>Tập trung vào mẫu khó.</b> Gradient chủ yếu đến từ token còn sai hoặc chưa chắc chắn (công thức, caption ngắn, tiêu đề), không bị 900 token dễ pha loãng.</div>
<div><b>Tự điều chỉnh theo thời gian.</b> Đầu train mọi token đều khó nên FL ≈ CE; cuối train token dễ tự "tắt". Trọng số lớp thì cố định suốt quá trình.</div>
<div><b>Xác suất bớt quá tự tin.</b> Mukhoti và cộng sự cho thấy model train bằng focal loss thường được hiệu chỉnh (calibrated) tốt hơn CE {{R:calib}}. Điều này hữu ích vì PaperGuard dùng độ tin cậy <code>conf</code> để quyết định khi nào cần người kiểm tra lại.</div>
</div>
<div class="note"><b>Trung thực về bằng chứng:</b> chưa có lần chạy P1 nào chỉ đổi CE → focal, nên chưa đo được riêng tác dụng của focal loss trên dữ liệu này. Lựa chọn dựa trên đặc điểm dữ liệu (lệch lớp, nhiều token dễ) và kết quả đã công bố.</div>
</article>

<!-- ============ F6 ============ -->
<article class="dossier" id="fZero">
<header><span class="dn">⓪</span><h3>Khởi tạo bằng 0: bước 0 của P1 = B2</h3><span class="tag chg">kỹ thuật</span><span class="where">6 bảng embedding + lớp <code>out</code> của Block Head</span></header>
<h4>1. Nó là gì? 2. Diff</h4>
<p>Sau khi nạp trọng số pre-train, P1 đặt về 0 mọi phần mới <b>chạm vào luồng chính</b>: 6 bảng embedding (cộng vào đầu vào) và lớp <code>out</code> của Block Head (cộng vào logits). Kết quả: ở bước 0, đầu vào và đầu ra của P1 trùng hệt LayoutLMv3 gốc.</p>
{{D:zero}}
<h4>4. Vì sao chọn cách này?</h4>
<div class="tw"><table class="alt">
<tr><th>Phương án</th><th>Nhược / lý do loại</th></tr>
<tr><td>Để khởi tạo ngẫu nhiên mặc định (độ lệch chuẩn 0,02)</td><td>6 vector ngẫu nhiên cộng vào mọi token ngay bước đầu, làm lệch đầu vào mà 12 lớp encoder đã quen trong pre-train; vài trăm bước đầu bị phí để "sửa nhiễu".</td></tr>
<tr><td>Đóng băng backbone, train module mới trước, rồi mở băng</td><td>Hai giai đoạn, thêm siêu tham số, tốn thời gian trong giới hạn 10 giờ Kaggle.</td></tr>
<tr class="pick"><td>✔ Khởi tạo 0 tại điểm nối</td><td>Một dòng code, không thêm siêu tham số; khởi đầu từ đúng điểm mạnh của B2.</td></tr>
</table></div>
<p>Kỹ thuật này có nhiều tiền lệ: Goyal và cộng sự khởi tạo γ = 0 cho BatchNorm cuối mỗi khối residual để mỗi khối bắt đầu như hàm đồng nhất {{R:goyal}}; Fixup cũng khởi tạo 0 lớp cuối của nhánh residual {{R:fixup}}; ControlNet dùng "zero convolution" để gắn nhánh điều khiển vào mô hình khuếch tán pre-train mà không làm hỏng nó lúc bắt đầu {{R:controlnet}}.</p>
<h4>5. Hơn cái cũ ở điểm nào?</h4>
<p>So sánh P1 với B2 trở nên <b>công bằng</b>: cả hai xuất phát từ cùng một hàm, nên mọi khác biệt cuối cùng đến từ những gì phần mới học được, không phải từ việc khởi đầu tốt hay xấu.</p>
</article>

<!-- ============ F7 ============ -->
<article class="dossier" id="fVote">
<header><span class="dn">+</span><h3>Bỏ phiếu trong block (hậu xử lý)</h3><span class="tag chg">không phải kiến trúc</span><span class="where">Sau khi dự đoán · 0 tham số</span></header>
<p>Sau khi có nhãn từng từ, mọi từ trong một block PDF lấy nhãn chiếm đa số. Bước này không có trong model, không học, và được báo cáo riêng (<code>raw</code> và <code>block_vote</code>) để thấy rõ phần đóng góp của Block Head so với phần của luật hậu xử lý.</p>
{{D:vote}}
</article>
</section>
"""

refs = Refs(REFDB)
body = fill(TPL, D, refs)
refsec = refs.section("sR", "R. Tài liệu tham khảo")
open("p1_dossier.html", "w", encoding="utf-8").write(body)
open("p1_refs.html", "w", encoding="utf-8").write(refsec)
print("p1 dossier", len(body), "refs", len(refs.order))
