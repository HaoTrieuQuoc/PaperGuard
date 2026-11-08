from dossier_lib import diff, Refs, fill, REFDB

T = "p1_pglayoutnet.py  →  p2_pglayoutnet.py"
D = {
    "graphic": diff(T, [
        ("h", "@@ pdf_parser.py: đếm thành phần của từng vùng (P2 gọi với with_stats=True) @@"),
        ("a", "PARSER", 105, 120), ("e",), ("a", "PARSER", 146, 146),
        ("h", "@@ hằng số mới @@"),
        ("a", "P2", 85, 88), ("a", "P2", 90, 90),
        ("h", "@@ word_features(): từ 1 mã (diện tích) thành 3 mã (diện tích, loại vùng, mật độ chữ) @@"),
        ("d", "P1", 128, 140), ("a", "P2", 134, 157),
        ("h", "@@ __getitem__(): style_ids rộng 7 cột @@"),
        ("d", "P1", 225, 225), ("a", "P2", 254, 254),
        ("h", "@@ __init__(): 2 bảng embedding mới @@"),
        ("a", "P2", 391, 392),
        ("h", "@@ forward(): cộng vào đầu vào, cùng chỗ với region_emb của P1 @@"),
        ("d", "P1", 347, 348), ("a", "P2", 414, 416),
    ]),
    "rel": diff(T, [
        ("h", "@@ hàm mới: 8 đặc trưng hình học cho mọi cặp block @@"),
        ("a", "P2", 311, 330),
        ("h", "@@ BlockContextHead.__init__(): bỏ 8 hệ số khoảng cách, thêm MLP 8 → 64 → 8 @@"),
        ("d", "P1", 289, 289), ("a", "P2", 341, 341), ("e",),
        ("d", "P1", 295, 295), ("a", "P2", 346, 346),
        ("h", "@@ zero_init(): lớp cuối của MLP bắt đầu bằng 0 → bias = 0 cho mọi cặp @@"),
        ("a", "P2", 352, 355), ("e",),
        ("h", "@@ BlockContextHead.forward(): công thức bias @@"),
        ("d", "P1", 307, 311), ("a", "P2", 369, 373),
    ]),
    "docpos": diff(T, [
        ("h", "@@ dataset: docpos không còn là cột thứ 6 của style_ids, mà là 1 số cho cả đoạn @@"),
        ("d", "P1", 233, 234), ("a", "P2", 262, 262), ("e",), ("a", "P2", 284, 284),
        ("h", "@@ bảng docpos_emb chuyển từ PGLayoutNet sang BlockContextHead @@"),
        ("d", "P1", 329, 329), ("a", "P2", 345, 345), ("e",), ("a", "P2", 353, 353),
        ("h", "@@ PGLayoutNet.forward(): bỏ khỏi đầu vào encoder, truyền xuống Block Head @@"),
        ("d", "P1", 339, 339), ("a", "P2", 406, 406), ("e",),
        ("d", "P1", 349, 350), ("e",),
        ("d", "P1", 358, 358), ("a", "P2", 424, 425),
        ("h", "@@ BlockContextHead.forward(): cộng vào vector block, SAU encoder @@"),
        ("d", "P1", 299, 299), ("a", "P2", 359, 359), ("e",), ("a", "P2", 367, 368),
    ]),
    "chunk": diff(T, [
        ("h", "@@ hằng số @@"),
        ("d", "P1", 84, 84), ("a", "P2", 84, 84), ("a", "P2", 89, 89),
        ("h", "@@ chunk_page(): cắt theo token → cắt theo token nhưng tránh xé block ngắn @@"),
        ("c", "P2", 194, 194), ("a", "P2", 195, 197), ("c", "P2", 198, 199),
        ("d", "P1", 180, 186), ("a", "P2", 200, 215), ("c", "P2", 216, 216),
    ]),
    "lr": diff(T, [
        ("h", "@@ VARIANT: thêm công tắc use_rel_bias và new_module_lr @@"),
        ("d", "P1", 44, 45), ("a", "P2", 43, 45),
        ("h", "@@ optimizer: 4 nhóm tham số (cũ/mới × có/không weight decay) @@"),
        ("a", "P2", 534, 544),
        ("d", "P1", 467, 468), ("a", "P2", 545, 546),
    ]),
    "labels": diff("p1_pglayoutnet.py (bản đã chạy trên Kaggle)  →  p2_pglayoutnet.py", [
        ("h", "@@ TrainingArguments @@"),
        ("c", "P2", 530, 530), ("a", "P2", 531, 531), ("c", "P2", 532, 533),
        ("n", "Bản P1 chạy trên Kaggle thiếu dòng này. File <code>p1_pglayoutnet.py</code> trong repo đã được vá sau (p1:464), nhưng kết quả P1 trong báo cáo là của lần chạy chưa vá."),
    ]),
}

TPL = r"""
<section id="sE">
<h2>E. Hồ sơ từng thay đổi: diff code, nó là gì, vì sao chọn nó</h2>
<p>Mỗi thay đổi của P2 được trình bày theo cùng một khuôn: <b>(1) nó là gì</b>, <b>(2) diff</b> so với P1 (dòng nào bỏ, dòng nào thêm), <b>(3) bằng chứng</b> cho thấy P1 sai ở đó, <b>(4) vì sao chọn cách này</b> thay vì các phương án khác, <b>(5) hơn cách cũ ở điểm nào</b>, và <b>(6) bài báo liên quan và kết quả thật</b>.</p>
<div class="note"><b>Cách đọc diff.</b> Mỗi khung so sánh <code>p1_pglayoutnet.py → p2_pglayoutnet.py</code>. Dòng <span style="background:var(--bad-soft);padding:0 4px">đỏ −</span> mang số dòng <code>p1:…</code> là dòng P1 bị bỏ; dòng <span style="background:var(--new-soft);padding:0 4px">xanh +</span> mang số <code>p2:…</code> là dòng P2 thêm. Dòng xám là ngữ cảnh không đổi. Code được lấy tự động từ file nên khớp từng ký tự. Muốn xem phần P1 thêm vào LayoutLMv3 (B2), xem <a href="p1_explained.html#sF">trang P1, mục F</a>.</div>
<div class="tw"><table>
<tr><th>#</th><th>Thay đổi</th><th>Bằng chứng lỗi ở P1</th><th>Ý tưởng mượn từ</th></tr>
<tr><td>①</td><td><a href="#eGraphic">Graphic v2</a></td><td>49 lỗi <code>table → figure</code></td><td>Nhận diện bảng bằng đường kẻ trong PDF {{R:hassan}}</td></tr>
<tr><td>②</td><td><a href="#eRel">Bias quan hệ có hướng</a></td><td>Caption ở trên 85% bảng, ở dưới 96% hình; bias của P1 đối xứng</td><td>Relation Networks {{R:relnet}}, bias liên tục của Swin V2 {{R:swinv2}}</td></tr>
<tr><td>③</td><td><a href="#eDocpos">DocPos xuống mức block</a></td><td>val: <code>body_text → references</code> 0 → 5</td><td>Điều kiện hoá đúng chỗ (conditioning)</td></tr>
<tr><td>④</td><td><a href="#eChunk">Cắt đoạn theo block</a></td><td>Đoạn dày nhất có 220 block, P1 chỉ nhận 128</td><td>Giữ đơn vị ngữ nghĩa nguyên vẹn khi chia văn bản dài</td></tr>
<tr><td>⑤</td><td><a href="#eLr">LR riêng cho module mới</a></td><td>Module khởi tạo 0 học chậm ở LR 3e-5</td><td>Discriminative fine-tuning của ULMFiT {{R:ulmfit}}</td></tr>
<tr><td>⑥</td><td><a href="#eLabels">Sửa <code>label_names</code></a></td><td>val accuracy hiển thị 0,45 trong khi thật là 0,989</td><td>Sửa lỗi cấu hình</td></tr>
</table></div>

<!-- ============ E1 ============ -->
<article class="dossier" id="eGraphic">
<header><span class="dn">①</span><h3>Graphic v2: vùng đồ họa được vẽ bằng gì, chứa bao nhiêu chữ</h3><span class="tag new">thêm</span><span class="where">Parser + tầng embedding · +2 bảng (5 + 6) × 768 = +8.448 tham số</span></header>
<h4>1. Nó là gì?</h4>
<p>P1 chỉ cho model biết "từ này nằm trên một vùng đồ họa to cỡ X". P2 mô tả thêm <b>thành phần</b> của vùng: được vẽ bằng gì và chứa dày hay thưa chữ. Parser đếm 4 loại lệnh vẽ trong mỗi vùng, rồi một luật đơn giản chia vùng thành 3 loại:</p>
<div class="svg-wrap">
<svg viewBox="0 0 900 250" role="img" aria-label="Cây quyết định loại vùng đồ họa">
  <defs><marker id="eA" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="var(--muted)"/></marker></defs>
  <g font-size="13" fill="var(--ink)" text-anchor="middle">
    <rect x="330" y="10" width="240" height="44" rx="10" fill="var(--panel)" stroke="var(--ink)"/><text x="450" y="30">Vùng có ảnh raster?</text><text x="450" y="46" font-size="11.5" fill="var(--muted)">n_img &gt; 0</text>
    <rect x="60" y="100" width="210" height="50" rx="10" fill="var(--img-soft)" stroke="var(--img)"/><text x="165" y="122" font-weight="700">raster (mã 4)</text><text x="165" y="140" font-size="11.5">ảnh chụp, ảnh chèn</text>
    <rect x="520" y="100" width="300" height="44" rx="10" fill="var(--panel)" stroke="var(--ink)"/><text x="670" y="120">≥ 80% nét vẽ là nét mảnh?</text><text x="670" y="136" font-size="11.5" fill="var(--muted)">n_thin / n_path ≥ 0,8 (nét mảnh: &lt; 1,5 pt)</text>
    <rect x="430" y="190" width="220" height="50" rx="10" fill="var(--text-soft)" stroke="var(--text)"/><text x="540" y="212" font-weight="700">rules (mã 2)</text><text x="540" y="230" font-size="11.5">giống bảng: đường kẻ mảnh</text>
    <rect x="680" y="190" width="200" height="50" rx="10" fill="var(--wpa-soft)" stroke="var(--wpa)"/><text x="780" y="212" font-weight="700">vector (mã 3)</text><text x="780" y="230" font-size="11.5">giống hình: nét dày, ô tô màu</text>
    <g stroke="var(--muted)" fill="none"><path d="M380,54 L200,98" marker-end="url(#eA)"/><path d="M520,54 L640,98" marker-end="url(#eA)"/><path d="M620,144 L560,188" marker-end="url(#eA)"/><path d="M720,144 L770,188" marker-end="url(#eA)"/></g>
    <text x="270" y="72" font-size="12" fill="var(--ok)">có</text><text x="600" y="72" font-size="12" fill="var(--bad)">không</text>
    <text x="570" y="170" font-size="12" fill="var(--ok)">có</text><text x="768" y="170" font-size="12" fill="var(--bad)">không</text>
    <text x="165" y="190" font-size="12" fill="var(--muted)">+ mật độ chữ: số từ / 1.000 pt²</text>
    <text x="165" y="208" font-size="12" fill="var(--muted)">ngăn [0,5; 1,5; 3,0] → mã 2…5</text>
  </g>
</svg>
</div>
<h4>2. Diff</h4>
{{D:graphic}}
<h4>3. Bằng chứng</h4>
<ul>
  <li>Trên val/train, một cây quyết định sâu 4 chỉ dùng <b>thành phần vùng</b> tách bảng khỏi hình với độ chính xác kiểm định chéo <b>94,7%</b>.</li>
  <li>Tỉ lệ nét mảnh (trung vị): <b>bảng 1,00</b>, <b>hình 0,05</b>. Bảng LNCS kiểu booktabs gần như chỉ có 3–4 đường kẻ ngang mảnh.</li>
  <li>Ngưỡng 0,8 và các ngăn mật độ lấy từ phân tích này; tập test không được dùng để chọn.</li>
</ul>
<h4>4. Vì sao chọn cách này?</h4>
<div class="tw"><table class="alt">
<tr><th>Phương án</th><th>Nhược / lý do loại</th></tr>
<tr><td>Thêm ngăn diện tích cho mã P1</td><td>Không giải quyết gốc rễ: bảng và hình cùng diện tích vẫn cùng mã.</td></tr>
<tr><td>Mô hình phát hiện bảng riêng (ví dụ Table Transformer huấn luyện trên PubTables-1M {{R:pubtables}})</td><td>Mạnh, nhưng là một mô hình nữa phải chạy trên ảnh mỗi trang; tăng chi phí suy luận và phụ thuộc thêm.</td></tr>
<tr><td>Đưa 4 số đếm thô qua lớp Linear</td><td>Số đếm trải rộng (vài nét đến hàng nghìn nét), cần chuẩn hoá; luật "tỉ lệ nét mảnh" đã tách gần hết, rời rạc hoá cho tín hiệu rõ và dễ giải thích.</td></tr>
<tr class="pick"><td>✔ Luật trên thành phần vùng + mật độ chữ, rồi tra embedding</td><td>Gần như miễn phí (parser đã duyệt lệnh vẽ), giải thích được. Dùng đường kẻ (ruling lines) để nhận diện bảng là cách tiếp cận kinh điển cho PDF {{R:hassan}}.</td></tr>
</table></div>
<h4>5. Hơn cái cũ ở điểm nào?</h4>
<div class="vs"><div><b>P1</b>: chữ trong bảng booktabs nhận "vùng đồ họa chiếm 5–15% trang", giống chữ trong biểu đồ cùng cỡ.</div><div class="win"><b>P2</b>: thêm "vùng vẽ bằng nét mảnh" và "chứa rất nhiều chữ". Biểu đồ thì "vector" và "thưa chữ". Hai tổ hợp này gần như không trùng nhau.</div></div>
<h4>6. Kết quả thật (P1 → P2, test)</h4>
<p><code>table → figure</code> <b>49 → 2</b>; <code>figure → equation</code> <b>29 → 6</b>. Ngược lại <code>figure → table</code> tăng nhẹ 3 → 11 (hình có lưới ô, ví dụ ma trận nhầm lẫn vẽ bằng nét mảnh).</p>
</article>

<!-- ============ E2 ============ -->
<article class="dossier" id="eRel">
<header><span class="dn">②</span><h3>Bias quan hệ có hướng trong Block Context Head</h3><span class="tag chg">thay</span><span class="where">Bên trong Block Head · −8 + 1.096 = +1.088 tham số</span></header>
<h4>1. Nó là gì?</h4>
<p>Trong attention, điểm giữa block i (đang hỏi) và block j (được nhìn) là <code>q<sub>i</sub>·k<sub>j</sub>/√d</code>. Một <b>bias vị trí</b> là một số cộng thêm vào điểm này, chỉ phụ thuộc vào vị trí tương đối của hai block. P1 dùng bias chỉ theo khoảng cách. P2 thay bằng một MLP nhỏ nhận <b>8 đặc trưng hình học</b> của cặp (i, j) và trả ra 1 bias cho mỗi head:</p>
<div class="formula">P1: b<sub>h</sub>(i,j) = −softplus(k<sub>h</sub>)·‖c<sub>j</sub> − c<sub>i</sub>‖ &nbsp;&nbsp;⟶&nbsp;&nbsp; P2: b(i,j) = W<sub>2</sub> · GELU(W<sub>1</sub> · g(i,j)) ∈ ℝ<sup>8 head</sup></div>
<div class="svg-wrap">
<svg viewBox="0 0 900 300" role="img" aria-label="8 đặc trưng hình học giữa hai block">
  <defs><marker id="gA" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="var(--accent)"/></marker><marker id="gB" markerWidth="8" markerHeight="8" refX="1" refY="4" orient="auto"><path d="M8,0 L0,4 L8,8 z" fill="var(--accent)"/></marker></defs>
  <g font-size="12.5" fill="var(--ink)">
    <rect x="60" y="30" width="300" height="110" rx="6" fill="var(--wpa-soft)" stroke="var(--wpa)"/><text x="74" y="52" font-weight="700">block j: hình</text>
    <rect x="110" y="180" width="200" height="34" rx="6" fill="var(--ok-soft)" stroke="var(--ok)"/><text x="118" y="202" font-weight="700" font-size="12">i: caption</text>
    <circle cx="210" cy="85" r="4" fill="var(--ink)"/><circle cx="210" cy="197" r="4" fill="var(--ink)"/>
    <line x1="210" y1="190" x2="210" y2="92" stroke="var(--accent)" stroke-width="2" marker-end="url(#gA)"/><text x="218" y="160" fill="var(--accent)">dy &lt; 0 (j ở trên)</text>
    <line x1="380" y1="140" x2="380" y2="180" stroke="var(--accent)" stroke-width="2" marker-start="url(#gB)" marker-end="url(#gA)"/><text x="388" y="164" fill="var(--accent)">gap_above &gt; 0</text>
    <line x1="360" y1="140" x2="395" y2="140" stroke="var(--muted)" stroke-dasharray="3 3"/><line x1="310" y1="180" x2="395" y2="180" stroke="var(--muted)" stroke-dasharray="3 3"/>
    <rect x="110" y="236" width="200" height="8" fill="var(--accent)" opacity=".5"/><text x="110" y="262" fill="var(--accent)">hov = phần chồng ngang / bề rộng nhỏ hơn = 1,0</text>
    <g transform="translate(480,24)">
      <text x="0" y="0" font-weight="700">g(i, j): 8 số cho mỗi cặp block</text>
      <text x="0" y="26"><tspan font-weight="700">dx, dy</tspan>  lệch tâm CÓ DẤU (phải/trái, dưới/trên)</text>
      <text x="0" y="50"><tspan font-weight="700">gap_below</tspan>  j bắt đầu dưới mép dưới của i bao xa</text>
      <text x="0" y="74"><tspan font-weight="700">gap_above</tspan>  j kết thúc trên mép trên của i bao xa</text>
      <text x="0" y="98"><tspan font-weight="700">hov</tspan>  độ chồng theo chiều ngang (cùng cột?)</text>
      <text x="0" y="122"><tspan font-weight="700">lh, lw</tspan>  log tỉ lệ cao, rộng (j so với i)</text>
      <text x="0" y="146"><tspan font-weight="700">dist</tspan>  khoảng cách tâm (cái duy nhất P1 dùng)</text>
      <text x="0" y="184" fill="var(--muted)">Đổi vai i ↔ j thì dx, dy, lh, lw đổi dấu, gap_below ↔ gap_above</text>
      <text x="0" y="204" fill="var(--muted)">→ b(i,j) ≠ b(j,i): bias KHÔNG đối xứng, có hướng.</text>
      <text x="0" y="234" fill="var(--muted)">P1 chỉ thấy dist, giống nhau cho "caption dưới hình"</text>
      <text x="0" y="254" fill="var(--muted)">và "caption trên bảng" nếu khoảng cách bằng nhau.</text>
    </g>
  </g>
</svg>
</div>
<h4>2. Diff</h4>
{{D:rel}}
<h4>3. Bằng chứng</h4>
<ul>
  <li>Trong dữ liệu: caption nằm <b>phía trên 85% bảng</b> nhưng <b>phía dưới 96% hình</b>. Quy luật mang tính <b>hướng</b>; khoảng cách đối xứng không biểu diễn được.</li>
  <li>Lỗi lớn nhất của P1 sau ①: <code>equation → body_text</code> 57 block. Công thức là block <b>hẹp</b>, <b>căn giữa</b>, <b>kẹp giữa</b> hai block rộng. Cần tỉ lệ bề rộng (lw), độ chồng (hov) và khe trên/dưới, không chỉ khoảng cách.</li>
</ul>
<h4>4. Vì sao chọn MLP, không chọn cách khác?</h4>
<div class="tw"><table class="alt">
<tr><th>Cách mã hoá vị trí tương đối</th><th>Dùng ở</th><th>Đối xứng?</th><th>Biết khe, chồng, kích thước?</th><th>Nhận xét</th></tr>
<tr><td>−k·khoảng cách</td><td>P1 (giống ALiBi {{R:alibi}})</td><td>Có</td><td>Không</td><td>Chỉ biểu diễn "gần thì chú ý hơn".</td></tr>
<tr><td>Bảng bucket Δx, Δy</td><td>LayoutLMv2/v3 {{R:lmv2,lmv3}}</td><td>Không</td><td>Không</td><td>Mỗi trục xét riêng, theo toạ độ một điểm; không tổ hợp được "ở trên VÀ chồng ngang VÀ rộng hơn".</td></tr>
<tr><td>Chỉ cộng embedding bbox vào vector block</td><td>Đã có (<code>box_proj</code>)</td><td>Không</td><td>Gián tiếp</td><td>Attention phải tự suy ra quan hệ qua tích vô hướng của hai vị trí tuyệt đối, kém trực tiếp.</td></tr>
<tr><td>GNN với đặc trưng cạnh</td><td>Họ mô hình đồ thị {{R:gcn}}</td><td>Tuỳ</td><td>Có</td><td>Phải xây đồ thị và thêm thư viện; nặng hơn nhiều so với 1.096 tham số.</td></tr>
<tr class="pick"><td>✔ MLP trên đặc trưng hình học → bias mỗi head</td><td>P2; cùng ý với Relation Networks {{R:relnet}} và bias vị trí liên tục của Swin V2 {{R:swinv2}}</td><td>Không</td><td>Có</td><td>Liên tục, có hướng, học tổ hợp đặc trưng; khởi tạo 0 nên bắt đầu không thiên vị.</td></tr>
</table></div>
<div class="paper"><span class="pt">Liên hệ với bài báo.</span> Relation Networks {{R:relnet}} tính một "trọng số hình học" giữa hai vật thể từ log của độ lệch tâm và tỉ lệ kích thước (chuẩn hoá theo kích thước hộp), đưa qua một lớp học được, rồi kết hợp vào trọng số attention của từng head. Swin Transformer V2 {{R:swinv2}} thay bảng bias tương đối bằng một mạng MLP 2 lớp nhỏ nhận toạ độ tương đối (thang log) và sinh bias cho từng head, để bias liên tục và dùng được với kích thước cửa sổ khác. P2 kết hợp hai ý: đặc trưng hình học hộp-với-hộp như Relation Networks, sinh bias bằng MLP như Swin V2, áp lên các block của trang tài liệu.</div>
<h4>5. Hơn cái cũ ở điểm nào?</h4>
<div class="vs"><div><b>P1</b>: một số k cho mỗi head; mọi head chỉ có thể "nhìn gần" hoặc "nhìn rộng". Bias khởi đầu ≈ −0,69 × khoảng cách.</div><div class="win"><b>P2</b>: mỗi head có thể học một quan hệ riêng ("tìm block rộng ngay trên tôi", "tìm block cùng cột ngay dưới tôi"). Bias khởi đầu bằng 0 cho mọi cặp, rồi học từ dữ liệu.</div></div>
<h4>6. Kết quả thật (P1 → P2, test)</h4>
<p><code>equation → body_text</code> <b>57 → 40</b>; <code>figure → equation</code> 29 → 6 (cùng với ①). Nhưng <code>body_text → equation</code> <b>tăng 5 → 53</b>. Giả thuyết: MLP học quy luật "block hẹp kẹp giữa hai block rộng là công thức" quá mạnh, nên các dòng văn ngắn đứng riêng bị gọi là công thức. Giả thuyết này <b>chưa được kiểm chứng</b>; bước tiếp theo là ablation <code>use_rel_bias=False</code>.</p>
</article>

<!-- ============ E3 ============ -->
<article class="dossier" id="eDocpos">
<header><span class="dn">③</span><h3>DocPos chuyển từ mức token xuống mức block</h3><span class="tag chg">di chuyển</span><span class="where">Tầng embedding → Block Head · ±0 tham số (vẫn 6 × 768)</span></header>
<h4>1. Nó là gì?</h4>
<p>Cùng một bảng <code>docpos_emb</code>, cùng 6 mã, nhưng <b>cộng ở chỗ khác</b>: P1 cộng vào embedding của <b>mọi token</b> trước 12 lớp encoder; P2 cộng vào <b>vector của mỗi block</b> trong Block Head, sau encoder. Đây là câu hỏi "đưa thông tin điều kiện vào tầng nào" (conditioning), giống tinh thần của FiLM {{R:film}}: tín hiệu toàn cục nên tác động ở nơi ra quyết định, thay vì làm méo biểu diễn từ gốc.</p>
<h4>2. Diff</h4>
{{D:docpos}}
<h4>3. Bằng chứng</h4>
<p>Trên val, P1 làm xuất hiện lỗi <code>body_text → references</code> (0 ở B2 → 5 ở P1); trên test P1 có 8 lỗi loại này. Khi cộng cùng một vector "trang cuối" vào mọi token, cả trang (kể cả kết luận, bảng) bị đẩy về <code>references_block</code> qua toàn bộ 12 lớp.</p>
<h4>4. Vì sao chọn cách này?</h4>
<div class="tw"><table class="alt">
<tr><th>Phương án</th><th>Nhược / lý do loại</th></tr>
<tr><td>Bỏ hẳn DocPos</td><td>Mất tín hiệu có ích cho title/author/abstract (chỉ ở trang 1) và references (cuối bài).</td></tr>
<tr><td>Giữ ở mức token nhưng giảm ảnh hưởng (LR nhỏ, hệ số nhỏ)</td><td>Thêm siêu tham số; vẫn làm lệch mọi token qua 12 lớp.</td></tr>
<tr class="pick"><td>✔ Cộng ở mức block, sau encoder</td><td>Encoder giữ nguyên biểu diễn nội dung; thông tin "trang thứ mấy" chỉ dùng ở bước suy luận giữa các block. Không thêm tham số.</td></tr>
</table></div>
<h4>6. Kết quả thật</h4>
<p><code>body_text → references</code> trên test: P1 8 → P2 <b>0</b>.</p>
</article>

<!-- ============ E4 ============ -->
<article class="dossier" id="eChunk">
<header><span class="dn">④</span><h3>Cắt đoạn theo ranh giới block, MAX_BLOCKS 128 → 256</h3><span class="tag chg">sửa dữ liệu</span><span class="where">Tiền xử lý · 0 tham số</span></header>
<h4>1. Nó là gì?</h4>
<p>LayoutLMv3 nhận tối đa 512 token, nên trang dài phải chia thành nhiều đoạn. B2 và P1 cắt <b>đúng chỗ đủ 510 token</b>. P2 vẫn giữ giới hạn đó, nhưng nếu chỗ cắt rơi vào giữa một block <b>ngắn</b> (phần đã nằm trong đoạn hiện tại ≤ 128 token), P2 lùi chỗ cắt về đầu block để đẩy nguyên block sang đoạn sau.</p>
<h4>2. Diff</h4>
{{D:chunk}}
<h4>3. Bằng chứng</h4>
<ul>
  <li>Đoạn dày nhất có <b>220 block</b>; với <code>MAX_BLOCKS = 128</code>, P1 bỏ ngoài Block Head các block thừa ở những trang này.</li>
  <li>Caption, tiêu đề, ô bảng bị xé đôi thì Block Head ở mỗi đoạn chỉ thấy một mảnh, và hai mảnh có thể nhận hai nhãn khác nhau.</li>
</ul>
<h4>4. Vì sao chọn cách này?</h4>
<div class="tw"><table class="alt">
<tr><th>Phương án</th><th>Nhược / lý do loại</th></tr>
<tr><td>Cửa sổ trượt có chồng lấn (stride)</td><td>Mỗi token chạy qua model 2 lần ở vùng chồng; phải gộp dự đoán; tăng thời gian train trong giới hạn 10 giờ.</td></tr>
<tr><td>Mô hình chuỗi dài (ví dụ Longformer {{R:longformer}})</td><td>Không có bản LayoutLMv3 chuỗi dài đã pre-train; phải bỏ trọng số pre-train hiện có.</td></tr>
<tr><td>Luôn đẩy cả block bị xé sang đoạn sau</td><td>Đoạn văn dài vẫn không vừa; thử nghiệm cho thấy số đoạn tăng <b>12,5%</b>.</td></tr>
<tr class="pick"><td>✔ Chỉ đẩy block ngắn (≤ 128 token)</td><td>Bảo toàn caption, tiêu đề, ô bảng; số đoạn chỉ tăng <b>0,5%</b>.</td></tr>
</table></div>
</article>

<!-- ============ E5 ============ -->
<article class="dossier" id="eLr">
<header><span class="dn">⑤</span><h3>Learning rate riêng cho module mới</h3><span class="tag new">thêm</span><span class="where">Huấn luyện · 0 tham số · 3e-5 (backbone) và 1e-4 (module mới)</span></header>
<h4>1. Nó là gì?</h4>
<p>Chia tham số thành 2 nhóm với LR khác nhau. Ý tưởng "mỗi phần của mạng một LR" được ULMFiT gọi là <b>discriminative fine-tuning</b> {{R:ulmfit}}: các lớp đã pre-train cần LR nhỏ để không quên kiến thức, phần mới cần LR lớn hơn để học kịp. Optimizer là AdamW, trong đó weight decay tách khỏi gradient {{R:adamw}}; bias, LayerNorm và bảng embedding mới không bị decay.</p>
<h4>2. Diff</h4>
{{D:lr}}
<h4>3. Vì sao cần?</h4>
<p>Mọi module mới bắt đầu từ 0 (hoặc ngẫu nhiên nhỏ bên trong Block Head). Ở LR 3e-5, chúng cần rất nhiều bước mới đạt độ lớn có ý nghĩa, trong khi tổng thời gian bị giới hạn 10 giờ.</p>
<h4>4. Vì sao chọn cách này?</h4>
<div class="tw"><table class="alt">
<tr><th>Phương án</th><th>Nhược / lý do loại</th></tr>
<tr><td>Tăng LR cho toàn model</td><td>Backbone pre-train dễ bị "quên" (catastrophic forgetting); phá protocol chung với B1/B2/P1.</td></tr>
<tr><td>Giảm dần LR theo lớp (layer-wise decay)</td><td>Thêm một siêu tham số cho 12 lớp; phải dò lại.</td></tr>
<tr><td>Đóng băng backbone rồi mở dần (gradual unfreezing {{R:ulmfit}})</td><td>Nhiều giai đoạn, khó gói trong 10 giờ.</td></tr>
<tr class="pick"><td>✔ 2 nhóm: 3e-5 và 1e-4</td><td>Backbone giữ đúng protocol (công bằng với B2); chỉ tham số không tồn tại trong B2 mới có LR khác.</td></tr>
</table></div>
<div class="note"><b>Trung thực:</b> 1e-4 (≈ 3,3 lần LR backbone) là giá trị thường dùng cho phần mới khi fine-tune, chưa được dò trên dữ liệu này.</div>
</article>

<!-- ============ E6 ============ -->
<article class="dossier" id="eLabels">
<header><span class="dn">⑥</span><h3>Sửa <code>label_names</code>: chấm điểm val đúng</h3><span class="tag chg">sửa lỗi</span><span class="where">Huấn luyện · 1 dòng</span></header>
<h4>1. Nó là gì? 3. Vì sao cần?</h4>
<p>Khi không khai báo <code>label_names</code>, <code>Trainer</code> của HuggingFace tự đoán tên nhãn bằng cách tìm các tham số có chữ "label" trong <code>forward</code>. P1 có cả <code>labels</code> lẫn <code>block_labels</code>, nên <code>Trainer</code> coi cả hai là nhãn và hàm tính điểm nhận sai mảng nhãn. Hệ quả: val accuracy hiển thị <b>0,45</b> trong khi accuracy thật của từ là <b>0,989</b>, early stopping và chọn checkpoint dựa trên con số sai.</p>
<h4>2. Diff</h4>
{{D:labels}}
<h4>5. Hơn cái cũ ở điểm nào?</h4>
<p>Điểm val macro-F1 phản ánh đúng chất lượng, nên <code>load_best_model_at_end</code> chọn đúng epoch tốt nhất (epoch 8 ở P2) và early stopping hoạt động đúng.</p>
</article>

<div class="key"><b>Tổng kết P1 → P2 trên test:</b> số block sai 252 → <b>220</b> (McNemar p = 0,038). Trên val thì ngược lại: 256 → 279 (p = 0,139, không có ý nghĩa). Nghĩa là các thay đổi sửa đúng những lỗi được nhắm tới, nhưng mức cải thiện tổng thể vẫn nằm trong vùng dao động của tập 80 bài và cần thêm seed hoặc ablation để khẳng định.</div>
</section>
"""

refs = Refs(REFDB)
body = fill(TPL, D, refs)
refsec = refs.section("sR", "R. Tài liệu tham khảo")
open("p2_dossier.html", "w", encoding="utf-8").write(body)
open("p2_refs.html", "w", encoding="utf-8").write(refsec)
print("p2 dossier", len(body), "refs", len(refs.order))
