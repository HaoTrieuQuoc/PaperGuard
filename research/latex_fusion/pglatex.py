"""PGLaTeXParser: read an arXiv LaTeX source into sections, sentences, tables, captions and equations (no LLM).

    from pglatex import parse_source
    doc = parse_source("research/datasets/Latex/arXiv-2212.02997v3")
    doc["tables"][0]["cells"][0]  # {"row", "col", "text", "value", "row_label", "col_header", ...}

Steps:
1. Main file: the .tex with \\documentclass and \\begin{document}. Rebuttal, response, supplementary and cover files
   lose to the paper.
2. Flatten: comments, \\iffalse blocks and comment environments are removed; \\input / \\include are replaced by
   the file. Every offset of the flat text maps back to file:line (`Source.where`).
3. Macros: \\newcommand, \\renewcommand, \\providecommand, \\DeclareRobustCommand and \\def with up to 9 arguments are
   collected and expanded inside extracted pieces only (cells, captions, sentences).
4. Body: sections with numbers ("3", "3.2"; appendix "A", "A.1"); everything after \\appendix is marked
   in_appendix; the bibliography is cut.
5. Floats: table / table* / wraptable / sidewaystable / \\captionof{table}. Each holds one or more tabulars
   (tabular, tabular*, tabularx, tabulary, tabu, longtable, NiceTabular, tblr). Captions and labels are read and
   numbered in document order (subtables get "2a"). Figures keep their caption only (project scope).
6. Tabular: rows split on \\\\ at brace depth 0, cells on &, rules recorded, \\multicolumn / \\multirow spans placed
   on the grid, cell text cleaned (formatting dropped, math symbols to Unicode) and parsed with the platform's
   number parser, so both sides read "85.2 ± 0.3" the same way. Header rows, label columns, row labels, group rows
   and column header paths are derived from the grid.
7. Text: floats and display math are cut out of each section; \\ref / \\eqref / \\cite are resolved
   ("Table 3", "(2)", "[CITE]"); the rest is split into sentences with their file:line.
"""
from __future__ import annotations

import bisect
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "platform" / "backend" / "src"))
from paperguard.consistency.tables import _is_number_cell, MISSING_RE, PAIR_RE  # noqa: E402

# ---------------------------------------------------------------- braces and environments

def skip_ws(s: str, i: int) -> int:
    while i < len(s) and s[i] in " \t\n\r":
        i += 1
    return i


def read_group(s: str, i: int, open_="{", close="}") -> tuple[str | None, int]:
    """Text inside the group that starts at s[i] (after spaces), and the index after it; (None, i) if none."""
    j = skip_ws(s, i)
    if j >= len(s) or s[j] != open_:
        return None, i
    depth, k = 0, j
    while k < len(s):
        c = s[k]
        if c == "\\":
            k += 2
            continue
        if c == open_:
            depth += 1
        elif c == close:
            depth -= 1
            if depth == 0:
                return s[j + 1:k], k + 1
        k += 1
    return s[j + 1:], len(s)


def read_arg(s: str, i: int) -> tuple[str | None, int]:
    """A {group} or a single token (\\name or one character), as TeX reads an undelimited argument."""
    j = skip_ws(s, i)
    if j >= len(s):
        return None, i
    if s[j] == "{":
        return read_group(s, j)
    if s[j] == "\\":
        m = re.match(r"\\(?:[A-Za-z@]+|[\s\S])?", s[j:])
        return m.group(0), j + len(m.group(0))
    return s[j], j + 1


def read_opt(s: str, i: int) -> tuple[str | None, int]:
    return read_group(s, i, "[", "]")


def env_end(s: str, start: int, name: str) -> tuple[int, int]:
    """For \\begin{name} whose text starts at `start` (just after the \\begin{...}), the offsets of the matching
    \\end{name}: (start of \\end, end of \\end{name})."""
    pat = re.compile(r"\\(begin|end)\{" + re.escape(name) + r"\}")
    depth = 1
    for m in pat.finditer(s, start):
        depth += 1 if m.group(1) == "begin" else -1
        if depth == 0:
            return m.start(), m.end()
    return len(s), len(s)


def split_top(s: str, sep: str) -> list[str]:
    """Split on `sep` ("&" or "\\\\") outside braces, outside nested tabular-like environments and not escaped."""
    out, cur, depth, env, i = [], [], 0, 0, 0
    while i < len(s):
        c = s[i]
        if c == "\\":
            m = re.match(r"\\(begin|end)\{([A-Za-z*]+)\}", s[i:])
            if m and m.group(2).rstrip("*") in TABULAR_ENVS | {"array", "matrix", "pmatrix", "bmatrix", "cases",
                                                              "aligned", "smallmatrix", "split", "gathered"}:
                env += 1 if m.group(1) == "begin" else -1
                cur.append(m.group(0))
                i += len(m.group(0))
                continue
            if sep == "\\\\" and s.startswith("\\\\", i) and depth == 0 and env == 0:
                out.append("".join(cur))
                cur = []
                i += 2
                _, i = read_opt(s, i)               # \\[2pt]
                continue
            if sep == "\\\\" and s.startswith("\\tabularnewline", i) and depth == 0 and env == 0:
                out.append("".join(cur))
                cur = []
                i += len("\\tabularnewline")
                continue
            cur.append(s[i:i + 2])
            i += 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        elif c == "&" and sep == "&" and depth == 0 and env == 0:
            out.append("".join(cur))
            cur = []
            i += 1
            continue
        cur.append(c)
        i += 1
    out.append("".join(cur))
    return out


# ---------------------------------------------------------------- source: main file, flattening, provenance

BAD_MAIN = re.compile(r"rebuttal|response|supp|appendix|cover|letter|review|reply|poster|slides|teaser", re.I)
COMMENT_RE = re.compile(r"(?<!\\)((?:\\\\)*)%.*")


def strip_comments(text: str) -> str:
    out = []
    for line in text.split("\n"):
        out.append(COMMENT_RE.sub(lambda m: m.group(1), line))
    s = "\n".join(out)
    s = _blank(s, r"\\iffalse\b", r"\\fi\b")
    s = _blank(s, r"\\begin\{comment\}", r"\\end\{comment\}")
    return s


def _blank(s: str, a: str, b: str) -> str:
    """Replace a...b blocks by their newlines only, so line numbers stay right."""
    while True:
        m = re.search(a, s)
        if not m:
            return s
        e = re.compile(b).search(s, m.end())
        end = e.end() if e else len(s)
        s = s[:m.start()] + "\n" * s[m.start():end].count("\n") + s[end:]


@dataclass
class Chunk:
    start: int          # offset in the flat text
    file: str
    line: int           # line in `file` at `start`


@dataclass
class Source:
    root: Path
    main: Path
    text: str
    chunks: list[Chunk]
    missing_inputs: list[str] = field(default_factory=list)

    def where(self, off: int) -> dict:
        k = bisect.bisect_right([c.start for c in self.chunks], off) - 1
        c = self.chunks[max(k, 0)]
        return {"file": c.file, "line": c.line + self.text.count("\n", c.start, off)}


INPUT_RE = re.compile(r"\\(input|include|subfile)\s*\{([^}]+)\}|\\input\s+([^\s{}\\]+)"
                      r"|\\(subimport|import|inputfrom|subinputfrom|includefrom|subincludefrom)\*?\s*\{([^}]*)\}\s*\{([^}]+)\}")


def _resolve(root: Path, base: Path, name: str) -> Path | None:
    name = name.strip().strip('"')
    for d in (base, root):
        for cand in (d / name, d / (name + ".tex")):
            if cand.is_file() and cand.suffix in (".tex", ".ltx", ""):
                return cand
    return None


def _read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="ignore").replace("\r\n", "\n")
    except OSError:
        return ""


def flatten(root: Path, main: Path) -> Source:
    parts: list[tuple[str, str, int]] = []      # (text, file, first line)
    missing: list[str] = []

    def walk(p: Path, depth: int):
        text = strip_comments(_read(p))
        try:
            rel = str(p.resolve().relative_to(root.resolve())).replace("\\", "/")
        except ValueError:
            rel = p.name
        pos, line = 0, 1
        for m in INPUT_RE.finditer(text):
            if m.group(4):                                  # \subimport{dir/}{file}: dir relative to this file
                sub = m.group(4).startswith("sub")
                base = (p.parent if sub else root) / m.group(5).strip()
                name = m.group(6)
                child = _resolve(base, base, name) if depth < 12 else None
            else:
                name = m.group(2) or m.group(3)
                child = _resolve(root, p.parent, name) if depth < 12 else None
            if child is None:
                if not name.endswith((".pgf", ".tikz", ".png", ".pdf", ".jpg", ".bbl")):
                    missing.append(name)
                continue
            parts.append((text[pos:m.start()], rel, line))
            line += text.count("\n", pos, m.end())
            walk(child, depth + 1)
            pos = m.end()
        parts.append((text[pos:], rel, line))

    walk(main, 0)
    chunks, flat, off = [], [], 0
    for t, f, ln in parts:
        chunks.append(Chunk(off, f, ln))
        flat.append(t)
        off += len(t)
    return Source(root, main, "".join(flat), chunks, missing)


def pick_main(root: Path) -> Path | None:
    best, best_key = None, None
    for p in root.rglob("*.tex"):
        t = _read(p)
        if "\\documentclass" not in t or "\\begin{document}" not in t:
            continue
        flat = flatten(root, p).text
        key = (not BAD_MAIN.search(p.stem), "\\title" in flat, "\\begin{abstract}" in flat or "\\abstract" in flat,
               len(re.findall(r"\\section", flat)) >= 3, len(flat))
        if best_key is None or key > best_key:
            best, best_key = p, key
    return best


# ---------------------------------------------------------------- macros

DEF_RE = re.compile(r"\\(?:re)?newcommand\*?|\\providecommand\*?|\\DeclareRobustCommand\*?|\\def(?=\\)")


def collect_macros(s: str) -> dict[str, tuple[int, str | None, str]]:
    """name -> (number of arguments, default of the optional first argument, body)."""
    macros: dict[str, tuple[int, str | None, str]] = {}
    for m in DEF_RE.finditer(s):
        i = m.end()
        if m.group(0) == "\\def":
            mm = re.match(r"\\([A-Za-z@]+)((?:#\d)*)", s[i:])
            if not mm:
                continue
            name, nargs = mm.group(1), len(re.findall(r"#\d", mm.group(2)))
            body, _ = read_group(s, i + mm.end())
            if body is not None:
                macros[name] = (nargs, None, body)
            continue
        name, i = read_arg(s, i)
        if not name or not name.startswith("\\"):
            continue
        n, i = read_opt(s, i)
        d, i = read_opt(s, i)
        body, _ = read_group(s, i)
        if body is None:
            continue
        try:
            nargs = int(n) if n else 0
        except ValueError:
            continue
        macros[name[1:]] = (nargs, d, body)
    # \DeclareMathOperator{\argmax}{arg\,max}
    for m in re.finditer(r"\\DeclareMathOperator\*?\s*\{\\([A-Za-z]+)\}\s*\{([^{}]*)\}", s):
        macros[m.group(1)] = (0, None, m.group(2))
    return macros


CMD_RE = re.compile(r"\\([A-Za-z@]+)")
KEEP = {"begin", "end", "multicolumn", "multirow", "caption", "label", "ref", "eqref", "cite", "section",
        "subsection", "subsubsection", "paragraph", "item", "hline", "toprule", "midrule", "bottomrule", "cmidrule"}


def expand(s: str, macros: dict, passes: int = 6) -> str:
    """Expand user macros (not the structural commands the parser reads)."""
    for _ in range(passes):
        changed, out, pos = False, [], 0
        for m in CMD_RE.finditer(s):
            if m.start() < pos:
                continue
            name = m.group(1)
            if name not in macros or name in KEEP:
                continue
            nargs, dflt, body = macros[name]
            i, args = m.end(), []
            if dflt is not None:
                o, j = read_opt(s, i)
                args.append(o if o is not None else dflt)
                i = j
            ok = True
            while len(args) < nargs:
                a, j = read_arg(s, i)
                if a is None:
                    ok = False
                    break
                args.append(a)
                i = j
            if not ok:
                continue
            rep = body
            for k, a in enumerate(args, 1):
                rep = rep.replace(f"#{k}", a)
            if name in ("xspace",) or not body.strip() and nargs == 0:
                rep = body
            out.append(s[pos:m.start()])
            out.append(rep + (" " if nargs == 0 and i < len(s) and s[i:i + 1].isalpha() else ""))
            pos = i
            changed = True
        out.append(s[pos:])
        s = "".join(out)
        if not changed or len(s) > 200_000:
            break
    return s


# ---------------------------------------------------------------- cleaning LaTeX to text

SYMBOLS = {
    "pm": "±", "mp": "∓", "times": "×", "uparrow": "↑", "downarrow": "↓", "Uparrow": "⇑", "Downarrow": "⇓",
    "rightarrow": "→", "leftarrow": "←", "to": "→", "dagger": "†", "ddagger": "‡", "star": "⋆", "ast": "∗",
    "sim": "~", "approx": "≈", "leq": "≤", "le": "≤", "geq": "≥", "ge": "≥", "neq": "≠", "infty": "∞",
    "cdot": "·", "cdots": "…", "ldots": "…", "dots": "…", "checkmark": "✓", "cmark": "✓", "xmark": "✗",
    "%": "%", "&": "&", "_": "_", "#": "#", "$": "$", "{": "{", "}": "}", "textasciitilde": "~", "degree": "°",
    "circ": "°", "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "Delta": "Δ", "epsilon": "ε",
    "lambda": "λ", "mu": "μ", "sigma": "σ", "tau": "τ", "theta": "θ", "pi": "π", "phi": "φ", "rho": "ρ",
    "eta": "η", "omega": "ω", "Omega": "Ω", "textdagger": "†", "textdaggerdbl": "‡", "S": "§", "P": "¶",
    "textbar": "|", "textless": "<", "textgreater": ">", "textendash": "–", "textemdash": "—", "%%": "%",
    "minus": "−", "ddag": "‡", "dag": "†", "bullet": "•", "triangle": "△", "blacktriangle": "▲", "diamond": "◇",
    "heartsuit": "♡", "spadesuit": "♠", "clubsuit": "♣", "square": "□", "blacksquare": "■", "flat": "♭",
}
DROP_WITH_ARG = {"cellcolor", "rowcolor", "columncolor", "color", "hspace", "vspace", "label", "phantom",
                 "hphantom", "vphantom", "setlength", "arraystretch", "addlinespace", "specialrule", "cline",
                 "cmidrule", "rule", "includegraphics", "footnotemark", "raisebox", "scalebox", "resizebox",
                 "setcounter", "addtocounter", "linespread", "fontsize", "renewcommand", "centering", "thispagestyle",
                 "vskip", "hskip", "kern", "captionsetup", "definecolor", "multicolumnspec", "pgfsetfillopacity"}
FORMAT_1 = {"textbf", "textit", "emph", "underline", "uline", "ul", "textsc", "textrm", "texttt", "textsf",
            "mathbf", "mathrm", "mathit", "mathcal", "mathbb", "mathsf", "mathtt", "boldsymbol", "bm", "text",
            "textup", "textmd", "textnormal", "mbox", "hbox", "makebox", "operatorname", "mathbfit", "pmb",
            "makecell", "shortstack", "thead", "tabincell", "parbox", "fbox", "framebox", "colorbox", "ensuremath",
            "textsubscript", "textsuperscript", "overline", "widetilde", "tilde", "hat", "widehat", "bar", "vec",
            "small", "footnotesize", "scriptsize", "tiny", "large", "Large", "normalsize", "mathbfsf", "rotatebox",
            "rotatehead", "adjustbox", "sout", "st", "cancel", "uwave", "dotuline", "dashuline", "textcolor",
            "highlight", "hl", "boxed", "mathnormal", "mathsc", "xspace", "mathop", "mathbin", "mathrel"}
BOLD = ("textbf", "mathbf", "bf", "bfseries", "boldsymbol", "bm", "pmb", "mathbfit", "bfseries")
UNDER = ("underline", "uline", "ul", "dotuline", "dashuline", "uwave")
SIZE_SWITCH = re.compile(r"\\(?:bf|it|em|sl|sc|rm|tt|sf|bfseries|itshape|mdseries|upshape|scshape|normalfont|"
                         r"tiny|scriptsize|footnotesize|small|normalsize|large|Large|LARGE|huge|Huge|centering|"
                         r"raggedright|raggedleft|arraybackslash|displaystyle|textstyle|scriptstyle|"
                         r"selectfont|noindent|par|newline|linebreak|nolinebreak|relax|protect|hfill|vfill|"
                         r"quad|qquad|enspace|thinspace|negthinspace|null|strut|unskip|ignorespaces|"
                         r"leavevmode|smallskip|medskip|bigskip|xspace|nobreak|allowbreak|vline|hline|toprule|"
                         r"midrule|bottomrule|hdashline|cdashline|Xhline|specialrule|morecmidrules|"
                         r"midrulec|rowfont|rowcolors|global|limits|nolimits|left|right|big|Big|bigg|Bigg|"
                         r"bigl|bigr|Bigl|Bigr|middle)\b\*?")


def clean(s: str, macros: dict | None = None) -> str:
    """LaTeX fragment -> plain text."""
    if macros:
        s = expand(s, macros)
    s = s.replace("\\\\", " ").replace("\\,", " ").replace("\\;", " ").replace("\\:", " ").replace("\\!", "")
    s = s.replace("\\ ", " ").replace("\\-", "").replace("~", " ").replace("\\/", "")
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == "\\" and s.startswith(("\\begin", "\\end"), i):
            m = re.match(r"\\(begin|end)\s*\{([A-Za-z*]+)\}", s[i:])
            if m:
                j = i + m.end()
                if m.group(1) == "begin":                   # drop the env's own arguments ({@{}c@{}}, [t], ...)
                    _, j = read_opt(s, j)
                    for _ in range(TABULAR_ARGS.get(m.group(2), 0)):
                        _, j = read_group(s, j)
                    if m.group(2) in ("minipage", "subtable", "adjustbox", "resizebox"):
                        _, j = read_group(s, j)
                out.append(" ")
                i = j
                continue
        if c == "\\":
            m = re.match(r"\\([A-Za-z@]+)\*?|\\([\s\S])?", s[i:])
            name = m.group(1) or m.group(2) or ""
            j = i + len(m.group(0))
            if name in SYMBOLS:
                out.append(SYMBOLS[name])
                i = j
                continue
            if name == "ding":                                  # pifont: \ding{51} ✓, \ding{55} ✗
                g, j = read_group(s, j)
                out.append({"51": "✓", "52": "✔", "55": "✗", "56": "✘", "72": "★", "73": "☆"}.get((g or "").strip(), ""))
                i = j
                continue
            if name in DROP_WITH_ARG:
                _, j = read_opt(s, j)
                if name in ("textcolor",):
                    pass
                for _k in range({"specialrule": 3, "raisebox": 1, "scalebox": 1, "resizebox": 2, "setlength": 2,
                                 "cmidrule": 1, "rule": 2, "setcounter": 2, "addtocounter": 2, "definecolor": 3,
                                 "fontsize": 2, "renewcommand": 2}.get(name, 1)):
                    if name == "cmidrule":
                        _, j = read_group(s, j, "(", ")")
                    _, j = read_group(s, j)
                if name in ("raisebox", "scalebox", "resizebox"):
                    _, j = read_opt(s, j)
                    _, j = read_opt(s, j)
                i = j
                continue
            if name == "textcolor" or name == "colorbox" or name == "fcolorbox":
                _, j = read_opt(s, j)
                _, j = read_group(s, j)
                if name == "fcolorbox":
                    _, j = read_group(s, j)
                g, j2 = read_group(s, j)
                out.append(" " + clean(g or "") + " ")
                i = j2 if g is not None else j
                continue
            if name in ("makecell", "thead", "shortstack", "parbox", "tabincell", "rotatebox", "adjustbox"):
                _, j = read_opt(s, j)
                if name in ("parbox", "rotatebox", "adjustbox"):
                    _, j = read_group(s, j)
            if name in ("multicolumn",):
                _, j = read_group(s, j)
                _, j = read_group(s, j)
            if name in ("multirow",):
                _, j = read_group(s, j)
                _, j = read_opt(s, j)
                _, j = read_group(s, j)
                _, j = read_opt(s, j)
            if name in ("cite", "citep", "citet", "citealp", "citeauthor", "citeyear", "parencite", "autocite"):
                _, j = read_opt(s, j)
                _, j = read_opt(s, j)
                _, j = read_group(s, j)
                out.append("[CITE]")
                i = j
                continue
            if name in ("footnote", "footnotetext", "thanks", "marginpar", "todo", "comment"):
                _, j = read_opt(s, j)
                _, j = read_group(s, j)
                i = j
                continue
            if name in ("url", "href"):
                g, j = read_group(s, j)
                if name == "href":
                    g, j = read_group(s, j)
                out.append(" " + (clean(g) if name == "href" and g else "[URL]") + " ")
                i = j
                continue
            if name in FORMAT_1 or name not in SYMBOLS:
                _, j2 = read_opt(s, j) if name in FORMAT_1 and name not in ("text",) else (None, j)
                g, j3 = read_group(s, j2)
                if g is not None and (name in FORMAT_1 or name not in KEEP):
                    out.append(clean(g))
                    i = j3
                    continue
            i = j
            continue
        if c in "{}$":
            i += 1
            continue
        if c in "^_":
            g, j = read_arg(s, i + 1)
            out.append(clean(g or ""))
            i = j
            continue
        out.append(c)
        i += 1
    text = "".join(out)
    text = text.replace("``", '"').replace("''", '"').replace("--", "–")
    return re.sub(r"\s+", " ", text).strip()


def has_cmd(s: str, names) -> bool:
    return any(re.search(r"\\" + n + r"\b", s) for n in names)


# ---------------------------------------------------------------- tabular

TABULAR_ENVS = {"tabular", "tabular*", "tabularx", "tabulary", "tabu", "longtable", "longtable*", "NiceTabular",
                "tblr", "longtblr", "supertabular", "xtabular"}
TABULAR_ARGS = {"tabular": 1, "tabular*": 2, "tabularx": 2, "tabulary": 2, "tabu": 1, "longtable": 1,
                "longtable*": 1, "NiceTabular": 1, "tblr": 1, "longtblr": 1, "supertabular": 1, "xtabular": 1}
RULE_RE = re.compile(r"^\s*\\(?:hline|toprule|midrule|bottomrule|cmidrule|cline|specialrule|addlinespace|"
                     r"hdashline|cdashline|Xhline|morecmidrules|arrayrulecolor|rowcolor|rowcolors|noalign|"
                     r"midrulec|hhline|SetRow|endhead|endfirsthead|endfoot|endlastfoot)\b\*?")


@dataclass
class TCell:
    text: str
    raw: str
    col: int
    colspan: int = 1
    rowspan: int = 1
    bold: bool = False
    under: bool = False
    value: object = None
    missing: bool = False
    covered: bool = False          # an empty cell under a \multirow above it
    part: int = -1                 # k-th value of a "56.3/71.0" or "21.14 / 0.682 / 0.213" cell
    n_parts: int = 0
    delta: bool = False            # the change printed beside a value ("64.2 ↓1.4" -> 64.2 and ↓1.4)


def _strip_rules(row: str) -> tuple[str, list[str]]:
    rules = []
    while True:
        m = RULE_RE.match(row)
        if not m:
            return row, rules
        name = m.group(0).strip()[1:]
        j = m.end()
        _, j = read_opt(row, j)
        if name.startswith("cmidrule"):
            _, j = read_group(row, j, "(", ")")
        n = {"cline": 1, "cmidrule": 1, "specialrule": 3, "rowcolor": 1, "rowcolors": 3, "noalign": 1,
             "Xhline": 1, "cdashline": 1, "arrayrulecolor": 1, "hhline": 1, "SetRow": 1, "midrulec": 0,
             "addlinespace": 0, "cellcolor": 1}.get(name.rstrip("*"), 0)
        for _ in range(n):
            _, j = read_group(row, j)
        rules.append(name)
        row = row[j:]


def parse_cell(raw: str, macros: dict, si: dict | None = None) -> TCell:
    """One cell. `si`: siunitx options of its S column (a number not in braces is printed by siunitx)."""
    s = expand(raw, macros).strip()
    if si is not None and not s.startswith(("\\multicolumn", "{")):
        # siunitx prints every number of the cell, also inside \textbf{...} / \best{...}; a {braced} cell is text
        s = re.sub(r"(?<![\w.\\])([-+−]?\d*\.?\d+(?:[eE][-+]?\d+)?)(?![\w.])",
                   lambda m: si_format(m.group(1), si), s)
    m = re.fullmatch(r"\\num\s*(?:\[([^\]]*)\])?\s*\{([^{}]+)\}", s)
    if m:
        s = si_format(m.group(2), {**(si or {}), **_si_opts(m.group(1) or "")})
    colspan = rowspan = 1
    m = re.match(r"\\multicolumn\s*\{\s*(\d+)\s*\}", s)
    if m:
        _, j = read_group(s, m.end())
        content, j = read_group(s, j)
        colspan, s = int(m.group(1)), (content or "") + s[j:]
        s = s.strip()
    m = re.match(r"\\multirow\s*(?:\[[^\]]*\])?\s*\{\s*(-?\d+)\s*\}", s)
    if m:
        _, j = read_opt(s, m.end())
        k = skip_ws(s, j)
        if s[k:k + 1] == "*":                               # \multirow{2}*{text}: the old width syntax
            j = k + 1
        else:
            _, j = read_group(s, j)
        _, j = read_opt(s, j)
        content, j = read_group(s, j)
        rowspan, s = int(m.group(1)), (content or "") + s[j:]
    bold = has_cmd(s, BOLD)
    under = has_cmd(s, UNDER)
    text = clean(s)
    c = TCell(text, raw.strip(), 0, colspan, rowspan, bold, under)
    c.value = _is_number_cell(text) if text else None
    if c.value is None and text and re.search(r"±\s*\.\d", text):    # "0.375$^{\pm .005}$" prints "0.375±.005"
        c.value = _is_number_cell(re.sub(r"±\s*\.(\d)", r"±0.\1", text))
    c.missing = c.value is None and bool(text) and bool(MISSING_RE.match(text))
    return c


DELTA_RE = re.compile(r"^([-+−]?\d[\d,]*\.?\d*%?[*†‡]*)\s*([(\[]?\s*(?:[↑↓▲▼]|[+−-](?=\s*\d))\s*\d*\.?\d+%?\s*[)\]]?)$")


def _split_delta(c: TCell) -> list[TCell]:
    """"64.2 ↓1.4" / "45.2 (+2.3)": a value with its change printed beside it (the PDF reads two cells)."""
    if c.value is not None or not c.text:
        return [c]
    m = DELTA_RE.match(c.text)
    if not m:
        return [c]
    v, d = _is_number_cell(m.group(1)), m.group(2).strip()
    if v is None:
        return [c]
    main = TCell(m.group(1), c.raw, c.col, c.colspan, c.rowspan, c.bold, c.under, value=v)
    delta = TCell(d, c.raw, c.col, c.colspan, c.rowspan, False, False,
                  value=_is_number_cell(re.sub(r"[↑↓▲▼]", "", d).strip("()[] ")), delta=True)
    return [main, delta]


TUPLE_PART = re.compile(r"[-+−]?\d*\.?\d+%?[*†‡§¶⋆∗]*")


def _split_pair(c: TCell) -> list[TCell]:
    """"56.3/71.0" holds two values (as on the PDF side: tables.PAIR_RE, at least one decimal or %);
    "21.14 / 0.682 / 0.213" (PSNR / SSIM / LPIPS) holds three."""
    t = re.sub(r"\s+", " ", c.text.replace("−", "-")).strip()
    if c.value is not None or "/" not in t:
        return [c]
    m = PAIR_RE.match(t)
    groups = list(m.groups()) if m else [g.strip() for g in t.split("/")]
    if not (2 <= len(groups) <= 4 and all(TUPLE_PART.fullmatch(g) for g in groups)
            and any("." in g or "%" in g for g in groups)):
        return [c]
    out = []
    for k, g in enumerate(groups):
        h = TCell(g, c.raw, c.col, c.colspan, c.rowspan, c.bold, c.under, part=k, n_parts=len(groups))
        h.value = _is_number_cell(g)
        if h.value is None:
            return [c]
        out.append(h)
    return out


def _pair_header(h: str, side: int, n: int = 2) -> str:
    """The header over "a/b" values: "(f1/acc)" -> "(f1)" / "(acc)", "MNLI-m/mm" -> "MNLI-m" / "MNLI-mm";
    "PSNR / SSIM / LPIPS" over three values gives each its name."""
    spaced = re.sub(r"\s*/\s*", "/", h)
    toks = spaced.split()
    hit = [i for i, w in enumerate(toks) if w.count("/") == n - 1 and all(w.split("/")) and re.search(r"[A-Za-z]", w)]
    if len(hit) != 1:
        return h
    i = hit[0]
    w = toks[i]
    lo, hi = w[:len(w) - len(w.lstrip("(["))], w[len(w.rstrip(")]")):]
    names = w[len(lo):len(w) - len(hi)].split("/")
    if n == 2 and "-" in names[0] and "-" not in names[1]:
        names[1] = names[0].rsplit("-", 1)[0] + "-" + names[1]
    return " ".join(toks[:i] + [lo + names[side] + hi] + toks[i + 1:])


def parse_tabular(body: str, macros: dict, cols: list[dict] | None = None, si: dict | None = None) -> dict:
    """Grid of one tabular body (the text between the column spec and \\end{...}). `cols` from col_spec gives the
    S columns; `si` holds the \\sisetup options in force."""
    # macros first, as TeX does: "\shline" is a rule, "\CCThree" a label, a macro may hold & or \\
    rows_raw = split_top(expand(body, macros), "\\\\")
    rows, rules_before, pending = [], [], []
    for r in rows_raw:
        r, rules = _strip_rules(r)
        pending += rules
        # rules at the end of a row belong before the next one
        if not r.strip():
            continue
        cells, col = [], 0
        for x in split_top(r, "&"):
            spec = cols[col] if cols and col < len(cols) else None
            opts = {**(si or {}), **spec["si"]} if spec and spec["si"] is not None else None
            c = parse_cell(x, macros, opts)
            c.col = col
            col += max(c.colspan, 1)
            for p in _split_pair(c):
                cells += _split_delta(p)
        rows.append(cells)
        rules_before.append(pending)
        pending = []
    # \multirow: the empty cells below it are covered by its text
    for i, cells in enumerate(rows):
        for c in cells:
            if abs(c.rowspan) > 1 and c.text:
                span = range(i + 1, min(len(rows), i + c.rowspan)) if c.rowspan > 0 else range(max(0, i + c.rowspan + 1), i)
                for k in span:
                    for d in rows[k]:
                        if d.col == c.col and not d.text:
                            d.text, d.covered = c.text, True
    n_cols = max((sum(max(c.colspan, 1) for c in cs) for cs in rows), default=0)
    return {"rows": rows, "rules_before": rules_before, "n_cols": n_cols}


FLAGS = {"✓", "✔", "✗", "✘", "×", "✕"}


def _is_num(c: TCell) -> bool:
    return c.value is not None and not c.covered


def structure(grid: dict) -> dict:
    """Header rows, label columns, group rows, and the cells with their row label and column header path."""
    rows = grid["rows"]
    n_cols = grid["n_cols"]
    if not rows:
        return {"header_rows": 0, "label_cols": [], "cells": [], "groups": []}

    def is_data(cs):
        nums = [c for c in cs if _is_num(c)]
        labels = [c for c in cs if not _is_num(c) and not c.missing and c.text and not c.covered]
        return len(nums) >= 2 or (len(nums) == 1 and (labels or any(c.missing for c in cs)))

    first = next((i for i, cs in enumerate(rows) if is_data(cs)), None)
    if first is None:
        return {"header_rows": len(rows), "label_cols": [], "cells": [], "groups": []}
    # a rule (\midrule) right after the top rows marks the header end when it comes before the first data row
    rule_rows = [i for i in range(1, first + 1) if any(r.startswith(("midrule", "hline", "cmidrule", "Xhline",
                                                                     "specialrule", "hdashline"))
                                                      for r in grid["rules_before"][i])]
    # rows between that rule and the first data row ("\multicolumn{4}{c}{Supervised}") are groups, not header
    header_n = max(rule_rows) if rule_rows else first
    data = list(range(header_n, len(rows)))

    # label columns: leftmost columns where most data cells are text
    def col_cells(k):
        return [c for i in data for c in rows[i] if c.col == k]
    label_cols = []
    for k in range(n_cols):
        cs = [c for c in col_cells(k) if c.text]
        if not cs:
            if label_cols and k == label_cols[-1] + 1:
                continue
            break
        if sum(_is_num(c) for c in cs) <= 0.3 * len(cs):
            label_cols.append(k)
        else:
            break

    # header path for each column: texts of header cells whose span covers it, top -> bottom
    col_header = [[] for _ in range(n_cols)]
    lab_header = []
    for i in range(header_n):
        for c in rows[i]:
            if not c.text:
                continue
            for k in range(c.col, c.col + max(c.colspan, 1)):
                if k < n_cols and (not col_header[k] or col_header[k][-1] != c.text):
                    col_header[k].append(c.text)
            if c.col in label_cols:
                lab_header.append(c.text)

    # ablation tables: label columns of ✓ / ✗ marks name components; their header is the component name
    flag_cols = {}
    for k in label_cols:
        vals = [c.text.replace(" ", "") for c in col_cells(k) if c.text]
        if len(vals) >= 2 and all(v in FLAGS or v in ("-", "–") for v in vals) and any(v in ("✓", "✔") for v in vals) \
                and col_header[k]:
            flag_cols[k] = col_header[k][-1]

    cells, groups, group = [], [], None
    for i in data:
        cs = rows[i]
        nonempty = [c for c in cs if c.text and not c.covered]
        # "\multicolumn{6}{c}{Zero-shot}" or a label alone on its row: a group over the rows below
        if nonempty and not any(_is_num(c) for c in cs) and (len(nonempty) == 1 or all(c.col in label_cols for c in nonempty)):
            group = " ".join(c.text for c in nonempty)
            groups.append({"row": i, "text": group})
            continue
        parts = [c.text for c in cs if c.col in label_cols and c.col not in flag_cols and c.text]
        on = [flag_cols[c.col] for c in cs if c.col in flag_cols and c.text.startswith(("✓", "✔"))]
        off = [flag_cols[c.col] for c in cs if c.col in flag_cols and c.text.startswith(("✗", "✘", "×", "✕"))]
        if on or off:                                     # ablation marks -> "with A, B; without C" (as the PDF side)
            parts.append(("with " + ", ".join(on) if on else "") + ("; " if on and off else "")
                         + ("without " + ", ".join(off) if off else ""))
        label = " ".join(parts)
        for c in cs:
            if c.col in label_cols or not (_is_num(c) or c.missing):
                continue
            hdr = []
            for k in range(c.col, c.col + max(c.colspan, 1)):
                for h in col_header[k] if k < n_cols else []:
                    if h not in hdr:
                        hdr.append(h)
            if c.part >= 0 and hdr:
                hdr = hdr[:-1] + [_pair_header(hdr[-1], c.part, c.n_parts)]
            cells.append({"row": i, "col": c.col, "part": c.part, "delta": c.delta, "text": c.text, "raw": c.raw,
                          "value": None if c.value is None else {"value": c.value.value, "decimals": c.value.decimals,
                                                                 "unit": c.value.unit, "std": c.value.std},
                          "missing": c.missing, "bold": c.bold, "underline": c.under,
                          "row_label": label, "label_parts": parts, "group": group, "col_header": hdr})
    return {"header_rows": header_n, "header_rule": bool(rule_rows), "label_cols": label_cols,
            "label_header": " / ".join(dict.fromkeys(lab_header)), "cells": cells, "groups": groups}


def col_spec(spec: str) -> list[dict]:
    """Column spec -> one dict per column: {"type": "l"/"c"/"r"/"p"/"X"/"S", "si": {siunitx options}}.
    *{n}{...} is expanded; @{} !{} >{} <{} and | are skipped."""
    for _ in range(5):
        m = re.search(r"\*\s*\{\s*(\d+)\s*\}\s*\{", spec)
        if not m:
            break
        g, j = read_group(spec, m.end() - 1)
        spec = spec[:m.start()] + (g or "") * int(m.group(1)) + spec[j:]
    cols, i = [], 0
    while i < len(spec):
        c = spec[i]
        if c in "@!><":
            _, i = read_group(spec, i + 1)
            continue
        if c in "lcrXLCRJYZ":
            cols.append({"type": c, "si": None})
            i += 1
            continue
        if c in "pmbw":
            j = i + 1
            if c == "w":
                _, j = read_group(spec, j)
            _, j = read_group(spec, j)
            cols.append({"type": c, "si": None})
            i = j
            continue
        if c in "Ss":
            o, j = read_opt(spec, i + 1)
            cols.append({"type": c, "si": _si_opts(o or "")})
            i = j
            continue
        if c == "Q":                                       # tblr Q[c] columns
            _, j = read_opt(spec, i + 1)
            cols.append({"type": "c", "si": None})
            i = j
            continue
        i += 1
    return cols


def _commas(o: str) -> list[str]:
    out, cur, depth = [], [], 0
    for c in o:
        depth += (c == "{") - (c == "}")
        if c == "," and depth == 0:
            out.append("".join(cur))
            cur = []
        else:
            cur.append(c)
    return out + ["".join(cur)]


def _si_opts(o: str) -> dict:
    out = {}
    for part in _commas(o):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k.strip()] = v.strip().strip("{}")
        elif part.strip():
            out[part.strip()] = "true"
    return out


def si_format(text: str, opts: dict) -> str:
    """How siunitx prints a number in an S column: fixed-exponent with drop-exponent scales it, and table-format
    (with table-auto-round, round-mode=places or round-precision) rounds it."""
    m = re.fullmatch(r"\s*([-+−]?)(\d*\.?\d+)(?:[eE]([-+]?\d+))?\s*", text)
    if not m or not opts:
        return text
    v = float(m.group(2)) * (10 ** int(m.group(3)) if m.group(3) else 1)
    fe = opts.get("fixed-exponent")
    if fe is not None and (opts.get("drop-exponent") in ("true", "") or "drop-exponent" in opts) \
            and opts.get("exponent-mode", "fixed") == "fixed":
        try:
            v = v / (10 ** int(fe))
        except ValueError:
            pass
    places = None
    # table-format=2.2: two integer digits, two decimals ("+1.3", "2.2(2)", "3.1e2" also occur)
    tf = re.match(r"\s*[-+]?\s*(\d*)(?:\.(\d+))?", opts.get("table-format", "")) if "table-format" in opts else None
    if "round-precision" in opts and opts.get("round-mode", "places") == "places":
        try:
            places = int(opts["round-precision"])
        except ValueError:
            places = None
    if places is None and tf is not None and ("table-auto-round" in opts or opts.get("round-mode") == "places"):
        places = int(tf.group(2) or 0)
    s = f"{v:.{places}f}" if places is not None else (f"{v:.10g}" if fe is not None else m.group(2))
    return (m.group(1).replace("−", "-") + s) if m.group(1) else s


def _sisetup(text: str) -> dict:
    out = {}
    for m in re.finditer(r"\\sisetup\s*\{", text):
        g, _ = read_group(text, m.end() - 1)
        out.update(_si_opts(g or ""))
    return out


def _has_data(inner: str) -> bool:
    """Does a nested tabular (text after \\begin{tabular}) hold at least two rows with two or more numbers?"""
    rows = [r for r in split_top(inner, "\\\\") if "&" in r]
    return sum(1 for r in rows if len(re.findall(r"(?<![\w.])\d+(?:\.\d+)?", r)) >= 2) >= 2


def _tabular_parts(s: str, tname: str, ta: int, tb: int, tc: int, macros: dict, si: dict | None = None) -> list[tuple]:
    """[(offset, grid, structure, part caption)] of one tabular env. A tabular whose cells hold tabulars
    ("(a) Cross-dataset" over one inner table, "(b) ..." over the next) gives its inner tabulars as the parts."""
    j = tb
    _, j = read_opt(s, j)                                   # \begin{tabular}[t]{lcc}
    spec = ""
    for _ in range(TABULAR_ARGS.get(tname, 1)):
        spec, j = read_group(s, j)
    body = s[j:tc]
    # a tabular inside a cell ("\multirow{3}{*}{\begin{tabular}{c}Perspective\\60° FoV\end{tabular}}") stacks a
    # label; only tabulars that hold data rows of their own make the outer one a layout of tables
    nested = [n for n in _envs(body, TABULAR_ENVS) if _has_data(body[n[2]:n[3]])]
    if not nested:
        si = {**(si or {}), **_sisetup(s[:ta])}
        grid = parse_tabular(body, macros, col_spec(expand(spec or "", macros)), si)
        return [(ta, grid, structure(grid), None)]
    outer = parse_tabular(re.sub(r"\\begin\{(" + "|".join(re.escape(n) for n in TABULAR_ENVS) + r")\}.*?\\end\{\1\}",
                                 " ", body, flags=re.S), macros)
    heads = [c.text for cs in outer["rows"] for c in cs if c.text and c.value is None]
    out = []
    for k, (nname, na, nb, nc, nz) in enumerate(nested):
        for off, grid, st, _ in _tabular_parts(body, nname, na, nb, nc, macros, si):
            out.append((j + off, grid, st, heads[k] if len(heads) == len(nested) else None))
    return out


# ---------------------------------------------------------------- document

SECTION_RE = re.compile(r"\\(part|chapter|section|subsection|subsubsection|paragraph)(\*?)\s*(?:\[[^\]]*\])?\s*\{")
LEVEL = {"part": 0, "chapter": 0, "section": 1, "subsection": 2, "subsubsection": 3, "paragraph": 4}
TABLE_FLOATS = {"table", "table*", "wraptable", "sidewaystable", "sidewaystable*", "SCtable", "floatingtable"}
FIG_FLOATS = {"figure", "figure*", "wrapfigure", "sidewaysfigure", "SCfigure", "subfigure"}
DISPLAY_MATH = {"equation": 1, "equation*": 0, "align": 2, "align*": 0, "gather": 2, "gather*": 0, "multline": 1,
                "multline*": 0, "eqnarray": 2, "eqnarray*": 0, "flalign": 2, "flalign*": 0, "displaymath": 0,
                "math": 0}


def _envs(s: str, names: set[str], start: int = 0, end: int | None = None):
    """(name, begin offset, content start, content end, env end) of each top-level env in `names`."""
    end = len(s) if end is None else end
    pat = re.compile(r"\\begin\{(" + "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True)) + r")\}")
    i = start
    while True:
        m = pat.search(s, i, end)
        if not m:
            return
        a, b = env_end(s, m.end(), m.group(1))
        yield m.group(1), m.start(), m.end(), a, b
        i = b


def _caption(s: str, macros: dict) -> list[tuple[str, int, int, str | None]]:
    """(caption text, offset of \\caption, offset after it, label) inside a float."""
    out = []
    for m in re.finditer(r"\\(captionof\s*\{(?:table|figure)\}|subcaptionbox|subcaption|caption)(?![A-Za-z])(\*?)", s):
        if m.group(2):
            continue
        _, j = read_opt(s, m.end())
        g, j = read_group(s, j)
        if g is None:
            continue
        lab = re.search(r"\\label\s*\{([^}]+)\}", g)
        out.append((clean(g, macros), m.start(), j, lab.group(1) if lab else None))
    labs = [(m.start(), m.group(1)) for m in re.finditer(r"\\label\s*\{([^}]+)\}", s)]
    fixed = []
    for k, (t, a, b, lab) in enumerate(out):
        if lab is None:
            nxt = out[k + 1][1] if k + 1 < len(out) else len(s)
            after = [l for o, l in labs if b <= o < nxt]
            before = [l for o, l in labs if (out[k - 1][2] if k else 0) <= o < a]
            lab = after[0] if after else (before[-1] if before else None)
        fixed.append((t, a, b, lab))
    return fixed


def _alpha(n: int) -> str:
    return chr(ord("A") + n - 1) if 1 <= n <= 26 else str(n)


def parse_source(root: str | Path) -> dict:
    root = Path(root)
    main = pick_main(root)
    if main is None:
        return {"latex_id": root.name, "error": "no main .tex"}
    src = flatten(root, main)
    s = src.text
    macros = collect_macros(s)
    b = s.find("\\begin{document}")
    global_si = _sisetup(s[:max(b, 0)])
    e = s.rfind("\\end{document}")
    body0, body1 = (b + len("\\begin{document}") if b >= 0 else 0), (e if e > b else len(s))
    bib = re.compile(r"\\bibliography\s*\{|\\begin\{thebibliography\}|\\printbibliography").search(s, body0, body1)
    app = re.compile(r"\\appendix\b|\\begin\{appendix\}|\\begin\{appendices\}").search(s, body0, body1)
    app_at = app.start() if app else None
    # supplementary material without \appendix: a section titled so, or an \input file named supp* / appendix*
    marks = [app_at] if app_at is not None else []
    sm = re.compile(r"\\(?:section|chapter)\*?\s*\{\s*(?:\\[A-Za-z]+\s*)*\{?\s*(?:Supplementary|Supplemental|Appendix|"
                    r"Appendices)", re.I).search(s, body0, body1)
    if sm:
        marks.append(sm.start())
    marks += [c.start for c in src.chunks if body0 < c.start < body1
              and re.search(r"(^|/)(supp|suppl|supplement\w*|appendix\w*|sm)[_.\-/]?", c.file, re.I)
              and c.file != str(main.name)]
    app_at = min(marks) if marks else None
    ref_end = bib.start() if bib else body1
    # text after the bibliography is kept (appendix often follows it) but marked as appendix
    if bib and (app_at is None or app_at > bib.start()):
        tail = s[bib.end():body1]
        if re.search(r"\\section", tail):
            app_at = bib.start()

    def in_app(off):
        return app_at is not None and off >= app_at

    def in_refs(off):
        return bib is not None and bib.start() <= off < (bib.end() if not s.startswith("\\begin{thebibliography}", bib.start())
                                                          else env_end(s, bib.end(), "thebibliography")[1])

    title = None
    tm = re.search(r"\\title\s*(?:\[[^\]]*\])?\s*\{", s)
    if tm:
        g, _ = read_group(s, tm.end() - 1)
        title = clean(g or "", macros)
    abstract = None
    am = re.search(r"\\begin\{abstract\}", s)
    if am:
        a2, _ = env_end(s, am.end(), "abstract")
        abstract = (am.end(), a2)
    else:
        am = re.search(r"\\abstract\s*\{", s)
        if am:
            g, j = read_group(s, am.end() - 1)
            abstract = (am.end(), j - 1)

    # ---- sections and their numbers
    secs, counters, app_counter = [], [0, 0, 0, 0, 0], 0
    for m in SECTION_RE.finditer(s, body0, body1):
        if in_refs(m.start()):
            continue
        g, j = read_group(s, m.end() - 1)
        lvl = LEVEL[m.group(1)]
        num = None
        if not m.group(2) and lvl >= 1:
            counters[lvl] += 1
            for k in range(lvl + 1, 5):
                counters[k] = 0
            if in_app(m.start()) and lvl == 1:
                if app_counter == 0:
                    counters[1] = 1
                app_counter += 1
            head = _alpha(counters[1]) if in_app(m.start()) else str(counters[1])
            num = ".".join([head] + [str(counters[k]) for k in range(2, lvl + 1)])
        lab = re.match(r"\s*\\label\s*\{([^}]+)\}", s[j:j + 200])
        secs.append({"level": lvl, "number": num, "title": clean(g or "", macros), "start": m.start(), "head_end": j,
                     "label": lab.group(1) if lab else None, "in_appendix": in_app(m.start())})
    for k, sec in enumerate(secs):
        nxt = next((x["start"] for x in secs[k + 1:]), body1)
        sec["end"] = min(nxt, ref_end) if sec["start"] < ref_end else nxt

    # ---- floats: tables and figures
    labels: dict[str, str] = {}
    tables, figures = [], []
    t_count, f_count, t_app_reset = 0, 0, False
    float_spans = []
    reset_at = [m.start() for m in re.finditer(r"\\setcounter\s*\{table\}\s*\{0\}", s)]
    for name, a, c0, c1, z in _envs(s, TABLE_FLOATS | FIG_FLOATS - {"subfigure"}, body0, body1):
        float_spans.append((a, z))
        inner = s[c0:c1]
        caps = _caption(inner, macros)
        is_table = name in TABLE_FLOATS or any(re.match(r"\\captionof\s*\{table\}", inner[x[1]:]) for x in caps)
        tabs = list(_envs(inner, TABULAR_ENVS))
        if name in FIG_FLOATS and not is_table:
            f_count += sum(1 for x in caps if not inner[x[1]:].startswith(("\\subcaption", "\\subcaptionbox")))
            for t, o, _, lab in caps:
                figures.append({"number": f_count, "caption": t, "label": lab, "in_appendix": in_app(a),
                                "src": src.where(c0 + o)})
                if lab:
                    labels[lab] = f"Figure {f_count}"
            continue
        if any(r < a for r in reset_at) and in_app(a) and not t_app_reset:
            t_count, t_app_reset = 0, True
        # a \caption inside a subtable environment (or \subcaption) is a sub-caption: "(a) ...", table "2a"
        sub_spans = [(sa, sz) for _, sa, _, _, sz in _envs(inner, {"subtable"})]

        def sub_of(o):
            return next((k for k, (sa, sz) in enumerate(sub_spans) if sa <= o < sz), None)
        is_sub = [inner[x[1]:].startswith(("\\subcaption", "\\subcaptionbox")) or sub_of(x[1]) is not None
                  for x in caps]
        main_caps = [x for x, sb in zip(caps, is_sub) if not sb]
        subs = [x for x, sb in zip(caps, is_sub) if sb]
        numbered = []
        for t, o, oe, lab in main_caps:
            t_count += 1
            num = (_alpha(t_count) if in_app(a) and t_app_reset else t_count)
            numbered.append((t, o, lab, num))
            if lab:
                labels[lab] = f"Table {num}"
        if not numbered:
            numbered = [(None, 0, None, None)]
        for k, (t, o, oe, lab) in enumerate(subs):
            if lab and numbered[0][3] is not None:
                labels[lab] = f"Table {numbered[0][3]}{chr(ord('a') + k)}"
        parts = []
        for tname, ta, tb, tc, tz in tabs:
            parts += _tabular_parts(inner, tname, ta, tb, tc, macros, global_si)
        tabs = parts
        for k, (ta, grid, st, part_caption) in enumerate(parts):
            # which caption names this tabular: the float caption nearest to it; a subtable adds its letter
            cap = min(numbered, key=lambda x: abs(x[1] - ta)) if len(numbered) > 1 else numbered[0]
            sk = sub_of(ta)
            sub_cap = None
            if sk is not None:
                inside = [x for x in subs if sub_of(x[1]) == sk]
                sub_cap = inside[0][0] if inside else None
            number = cap[3] if sk is None or cap[3] is None else f"{cap[3]}{chr(ord('a') + sk)}"
            sub_cap = sub_cap or part_caption
            tables.append({
                "table_id": f"tex-table-{len(tables) + 1}", "float": name, "number": number, "caption": cap[0],
                "sub_caption": sub_cap, "label": cap[2], "part": k, "n_parts": len(tabs), "in_appendix": in_app(a),
                "src": src.where(c0 + ta), "off": c0 + ta, "n_rows": len(grid["rows"]), "n_cols": grid["n_cols"],
                "header_rows": st["header_rows"], "label_cols": st["label_cols"],
                "label_header": st.get("label_header", ""), "groups": st["groups"], "cells": st["cells"],
                "grid": [[c.text for c in cs] for cs in grid["rows"]],
            })
        if not tabs:
            for t, o, lab, num in numbered:
                if t is not None:
                    tables.append({"table_id": f"tex-table-{len(tables) + 1}", "float": name, "number": num,
                                   "caption": t, "label": lab, "part": 0, "n_parts": 0, "in_appendix": in_app(a),
                                   "src": src.where(c0 + o), "off": c0 + o, "n_rows": 0, "n_cols": 0, "header_rows": 0,
                                   "label_cols": [], "label_header": "", "groups": [], "cells": [], "grid": [],
                                   "note": "no tabular (image or tikz table)"})

    # ---- display equations
    equations, e_count = [], 0
    for name, a, c0, c1, z in _envs(s, set(DISPLAY_MATH), body0, body1):
        inner = s[c0:c1]
        if DISPLAY_MATH[name] == 1:
            n = 0 if re.search(r"\\(nonumber|notag)\b", inner) else 1
        elif DISPLAY_MATH[name] == 2:
            lines = split_top(inner, "\\\\")
            n = sum(1 for ln in lines if ln.strip() and not re.search(r"\\(nonumber|notag)\b", ln))
        else:
            n = 0
        nums = list(range(e_count + 1, e_count + n + 1))
        e_count += n
        for lab in re.findall(r"\\label\s*\{([^}]+)\}", inner):
            if nums:
                labels[lab] = f"({nums[0]})"
        equations.append({"env": name, "numbers": nums, "tex": inner.strip()[:2000],
                          "labels": re.findall(r"\\label\s*\{([^}]+)\}", inner), "in_appendix": in_app(a),
                          "src": src.where(c0)})
        float_spans.append((a, z))
    for m in re.finditer(r"\\\[(.+?)\\\]|\$\$(.+?)\$\$", s[body0:body1], re.S):
        equations.append({"env": "\\[", "numbers": [], "tex": (m.group(1) or m.group(2)).strip()[:2000],
                          "labels": [], "in_appendix": in_app(body0 + m.start()), "src": src.where(body0 + m.start())})
        float_spans.append((body0 + m.start(), body0 + m.end()))
    for sec in secs:
        if sec["label"] and sec["number"]:
            labels[sec["label"]] = sec["number"]

    # ---- sentences
    float_spans.sort()

    def text_of(a, z):
        """Section text without floats and display math; returns [(plain text, flat offset)] paragraphs."""
        pieces, pos = [], a
        for fa, fz in float_spans:
            if fz <= a or fa >= z:
                continue
            if fa > pos:
                pieces.append((pos, fa))
            pos = max(pos, fz)
        if pos < z:
            pieces.append((pos, z))
        paras = []
        for pa, pz in pieces:
            chunk = s[pa:pz]
            for pm in re.finditer(r"(?:[^\n]|\n(?!\s*\n))+", chunk):
                raw = pm.group(0)
                if not raw.strip():
                    continue
                paras.append((raw, pa + pm.start()))
        return paras

    def resolve_refs(t: str) -> str:
        t = re.sub(r"\\(?:eqref)\s*\{([^}]+)\}", lambda m: labels.get(m.group(1).strip(), "(?)"), t)
        t = re.sub(r"\\(?:ref|autoref|cref|Cref|nameref|subref)\*?\s*\{([^}]+)\}",
                   lambda m: ", ".join(labels.get(x.strip(), "?") .replace("Table ", "").replace("Figure ", "")
                                       if m.group(0)[1:4] == "ref" else labels.get(x.strip(), "?")
                                       for x in m.group(1).split(",")), t)
        return t

    sentences = []
    blocks = []
    if abstract:
        blocks.append(("abstract", None, abstract[0], abstract[1], False))
    for k, sec in enumerate(secs):
        if sec["start"] >= ref_end and not sec["in_appendix"]:
            continue
        blocks.append((sec["title"], sec["number"], sec["head_end"], sec["end"], sec["in_appendix"]))
    para = 0
    for title_, num, a, z, app_ in blocks:
        for raw, off in text_of(a, z):
            if re.match(r"\s*\\(begin|end)\{(abstract|itemize|enumerate)\}\s*$", raw):
                continue
            t = clean(resolve_refs(raw), macros)
            if not t or len(t) < 3:
                continue
            para += 1
            for k, sent in enumerate(split_sentences(t)):
                sentences.append({"section": title_, "section_number": num, "text": sent, "in_appendix": app_,
                                  "para": para, "index": k, "off": off, "src": src.where(off)})

    return {"latex_id": root.name, "main": str(main.relative_to(root)).replace("\\", "/"),
            "missing_inputs": sorted(set(src.missing_inputs)), "title": title, "n_macros": len(macros),
            "appendix_at": src.where(app_at) if app_at is not None else None,
            "body_start": body0, "appendix_off": app_at,
            "sections": [{k: v for k, v in x.items() if k not in ("start", "end", "head_end")}
                         | {"src": src.where(x["start"]), "off": x["start"]} for x in secs],
            "tables": tables, "figures": figures, "equations": equations, "sentences": sentences, "labels": labels}


ABBR = re.compile(r"(?:\b(?:e\.g|i\.e|et al|etc|vs|Fig|Figs|Tab|Tabs|Eq|Eqs|Sec|Secs|Ref|No|cf|resp|approx|Dr|Mr|"
                  r"Mrs|Prof|Inc|Ltd|Corp|Jr|St|w\.r\.t|a\.k\.a|viz|al)\.)$")


def split_sentences(t: str) -> list[str]:
    out, cur = [], 0
    for m in re.finditer(r"[.!?](?=\s+[A-Z(\[])", t):
        left = t[cur:m.end()]
        if ABBR.search(left) or re.search(r"\b[A-Z]\.$", left) or re.search(r"\d\.$", left):
            continue
        out.append(left.strip())
        cur = m.end()
    if t[cur:].strip():
        out.append(t[cur:].strip())
    return [x for x in out if x]
