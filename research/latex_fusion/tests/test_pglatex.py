"""PGLaTeXParser on small hand-written sources (no dataset needed)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pglatex as P  # noqa: E402


def grid_of(body, macros=None, spec="", si=None):
    g = P.parse_tabular(body, macros or {}, P.col_spec(spec), si)
    return g, P.structure(g)


def test_clean_formatting_and_symbols():
    assert P.clean(r"\textbf{85.2}$\pm$0.3") == "85.2±0.3"
    assert P.clean(r"\underline{\textit{Ours}}~\cite{a,b}") == "Ours [CITE]"
    assert P.clean(r"AP$_{50}$ $\uparrow$") == "AP50 ↑"
    assert P.clean(r"\cellcolor{gray!20}91.4\%") == "91.4%"
    assert P.clean(r"\textcolor{red}{\textbf{3.1}}") == "3.1"
    assert P.clean(r"\makecell[c]{Speed-up\\(vs. Uniform)}") == "Speed-up (vs. Uniform)"
    assert P.clean(r"\ding{51} / \ding{55}") == "✓ / ✗"


def test_comments_and_macros():
    s = P.strip_comments("a % comment\n50\\% kept\n\\iffalse hidden\n\\fi b")
    assert "comment" not in s and "50\\% kept" in s and "hidden" not in s and s.count("\n") == 3
    m = P.collect_macros(r"\newcommand{\ours}{OurNet} \newcommand{\best}[1]{\textbf{#1}} \def\eg{e.g.}")
    assert P.clean(r"\ours{} gets \best{91.2}", m) == "OurNet gets 91.2"
    assert P.expand(r"\eg", m) == "e.g."


def test_multicolumn_header_paths_and_row_labels():
    body = r"""\toprule
    \multirow{2}{*}{Method} & \multicolumn{2}{c}{ImageNet} & COCO \\ \cmidrule(lr){2-3}
     & Top-1 & Top-5 & AP \\ \midrule
    \multicolumn{4}{c}{\textit{Supervised}} \\
    ResNet-50 & 76.1 & 92.9 & 38.0 \\
    Ours & \textbf{78.3} & 94.0 & 40.1 \\ \bottomrule"""
    g, st = grid_of(body)
    assert st["header_rows"] == 2 and st["label_cols"] == [0]
    c = next(c for c in st["cells"] if c["text"] == "78.3")
    assert c["row_label"] == "Ours" and c["col_header"] == ["ImageNet", "Top-1"] and c["bold"]
    assert c["group"] == "Supervised"
    assert next(c for c in st["cells"] if c["text"] == "40.1")["col_header"] == ["COCO", "AP"]


def test_multirow_label_fills_rows_below():
    body = r"""Data & Method & Acc \\ \hline
    \multirow{2}{*}{CIFAR} & A & 90.1 \\
     & B & 91.5 \\"""
    _, st = grid_of(body)
    assert [c["row_label"] for c in st["cells"]] == ["CIFAR A", "CIFAR B"]


def test_siunitx_columns_print_like_the_pdf():
    spec = r"l*{2}{S[table-format=2.2,drop-exponent=true,fixed-exponent=-2,exponent-mode=fixed]}"
    _, st = grid_of(r"Method & {A} & {B} \\ DDIM & 0.3098963 & \textbf{0.2937987} \\", spec=spec,
                    si={"table-auto-round": "true"})
    assert [c["text"] for c in st["cells"]] == ["30.99", "29.38"]
    assert P.si_format("1.23456", {"round-mode": "places", "round-precision": "3"}) == "1.235"
    assert P.parse_cell(r"\num[round-mode=places,round-precision=1]{12.345}", {}).text == "12.3"


def test_pairs_triples_and_deltas_split_like_the_pdf():
    _, st = grid_of(r"Method & MRPC (f1/acc) & PSNR / SSIM / LPIPS & Acc \\ \midrule"
                    r" Ours & 80.9/77.7 & 21.14 / 0.682 / 0.213 & 64.2 {\scriptsize $\downarrow$1.4} \\")
    by = {c["text"]: c for c in st["cells"]}
    assert by["80.9"]["col_header"] == ["MRPC (f1)"] and by["77.7"]["col_header"] == ["MRPC (acc)"]
    assert by["0.682"]["col_header"] == ["SSIM"] and by["0.213"]["part"] == 2
    assert by["64.2"]["value"]["value"] == 64.2 and by["↓1.4"]["delta"]
    _, st = grid_of(r"Setting & Acc \\ 96/96 & 0.36 \\ 336/168 & 0.39 \\")
    assert [c["row_label"] for c in st["cells"]] == ["96/96", "336/168"]      # integer pairs stay labels


def test_pm_with_bare_decimal():
    c = P.parse_cell(r"0.375$^{\pm .005}$", {})
    assert c.value.value == 0.375 and c.value.std == 0.005


def test_label_tabular_inside_a_cell_is_not_a_table_part():
    s = (r"\begin{tabular}{llc} Query & Method & Acc \\ \multirow{2}{*}{\begin{tabular}[c]{@{}c@{}}Pano\\360\end{tabular}}"
         r" & A & 33.5 \\ & B & 17.2 \\ \end{tabular}")
    m = next(P._envs(s, P.TABULAR_ENVS))
    parts = P._tabular_parts(s, m[0], m[1], m[2], m[3], {})
    assert len(parts) == 1
    assert [c["row_label"] for c in parts[0][2]["cells"]] == ["Pano 360 A", "Pano 360 B"]


def _write(root: Path, name: str, text: str):
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def test_parse_source_numbers_refs_and_provenance(tmp_path):
    _write(tmp_path, "main.tex", "\\documentclass{llncs}\n\\newcommand{\\ours}{GazeNet}\n\\title{A Title}\n"
           "\\begin{document}\n\\begin{abstract}We reach 91.2\\% accuracy.\\end{abstract}\n"
           "\\section{Intro}\\label{sec:intro}\nAs Table~\\ref{tab:main} shows, \\ours{} wins (Eq.~\\eqref{eq:a}).\n"
           "\\begin{equation}x=1\\label{eq:a}\\end{equation}\n\\input{sec/exp}\n"
           "\\appendix\n\\section{More}\n\\begin{table}\\caption{Extra.}\\begin{tabular}{lc}A & B\\\\ x & 1.5\\\\ y & 2.5\\\\"
           "\\end{tabular}\\end{table}\n\\end{document}\n")
    _write(tmp_path, "sec/exp.tex", "\\section{Experiments}\n% a comment line\n"
           "\\begin{table}[t]\n\\caption{Main results.}\\label{tab:main}\n\\centering\n"
           "\\begin{tabular}{lcc}\\toprule\nMethod & Acc & F1 \\\\ \\midrule\nBase & 88.0 & 80.1 \\\\\n"
           "\\ours & \\textbf{91.2} & 84.5 \\\\ \\bottomrule\n\\end{tabular}\n\\end{table}\n"
           "\\begin{table}\\begin{subtable}{.5\\linewidth}\\caption{Left.}\\begin{tabular}{lc}M & A\\\\ p & 1.1\\\\ q & 1.2\\\\"
           "\\end{tabular}\\end{subtable}\\caption{Two parts.}\\end{table}\n")
    d = P.parse_source(tmp_path)
    assert d["title"] == "A Title" and d["main"] == "main.tex"
    t1 = d["tables"][0]
    assert t1["number"] == 1 and t1["caption"] == "Main results." and t1["src"] == {"file": "sec/exp.tex", "line": 6}
    best = next(c for c in t1["cells"] if c["text"] == "91.2")
    assert best["row_label"] == "GazeNet" and best["col_header"] == ["Acc"] and best["bold"]
    assert d["tables"][1]["number"] == "2a" and d["tables"][1]["sub_caption"] == "Left."
    assert d["tables"][2]["in_appendix"] and d["tables"][2]["number"] == 3
    texts = [s["text"] for s in d["sentences"]]
    assert "We reach 91.2% accuracy." in texts
    assert "As Table 1 shows, GazeNet wins (Eq. (1))." in texts
    sec = {s["title"]: s for s in d["sections"]}
    assert sec["Experiments"]["number"] == "2" and sec["More"]["number"] == "A"
    assert d["equations"][0]["numbers"] == [1]


def test_ablation_marks_and_old_multirow_syntax():
    _, st = grid_of(r"EXP & ALN & sAUC \\ \midrule \xmark & \cmark & 0.70 \\ \cmark & \cmark & 0.71 \\")
    assert [c["row_label"] for c in st["cells"]] == ["with ALN; without EXP", "with EXP, ALN"]
    c = P.parse_cell(r"\multirow{-2}*{FPS}", {})
    assert c.text == "FPS" and c.rowspan == -2
