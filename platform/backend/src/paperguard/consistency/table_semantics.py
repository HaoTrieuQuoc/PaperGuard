"""Table semantics: what each column and row of a parsed table stands for (Phase 2 of pg-consistency-2.0).

    record = annotate(table, vocab)          # tables.Table -> schema.TableRecord

tables.py already gives the structure (cells with row, column, row label, column header path top -> bottom, row-group
labels). This layer gives every column and row a role, with the evidence for it:

  columns  evaluation_dataset | metric | aggregate_metric | training_configuration | model | condition | unknown
  rows     training_configuration | model | experiment_condition | baseline | unknown

Evidence, strongest first: the caption (legends "• : method w/ our X", definitions "mAP is the mean AP across
datasets", abbreviations "certified accuracy (UCert)"), the header text against the dataset / metric vocabularies,
the header hierarchy (a parent header naming a dataset or a metric), and the neighbouring headers (several dataset
columns next to "mAP"; one sub-header repeated under several datasets is a metric). Nothing is filled in without a
source: an ambiguous column stays "unknown" / "unresolved" and gets a review flag.
No learned model, no paper-specific rule.
"""
from __future__ import annotations

import re
from collections import Counter

from . import vocab as V
from .schema import CellRecord, ColumnInfo, Field, RowInfo, Source, TableRecord

# Phase 4 switches (ablation)
REFINE = True      # row roles: a published method (citation / venue) or "Method + modifier" is not a configuration
IDENTITY = True    # experiment identity of rows: variant descriptors, additive "+ X" rows, dataset blocks
VENUE_RE = re.compile(r"\[\d[\d,\s–-]*\]|\((?:[A-Z][\w’']*\s*’?\d{2}|\d{4})\)")
CITE = re.compile(r"\s*\[(?:CITE\]|[\d,\s–-]*\]?)|\s*\((?:[A-Z][\w’']*\s*’?\d{2}|\d{4})\)")   # "[19]", "[CITE]" (LaTeX), "(ICCV’23)"
ARROWS = re.compile(r"[↑↓⇑⇓]")
UNIT_IN = re.compile(r"\s*[\(\[]\s*(%|ms|s|m|mm|cm|dB|G|M|K|GB|MB)\s*[\)\]]\s*")
MARKERS = "◦•∗*†‡§¶#⋆✓✗○●▲△□■♣♠♦♥"
MARKER_RE = re.compile(rf"^[\s{re.escape(MARKERS)}]+|[\s{re.escape(MARKERS)}]+$")
# "L+C+O+D", "C,L,O365", "L & C": short capitalised parts joined by + , &
CONFIG_RE = re.compile(r"^[A-Z][A-Za-z0-9]{0,6}(?:\s*[+,&]\s*[A-Z][A-Za-z0-9]{0,6})+$")
# removals only ("w/o X", "- X"): "+ X" / "w/ X" rows are often a method added to a base ("+ Detic"), not a config
ABLATION_RE = re.compile(r"^(?:w/o|without|no|remove|removing|[-−–])\s*[A-Za-z]", re.I)
BASELINE_RE = re.compile(r"^(?:baselines?|vanilla|plain|naive|default|reference)\b", re.I)
AGG_WORD = re.compile(r"^(?:mean|avg\.?|average|overall|all|total|macro|micro)\b", re.I)
SETTING_RE = re.compile(r"^(?:[\w-]*\s*[=<>≤≥]\s*[\d.]+|\d+[- ]?(?:shot|way|step|bit|layer|block|epoch|run)s?|"
                        r"\d+(?:\.\d+)?\s*%?)$", re.I)
TRAIN_WORDS = re.compile(r"\b(?:train(?:ing|ed)?|pre-?train(?:ing|ed)?|fine-?tun(?:e|ing|ed)|joint(?:ly)?)\b", re.I)
EVAL_SECTION = re.compile(r"\b(?:eval(?:uat\w*)?|test(?:ed|ing)?|performance|results?|transfer)\s+(?:on|across)\b", re.I)

# "◦ : method w/o our Plain-DNet", "Single: single-dataset training"
LEGEND_RE = re.compile(rf"(?:^|(?<=[.;,]\s)|(?<=\s))(?P<key>[{re.escape(MARKERS)}]|[A-Z][\w+-]{{0,14}})\s*:\s*"
                       r"(?P<def>[^.;:,]{3,90})")
# "mAP is the mean AP across datasets", "“Mean” is the averaged mIoU score from all folds"
AGG_DEF = re.compile(r"[“\"']?(?P<agg>[\w@-]+)[”\"']?\s+(?:is|denotes|means|represents|indicates|stands\s+for)\s+the\s+"
                     r"(?P<how>mean|average|averaged|avg\.?)\s+(?P<metric>[\w@.-]+?)(?:\s+scores?)?\s+"
                     r"(?:across|over|from|of)\s+(?:all\s+|the\s+)?(?P<over>[\w-]+)", re.I)
WITH_OUR = re.compile(r"\b(?:w/|with)\s+(?:our\s+|the\s+proposed\s+)?(?P<name>[A-Z][^,;.]{1,40})$")
WITHOUT_OUR = re.compile(r"\b(?:w/o|without)\s+(?:our\s+|the\s+proposed\s+)?(?P<name>[A-Z][^,;.]{1,40})$")
OUR_NAME = re.compile(r"\b(?:we\s+\w+\s+)?our\s+(?P<name>[A-Z][\w^+-]*(?:\s?-\s?[A-Za-z^]+|\s[A-Z]\b|\s[A-Z][a-z]{0,2}\b)*)")


def _join_split(name: str) -> str:
    """'Plain- D N et' -> 'Plain-DNet': letters the PDF set apart (super/subscripts) joined back."""
    s = re.sub(r"\s*-\s*", "-", name.strip())
    parts = s.split()
    out = []
    for p in parts:
        if out and (len(p) <= 2 or len(out[-1].split("-")[-1]) <= 1):
            out[-1] += p
        else:
            out.append(p)
    return " ".join(out).strip(" -")


def clean_header(h: str) -> tuple[str, str]:
    """('COCO [19]' -> 'COCO', ''), ('UCert [%]' -> 'UCert', '%'), ('PSNR ↑' -> 'PSNR', '')."""
    unit = ""
    m = UNIT_IN.search(h or "")
    if m:
        unit = m.group(1)
        h = UNIT_IN.sub(" ", h)
    h = ARROWS.sub(" ", CITE.sub(" ", h or ""))
    return re.sub(r"\s+", " ", h).strip(" :,"), unit


def _dataset(text: str, vocab) -> str | None:
    """The dataset a header names, when the whole header is a dataset name (or a dataset name + a version)."""
    t = text.strip()
    if not t or len(t) > 40:
        return None
    k = V.norm(t)
    known = getattr(vocab, "datasets", None) or V.DATASET_KEYS
    if k in known:
        return known[k]
    if hasattr(vocab, "dataset_mentions"):
        ms = vocab.dataset_mentions(t)
        if len(ms) == 1 and ms[0][1] - ms[0][0] >= 0.7 * len(t):
            return ms[0][3]
    return None


COST_RE = re.compile(r"^#?\s*(?:params?|parameters?|flops?|gflops|macs?|gmacs|latency|runtime|run\s*time|time|"
                     r"inference\s+time|throughput|fps|memory|mem\.?|gpu\s*(?:hours?|memory|mem\.?)?|size|model\s+size|"
                     r"nfe|speed)\b", re.I)
# "AP ped.", "AP 50 b", "mIoU (val)": a metric word first, then a qualifier
METRIC_LEAD = re.compile(r"^(?:AP|mAP|AR|IoU|mIoU|F1|Acc\.?|PSNR|SSIM|LPIPS|FID|BLEU|CIDEr|METEOR|ROUGE(?:-L)?|R@\d+|"
                         r"Top-?[15])\b")


def _metric(text: str, vocab, whole: bool = True) -> tuple[str, str] | None:
    """(key, surface) when the header is a metric ("Top1-Error", "mIoU", "Val AP"); whole=False: names one anywhere."""
    t = text.strip()
    if not t or (whole and len(t) > 30):
        return None
    found = vocab.metric_mentions(t) if hasattr(vocab, "metric_mentions") else [
        (a, b, k, s) for a, b, k, s in V.metric_mentions(t, header=True)]
    if not found:
        found = list(V.metric_mentions(t, header=True))
    if found:
        a, b, k, s = max(found, key=lambda f: f[1] - f[0])
        if not whole or b - a >= 0.4 * len(t):
            return k, s
    return None


def _caption_facts(caption: str) -> dict:
    cap = re.sub(r"\s+", " ", caption or "")
    legend = {}
    for m in LEGEND_RE.finditer(cap):
        key, d = m.group("key").strip(), m.group("def").strip()
        if key.lower() in ("table", "tab", "note", "notes", "e.g", "i.e") or re.fullmatch(r"\d+", key):
            continue
        legend.setdefault(key, d)
    aggs = {}
    for m in AGG_DEF.finditer(cap):
        aggs[V.norm(m.group("agg"))] = {"metric": m.group("metric"), "how": m.group("how").lower(),
                                        "over": m.group("over"), "text": m.group(0)}
    abbr = {}
    for m in V.ACRONYM_DEF_RE.finditer(cap):
        long_words = m.group("long").split()
        short = m.group("short")
        # the long form: as many words before "(" as the short form has capitals, at least 2
        n = max(2, sum(1 for ch in short if ch.isupper()))
        abbr[short] = " ".join(long_words[-n - 2:]) if len(long_words) > n else " ".join(long_words)
    own = None
    m = OUR_NAME.search(cap)
    if m:
        own = _join_split(m.group("name"))
    metrics = {k for _, _, k, _ in V.metric_mentions(cap)}
    datasets = {d for d in V.DATASETS if re.search(r"(?<![\w-])" + re.escape(d) + r"(?![\w-])", cap)}
    return {"legend": legend, "aggregates": aggs, "abbr": abbr, "own": own, "metrics": metrics,
            "datasets": datasets, "text": cap}


def _src(kind, ref, text) -> Source:
    return Source(kind, ref, (text or "")[:160])


# --------------------------------------------------------------------------------------------- headers
def _span_parents(paths: dict[int, list[str]]) -> tuple[dict[int, list[str]], set[int]]:
    """A top header printed once over a block of columns ("MOT15" over "FairMOT TASR SATSR IOR ByteTrack ...") lands on
    one column only. When the columns split into equal blocks with the same sub-headers and each block holds exactly
    one top header, the top header is given to its whole block. Otherwise nothing is changed."""
    cols = sorted(paths)
    if len(cols) < 4:
        return paths, set()
    depth = Counter(len(paths[c]) for c in cols)
    if len(depth) < 2:
        return paths, set()
    deep = max(depth)
    tops = {c: paths[c][0] for c in cols if len(paths[c]) == deep}
    if len(set(tops.values())) < 2:
        return paths, set()
    if any(not paths[c] for c in cols):
        return paths, set()
    leaves = [paths[c][-1] for c in cols]
    for p in range(2, len(cols) // 2 + 1):
        if len(cols) % p:
            continue
        blocks = [cols[i:i + p] for i in range(0, len(cols), p)]
        if any([paths[c][-1] for c in b] != leaves[:p] for b in blocks):
            continue
        owner = []
        for b in blocks:
            t = [tops[c] for c in b if c in tops]
            if len(set(t)) != 1:
                break
            owner.append(t[0])
        else:
            out, changed = dict(paths), set()
            for b, top in zip(blocks, owner):
                for c in b:
                    if len(paths[c]) < deep:
                        out[c] = [top] + list(paths[c])
                        changed.add(c)
            return out, changed
    return paths, set()


# ------------------------------------------------------------------------------------------------ annotate
def annotate(table, vocab=None, document_id: str = "") -> TableRecord:
    from . import anchor as A
    # Header roles are read against the GENERIC dataset / metric vocabularies only. The paper's learned vocabulary
    # (extract.PaperVocab after learn_from_tables) is learned from these very headers, so it would confirm any
    # header as a metric ("CCM" heading a method column became a "metric"): circular evidence. `vocab` is accepted
    # for API stability and not used for roles.
    from .extract import PaperVocab
    vocab = PaperVocab()
    cap = _caption_facts(table.caption)
    tid = table.table_id
    rec = TableRecord(tid, document_id, table.page, table.label, table.caption, header_rows=table.header_rows,
                      footnotes=[f"{k}: {d}" for k, d in cap["legend"].items()],
                      provenance={"source": "tables.build_table", "bbox": table.bbox})

    # ---- columns
    raw = {}
    for c in table.cells:
        raw.setdefault(c.col, [h for h in (c.col_header or []) if h.strip()])
    paths, spanned = _span_parents(raw)
    info = {}
    for col, path in paths.items():
        clean = [clean_header(h) for h in path]
        leaf, unit = clean[-1] if clean else ("", "")
        info[col] = {"path": path, "clean": [c for c, _ in clean], "leaf": leaf,
                     "unit": unit or next((u for _, u in clean if u), ""),
                     "ds": _dataset(leaf, vocab), "metric": _metric(leaf, vocab),
                     "parent_ds": next((d for d in (_dataset(c, vocab) for c, _ in clean[:-1]) if d), None),
                     "parent_metric": next((m for m in (_metric(c, vocab) for c, _ in clean[:-1]) if m), None)}
    # a sub-header repeated under several different parent headers is a measure (metric) of each
    by_leaf = Counter()
    parents_of = {}
    for col, x in info.items():
        if len(x["clean"]) >= 2:
            parents_of.setdefault(V.norm(x["leaf"]), set()).add(V.norm(x["clean"][0]))
    for k, ps in parents_of.items():
        by_leaf[k] = len(ps)
    n_ds_cols = sum(1 for x in info.values() if x["ds"])
    cited = {col for col, x in info.items() if any(CITE.search(h) for h in x["path"][-1:])}
    # per-category result columns ("car truck bus pedestrian"): >= 3 lower-case class names, none a metric/dataset
    cat = {col for col, x in info.items() if re.fullmatch(r"[a-z][a-z .-]{1,22}", x["leaf"] or "")
           and not x["ds"] and not x["metric"] and not COST_RE.match(x["leaf"])}
    categories = cat if len(cat) >= 3 else set()

    for col in sorted(info):
        x = info[col]
        leaf, cid = x["leaf"], f"{tid}:c{col}"
        ci = ColumnInfo(cid, col, " / ".join(x["path"]), list(x["path"]))
        ci.unit = Field.of(x["unit"], "header", cid, x["path"][-1] if x["path"] else "") if x["unit"] \
            else Field.missing("not_reported")
        ci.aggregation = Field.missing("not_applicable")
        if col in spanned:
            ci.flags.append("parent_header_spanned")
        if len(x["path"]) >= 2:
            ci.flags.append("multi_level")
        agg_def = cap["aggregates"].get(V.norm(leaf))
        agg_m = re.fullmatch(r"m(?P<m>AP|IoU|Acc|F1|R|AR|ACC)(?P<rest>[@\d.]*)", leaf)
        others_ds = n_ds_cols - (1 if x["ds"] else 0)
        if not leaf:
            ci.role, ci.explanation = "unknown", "no header text"
            ci.dataset, ci.metric = Field.missing("unresolved", "no header"), Field.missing("unresolved", "no header")
            ci.flags.append("unknown_role")
        elif agg_def or ((agg_m or AGG_WORD.match(leaf)) and others_ds >= 2) or (AGG_WORD.match(leaf) and len(categories) >= 3):
            ci.role = "aggregate_metric"
            ci.dataset = Field.missing("not_applicable", "an aggregate over the dataset columns")
            if agg_def:
                ci.metric = Field.of(agg_def["metric"], "caption", tid, agg_def["text"], inherited=True,
                                     method="caption_aggregate_definition", confidence=0.95)
                ci.aggregation = Field.of(f"{agg_def['how']} over {agg_def['over']}", "caption", tid, agg_def["text"],
                                          inherited=True, method="caption_aggregate_definition", confidence=0.95)
                ci.confidence, ci.explanation = 0.95, f"caption defines it: “{agg_def['text']}”"
            else:
                ind = agg_m.group("m") + agg_m.group("rest") if agg_m else None
                pm = x["parent_metric"]
                if ind:
                    ci.metric = Field.of(ind, "header", cid, leaf, method="aggregate_prefix", confidence=0.6,
                                         explanation=f"“{leaf}” read as the mean {ind} of the dataset columns")
                elif pm:
                    ci.metric = Field.of(pm[1], "parent_header", cid, x["path"][0], inherited=True, confidence=0.8)
                else:
                    ci.metric = Field.missing("unresolved", "aggregate column, metric not stated")
                over = "dataset" if others_ds >= 2 else "category"
                ci.aggregation = Field.of(f"mean over the {over} columns", "sibling_columns", cid, leaf, inherited=True,
                                          method=f"aggregate_next_to_{over}s", confidence=0.6)
                ci.confidence = 0.6
                ci.explanation = (f"“{leaf}” next to {others_ds} dataset columns" if over == "dataset"
                                  else f"“{leaf}” next to {len(categories)} per-category columns")
                ci.flags.append("aggregate_inferred")
            ci.flags.append("aggregate_metric")
        elif x["ds"] and not x["metric"]:
            ci.role = "evaluation_dataset"
            ci.dataset = Field.of(x["ds"], "header", cid, x["path"][-1], method="dataset_vocabulary", confidence=0.9)
            ci.confidence, ci.explanation = 0.9, f"header names the dataset {x['ds']}"
        elif x["metric"]:
            ci.role = "metric"
            ci.metric = Field.of(x["metric"][1], "header", cid, x["path"][-1], method="metric_vocabulary",
                                 confidence=0.9)
            ci.confidence, ci.explanation = 0.9, f"header names the metric {x['metric'][1]}"
        elif CONFIG_RE.match(leaf):
            ci.role, ci.confidence = "training_configuration", 0.6
            ci.explanation = "header is a combination of short names (training configuration)"
        elif leaf in cap["abbr"] and _metric(cap["abbr"][leaf], vocab, whole=False):
            ci.role = "metric"
            ci.metric = Field.of(leaf, "header", cid, x["path"][-1], method="caption_abbreviation", confidence=0.85)
            ci.aliases.append(cap["abbr"][leaf])
            ci.confidence = 0.85
            ci.explanation = f"caption defines “{leaf}” as “{cap['abbr'][leaf]}”"
        elif METRIC_LEAD.match(leaf):
            ci.role, ci.confidence = "metric", 0.75
            m0 = METRIC_LEAD.match(leaf).group(0)
            ci.metric = Field.of(leaf, "header", cid, x["path"][-1], method="metric_then_qualifier", confidence=0.75,
                                 explanation=f"metric “{m0}” with the qualifier “{leaf[len(m0):].strip()}”")
            ci.explanation = f"header starts with the metric {m0}"
        elif COST_RE.match(leaf):
            ci.role, ci.confidence = "metric", 0.8
            ci.metric = Field.of(leaf, "header", cid, x["path"][-1], method="cost_measure", confidence=0.8)
            ci.explanation = "cost / efficiency measure (parameters, FLOPs, time, memory)"
            ci.flags.append("cost_metric")
        elif col in categories:
            ci.role, ci.confidence = "condition", 0.5
            ci.explanation = f"one of {len(categories)} per-category columns (lower-case class names)"
            ci.flags.append("per_category")
        elif by_leaf[V.norm(leaf)] >= 2 and (x["parent_ds"] or not ARROWS.search(x["path"][-1])):
            ci.role, ci.confidence = "metric", 0.7
            ci.metric = Field.of(leaf, "header", cid, x["path"][-1], method="repeats_under_parents", confidence=0.7)
            ci.explanation = f"“{leaf}” repeats under {by_leaf[V.norm(leaf)]} different parent headers"
        elif col in cited and n_ds_cols >= 2:
            ci.role, ci.confidence = "evaluation_dataset", 0.6
            ci.dataset = Field.of(leaf, "sibling_columns", cid, x["path"][-1], inherited=False,
                                  method="cited_header_among_datasets", confidence=0.6,
                                  explanation=f"cited header next to {n_ds_cols} known dataset columns")
            ci.explanation = "cited header among dataset columns"
            ci.flags.append("dataset_by_siblings")
        elif ARROWS.search(x["path"][-1] if x["path"] else ""):
            ci.role, ci.confidence = "metric", 0.7
            ci.metric = Field.of(leaf, "header", cid, x["path"][-1], method="direction_arrow", confidence=0.7)
            ci.explanation = "header carries a better-direction arrow (↑/↓): a measure"
        else:
            ci.role, ci.confidence, ci.explanation = "unknown", 0.0, f"“{leaf}” is not a known dataset or metric"
            ci.flags.append("unknown_role")
        if leaf in cap["abbr"] and cap["abbr"][leaf] not in ci.aliases:
            ci.aliases.append(cap["abbr"][leaf])
        rec.columns.append(ci)

    # ---- fill the second slot of each column (dataset of a metric column, metric of a dataset column)
    agg_cols = [c for c in rec.columns if c.role == "aggregate_metric" and c.metric.known]
    for ci in rec.columns:
        x = info[ci.col]
        if ci.role == "metric":
            if x["parent_ds"]:
                ci.dataset = Field.of(x["parent_ds"], "parent_header", ci.column_id, x["path"][0], inherited=True,
                                      method="parent_header", confidence=0.85 if ci.col not in spanned else 0.7)
            elif len(cap["datasets"]) == 1:
                d = next(iter(cap["datasets"]))
                ci.dataset = Field.of(d, "caption", tid, table.caption, inherited=True, method="caption_single_dataset",
                                      confidence=0.7)
            elif cap["datasets"]:
                ci.dataset = Field.missing("unresolved", "caption names several datasets", sorted(cap["datasets"]))
            else:
                ci.dataset = Field.missing("not_reported")
        elif ci.role == "evaluation_dataset":
            if x["parent_metric"]:
                ci.metric = Field.of(x["parent_metric"][1], "parent_header", ci.column_id, x["path"][0], inherited=True,
                                     method="parent_header", confidence=0.85)
            elif len({c.metric.value for c in agg_cols}) == 1:
                a = agg_cols[0]
                ci.metric = Field(a.metric.value, "inherited",
                                  a.metric.source if a.metric.source.kind == "caption" else
                                  Source("sibling_columns", a.column_id, a.original_header),
                                  "from_aggregate_column", min(0.9, a.metric.confidence),
                                  f"the aggregate column “{a.original_header}” is the mean {a.metric.value} of the "
                                  "dataset columns")
            elif len(cap["metrics"]) == 1:
                k = next(iter(cap["metrics"]))
                ci.metric = Field.of(k, "caption", tid, table.caption, inherited=True, method="caption_single_metric",
                                     confidence=0.7)
            elif cap["metrics"]:
                ci.metric = Field.missing("unresolved", "caption names several metrics", sorted(cap["metrics"]))
                ci.flags.append("ambiguous_metric")
            else:
                ci.metric = Field.missing("unresolved", "no metric stated for this dataset column")
                ci.flags.append("ambiguous_metric")
        elif ci.role in ("training_configuration", "model", "condition"):
            ci.dataset = Field.missing("not_reported")
            ci.metric = Field.missing("unresolved", "column is not a measure")
        if ci.confidence < 0.7 and "low_confidence" not in ci.flags:
            ci.flags.append("low_confidence")

    # transposed tables (methods as columns): only when no column reads as a dataset / metric
    measured = sum(1 for c in rec.columns if c.role in ("evaluation_dataset", "metric", "aggregate_metric"))
    transposed = A._transposed(table) and measured * 2 < max(1, len(rec.columns))
    if transposed:
        for ci in rec.columns:
            if ci.role == "unknown" and info[ci.col]["leaf"]:
                ci.role, ci.confidence = "model", 0.6
                ci.explanation = "table lists methods as columns (label column headed Dataset/Task)"
                ci.flags = [f for f in ci.flags if f != "unknown_role"] + ["transposed"]

    # ---- rows
    labels = A._row_labels(table)
    own_cap = cap["own"]
    legend = cap["legend"]
    markers = {}
    for c in table.cells:
        for _, txt in (c.label_parts or []):
            t = (txt or "").strip()
            if t and all(ch in MARKERS or ch.isspace() for ch in t):
                markers.setdefault(c.row, t.strip())
    row_groups = {}
    for c in table.cells:
        row_groups.setdefault(c.row, list(c.groups or []))
    names = {r: MARKER_RE.sub("", CITE.sub(" ", lb or "")).strip() for r, lb in labels.items()}
    is_cfg = {r: bool(CONFIG_RE.match(n)) for r, n in names.items()}
    method_plus = {}                       # row -> (method, modifier): "SCCAN + AENet", "OpenKD +T"
    if REFINE:
        published = {r for r, lb in labels.items() if VENUE_RE.search(lb or "")}
        # method names of other rows: method-shaped (not "L", not a plain word) or published
        plain = {n for r, n in names.items() if not is_cfg[r] and n and len(n) >= 3
                 and (A._name_regex(n) is not None or r in published)}
        for r, n in names.items():
            if not is_cfg[r]:
                continue
            parts = [x.strip() for x in re.split(r"\s*[+,&]\s*", n) if x.strip()]
            head, rest = parts[0], parts[1:]
            method_like = len(head) >= 4 and re.search(r"[a-z]", head) and re.search(r"[A-Z]", head)
            if head in plain or (method_like and all(len(x) <= 3 for x in rest)):
                is_cfg[r] = False          # the method of another row, or a method with a short modifier
                method_plus[r] = (head, n[len(head):].strip())
        for r in published:
            is_cfg[r] = False              # "SCCAN (ICCV’23) [45]": a published method, not a training setting
    # the first configuration of a series ("L" above "L+C", "L+C+O"): a part of the other combinations
    combo_parts = {p.strip() for r, n in names.items() if is_cfg[r] for p in re.split(r"[+,&]", n)}
    if sum(is_cfg.values()) >= 2:
        for r, n in names.items():
            short = re.fullmatch(r"[A-Z0-9]{1,3}", n or "") if REFINE else re.fullmatch(r"[A-Z][A-Za-z0-9]{0,6}", n or "")
            if not is_cfg[r] and n in combo_parts and short and r not in method_plus:
                is_cfg[r] = True
    n_cfg = sum(is_cfg.values())
    # "Detic [41] L,C": a method followed by its training combination in one merged label
    split_cfg = {}
    for r, n in names.items():
        head, _, tail = (n or "").rpartition(" ")
        if head and not is_cfg[r] and CONFIG_RE.match(tail) and A._name_regex(A._name_of(head)[0]) is not None:
            split_cfg[r] = (head.strip(), tail)
    for r in sorted({c.row for c in table.cells}):
        lb = labels.get(r, "")
        name = names.get(r, "")
        rid = f"{tid}:r{r}"
        ri = RowInfo(rid, r, lb)
        ri.model_variant = Field.missing("not_reported")
        ri.training_configuration = Field.missing("not_applicable")
        ri.training_datasets = Field.missing("not_applicable")
        mk = markers.get(r)
        leg = legend.get(name) or legend.get(name.split()[0] if name else "")
        if transposed:
            ri.role, ri.confidence = "unknown", 0.5
            ri.model = Field.missing("not_applicable", "methods are columns in this table")
            ri.explanation = "transposed table: the row label is a dataset / setting"
            d = _dataset(name, vocab)
            ri.evaluation_dataset = Field.of(d, "row_label", rid, lb, method="dataset_vocabulary", confidence=0.9) \
                if d else Field.missing("not_reported")
        elif (leg and TRAIN_WORDS.search(leg)) or is_cfg.get(r, False) or (ABLATION_RE.match(name or "") and not A.OURS_ONLY.match(name)) \
                or (n_cfg >= 3 and n_cfg * 3 >= 2 * len(names) and re.fullmatch(r"[A-Z][a-z]{2,12}", name or "")):
            ri.role = "training_configuration"
            how = ("legend" if leg and TRAIN_WORDS.search(leg) else "combination" if is_cfg.get(r, False)
                   else "ablation" if ABLATION_RE.match(name or "") else "neighbouring_rows")
            conf = {"legend": 0.9, "combination": 0.85, "ablation": 0.8, "neighbouring_rows": 0.55}[how]
            if how == "combination" and not CONFIG_RE.match(name or ""):
                conf = 0.75                                       # "L": the first part of the series
            src = _src("legend", tid, f"{name}: {leg}") if how == "legend" else _src("row_label", rid, lb)
            ri.training_configuration = Field(name, "extracted", src, how, conf,
                                              f"defined in the caption as “{leg}”" if how == "legend" else "")
            ri.confidence = conf
            ri.explanation = {"legend": f"caption: “{name}: {leg}”", "combination": "parts joined by +",
                              "ablation": "w/o / w/ a component", "neighbouring_rows":
                              "single word among combination rows"}[how]
            if how == "neighbouring_rows":
                ri.flags.append("low_confidence")
            # the parts of a combination name datasets / components only when the paper says which: here they
            # stay unresolved, with the dataset columns whose name starts with the letter as candidates
            if how == "combination":
                ri.explanation = "parts joined by +" if CONFIG_RE.match(name) else "first part of the combination rows"
                parts = [p.strip() for p in re.split(r"[+,&]", name) if p.strip()]
                cands = []
                for p in parts:
                    full = [c.dataset.value for c in rec.columns if c.dataset.known
                            and str(c.dataset.value).upper().startswith(p.upper())]
                    cands.append({"part": p, "candidates": sorted(set(full))})
                ri.training_datasets = Field.missing("unresolved", "the parts of the combination are not defined",
                                                     cands)
            # the model of a configuration row: a legend marker ("• : method w/ our X"), else the caption's own
            # method when every row of the table is a configuration; never the row label itself
            mdef = legend.get(mk) if mk else None
            if mdef and WITH_OUR.search(mdef):
                nm = _join_split(WITH_OUR.search(mdef).group("name"))
                ri.model = Field.of(nm, "legend", tid, f"{mk} : {mdef}", inherited=True, method="caption_legend",
                                    confidence=0.9)
                ri.model_variant = Field.of(f"w/ {nm}", "legend", tid, f"{mk} : {mdef}", inherited=True,
                                            method="caption_legend", confidence=0.9)
            elif mdef and WITHOUT_OUR.search(mdef):
                nm = _join_split(WITHOUT_OUR.search(mdef).group("name"))
                ri.model = Field.missing("not_reported", f"legend: “{mk} : {mdef}” (a method without {nm})")
                ri.model_variant = Field.of(f"w/o {nm}", "legend", tid, f"{mk} : {mdef}", inherited=True,
                                            method="caption_legend", confidence=0.9)
                ri.flags.append("baseline_variant")
            elif own_cap and n_cfg * 3 >= 2 * len(names):
                ri.model = Field.of(own_cap, "caption", tid, table.caption, inherited=True, method="caption_own_method",
                                    confidence=0.6)
                ri.flags.append("model_from_caption")
            else:
                ri.model = Field.missing("unresolved", "configuration row; the model is not stated")
        elif r in method_plus:
            head, mod = method_plus[r]
            ri.role, ri.confidence = "model", 0.8
            ri.model = Field.of(head, "row_label", rid, lb, method="method_plus_modifier", confidence=0.8)
            ri.model_variant = Field.of(mod, "row_label", rid, lb, method="method_plus_modifier", confidence=0.8)
            ri.explanation = f"method “{head}” with the modifier “{mod}”"
        elif r in split_cfg:
            head, tail = split_cfg[r]
            ri.role, ri.confidence = "model", 0.8
            ri.model = Field.of(A._name_of(head)[0], "row_label", rid, lb, method="name_then_combination",
                                confidence=0.8)
            ri.training_configuration = Field.of(tail, "row_label", rid, lb, method="name_then_combination",
                                                 confidence=0.8)
            ri.training_datasets = Field.missing("unresolved", "the parts of the combination are not defined")
            ri.explanation = f"method “{head}” trained with “{tail}”"
        elif BASELINE_RE.match(name or ""):
            ri.role, ri.confidence = "baseline", 0.8
            ri.model = Field.missing("unresolved", "a baseline row")
            ri.explanation = "row labelled as a baseline"
        elif name and (A._name_regex(A._name_of(name)[0]) is not None or V.OURS_LABEL_RE.search(lb or "")):
            ri.role, ri.confidence = "model", 0.8
            ri.model = Field.of(A._name_of(name)[0], "row_label", rid, lb, method="name_shape", confidence=0.8)
            ri.explanation = "row label is a method name"
        elif name and SETTING_RE.match(name):
            ri.role, ri.confidence = "experiment_condition", 0.7
            ri.model = Field.missing("not_reported")
            ri.explanation = "row label is a setting value"
        else:
            ri.role, ri.confidence = "unknown", 0.0
            ri.model = Field.missing("unresolved", "row label is not a method, configuration or setting")
            ri.flags.append("unknown_role")
        if not transposed:
            gs = row_groups.get(r) or []
            d = next((x for x in (_dataset(g, vocab) for g in gs) if x), None)
            ri.evaluation_dataset = Field.of(d, "group_header", rid, " / ".join(gs), inherited=True,
                                             method="row_group_dataset", confidence=0.8) if d \
                else Field.missing("not_reported")
            rest = [g for g in gs if not _dataset(g, vocab)]
            ri.condition = Field.of(" / ".join(rest), "group_header", rid, " / ".join(gs), inherited=True,
                                    method="row_group", confidence=0.7) if rest else Field.missing("not_reported")
        else:
            ri.condition = Field.missing("not_reported")
        rec.rows.append(ri)

    if IDENTITY and not transposed:
        _row_identity(rec, table, labels, names, vocab)

    # ---- cells
    for c in table.cells:
        n = c.value
        # normalized_value: the value on the table's own scale; a scale change (fraction vs %) is decided by the
        # numerical checker (checker.scale_factor / anchor.num_agree), not here
        rec.cells.append(CellRecord(f"{tid}:r{c.row}c{c.col}", f"{tid}:r{c.row}", f"{tid}:c{c.col}", c.text, n.value,
                                    n.value, n.unit or "", table.page, list(c.bbox)))
    return rec


ADDITIVE_RE = re.compile(r"^\s*(?:\+|w/\s|with\s)\s*(?P<what>\S.*)$", re.I)


def _row_identity(rec, table, labels, names, vocab):
    """Experiment identity of each row: the method (base name) and what makes this row a variant of it.

    * label parts beyond the method part ("Deformable DETR | Swin-T | without Two-Stage"), a parenthesised part
      ("3D-LLM(full+sr)"), hyper-parameters after "|" ("FCFL| α =0.3, r =0.4") -> model_variant
    * an additive row ("+ B-TTDM" under "DDPM-IP") -> the method of the row above it + the addition
    * a dataset at the start of a block's first label ("MNIST FedFa| ...", "CIFAR-10 FedFa| ...", >= 2 such heads)
      -> evaluation dataset of the rows of that block (inherited, source = the head row)
    Every value keeps its source (the row label it comes from). Nothing is filled when the label does not say it."""
    from . import anchor as A
    by_row = {}
    for c in table.cells:
        by_row.setdefault(c.row, c)
    rows = sorted(rec.rows, key=lambda r: r.row)
    # dataset blocks
    # a block head: "<X> <method>| ..." where the same method opens other blocks with another X ("MNIST FedFa",
    # "CIFAR-10 FedFa", "Shakespeare FedFa"); at least one X must be a known dataset, the others then are datasets too
    cand = {}
    for ri in rows:
        n = names.get(ri.row) or ""
        first = n.split(" ", 1)
        if len(first) == 2 and re.match(r"[A-Za-z]", first[0]):
            rest = V.norm(A._name_of(first[1].split("|")[0])[0])
            cand.setdefault(rest, []).append((ri.row, first[0], first[1].strip()))
    heads = {}
    for rest, lst in cand.items():
        xs = {x for _, x, _ in lst}
        if rest and len(lst) >= 2 and len(xs) == len(lst) and any(_dataset(x, vocab) for x in xs):
            for r0, x, tail in lst:
                heads[r0] = (_dataset(x, vocab) or x, tail)
    cur = None
    for ri in rows:
        if len(heads) >= 2:
            if ri.row in heads:
                cur = (heads[ri.row][0], ri)
            if cur and not ri.evaluation_dataset.known:
                d, head_row = cur
                ri.evaluation_dataset = Field(d, "inherited", Source("row_label", head_row.row_id, head_row.label),
                                              "dataset_block_head", 0.75,
                                              f"block of rows that starts with “{head_row.label}”")
            if ri.row in heads and ri.role == "model":
                ri.model = Field.of(A._name_of(heads[ri.row][1].split("|")[0])[0].strip(), "row_label", ri.row_id,
                                    ri.label, method="after_dataset_prefix", confidence=0.75)
    prev_base = None
    for ri in rows:
        lb = labels.get(ri.row, "") or ""
        n = names.get(ri.row) or ""
        add = ADDITIVE_RE.match(n)
        if add and prev_base is not None and ri.role in ("model", "unknown"):
            pb, prow = prev_base
            ri.role = "model"
            ri.model = Field(pb, "inherited", Source("row_label", prow.row_id, prow.label), "additive_row", 0.75,
                             f"“{lb}” adds to the method of the row above (“{prow.label}”)")
            ri.model_variant = Field.of(n, "row_label", ri.row_id, lb, method="additive_row", confidence=0.75)
            continue
        if ri.role != "model" or not ri.model.known:
            continue
        desc = []
        if ri.model_variant.known:
            desc.append(str(ri.model_variant.value))
        c = by_row.get(ri.row)
        parts = [t.strip() for _, t in (c.label_parts if c else []) if t and t.strip()
                 and not all(ch in MARKERS or ch.isspace() for ch in t)]
        base = str(ri.model.value)
        if len(parts) >= 2:                    # "MAE [34] | IN1K": the method is the first label part
            b0 = A._name_of(CITE.sub(" ", parts[0]))[0].strip()
            if b0 and V.norm(base).startswith(V.norm(b0)) and V.norm(base) != V.norm(b0):
                base = b0
                ri.model = Field.of(b0, "row_label", ri.row_id, lb, method="first_label_part",
                                    confidence=ri.model.confidence)
        if "|" in base:
            base, hp = base.split("|", 1)
            desc.append(hp.strip())
            ri.model = Field.of(base.strip(), "row_label", ri.row_id, lb, method="before_hyperparameters",
                                confidence=ri.model.confidence)
        _, conds = A._name_of(CITE.sub(" ", parts[0] if parts else n))
        desc += [x for x in conds if x]
        desc += [CITE.sub(" ", p).strip() for p in parts[1:]]
        if ri.training_configuration.known:
            desc.append(str(ri.training_configuration.value))
        desc = [d for d in dict.fromkeys(d.strip() for d in desc) if d and V.norm(d) != V.norm(ri.model.value)]
        if desc and not (ri.model_variant.known and ri.model_variant.method == "caption_legend"):
            ri.model_variant = Field.of("; ".join(desc), "row_label", ri.row_id, lb, method="row_label_parts",
                                        confidence=0.8)
        if not add:
            prev_base = (str(ri.model.value), ri)


SYNONYMS = True   # Phase 5: equivalent wordings of experiment conditions (generic, not taken from any test case)
CONDITION_SYNONYMS = [
    (re.compile(r"\bone[- ]stage\b", re.I), "without two-stage"),
    (re.compile(r"\bsingle[- ]stage\b", re.I), "without two-stage"),
    (re.compile(r"\btwo[- ]stage\b", re.I), "with two-stage"),
    (re.compile(r"\bfrom scratch\b", re.I), "without pre-training w/o pretrain"),
    (re.compile(r"\b(?:pre-?trained|pre-?training)\b", re.I), "with pre-training w/ pretrain"),
    (re.compile(r"\bw/o\b", re.I), "without"),
    (re.compile(r"\bwithout\b", re.I), "w/o"),
    (re.compile(r"(?<!\w)w/(?!o)", re.I), "with"),
]


def expand_conditions(text: str) -> str:
    """The text plus the canonical wording of the conditions it states ("one-stage" -> "without two-stage"), so that
    descriptor words of a row label ("without Two-Stage") can be found in a sentence that words them differently."""
    if not SYNONYMS or not text:
        return text
    extra = [canon for rx, canon in CONDITION_SYNONYMS if rx.search(text)]
    return text + (" " + " ".join(extra) if extra else "")


def identity_tokens(ri) -> tuple[str, set]:
    """(normalised method name, descriptor words) of a row: what tells it apart from other rows of the same method."""
    from .anchor import _tokens
    if ri is None:
        return "", set()
    base = V.norm(str(ri.model.value)) if ri.model.known else ""
    words = set()
    for f in (ri.model_variant, ri.training_configuration, ri.condition):
        if f.known:
            words |= _tokens(str(f.value))
            words |= _tokens(re.sub(r"[+,;&|]", " ", str(f.value)))     # "IN1K+K710+MiT" also names its parts
    if not ri.model.known and ri.training_configuration.known:
        words |= _tokens(str(ri.training_configuration.value))
    return base, words - (_tokens(str(ri.model.value)) if ri.model.known else set())


def column_tokens(ci: ColumnInfo) -> set[str]:
    """Words naming a column through its semantics: its dataset, its metric, the long forms the caption gives."""
    from .anchor import _tokens
    out = set()
    for f in (ci.dataset, ci.metric):
        if f.known:
            out |= _tokens(str(f.value))
    for a in ci.aliases:
        out |= _tokens(a)
    return out
