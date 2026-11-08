"""Helpers: render diffs straight from the real .py files, and numbered citations."""
import html
import re
from pathlib import Path

ROOT = Path(r"C:\Capstone_PaperGuard\PaperGuard\research\layoutnet")
FILES = {
    "B2": ROOT / "kaggle/b2_layoutlmv3/b2_layoutlmv3.py",
    "P1": ROOT / "kaggle/p1_pglayoutnet/p1_pglayoutnet.py",
    "P2": ROOT / "kaggle/p2_pglayoutnet/p2_pglayoutnet.py",
    "PARSER": ROOT / "pglayoutnet/pdf_parser.py",
}
SHORT = {"B2": "b2", "P1": "p1", "P2": "p2", "PARSER": "pdf_parser"}
LINES = {k: v.read_text(encoding="utf-8").splitlines() for k, v in FILES.items()}


def code_html(line):
    """Escape a code line and grey out a trailing # comment (outside string literals)."""
    cut = None
    for m in re.finditer(r"#", line):
        before = line[:m.start()]
        if before.count('"') % 2 == 0 and before.count("'") % 2 == 0:
            cut = m.start()
            break
    if cut is None:
        return html.escape(line)
    return html.escape(line[:cut]) + f'<span class="cmt">{html.escape(line[cut:])}</span>'


def diff(title, spec):
    """spec items:
    ('h', text)                 hunk header
    ('a'|'d'|'c', FILE, a, b)   lines a..b (1-based, inclusive) of FILE as added / deleted / context
    ('dl'|'al'|'cl', [lines])   literal lines without line numbers (e.g. library code)
    ('n', html)                 explanation row (Vietnamese)
    ('e',)                      ellipsis
    """
    rows = []
    for it in spec:
        k = it[0]
        if k == "h":
            rows.append(f'<tr class="h"><td colspan="3">{html.escape(it[1])}</td></tr>')
        elif k == "e":
            rows.append('<tr class="e"><td colspan="3">⋯</td></tr>')
        elif k == "n":
            rows.append(f'<tr class="n"><td colspan="3">{it[1]}</td></tr>')
        elif k in ("a", "d", "c"):
            f, a, b = it[1], it[2], it[3]
            for no in range(a, b + 1):
                sg = {"a": "+", "d": "−", "c": " "}[k]
                cls = {"a": "a", "d": "d", "c": "c"}[k]
                rows.append(f'<tr class="{cls}"><td class="ln">{SHORT[f]}:{no}</td><td class="sg">{sg}</td>'
                            f'<td class="cd">{code_html(LINES[f][no - 1])}</td></tr>')
        elif k in ("al", "dl", "cl"):
            sg = {"al": "+", "dl": "−", "cl": " "}[k]
            cls = k[0]
            for ln in it[1]:
                rows.append(f'<tr class="{cls}"><td class="ln"></td><td class="sg">{sg}</td>'
                            f'<td class="cd">{code_html(ln)}</td></tr>')
    return (f'<div class="diff"><div class="dh">{html.escape(title)}</div><div class="dw"><table>'
            + "".join(rows) + "</table></div></div>")


class Refs:
    def __init__(self, db):
        self.db, self.order = db, []

    def cite(self, *keys):
        out = []
        for k in keys:
            if k not in self.order:
                self.order.append(k)
            n = self.order.index(k) + 1
            out.append(f'<a class="ref" href="#ref-{k}" title="{html.escape(self.db[k][0])}">[{n}]</a>')
        return "".join(out)

    def section(self, sid, heading):
        items = []
        for k in self.order:
            text, link = self.db[k]
            a = f' <a href="{link}" target="_blank" rel="noopener">{html.escape(link.replace("https://", ""))}</a>' if link else ""
            items.append(f'<li id="ref-{k}">{text}.{a}</li>')
        return (f'<section id="{sid}">\n<h2>{heading}</h2>\n<p class="muted">Số trong ngoặc vuông trên trang '
                f'trỏ tới danh sách này. Các trích dẫn được diễn giải lại bằng tiếng Việt, không phải nguyên văn.</p>\n'
                f'<ol class="refs">' + "".join(items) + "</ol>\n</section>\n")


def fill(template, diffs, refs):
    out = re.sub(r"\{\{D:(\w+)\}\}", lambda m: diffs[m.group(1)], template)
    out = re.sub(r"\{\{R:([\w,]+)\}\}", lambda m: refs.cite(*m.group(1).split(",")), out)
    return out


REFDB = {
    "lmv3": ("Y. Huang, T. Lv, L. Cui, Y. Lu, F. Wei (2022). <i>LayoutLMv3: Pre-training for Document AI with Unified Text and Image Masking</i>. ACM Multimedia 2022", "https://arxiv.org/abs/2204.08387"),
    "lmv1": ("Y. Xu, M. Li, L. Cui, S. Huang, F. Wei, M. Zhou (2020). <i>LayoutLM: Pre-training of Text and Layout for Document Image Understanding</i>. KDD 2020", "https://arxiv.org/abs/1912.13318"),
    "lmv2": ("Y. Xu et al. (2021). <i>LayoutLMv2: Multi-modal Pre-training for Visually-rich Document Understanding</i>. ACL 2021", "https://arxiv.org/abs/2012.14740"),
    "bert": ("J. Devlin, M.-W. Chang, K. Lee, K. Toutanova (2019). <i>BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding</i>. NAACL 2019", "https://arxiv.org/abs/1810.04805"),
    "vaswani": ("A. Vaswani et al. (2017). <i>Attention Is All You Need</i>. NeurIPS 2017", "https://arxiv.org/abs/1706.03762"),
    "grobid": ("P. Lopez (2009). <i>GROBID: Combining Automatic Bibliographic Data Recognition and Term Extraction for Scholarship Publications</i>. ECDL 2009, LNCS 5714", ""),
    "cermine": ("D. Tkaczyk, P. Szostek, M. Fedoryszak, P. J. Dendek, Ł. Bolikowski (2015). <i>CERMINE: Automatic Extraction of Structured Metadata from Scientific Literature</i>. IJDAR 18(4)", ""),
    "vila": ("Z. Shen, K. Lo, L. L. Wang, B. Kuehl, D. S. Weld, D. Downey (2022). <i>VILA: Improving Structured Content Extraction from Scientific PDFs Using Visual Layout Groups</i>. TACL 10", "https://arxiv.org/abs/2106.00676"),
    "pdffig": ("C. Clark, S. Divvala (2016). <i>PDFFigures 2.0: Mining Figures from Research Papers</i>. JCDL 2016", ""),
    "alibi": ("O. Press, N. A. Smith, M. Lewis (2022). <i>Train Short, Test Long: Attention with Linear Biases Enables Input Length Extrapolation</i>. ICLR 2022", "https://arxiv.org/abs/2108.12409"),
    "sbert": ("N. Reimers, I. Gurevych (2019). <i>Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks</i>. EMNLP 2019", "https://arxiv.org/abs/1908.10084"),
    "crf": ("J. Lafferty, A. McCallum, F. Pereira (2001). <i>Conditional Random Fields: Probabilistic Models for Segmenting and Labeling Sequence Data</i>. ICML 2001", ""),
    "gcn": ("T. N. Kipf, M. Welling (2017). <i>Semi-Supervised Classification with Graph Convolutional Networks</i>. ICLR 2017", "https://arxiv.org/abs/1609.02907"),
    "preln": ("R. Xiong et al. (2020). <i>On Layer Normalization in the Transformer Architecture</i>. ICML 2020", "https://arxiv.org/abs/2002.04745"),
    "dsn": ("C.-Y. Lee, S. Xie, P. Gallagher, Z. Zhang, Z. Tu (2015). <i>Deeply-Supervised Nets</i>. AISTATS 2015", "https://arxiv.org/abs/1409.5185"),
    "focal": ("T.-Y. Lin, P. Goyal, R. Girshick, K. He, P. Dollár (2017). <i>Focal Loss for Dense Object Detection</i>. ICCV 2017", "https://arxiv.org/abs/1708.02002"),
    "calib": ("J. Mukhoti, V. Kulharia, A. Sanyal, S. Golodetz, P. H. S. Torr, P. K. Dokania (2020). <i>Calibrating Deep Neural Networks using Focal Loss</i>. NeurIPS 2020", "https://arxiv.org/abs/2002.09437"),
    "cbloss": ("Y. Cui, M. Jia, T.-Y. Lin, Y. Song, S. Belongie (2019). <i>Class-Balanced Loss Based on Effective Number of Samples</i>. CVPR 2019", "https://arxiv.org/abs/1901.05555"),
    "dice": ("X. Li, X. Sun, Y. Meng, J. Liang, F. Wu, J. Li (2020). <i>Dice Loss for Data-imbalanced NLP Tasks</i>. ACL 2020", "https://arxiv.org/abs/1911.02855"),
    "ls": ("C. Szegedy, V. Vanhoucke, S. Ioffe, J. Shlens, Z. Wojna (2016). <i>Rethinking the Inception Architecture for Computer Vision</i> (label smoothing). CVPR 2016", "https://arxiv.org/abs/1512.00567"),
    "goyal": ("P. Goyal et al. (2017). <i>Accurate, Large Minibatch SGD: Training ImageNet in 1 Hour</i>", "https://arxiv.org/abs/1706.02677"),
    "fixup": ("H. Zhang, Y. N. Dauphin, T. Ma (2019). <i>Fixup Initialization: Residual Learning Without Normalization</i>. ICLR 2019", "https://arxiv.org/abs/1901.09321"),
    "controlnet": ("L. Zhang, A. Rao, M. Agrawala (2023). <i>Adding Conditional Control to Text-to-Image Diffusion Models</i> (ControlNet). ICCV 2023", "https://arxiv.org/abs/2302.05543"),
    "relnet": ("H. Hu, J. Gu, Z. Zhang, J. Dai, Y. Wei (2018). <i>Relation Networks for Object Detection</i>. CVPR 2018", "https://arxiv.org/abs/1711.11575"),
    "swinv2": ("Z. Liu et al. (2022). <i>Swin Transformer V2: Scaling Up Capacity and Resolution</i>. CVPR 2022", "https://arxiv.org/abs/2111.09883"),
    "pubtables": ("B. Smock, R. Pesala, R. Abraham (2022). <i>PubTables-1M: Towards Comprehensive Table Extraction from Unstructured Documents</i>. CVPR 2022", "https://arxiv.org/abs/2110.00061"),
    "hassan": ("T. Hassan, R. Baumgartner (2007). <i>Table Recognition and Understanding from PDF Files</i>. ICDAR 2007", ""),
    "ulmfit": ("J. Howard, S. Ruder (2018). <i>Universal Language Model Fine-tuning for Text Classification</i> (ULMFiT). ACL 2018", "https://arxiv.org/abs/1801.06146"),
    "adamw": ("I. Loshchilov, F. Hutter (2019). <i>Decoupled Weight Decay Regularization</i> (AdamW). ICLR 2019", "https://arxiv.org/abs/1711.05101"),
    "longformer": ("I. Beltagy, M. E. Peters, A. Cohan (2020). <i>Longformer: The Long-Document Transformer</i>", "https://arxiv.org/abs/2004.05150"),
    "film": ("E. Perez, F. Strub, H. de Vries, V. Dumoulin, A. Courville (2018). <i>FiLM: Visual Reasoning with a General Conditioning Layer</i>. AAAI 2018", "https://arxiv.org/abs/1709.07871"),
}
