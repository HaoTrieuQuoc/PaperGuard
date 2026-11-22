"""Phase 3 (pg-consistency-2.0): multi-observation claim frames and their table evidence.

    frames, f_text, f_cells, skipped = frame_claims(tables, sents, agree, vocab, pinned)

A sentence with several numbers usually states ONE claim whose numbers are related ("improved from 37.2% to 46.0%,
51.8%, and 51.9%", "65.00% on JD and 70.09% on DailyDialog", "79.6% and 63.4% on CUB and SUN, respectively").
anchor.py reads a sentence number by number and drops such lists (list_ambiguous / ambiguous_cell / from_to). Here:

1. build_frame(): the numbers of a sentence and the relation between them -> schema.ClaimFrame with one Observation
   per number. The pattern decides the mapping, never the position alone:
     single_result, from_to_comparison, performance_progression, ordered_list (values without names: unmapped),
     explicit_model_comparison ("x for A compared to y for B"), numerical_range (never aligned to cells),
     multi_dataset_result ("x on A and y on B", "x, y on A, B respectively"), aggregate_result, unknown.
   Each observation keeps its span; its context is shared (the sentence) or its own (the name bound to it).
2. align_frame(): each observation -> one table cell, in stages: candidate tables (a named "Table N" restricts them),
   context compatibility (a dataset / metric the observation states must not conflict with the column), row + column
   identity, numerical validation, alignment record. An observation is aligned only when exactly one cell satisfies all
   its stated context. An ordered series (progression / ordered list) is aligned to consecutive rows of ONE
   semantically compatible column only when the whole series fits (all values equal, or all but one equal and that
   one is a typo-like near miss) and no other column / window fits.
3. The aligned observations are returned as text claims pinned to their cells, the same shape as anchor.py claims, so
   the existing checker (checker.check) does the numerical verification. Only observations anchor.py did not pin.

Context boundaries: the sentence; the previous sentence of the SAME block (paragraph) gives a metric or an evaluation
dataset only when the sentence states none (PREV_CONTEXT), never a model, a split or a training configuration.
Rules only, no learned model.
"""
from __future__ import annotations

import re
from collections import Counter

from . import vocab as V
from .numbers import find_numbers, is_year, near_miss
from .schema import Alignment, ClaimFrame, Field, Observation, Source

from .anchor import OURS_SENT  # noqa: E402

# switches (ablation)
ENABLED = True          # build frames and pin aligned observations
ORDERED = True          # align ordered series (progression / respectively lists) to table columns
PREV_CONTEXT = True     # metric / dataset from the previous sentence of the same paragraph
VARIANTS = True         # Phase 4: rows matched by experiment identity (method + variant descriptors), ties = ambiguous

OURS = "__ours__"
REF_BEFORE = re.compile(r"(?:Table|Tab\.|Fig\.|Figure|Eq\.|Section|Sec\.|§|Theorem|Lemma|\[)\s*$", re.I)
CITE = re.compile(r"\[(?:[\d,\s–-]+|CITE)\]")
NAME = r"[A-Za-z0-9][\w.+/-]*(?:[ -][A-Z0-9][\w.+/-]*){0,2}"
# patterns, applied on the sentence with the numbers replaced by placeholders "⟨k⟩"
RANGE_RE = re.compile(r"\b(?:rang\w*\s+(?:from\s+)?|between\s+)⟨(\d+)⟩\s*(?:%\s*)?(?:to|and|-|–)\s*⟨(\d+)⟩")
FROM_TO_RE = re.compile(r"\bfrom\s+(?:[\w%-]+\s+){0,3}?⟨(\d+)⟩[^⟨.;]{0,40}?\bto\s+⟨(\d+)⟩((?:\s*%?\s*,\s*⟨\d+⟩)*"
                        r"(?:\s*%?\s*,?\s*and\s+⟨\d+⟩)?)")
LIST_RE = re.compile(r"⟨(\d+)⟩((?:\s*%?\s*,\s*⟨\d+⟩)*\s*%?\s*,?\s*and\s+⟨\d+⟩)")
RESPECTIVELY = re.compile(r"\brespectively\b", re.I)
VS_RE = re.compile(r"⟨(\d+)⟩\s*%?\s*(?:vs\.?|versus|compared\s+(?:to|with))\s*⟨(\d+)⟩", re.I)
AGG_RE = re.compile(r"\b(?:average|mean|avg\.?|overall)\b", re.I)
TRAIN_CUE = re.compile(r"\btrain\w*\s+(?:only\s+)?(?:on|with)\s+(?:[\w-]+\s+){0,3}?(?:dataset,?\s+)?$", re.I)
# a name bound to one value: "65.00% on JD dataset", "2.46 for the CIFAR dataset", "(94.91% for CW-UAT"
AFTER_NAME = re.compile(r"^\s*%?\s*(?:[\w-]+\s+){0,3}?(?:for|on|in)\s+(?:the\s+)?(?P<name>" + NAME + r")")
AFTER_MEASURE = re.compile(r"^\s*%?\s*(?P<name>[A-Za-z][\w@.-]*)(?=\s*(?:[,;.)]|and\b|$))")
BEFORE_NAME = re.compile(r"(?P<name>" + NAME + r")\s*[(:]\s*$")


# ------------------------------------------------------------------------------------------------- numbers
def sentence_values(text: str):
    """(start, end, Number) of the result-like numbers: no years, no references, no digits inside names."""
    from .anchor import CITE_BRACKETS
    cites = [m.span() for m in CITE_BRACKETS.finditer(text)]
    out = []
    for s, e, n in find_numbers(text):
        if any(a <= s < b for a, b in cites) or (s > 0 and (text[s - 1].isalpha() or text[s - 1] in "-_")):
            continue
        if is_year(n) or REF_BEFORE.search(text[max(0, s - 12):s]):
            continue
        if n.decimals == 0 and not n.unit and n.value < 10:
            continue
        out.append((s, e, n))
    return out


def _mask(text: str, vals) -> str:
    """The sentence with every value replaced by ⟨k⟩ (k = index in vals), so patterns see the structure."""
    out, last = [], 0
    for k, (s, e, _) in enumerate(vals):
        out.append(text[last:s])
        out.append(f"⟨{k}⟩")
        last = e
    out.append(text[last:])
    return "".join(out)


def _list_indices(seg: str) -> list[int]:
    return [int(x) for x in re.findall(r"⟨(\d+)⟩", seg)]


# ------------------------------------------------------------------------------------------------- names
class Lexicon:
    """What a name in a sentence can be, from the paper's tables (row names, column datasets / metrics / headers,
    row-group labels) and the generic dataset / metric lists."""

    def __init__(self, rows, sem: dict, own: set | None = None):
        from .anchor import _name_regex, _tokens
        self.rows = rows
        self.own = own or set()
        self.sem_rows = [r for rec in sem.values() for r in rec.rows]
        self.base_rx = []
        if VARIANTS:
            seen = set()
            for r in self.sem_rows:
                if r.model.known and V.norm(str(r.model.value)) not in seen:
                    seen.add(V.norm(str(r.model.value)))
                    rx = _name_regex(str(r.model.value))
                    if rx is not None:
                        self.base_rx.append((rx, str(r.model.value)))
        self.datasets = {V.norm(d): d for d in V.DATASETS}
        self.headers = set()
        for rec in sem.values():
            for c in rec.columns:
                if c.dataset.known:
                    self.datasets[V.norm(str(c.dataset.value))] = str(c.dataset.value)
                for h in c.header_path:
                    self.headers |= _tokens(h)
            for r in rec.rows:
                if r.evaluation_dataset.known:
                    self.datasets[V.norm(str(r.evaluation_dataset.value))] = str(r.evaluation_dataset.value)
                if r.condition.known:
                    self.headers |= _tokens(str(r.condition.value))
        for r in rows:
            for x in r["cells"]:
                self.headers |= x["group"] | x["col"]

    def kind(self, name: str, text: str = "") -> str:
        from .anchor import _tokens
        n = name.strip(" .,")
        if not n:
            return "none"
        is_ds = V.norm(n) in self.datasets or \
            V.norm(re.sub(r"\s+(?:dataset|benchmark)s?$", "", n, flags=re.I)) in self.datasets
        if VARIANTS and is_ds:
            return "dataset"                               # "CIFAR-10" split off "CIFAR-10 FedFa" is not a method
        if any(r["rx"].fullmatch(n) or (r["rx"].search(n) and len(n) <= len(r["name"]) + 3) for r in self.rows
               if r["axis"] == "row"):
            return "model"
        if is_ds:
            return "dataset"
        if any(True for _ in V.metric_mentions(n, header=True)):
            return "metric"
        t = _tokens(n)
        if t and t <= self.headers:
            return "condition"
        return "unknown"


def _base_plus_variant(names, lex):
    """Several method names that are one experiment: "the integration of B-TTDM with DDPM-IP" = the row "+ B-TTDM"
    under DDPM-IP. Returns (base mention, other mentions) when one table row has the base as its method and every
    other mention among its variant words."""
    from .table_semantics import identity_tokens
    for base in names:
        others = [n for n in names if n != base]
        ot = set().union(*[_tok(o) for o in others]) if others else set()
        if not ot:
            continue
        for ri in lex.sem_rows:
            b, desc = identity_tokens(ri)
            if b == V.norm(base) and ot <= desc:
                return base, others
    return None


def _dataset_mentions(text: str, lex: Lexicon):
    out = []
    for key, disp in lex.datasets.items():
        if len(key) < 3:
            continue
        for m in re.finditer(r"(?<![\w-])" + r"[\s\-]?".join(re.escape(ch) for ch in disp.replace(" ", "")) +
                             r"(?![\w])", text, re.I):
            out.append((m.start(), m.end(), disp))
    out.sort()
    dedup, last = [], -1
    for s, e, d in out:
        if s >= last:
            dedup.append((s, e, d))
            last = e
    return dedup


def _context(text, vals, lex: Lexicon, sid: str) -> dict:
    """Shared context stated by the sentence. Training vs evaluation dataset by the cue before the name."""
    ctx = {}
    ds = _dataset_mentions(text, lex)
    first = vals[0][0] if vals else len(text)
    train = [d for d in ds if TRAIN_CUE.search(text[max(0, d[0] - 50):d[0]])]
    evals = [d for d in ds if d not in train]
    if train:
        ctx["training_datasets"] = Field.of(", ".join(dict.fromkeys(d[2] for d in train)), "sentence", sid,
                                            text[train[0][0]:train[-1][1]], method="train_cue", confidence=0.8)
    before = [d for d in evals if d[1] <= first + 2]
    if len({d[2] for d in evals}) == 1:
        d = evals[0]
        ctx["evaluation_dataset"] = Field.of(d[2], "sentence", sid, text[d[0]:d[1]], method="dataset_mention",
                                             confidence=0.9)
    elif len({d[2] for d in before}) == 1:
        d = before[-1]
        ctx["evaluation_dataset"] = Field.of(d[2], "sentence", sid, text[d[0]:d[1]], method="dataset_before_values",
                                             confidence=0.7)
    elif evals:
        ctx["evaluation_dataset"] = Field.missing("unresolved", "several datasets in the sentence",
                                                  sorted({d[2] for d in evals}))
    models = []
    for r in lex.rows:
        if r["axis"] != "row":
            continue
        for m in r["rx"].finditer(text):
            models.append((m.start(), m.end(), m.group(0)))
    if VARIANTS:
        # a dataset split off a label ("CIFAR-10" of "CIFAR-10 FedFa") is not a method mention
        models = [m for m in models if V.norm(m[2]) not in lex.datasets]
    # the method names of the semantic rows; a shorter name of a method already named ("GOEmbed" next to
    # "GOEmbedFusion") must not make the named method ambiguous
    named = [V.norm(m[2]) for m in models]
    for rx, _ in (getattr(lex, "base_rx", []) if not models else []):     # fallback: no method found by anchor
        for m in rx.finditer(text):
            if any(True for _ in V.metric_mentions(m.group(0), header=True)):
                continue                                   # "FID" heading a row of metrics is not a method
            nm = V.norm(m.group(0))
            if any(o != nm and (o.startswith(nm) or nm.startswith(o)) for o in named):
                continue
            models.append((m.start(), m.end(), m.group(0)))
    # "MFDG" inside "MFDG-EN": only the longer mention is a method mention
    models = sorted({m for m in models if not any(o[0] <= m[0] and m[1] <= o[1] and (o[1] - o[0]) > (m[1] - m[0])
                                                  for o in models)})
    # a metric word inside a method name ("MAE" in "ViC-MAE") is not a metric
    ms = [m for m in V.metric_mentions(text) if not any(a <= m[0] and m[1] <= b for a, b, _ in models)
          and not (m[0] > 0 and text[m[0] - 1] in "-_")]
    if not ms and VARIANTS:
        # header-style metric written as printed next to a number or after "an ... of": "47.3 AP", "an AP of 47.8"
        ms = [m for m in V.metric_mentions(text, header=True) if m[3][:1].isupper() and m[3] != m[3].lower()
              and not any(a <= m[0] and m[1] <= b for a, b, _ in models)
              and (re.search(r"\d\s*%?\s*$", text[max(0, m[0] - 8):m[0]]) or re.match(r"\s+of\b", text[m[1]:m[1] + 4]))]
    keys = {m[2] for m in ms}
    if len(keys) == 1:
        m = ms[0]
        ctx["metric"] = Field.of(m[3], "sentence", sid, m[3], method="metric_mention", confidence=0.9)
    elif keys:
        ctx["metric"] = Field.missing("unresolved", "several metrics in the sentence", sorted(keys))
    names = list(dict.fromkeys(n for _, _, n in models))
    if not names and OURS_SENT.search(text):
        m = OURS_SENT.search(text)
        ctx["model"] = Field.of(OURS, "sentence", sid, m.group(0), method="our_method", confidence=0.7,
                                explanation="“our method”: the row labelled Ours / the paper's own method")
    if len(names) == 1:
        s, e, n = models[0]
        ctx["model"] = Field.of(n, "sentence", sid, text[s:e], method="table_row_name", confidence=0.9)
    elif names:
        # the subject: the only method named before the first value, the others come after it ("MFDG-EN obtains
        # 65.00% ..., underperforming MFDG")
        before = list(dict.fromkeys(n for s, e, n in models if e <= first))
        combo = _base_plus_variant(names, lex) if VARIANTS else None
        if combo:
            base, others = combo
            s, e, n = next(m for m in models if m[2] == base)
            ctx["model"] = Field.of(base, "sentence", sid, text[s:e], method="base_plus_variant_mentions",
                                    confidence=0.75, explanation=f"“{' / '.join(others)}” is a variant of {base}")
            ctx["model_variant"] = Field.of(", ".join(others), "sentence", sid, ", ".join(others),
                                            method="base_plus_variant_mentions", confidence=0.75)
        elif len(before) == 1:
            s, e, n = next(m for m in models if m[2] == before[0])
            ctx["model"] = Field.of(n, "sentence", sid, text[s:e], method="subject_before_values", confidence=0.75,
                                    explanation="the only method named before the values")
        else:
            ctx["model"] = Field.missing("unresolved", "several table methods named", names)
    if VARIANTS and "model" in ctx and ctx["model"].known and "model_variant" not in ctx:
        # the words of the sentence that name ONE variant row of the method ("IN1K+K710+MiT", "B-TTDM")
        from .table_semantics import identity_tokens
        sw = _tok(text)
        hits = {}
        for ri in getattr(lex, "sem_rows", []):
            b, desc = identity_tokens(ri)
            if b and b == V.norm(str(ctx["model"].value)) and desc & sw:
                parts = [p.strip() for f in (ri.model_variant, ri.training_configuration) if f.known
                         for p in re.split(r"[;|]|\s\+\s|^\+\s*", str(f.value)) if p.strip()]
                said = [m.group(0) for p in parts for m in [re.search(r"(?<![\w-])" + re.escape(p) + r"(?![\w])",
                                                                       text, re.I)] if m]
                hits[ri.row_id] = said or sorted(desc & sw)
        if len(hits) == 1:
            words = next(iter(hits.values()))
            ctx["model_variant"] = Field.of(" ".join(words), "sentence", sid, " ".join(words),
                                            method="variant_words_in_sentence", confidence=0.7,
                                            explanation="words of the sentence that name one variant row")
    ctx["_models"] = models                                   # runtime only, removed by build_frame
    return ctx


# ------------------------------------------------------------------------------------------------- frames
def build_frame(sent, sid: str, document_id: str, lex: Lexicon, prev=None) -> ClaimFrame | None:
    text = sent.text
    vals = sentence_values(text)
    if not vals:
        return None
    masked = _mask(text, vals)
    ctx = _context(text, vals, lex, sid)
    models = ctx.pop("_models", [])
    if PREV_CONTEXT and prev is not None and getattr(prev, "block", None) == getattr(sent, "block", None):
        pctx = _context(prev.text, sentence_values(prev.text), lex, sid + ":prev")
        pctx.pop("_models", None)
        for k in ("metric", "evaluation_dataset"):
            if k not in ctx and k in pctx and pctx[k].known:
                f = pctx[k]
                ctx[k] = Field(f.value, "inherited", Source("previous_sentence", sid + ":prev", f.source.text),
                               "previous_sentence_same_paragraph", min(0.6, f.confidence),
                               "stated in the previous sentence of the same paragraph")
    frame = ClaimFrame(f"{document_id}:{sid}", document_id, sid, getattr(sent, "section_title", "") or "",
                       "unknown", text, ctx, [], {}, [])
    obs_ctx: dict[int, dict] = {k: {} for k in range(len(vals))}
    order: list[int] = []
    ctype = "unknown"

    m = RANGE_RE.search(masked)
    if m:
        ctype = "numerical_range"
        a, b = int(m.group(1)), int(m.group(2))
        frame.comparison = {"pattern": "range", "low": a, "high": b}
    if ctype == "unknown":
        m = FROM_TO_RE.search(masked)
        if m:
            start, to = int(m.group(1)), int(m.group(2))
            rest = _list_indices(m.group(3) or "")
            order = [start, to] + rest
            ctype = "performance_progression" if rest else "from_to_comparison"
            frame.comparison = {"pattern": "from_to" if not rest else "progression", "order": order}
    if ctype == "unknown" and len(vals) >= 2 and models:
        # "A achieves 45.2%, while B achieves 47.1%": each value after its own method, no other value in between
        subj = {}
        for k, (s, e, _) in enumerate(vals):
            prev_end = vals[k - 1][1] if k else 0
            near = [m for m in models if prev_end <= m[0] and m[1] <= s]
            if near:
                subj[k] = near[-1][2]
        if len(subj) == len(vals) and len(set(subj.values())) >= 2:
            ctype = "explicit_model_comparison"
            for k, nm in subj.items():
                obs_ctx[k]["model"] = Field.of(nm, "sentence", sid, nm, method="method_before_value", confidence=0.8)
            frame.comparison = {"pattern": "method_per_value"}
    if ctype in ("unknown", "explicit_model_comparison"):
        # a name bound to each value: "65.00% on JD and 70.09% on DailyDialog", "83.0 mIoU and 67.2 PQ"
        bound = {}
        for k, (s, e, _) in enumerate(vals):
            a = AFTER_NAME.match(text[e:e + 60])
            if a:
                nm = a.group("name")
                kd = lex.kind(nm, text)
                if kd != "unknown" and kd != "none":
                    bound[k] = (kd, nm.strip(" .,"), "after")
                    continue
            am = AFTER_MEASURE.match(text[e:e + 30])
            if am and lex.kind(am.group("name").strip(" .,")) in ("metric", "condition"):
                bound[k] = ("metric", am.group("name").strip(" .,"), "after")
                continue
            b = BEFORE_NAME.search(text[max(0, s - 40):s])
            if b and lex.kind(b.group("name")) in ("model", "dataset", "condition"):
                bound[k] = (lex.kind(b.group("name")), b.group("name").strip(), "before")
        fld_of = {"model": "model", "dataset": "evaluation_dataset", "metric": "metric", "condition": "condition"}
        if ctype == "explicit_model_comparison":
            for k, (kd, nm, how) in bound.items():          # add each value's own measure / dataset
                if fld_of[kd] not in obs_ctx[k]:
                    obs_ctx[k][fld_of[kd]] = Field.of(nm, "sentence", sid, nm, method=f"name_{how}_value",
                                                      confidence=0.85)
        elif len(bound) >= 2 and len(bound) == len(vals) and len({v[1] for v in bound.values()}) >= 2:
            kinds = {v[0] for v in bound.values()}
            ctype = "explicit_model_comparison" if kinds == {"model"} else "multi_dataset_result"
            for k, (kd, nm, how) in bound.items():
                obs_ctx[k][fld_of[kd]] = Field.of(nm, "sentence", sid, nm, method=f"name_{how}_value",
                                                  confidence=0.85)
            frame.comparison = {"pattern": "paired_names"}
            if VARIANTS:
                # "2.46 for CIFAR and 6.69 for FFHQ": the dataset found in the sentence is the second value's own
                # name, not the context of every value
                own_names = {V.norm(str(f.value)) for oc in obs_ctx.values() for f in oc.values() if f.known}
                d = frame.context.get("evaluation_dataset")
                if d is not None and d.known and V.norm(str(d.value)) in own_names:
                    del frame.context["evaluation_dataset"]
    if ctype == "unknown" and RESPECTIVELY.search(text):
        m = LIST_RE.search(masked)
        if m:
            idx = [int(m.group(1))] + _list_indices(m.group(2))
            # the names list: "A, B(,) and C" outside the values, same length, one kind
            rest = masked[:m.start()] + " " * (m.end() - m.start()) + masked[m.end():]
            lists = []
            for lm in re.finditer(r"(?P<l>" + NAME + r"(?:\s*,\s*" + NAME + r")*\s*,?\s*and\s+" + NAME + r")", rest):
                names = [x.strip(" .") for x in re.split(r"\s*,\s*(?:and\s+)?|\s+and\s+", lm.group("l")) if x.strip()]
                names = [re.sub(r"^(?:the|on|in|for)\s+", "", x) for x in names]
                kinds = [lex.kind(x) for x in names]
                kset = set(kinds)
                if len(names) == len(idx) and len(kset) == 1 and kinds[0] in ("dataset", "model", "metric",
                                                                                "condition"):
                    lists.append((names, kinds[0]))
                elif len(names) == len(idx) and "dataset" in kset and kset <= {"dataset", "unknown", "condition"} \
                        and kinds.count("dataset") >= len(names) - 1:
                    lists.append((names, "dataset"))           # "MNIST, CIFAR-10, and Shakespeare"
            if len(lists) == 1:
                names, kd = lists[0]
                ctype = "multi_dataset_result" if kd == "dataset" else "ordered_list"
                fld = {"model": "model", "dataset": "evaluation_dataset", "metric": "metric",
                       "condition": "condition"}[kd]
                for k, nm in zip(idx, names):
                    obs_ctx[k][fld] = Field.of(nm, "sentence", sid, nm, method="respectively_list", confidence=0.85)
                frame.comparison = {"pattern": "respectively", "order": idx, "names": names}
            else:
                ctype = "ordered_list"
                order = idx
                frame.comparison = {"pattern": "list_unmapped", "order": idx,
                                    "why": "no single names list of the same length"}
    if ctype == "unknown":
        m = VS_RE.search(masked)
        if m:
            ctype = "explicit_model_comparison"
            a, b = int(m.group(1)), int(m.group(2))
            frame.comparison = {"pattern": "vs", "order": [a, b]}
            pos = vals[a][0]
            names_before = list(dict.fromkeys(n for s0, e0, n in models if e0 <= pos))
            if len(names_before) == 2 and len(set(n for _, _, n in models)) == 2:
                for k, nm in zip((a, b), names_before):
                    obs_ctx[k]["model"] = Field.of(nm, "sentence", sid, nm, method="vs_mention_order",
                                                   confidence=0.7,
                                                   explanation="two methods named before “x vs y”, in that order")
                frame.comparison["mapped"] = "mention_order"
            # "(451.9 versus 606.9) on 16-Lines": a name after the pair applies to both values
            tail = re.match(r"^\s*%?\s*\)?\s*(?:on|for|in|at)\s+(?:the\s+)?(?P<name>" + NAME + r")",
                            text[vals[b][1]:vals[b][1] + 60])
            if VARIANTS and tail and lex.kind(tail.group("name")) in ("condition", "dataset", "metric"):
                kd = lex.kind(tail.group("name"))
                fld = {"condition": "condition", "dataset": "evaluation_dataset", "metric": "metric"}[kd]
                for k in (a, b):
                    obs_ctx[k].setdefault(fld, Field.of(tail.group("name").strip(), "sentence", sid,
                                                        tail.group("name").strip(), method="name_after_pair",
                                                        confidence=0.75))
    if ctype == "unknown" and len(vals) == 1:
        cue = AGG_RE.search(text[max(0, vals[0][0] - 60):vals[0][1] + 30])
        ctype = "aggregate_result" if cue else "single_result"
        if cue:
            frame.context["aggregation"] = Field.of(cue.group(0).lower(), "sentence", sid, cue.group(0),
                                                    method="aggregate_cue", confidence=0.8)
    if ctype == "unknown" and LIST_RE.search(masked):
        ctype = "ordered_list"
        m = LIST_RE.search(masked)
        order = [int(m.group(1))] + _list_indices(m.group(2))
        frame.comparison = {"pattern": "list_unmapped", "order": order}
    frame.claim_type = ctype
    frame._clauses = []
    for k, (s, e, n) in enumerate(vals):
        start = vals[k - 1][1] if k else 0
        frame._clauses.append(text[start:e])
    for k, (s, e, n) in enumerate(vals):
        oc = dict(obs_ctx[k])
        frame.observations.append(Observation(
            f"{frame.claim_id}:o{k}", n.value, n.value, n.unit or "", text[s:e], oc,
            {"document_id": document_id, "sentence_id": sid, "span": [s, e], "page": getattr(sent, "page", None),
             "block": getattr(sent, "block", None)},
            "own_name" if oc else ("ordered_series" if k in order else "shared_context")))
        frame.evidence_spans.append([s, e])
    frame._vals = vals                                        # runtime only (not serialised)
    return frame


# ------------------------------------------------------------------------------------------------- alignment
def _typo_like(a, b) -> bool:
    from .anchor import _one_digit_off
    return bool(near_miss(a, b, 1, 1)) or _one_digit_off(a, b)


def _ctx_of(frame, k) -> dict:
    c = dict(frame.context)
    c.update(frame.observations[k].context)
    return c


def _tok(v) -> set:
    from .anchor import _tokens
    return _tokens(re.sub(r"\s+(?:dataset|benchmark)s?$", "", str(v), flags=re.I))


def _cell_ok(x, r, ctx) -> tuple[bool, list, list]:
    """Is cell x (of row r) compatible with the observation context? (ok, matched fields, conflicting fields)"""
    from .anchor import _metric_keys
    matched, conflict = [], []
    ci, ri = x.get("sem_col"), x.get("sem_row")
    words = x["col"] | x["group"] | x.get("sem_tokens", set())
    m = ctx.get("model")
    if m is not None and m.known:
        if r.get("identity"):
            mv = str(m.value).strip()
            by_rx = any((ax == "ours") if m.value == OURS else rx.fullmatch(mv) for rx, ax in r.get("rxs", []))
            if not (by_rx or _identity_match(ri, mv, r.get("own") or set())):
                return False, matched, ["model"]
        elif m.value == OURS:
            if r.get("axis") != "ours":
                return False, matched, ["model"]
        elif not r["rx"].fullmatch(str(m.value).strip()):
            return False, matched, ["model"]
        matched.append("model")
    d = ctx.get("evaluation_dataset")
    if d is not None and d.known:
        dt = _tok(d.value)
        if dt and dt <= words:
            matched.append("evaluation_dataset")
        elif ci is not None and ci.dataset.known and V.norm(str(ci.dataset.value)) != V.norm(str(d.value)):
            return False, matched, ["evaluation_dataset"]
        elif ri is not None and ri.evaluation_dataset.known and \
                V.norm(str(ri.evaluation_dataset.value)) == V.norm(str(d.value)):
            matched.append("evaluation_dataset")               # the row's block / group is that dataset
        elif ri is not None and ri.evaluation_dataset.known and \
                V.norm(str(ri.evaluation_dataset.value)) != V.norm(str(d.value)):
            return False, matched, ["evaluation_dataset"]
        else:
            return False, matched, ["evaluation_dataset"]          # the dataset is stated: it must be found
    mt = ctx.get("metric")
    if mt is not None and mt.known:
        keys = _metric_keys(str(mt.value))
        hk = _metric_keys(" ".join(x["cell"].col_header or []))
        if ci is not None and ci.metric.known:
            hk |= _metric_keys(str(ci.metric.value))
        if (keys and keys & hk) or (_tok(mt.value) and _tok(mt.value) <= words):
            matched.append("metric")
        elif hk:
            return False, matched, ["metric"]
    cd = ctx.get("condition")
    if cd is not None and cd.known:
        if _tok(cd.value) and _tok(cd.value) <= words:
            matched.append("condition")
        else:
            return False, matched, ["condition"]
    ag = ctx.get("aggregation")
    if ci is not None and ci.role == "aggregate_metric" and not (ag is not None and ag.known):
        return False, matched, ["aggregation"]
    if ag is not None and ag.known and ci is not None and ci.role == "evaluation_dataset" \
            and not (d is not None and d.known):
        return False, matched, ["aggregation"]                  # "a mean AP of 41.7": not one dataset's column
    if ag is not None and ag.known and ci is not None and ci.role == "aggregate_metric":
        matched.append("aggregation")
    return True, matched, conflict


def _context_from_cells(frame, aligned):
    """After an alignment: the context the table gives. Shared fields (model, metric, evaluation dataset) go to the
    frame only when every aligned cell agrees; per-row fields (training configuration, variant) go to each observation.
    Every such field is `inherited` with the cell as its source; a field the sentence states is never overwritten."""
    def src(x, kind):
        c = x["cell"]
        return Source("table_cell", f"{x['sem_row'].row_id.rsplit(':r', 1)[0] if x.get('sem_row') else ''}:r{c.row}c{c.col}",
                      c.text)
    for fld, get in (("model", lambda x: x["sem_row"].model if x.get("sem_row") else None),
                     ("metric", lambda x: x["sem_col"].metric if x.get("sem_col") else None),
                     ("evaluation_dataset", lambda x: x["sem_col"].dataset if x.get("sem_col") else None)):
        if fld in frame.context and frame.context[fld].known:
            continue
        fs = [get(x) for _, x in aligned]
        if fs and all(f is not None and f.known for f in fs) and len({str(f.value) for f in fs}) == 1:
            f0 = fs[0]
            frame.context[fld] = Field(f0.value, "inherited", src(aligned[0][1], "table_cell"),
                                       "from_aligned_cells:" + (f0.method or ""), min(0.9, f0.confidence),
                                       f"every aligned cell has {fld} = {f0.value} "
                                       f"({f0.source.kind if f0.source else 'table'})")
    for k, x in aligned:
        ri = x.get("sem_row")
        ob = frame.observations[k]
        for fld in ("training_configuration", "model_variant"):
            f = getattr(ri, fld, None) if ri is not None else None
            if f is not None and f.known and fld not in ob.context:
                ob.context[fld] = Field(f.value, "inherited", src(x, "table_cell"), "from_aligned_cell",
                                        min(0.9, f.confidence), f"row “{ri.label}” of the aligned cell")


def table_entries(tables, sem, named_tables=None):
    """(pseudo-row, cell entry) for EVERY numeric cell of the tables, with the same fields as anchor.build_rows
    entries (column / group words, semantic column and row). Used for ordered series, which name no row."""
    from .anchor import _expand, _synonyms, _tokens
    from .table_semantics import column_tokens
    tabs = {t.table_id: t for t in tables}
    out = []
    for tid, rec in sem.items():
        t = tabs.get(tid)
        if t is None or (named_tables and t.number is not None and str(t.number) not in named_tables):
            continue
        cols = {c.col: c for c in rec.columns}
        rws = {r.row: r for r in rec.rows}
        for c in t.cells:
            ci, ri = cols.get(c.col), rws.get(c.row)
            hdr = [h for h in (c.col_header or []) if len(re.findall(r"[A-Za-z]", h)) >= 2] or list(c.col_header or [])
            x = {"cell": c, "col": _synonyms(_tokens(hdr[-1] if hdr else "")),
                 "group": _tokens(" ".join(hdr[:-1] + list(c.groups))), "caption": _tokens(t.caption),
                 "label": c.row_label, "sem_col": ci, "sem_row": ri,
                 "sem_tokens": column_tokens(ci) if ci else set()}
            name = (ri.training_configuration.value if ri and ri.training_configuration.known else None) or c.row_label
            out.append(({"table": t, "name": name, "rx": re.compile(r"$^"), "axis": "row", "role":
                         ri.role if ri else None}, x))
    return out


def _identity_match(ri, mention: str, own: set) -> bool:
    """Does the sentence's method mention name this row's experiment? The method (base name) of the row, a variant
    part of it ("B-TTDM" for "+ B-TTDM"), its configuration, or "our method" / the paper's own name for an Ours row."""
    from .table_semantics import identity_tokens
    if ri is None:
        return False
    base, desc = identity_tokens(ri)
    ours = bool(V.OURS_LABEL_RE.search(ri.label or "")) or (base and base in own)
    if mention == OURS:
        return ours
    mn = V.norm(mention)
    if base and mn == base:
        return True
    if mn in own and ours:
        return True
    if ri.training_configuration.known and mn == V.norm(str(ri.training_configuration.value)):
        return True
    t = _tok(mention)
    return bool(t) and len(mn) >= 3 and t <= desc


def _support(x, ctx, clause: set) -> int:
    """How much of what the sentence says names this cell's column: each stated field found among the column / group
    words, and a caption alias of the column ("certified average UAP accuracy" = UCert) said in the value's clause."""
    words = x["col"] | x["group"] | x.get("sem_tokens", set())
    sc = 0
    for f in ("evaluation_dataset", "metric", "condition"):
        v = ctx.get(f)
        if v is not None and v.known and _tok(v.value) and _tok(v.value) <= words:
            sc += 2
    ci = x.get("sem_col")
    if ci is not None and any(_tok(a) and _tok(a) <= clause for a in ci.aliases):
        sc += 3
    if VARIANTS and x.get("sem_row") is not None:
        from .table_semantics import identity_tokens
        _, desc = identity_tokens(x["sem_row"])
        sc += 2 * len(desc & ctx.get("_sentence_words", set()))
    if x["col"] and x["col"] <= clause:
        sc += 1
    return sc


def align_frame(frame, rows, sem, agree, named_tables=None, tables=()):
    """[(observation index, row, cell entry, Alignment, verdict)] with verdict "match" | "typo"."""
    out = []
    if frame.claim_type in ("numerical_range", "unknown"):
        return out
    vals = frame._vals
    pool = [(r, x) for r in rows if r["axis"] in ("row", "ours") for x in r["cells"]
            if not named_tables or r["table"].number is None or str(r["table"].number) in named_tables]
    # ---- ordered series to consecutive rows of one compatible column
    order = frame.comparison.get("order") or []
    stated = [f for f in ("evaluation_dataset", "metric") if f in frame.context and frame.context[f].known]
    if ORDERED and frame.claim_type in ("performance_progression", "ordered_list") and len(order) >= 3 \
            and frame.comparison.get("pattern") in ("progression", "list_unmapped") and stated:
        series = [vals[k][2] for k in order]
        fits = []
        by_col = {}
        for r, x in table_entries(tables, sem, named_tables):    # every cell: the series names no row
            by_col.setdefault((r["table"].table_id, x["cell"].col), {})[x["cell"].row] = (r, x)
        for key, cells in by_col.items():
            r0, x0 = next(iter(cells.values()))
            ok, _, _ = _cell_ok(x0, {"name": "", "rx": re.compile("$^")}, {k: v for k, v in frame.context.items()
                                                                            if k != "model"})
            if not ok:
                continue
            rws = sorted(cells)
            for i in range(len(rws) - len(series) + 1):
                win = [cells[rw] for rw in rws[i:i + len(series)]]
                if any(rws[i + j + 1] - rws[i + j] != 1 for j in range(len(series) - 1)):
                    continue                                   # rows must be consecutive in the table
                variants = {str(x["sem_row"].model_variant.value) if x.get("sem_row") else None for _, x in win}
                if len(variants) > 1:
                    continue                                   # the series stays inside one group of rows
                eq = [agree(n, x["cell"].value) for n, (_, x) in zip(series, win)]
                bad = [j for j, e in enumerate(eq) if not e]
                if not bad or (len(bad) == 1 and len(series) >= 3 and
                               _typo_like(series[bad[0]], win[bad[0]][1]["cell"].value)):
                    fits.append((key, win, bad))
        if len(fits) == 1:
            key, win, bad = fits[0]
            for j, (k, (r, x)) in enumerate(zip(order, win)):
                ri, ci = x.get("sem_row"), x.get("sem_col")
                matched = ["evaluation_dataset"] if "evaluation_dataset" in frame.context else []
                out.append((k, r, x, Alignment(
                    f"{frame.observations[k].observation_id}->cell", frame.observations[k].observation_id,
                    f"{r['table'].table_id}:r{x['cell'].row}c{x['cell'].col}", "text_to_table",
                    "ordered_series_to_column", matched, [], [], 0.8 if not bad else 0.6,
                    {"table_id": r["table"].table_id, "row": x["cell"].row, "col": x["cell"].col,
                     "series_position": j}), "typo" if j in bad else "match"))
            frame.comparison["aligned"] = "ordered_series"
            _context_from_cells(frame, [(k, x) for k, _, x, _, _ in out])
            return out
        frame.comparison["aligned"] = "none" if not fits else f"ambiguous:{len(fits)}_windows"
        return out
    # ---- one observation at a time: exactly one cell satisfies everything the observation states
    if VARIANTS:
        # the anchor's name regexes of each table row stay valid ("GOEmbed" names the "GOEmbedFusion" row there)
        rxs = {}
        for r in rows:
            if r["axis"] in ("row", "ours"):
                for x in r["cells"]:
                    rxs.setdefault((r["table"].table_id, x["cell"].row), []).append((r["rx"], r["axis"]))
        pool = [(dict(r, identity=True, own=getattr(frame, "_own", set()),
                      rxs=rxs.get((r["table"].table_id, x["cell"].row), [])), x)
                for r, x in table_entries(tables, sem, named_tables)]
    from .table_semantics import expand_conditions
    words = _tok(expand_conditions(frame.text))         # "one-stage" also says "without two-stage"
    for k, ob in enumerate(frame.observations):
        ctx = _ctx_of(frame, k)
        if frame.claim_type in ("from_to_comparison", "performance_progression") and k == (order[0] if order else -1):
            continue                                           # the starting value: the baseline row is not named
        # a value with no context of its own, in a sentence of several values: which value is meant is not stated
        # ("AM and AMT ... 82.5 and 82.8, respectively" with AM unknown). Such a value may only be SUPPORTED by an
        # equal cell, never paired as a contradiction; an unmapped list / comparison is not aligned at all.
        shared_only = len(frame._vals) > 1 and not ob.context
        if shared_only and frame.claim_type in ("ordered_list", "explicit_model_comparison", "multi_dataset_result",
                                                "numerical_range", "unknown"):
            continue
        m = ctx.get("model")
        if not (m is not None and m.known):
            continue                                           # no method: no row
        if not any(f is not None and f.known for f in (ctx.get("metric"), ctx.get("evaluation_dataset"),
                                                       ctx.get("condition"))) and \
                frame.claim_type not in ("multi_dataset_result", "explicit_model_comparison", "aggregate_result"):
            continue                                           # no column named
        n = vals[k][2]
        ctx = dict(ctx, _sentence_words=words)
        clause = _tok(frame._clauses[k]) if getattr(frame, "_clauses", None) else set()
        cands = []
        for r, x in pool:
            ok, matched, _ = _cell_ok(x, r, ctx)
            if ok and (x["cell"].value.decimals > 0) == (n.decimals > 0):
                cands.append((_support(x, ctx, clause), r, x, matched))
        cells = {}
        for sc, r, x, mt in cands:
            if id(x["cell"]) not in cells or sc > cells[id(x["cell"])][0]:
                cells[id(x["cell"])] = (sc, r, x, mt)
        if not cells:
            continue
        top = max(v[0] for v in cells.values())
        best = [v for v in cells.values() if v[0] == top]
        if len(best) != 1:
            frame.comparison.setdefault("ambiguous", []).append(ob.observation_id.split(":")[-1])
            continue
        _, r, x, matched = best[0]
        if agree(n, x["cell"].value):
            verdict = "match"
        elif _typo_like(n, x["cell"].value) and not shared_only:
            verdict = "typo"
        else:
            continue                                           # a far value: not claimed here (anchor decides)
        unres = [f for f in ("metric", "evaluation_dataset") if f not in matched]
        out.append((k, r, x, Alignment(
            f"{ob.observation_id}->cell", ob.observation_id, f"{r['table'].table_id}:r{x['cell'].row}c{x['cell'].col}",
            "text_to_table", "context_unique_cell", sorted(set(matched)), [], unres, 0.75,
            {"table_id": r["table"].table_id, "row": x["cell"].row, "col": x["cell"].col}), verdict))
    return out


# ------------------------------------------------------------------------------------------------- pipeline
def frame_claims(tables, sents, agree, vocab=None, pinned: set | None = None, document_id: str = ""):
    """(frames, text claims, cell claims, skipped). Text claims are pinned to their cells (anchor.py shape)."""
    from . import anchor as A
    skipped = Counter()
    if not ENABLED:
        return [], [], [], skipped
    pinned = pinned or set()
    abbr = A.abbreviations(sents)
    sem = A.table_records(tables, vocab)
    rows = A.paper_rows(tables, sents, abbr, sem)
    if not rows:
        return [], [], [], skipped
    own = {V.norm(n) for n in A.own_method_raw(sents)}
    lex = Lexicon(rows, sem, own)
    from .cell_facts import build_facts
    facts = build_facts(tables, sem)
    frames, texts, cells = [], [], []
    prev = None
    for i, sent in enumerate(sents):
        if sent.section_kind in ("related_work", "references", "back"):
            prev = sent
            continue
        vals = sentence_values(sent.text)
        if len(vals) < 1:
            prev = sent
            continue
        fr = build_frame(sent, f"s{i}", document_id, lex, prev)
        prev = sent
        if fr is None:
            continue
        fr._own = own
        fr._sent = sent
        named = {m.group(1) for m in re.finditer(r"\b(?:Table|Tab\.)\s*(\d+)", sent.text)}
        al = align_frame(fr, rows, sem, agree, named, tables)
        fr._alignments = [a for _, _, _, a, _ in al]
        frames.append(fr)
        skipped[f"frame:{fr.claim_type}"] += 1
        for k, r, x, aln, verdict in al:
            s, e, n = fr._vals[k]
            if (sent.block, (s, e)) in pinned:
                skipped["frame:already_pinned"] += 1
                continue
            t, c = r["table"], x["cell"]
            header = next((h for h in reversed(c.col_header or []) if len(re.findall(r"[A-Za-z]", h)) >= 2),
                          c.col_header[-1] if c.col_header else "")
            cell = A._cell_claim(t, c, r["name"], header)
            if x.get("label"):
                cell["table"]["row_label"] = x["label"]
            fact = facts.get((t.table_id, c.row, c.col))
            if fact is not None:
                cell["cell_fact"] = fact.to_dict()
            cell["source"] = "claim_frame"
            boxes = sent.boxes(s, e)
            page, bbox = boxes[0] if boxes else (sent.page, None)
            ctx = _ctx_of(fr, k)
            how = ", ".join(f"{f}={ctx[f].value}" for f in ("model", "evaluation_dataset", "metric", "condition")
                            if f in ctx and ctx[f].known)
            claim = {
                "record_kind": "text", "source": "claim_frame", "page": page, "bbox": bbox, "boxes": boxes,
                "value_text": sent.text[s:e], "_num": n, "percent_context": False,
                "section_kind": sent.section_kind, "section_title": sent.section_title,
                "evidence": sent.text.strip(), "evidence_span": [s, e], "block": sent.block,
                "markers": {"bound": None, "aggregate": None}, "table_ref": t.table_id,
                "metric": dict(cell["metric"]), "model": dict(cell["model"], how="claim_frame"),
                "dataset": dict(cell["dataset"]) if cell["dataset"] else None, "dataset_multi": False,
                "split": None, "conf": 0.7, "role": "absolute_result", "conditions": [],
                "caveats": ["Giá trị nằm trong một câu nhiều số; ô bảng ghép theo cấu trúc của câu"],
                "_pinned": cell, "_pinned_src": c, "_verdict": verdict, "_force_b": True,
                "_pin_method": "claim_frame:" + aln.matching_method, "_frame_id": fr.claim_id,
                "_pin_reason": (f"Câu nhiều số ({fr.claim_type}); giá trị {sent.text[s:e]} ứng với {t.label}, hàng "
                                f"“{x.get('label') or c.row_label}”, cột “{header}”"
                                + (f" ({how})" if how else "")
                                + (" — dãy số khớp theo thứ tự các hàng của cột" if aln.matching_method ==
                                   "ordered_series_to_column" else "")
                                + (f". Ô so sánh: {fact.ref()}" if fact is not None else "")),
            }
            texts.append(claim)
            cells.append(cell)
            skipped[f"frame:pinned_{verdict}"] += 1
    return frames, texts, cells, skipped
