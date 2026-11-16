"""Rule-based fact extraction (source "rules"): numeric claims from sentences and table cells, each with the
metric / model / dataset / split it is about and the evidence (page + box) of every part.

This is the fallback used while FactTagger (LUKE NER + RE) is not installed, and the table reader also complements
FactTagger. Every claim says how sure the extraction is (`conf`) and why (`caveats`); the checker only lets
well-founded claims raise a "contradiction", the rest can at most ask for a review.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict

from . import vocab as V
from .document import Sentence
from .numbers import Number, find_numbers, is_year
from .tables import Table

REF_BEFORE = re.compile(r"(?:\b(?:Table|Tab\.|Tables|Fig\.|Figs\.|Figure|Figures|Section|Sections|Sect\.|Sec\.|"
                        r"Eq\.|Eqs\.|Equation|Equations|Algorithm|Alg\.|Step|Steps|Line|Lines|Chapter|Appendix|"
                        r"Theorem|Lemma|Definition|Corollary|Proposition|Example|Remark|version|Version|RQ|Q|Phase|"
                        r"Stage|Module|Modules|Layer|Block|Part|Case|Exp\.|Experiment|Round|Task|page|pages|pp\.)"
                        r"\s*~?\(?|\bv)$")
CITE_RE = re.compile(r"\[(?:\d+(?:\s*[,–-]\s*\d+)*)\]|\(\s*[A-Z][a-z]+(?: et al\.)?,?\s+(?:19|20)\d{2}[a-z]?\s*\)")
MULTI_DATASET_RE = re.compile(r"\b(?:each|every|all|both|the\s+(?:two|three|four|five|six))\s+(?:of\s+the\s+)?"
                              r"(?:data\s?sets?|benchmarks?)\b", re.I)
SCHEDULE_RE = re.compile(r"\b(?:from\s+[\d.]+\s+to|between|warm-?up|decay(?:s|ed)?\s+to|reduc\w+\s+to|"
                         r"multipl\w+\s+by|divided\s+by|increase\w*\s+to|grid\s+search|search\w*\s+(?:over|in)|"
                         r"range|ranging|candidates?|\{)", re.I)


BASELINE_AFTER = re.compile(r"^\s*%?\s*(?:\w+\s+){0,2}?(?:for|of|by|from|with)\s+(?:the\s+|a\s+|our\s+)?(?:strongest|best|"
                            r"previous|prior|second[- ]best|competing|existing|baseline|strong)\b[^.;]{0,25}?"
                            r"(?:baselines?|competitors?|methods?|models?|work|approach(?:es)?|systems?)?", re.I)
COMPARE_BEFORE = re.compile(r"\b(?:compared\s+(?:with|to)|versus|vs\.?|against|than|whereas|while)\s+(?:the\s+)?"
                            r"(?:about\s+|only\s+)?$", re.I)


def _strip_cites(text: str) -> str:
    return CITE_RE.sub(lambda m: " " * len(m.group(0)), text)


def _phrases(text: str, maxn: int):
    """Every phrase of up to `maxn` words, longest first at each word, as (start, end, norm key, text). Words
    covered by a match are not started again."""
    toks = list(re.finditer(r"[^\s,;:]+", text))
    i = 0
    while i < len(toks):
        hit = False
        for n in range(min(maxn, len(toks) - i), 0, -1):
            st = toks[i].start()
            en = toks[i + n - 1].end()
            ph = text[st:en]
            core = ph.strip("()[]{}.\"'“”")
            off = ph.find(core) if core else 0
            k = V.norm(core)
            if k:
                yield st + off, st + off + len(core), k, core
            # the caller decides whether k is a name; we cannot know here, so always try all lengths
        i += 1


def _longest(found):
    found = sorted(found, key=lambda t: (t[0], -(t[1] - t[0])))
    out, last = [], -1
    for t in sorted(found, key=lambda t: -(t[1] - t[0])):
        if not any(o[0] < t[1] and t[0] < o[1] for o in out):
            out.append(t)
    return sorted(out)


class PaperVocab:
    """Names this paper uses, learned from its tables and text, on top of the generic lists."""

    def __init__(self):
        self.metric_forms: dict[str, str] = {}        # surface (lower) -> metric key
        self.metric_res: list[tuple[str, re.Pattern]] = []
        self.datasets: dict[str, str] = dict(V.DATASET_KEYS)   # norm -> display
        self.models: dict[str, str] = {}              # norm -> display (table row names)
        self.ours: set[str] = set()                   # norm of names that are the paper's own method
        self.proposed: list[str] = []

    def add_metric(self, surface: str, key: str | None = None):
        s = surface.strip()
        if not s or len(s) > 40:
            return
        key = key or V.norm(s)
        if s.lower() not in self.metric_forms:
            self.metric_forms[s.lower()] = key
            self.metric_res.append((key, re.compile(rf"(?<![\w@-]){re.escape(s)}(?![\w@])",
                                                    0 if s.isupper() else re.I)))

    def metric_mentions(self, text: str):
        found = list(V.metric_mentions(text))
        for key, rx in self.metric_res:
            for m in rx.finditer(text):
                found.append((m.start(), m.end(), key, m.group(0)))
        found.sort(key=lambda t: (t[0], -(t[1] - t[0])))
        out, last = [], -1
        for t in found:
            if t[0] >= last:
                out.append(t)
                last = t[1]
        return out

    def dataset_mentions(self, text: str):
        return _longest([(st, en, k, ph) for st, en, k, ph in _phrases(text, 4) if len(k) >= 3 and k in self.datasets])

    def model_mentions(self, text: str):
        out = []
        for m in V.OURS_RE.finditer(text):
            out.append((m.start(), m.end(), "__ours__", m.group(0)))
        for m in V.WE_RESULT_RE.finditer(text):
            out.append((m.start(), m.end(), "__ours__", m.group(0)))
        names = set(self.models) | set(self.ours)
        if names:
            taken = [(a, b) for a, b, _, _ in out]
            for st, en, k, ph in _longest([x for x in _phrases(text, 4) if len(x[2]) >= 2 and x[2] in names]):
                if not any(a < en and st < b for a, b in taken):
                    out.append((st, en, k, ph))
        out.sort()
        return out

    def is_ours(self, key: str) -> bool:
        return key == "__ours__" or key in self.ours or any(key.startswith(p) for p in self.ours if len(p) >= 3)


# ---------------------------------------------------------------------------------------------- tables
def _cond_parens(labels: list[str]) -> set[str]:
    """Parentheticals that follow several different names are experimental conditions ("(adversarial label)"),
    not part of a name ("Min-PRv1(score)")."""
    seen = defaultdict(set)
    for lab in labels:
        for m in re.finditer(r"\(([^()]{2,40})\)", lab):
            seen[V.norm(m.group(1))].add(V.norm(lab[:m.start()]))
    return {k for k, prefixes in seen.items() if len(prefixes) >= 2}


def _split_model(label: str, conds: set[str]) -> tuple[str, list[str]]:
    name, extra = label, []
    for m in reversed(list(re.finditer(r"\(([^()]{2,40})\)", label))):
        if V.norm(m.group(1)) in conds or V.OURS_LABEL_RE.fullmatch(m.group(0).strip("() ")):
            extra.insert(0, m.group(1).strip())
            name = name[:m.start()] + name[m.end():]
    name = re.sub(r"\[[^\]]*\]", "", name)               # "Nerfies [20]" -> "Nerfies"
    return re.sub(r"\s+", " ", name).strip(" ,;:"), extra


def learn_from_tables(tables: list[Table], vocab: PaperVocab):
    for t in tables:
        rows = {V.norm(c.row_label) for c in t.cells}
        known = bool(V.metric_mentions(t.caption)) or any(V.metric_mentions(h, header=True) for c in t.cells
                                                          for h in c.col_header)
        for c in t.cells:
            for h in c.col_header:
                _learn_header_token(h, vocab, known, rows)
            for g, gh in zip(c.groups, c.group_headers or [""] * len(c.groups)):
                if V.DATASET_HEADER_RE.match(gh or "") and len(V.norm(g)) >= 3:
                    vocab.datasets.setdefault(V.norm(g), g)
            for hdr, txt in c.label_parts:
                if V.DATASET_HEADER_RE.match(hdr or "") and len(V.norm(txt)) >= 3:
                    vocab.datasets.setdefault(V.norm(txt), txt)


def _learn_header_token(h: str, vocab: PaperVocab, table_has_metric: bool, rows: set):
    """An acronym-like column header (RPR, MRFR, FPS) is a metric of this paper, unless the table already names its
    metric (then such headers are datasets/tasks: "XOR", "IRIS") or the token is a model name."""
    text = re.sub(r"[↑↓()%]|\(%\)", " ", h).strip()
    if V.metric_mentions(text, header=True):
        return
    for tok in re.findall(r"\b[A-Z][A-Za-z0-9@-]{1,9}\b", text):
        k = V.norm(tok)
        if sum(ch.isupper() for ch in tok) < 2 or re.fullmatch(r"[A-Z][a-z]+", tok) or k in vocab.datasets:
            continue
        if k in vocab.ours or k in vocab.models or k in rows or any(k in r for r in rows if len(k) >= 3):
            continue
        if table_has_metric:
            vocab.datasets.setdefault(k, tok)
        else:
            vocab.add_metric(tok)


def learn_acronyms(sentences: list[Sentence], vocab: PaperVocab):
    """"reduction of perturbation rate (RPR)": the long form names the same metric as the acronym."""
    for s in sentences:
        for m in V.ACRONYM_DEF_RE.finditer(s.text):
            short = m.group("short")
            if short.lower() not in vocab.metric_forms:
                continue
            words = m.group("long").split()
            letters = [ch for ch in short if ch.isalpha()]
            for n in range(min(len(words), 6), 0, -1):
                cand = words[-n:]
                if [w[0].lower() for w in cand] == [c.lower() for c in letters[:n]] and n == len(letters):
                    key = vocab.metric_forms[short.lower()]
                    forms = [" ".join(cand)]
                    if n >= 3:                            # "reduced perturbation rate" is also "perturbation rate"
                        forms.append(" ".join(cand[1:]))
                    for f in forms:
                        vocab.add_metric(f, key)
                        if f.endswith(("rate", "ratio", "score", "error")):
                            vocab.add_metric(f + "s", key)
                    break


def learn_proposed(vocab: PaperVocab, front_text: str):
    for m in V.PROPOSED_NAME_RE.finditer(front_text):
        name = m.group("name")
        if len(name) >= 3 and sum(ch.isupper() or ch.isdigit() for ch in name) >= 2 and name.lower() not in (
                "we", "the", "this", "our", "in", "a", "an"):
            k = V.norm(name)
            if k not in vocab.datasets and k not in vocab.metric_forms:
                vocab.ours.add(k)
                if name not in vocab.proposed:
                    vocab.proposed.append(name)


def learn_text_names(sentences: list[Sentence], vocab: PaperVocab, front_text: str):
    rx = re.compile(r"\b(?:the\s+)?([A-Z][\w\-]+(?:[ -][A-Z0-9][\w\-]*)?)\s+(?:dataset|benchmark|corpus)\b|"
                    r"\b(?:dataset|benchmark)s?\s+(?:called\s+|named\s+)?([A-Z][\w\-]+(?:[ -][A-Z0-9][\w\-]*)?)")
    stop = {"The", "This", "Our", "Each", "Every", "A", "An", "Both", "These", "Real", "Public", "Large", "Synthetic",
            "Original", "Test", "Training", "Validation", "Benchmark", "New", "Same", "Whole", "Entire", "Full"}
    for s in sentences:
        for m in rx.finditer(s.text):
            name = (m.group(1) or m.group(2) or "").strip()
            first = name.split()[0] if name else ""
            if name and first not in stop and len(V.norm(name)) >= 3 and not V.metric_mentions(name):
                vocab.datasets.setdefault(V.norm(name), name)


def _metric_of(text: str, vocab: PaperVocab, header=True):
    found = [(s, e, k, surf) for s, e, k, surf in vocab.metric_mentions(text)
             if header or surf not in V.HEADER_ONLY]
    if not found:
        found = V.metric_mentions(text, header=header)
    return found


def table_claims(tables: list[Table], vocab: PaperVocab, section_of_page) -> tuple[list[dict], Counter]:
    claims, skipped = [], Counter()
    for t in tables:
        conds = _cond_parens([c.row_label for c in t.cells])
        cap_metrics = {k for _, _, k, _ in _metric_of(t.caption, vocab, header=False)}
        cap_datasets = {k: surf for _, _, k, surf in vocab.dataset_mentions(t.caption)}
        cap_splits = {k for _, _, k, _ in V.split_mentions(t.caption)}
        pct_caption = "(%)" in t.caption or "in %" in t.caption
        for c in t.cells:
            n = c.value
            if n.sign == "+" or n.unit == "pp":
                skipped["table:relative_change"] += 1
                continue
            metric = metric_text = None
            from_row = False
            for h in reversed(c.col_header):
                f = _metric_of(h, vocab)
                if f:
                    metric, metric_text = f[-1][2], f[-1][3]
                    break
            if metric is None:
                f = _metric_of(c.row_label, vocab)
                if f:
                    metric, metric_text, from_row = f[0][2], f[0][3], True
            if metric is None and len(cap_metrics) == 1:
                metric = next(iter(cap_metrics))
                metric_text = metric
            if metric is None:
                skipped["table:no_metric"] += 1
                continue
            # dataset: column header, group label, label column called "Dataset", row label, caption
            dataset = dataset_text = None
            dataset_how = None
            for h in c.col_header:
                dm = vocab.dataset_mentions(h)
                if dm:
                    dataset, dataset_text, dataset_how = dm[0][2], dm[0][3], "header"
            if dataset is None:
                for g, gh in zip(c.groups, (c.group_headers or []) + [""] * len(c.groups)):
                    dm = vocab.dataset_mentions(g)
                    if dm or V.DATASET_HEADER_RE.match(gh or ""):
                        dataset = dm[0][2] if dm else V.norm(g)
                        dataset_text, dataset_how = (dm[0][3] if dm else g), "group"
                        break
            row_label = c.row_label
            label_bits = []
            for hdr, txt in c.label_parts:
                if V.DATASET_HEADER_RE.match(hdr or "") and dataset is None:
                    dataset, dataset_text, dataset_how = V.norm(txt), txt, "column"
                    continue
                label_bits.append((hdr, txt))
            if dataset is None:
                dm = vocab.dataset_mentions(row_label)
                if dm and dm[-1][1] >= len(row_label.rstrip()) - 1 and dm[-1][0] > 0:
                    dataset, dataset_text, dataset_how = dm[-1][2], dm[-1][3], "row"
                    label_bits = [(h, x.replace(dm[-1][3], "").strip()) for h, x in label_bits]
            if dataset is None and len(cap_datasets) == 1:
                dataset, dataset_text = next(iter(cap_datasets.items()))
                dataset_how = "caption"
            # model: the row (or the column when the rows are metrics)
            if from_row:
                cand = [h for h in c.col_header if not _metric_of(h, vocab) and not vocab.dataset_mentions(h)]
                raw_model = cand[-1] if cand else ""
            else:
                main = [x for h, x in label_bits if not re.match(r"^(?:img\s?size|size|resolution|input|"
                                                                  r"params?|#?param)", h or "", re.I)]
                raw_model = " ".join(main) if main else " ".join(x for _, x in label_bits)
            model_name, extra = _split_model(raw_model, conds)
            if not model_name:
                skipped["table:no_model"] += 1
                continue
            mkey = V.norm(model_name)
            ours = bool(V.OURS_LABEL_RE.search(raw_model)) or vocab.is_ours(mkey)
            vocab.models.setdefault(mkey, model_name)
            if ours:
                vocab.ours.add(mkey)
            other_groups = [g for g in c.groups if V.norm(g) != dataset]
            other_hdr = [h for h in c.col_header if not _metric_of(h, vocab) and not vocab.dataset_mentions(h)]
            other_labels = [f"{h}: {x}" if h else x for h, x in c.label_parts if x not in raw_model
                            and V.norm(x) != dataset]
            conditions = [x for x in extra + other_groups + other_hdr + other_labels if x]
            split = next(iter(cap_splits), None) if len(cap_splits) == 1 else None
            for h in c.col_header:
                sm = V.split_mentions(h)
                if sm:
                    split = sm[0][2]
            pct = "%" in n.unit or pct_caption or any("%" in h for h in c.col_header)
            kind, title = section_of_page(t.page, t.bbox)
            claims.append({
                "record_kind": "table", "source": "rules", "page": t.page, "bbox": c.bbox,
                "value_text": c.text, "_num": n, "percent_context": pct,
                "metric": {"key": metric, "text": metric_text, "how": "row" if from_row else "header"},
                "model": {"key": mkey, "text": model_name, "ours": ours, "how": "row"},
                "dataset": {"key": dataset, "text": dataset_text, "how": dataset_how} if dataset else None,
                "split": {"key": split, "text": split} if split else None,
                "conditions": conditions,
                "section_kind": "table", "section_title": kind and title,
                "table": {"table_id": t.table_id, "table_label": t.label, "caption": t.caption[:200],
                          "row_label": c.row_label, "col_header": " / ".join(c.col_header),
                          "group": " / ".join(c.groups), "row": c.row, "col": c.col, "page": t.page,
                          "caption_bbox": t.caption_bbox},
                "evidence": f"{t.label}: {c.row_text}",
                "markers": {"bound": None, "aggregate": None},
                "conf": 0.9 if c.col_header and dataset_how != "caption" else 0.8,
                "caveats": [], "role": "absolute_result",
            })
    return claims, skipped


# ---------------------------------------------------------------------------------------------- text
def _nearest(mentions, s, e, text, before=150, after=30, glue=14):
    """Mention for a number at [s, e): one right after it ("92.3% accuracy"), else the closest before it."""
    fol = [m for m in mentions if m[0] >= e and m[0] - e <= glue
           and re.fullmatch(r"[\s%)]*(?:in|of|on|for|the|top-1|mean|average|\(|,)?[\s(]*", text[e:m[0]], re.I)]
    if fol:
        return min(fol, key=lambda m: m[0]), "after"
    pre = [m for m in mentions if m[1] <= s and s - m[1] <= before]
    if pre:
        return max(pre, key=lambda m: m[1]), "before"
    fol = [m for m in mentions if m[0] >= e and m[0] - e <= after
           and not re.search(r"\d|\b(?:and|while|whereas|but|or)\b|[;,]", text[e:m[0]])]
    if fol:
        return min(fol, key=lambda m: m[0]), "after"
    return None, None


def text_claims(sentences: list[Sentence], vocab: PaperVocab) -> tuple[list[dict], list[dict], Counter, int]:
    """(result claims, setting claims, skipped counts, numbers seen)."""
    results, settings, skipped = [], [], Counter()
    n_numbers = 0
    last_model: dict[str, tuple] = {}                  # block -> last model mention (key, surface, sentence)
    table_ref: dict[str, str] = {}                     # block -> last "Table N" the paragraph points to
    for sent in sentences:
        if sent.section_kind in ("related_work", "references", "back"):
            continue
        text = sent.text
        clean = _strip_cites(text)
        # "+1 . 8%": numbers some PDFs write in pieces (same length, so offsets stay valid)
        clean = re.sub(r"(\d) \. (\d+)", lambda m: m.group(1) + "." + m.group(2) + "  ", clean)
        for m in re.finditer(r"\bTab(?:le|\.)\s*(\d+)", clean):
            table_ref[sent.block] = f"table-{m.group(1)}"
        cited = bool(CITE_RE.search(text))
        nums = [(s, e, n) for s, e, n in find_numbers(clean)]
        metrics = vocab.metric_mentions(clean)
        models = vocab.model_mentions(clean)
        datasets = vocab.dataset_mentions(clean)
        splits = V.split_mentions(clean)
        sets = V.setting_mentions(clean)
        if models:
            last_model[sent.block] = (models[-1], sent)
        kept = []
        for s, e, n in nums:
            if is_year(n) and not any(m for m in metrics if abs(m[0] - e) < 20):
                continue
            pre = clean[max(0, s - 22):s]
            if REF_BEFORE.search(pre.rstrip()) or re.search(r"\(\s*$", pre) and re.match(r"\s*\)", clean[e:e + 2]) \
                    and n.decimals == 0:
                continue                                    # "Table 2", "Eq. (3)"
            if n.decimals == 0 and not n.unit and n.value < 10 and not metrics and not sets:
                continue                                    # small counts in prose
            if n.decimals == 0 and not n.unit and re.match(r"\s*[).]\s", clean[e:e + 3]) \
                    and not re.search(r"\(\s*$", clean[max(0, s - 2):s]) and (s < 3 or clean[s - 2:s] in (". ", ", ", "; ")):
                continue                                    # enumeration "2) SPD-Conv …"
            kept.append((s, e, n))
        n_numbers += len(kept)
        resp = "respectively" in clean.lower()
        multi_ds = bool(MULTI_DATASET_RE.search(clean))
        # "A, B and C of x, y and z, respectively"
        resp_metric = resp_model = resp_ds = None
        if resp and kept:
            first = kept[0][0]
            for lst, name in ((metrics, "m"), (models, "o"), (datasets, "d")):
                before = [m for m in lst if m[1] <= first]
                uniq = list(dict.fromkeys(m[2] for m in before))
                if len(uniq) == len(kept) >= 2:
                    picked = [next(m for m in before if m[2] == u) for u in uniq]
                    if name == "m":
                        resp_metric = picked
                    elif name == "o":
                        resp_model = picked
                    else:
                        resp_ds = picked
        setting_vals = Counter()
        per_num = []
        for idx, (s, e, n) in enumerate(kept):
            before_txt = clean[max(0, s - 45):s]
            after_txt = clean[e:e + 30]
            relative = n.sign == "+" or n.unit in ("pp",) or bool(V.RELATIVE_BEFORE.search(before_txt)) \
                or bool(V.RELATIVE_AFTER.match(V.LIST_TAIL.sub("", clean[e:e + 70], count=1)[:30])) or bool(V.RELATIVE_RANGE.search(clean[max(0, s - 90):s]))
            if not relative and per_num and per_num[-1][3] and re.search(r"\band\s*$", clean[max(0, s - 40):s]) \
                    and not re.search(r"[.;]\s", clean[per_num[-1][1]:s]):
                relative = True                           # "drops by 5.1% on JD and 0.1% on DailyDialog"
            met, mhow = (resp_metric[idx], "respectively") if resp_metric else _nearest(metrics, s, e, clean)
            st, _ = _nearest(sets, s, e, clean, before=40, after=14, glue=14)
            per_num.append((s, e, n, relative, met, mhow, st))
            if st and not met:
                setting_vals[st[2]] += 1
        for idx, (s, e, n, relative, met, mhow, st) in enumerate(per_num):
            if met is None and st is None:
                skipped["text:no_metric"] += 1
                continue
            if relative:
                skipped["text:relative_change"] += 1
                continue
            bound = None
            for b, rx in V.BOUND_BEFORE:
                if rx.search(clean[max(0, s - 25):s]):
                    bound = b
                    break
            agg = V.AGGREGATE_BEFORE.search(clean[max(0, s - 40):s])
            boxes = sent.boxes(s, e)
            page, bbox = (boxes[0] if boxes else (sent.page, None))
            n.bound = bound
            if resp_model:
                mod, mod_how = resp_model[idx], "respectively"
            else:
                mod, mod_how = _nearest(models, s, e, clean, before=220, after=40, glue=20)
            inherited = False
            if mod is None and sent.block in last_model and last_model[sent.block][1] is not sent:
                mod, inherited = last_model[sent.block][0], True
            if resp_ds:
                ds = resp_ds[idx]
            else:
                ds, _ = _nearest(datasets, s, e, clean, before=200, after=60, glue=30)
            spl, _ = _nearest(splits, s, e, clean, before=80, after=30, glue=20)
            base = {
                "record_kind": "text", "source": "rules", "page": page, "bbox": bbox, "boxes": boxes,
                "value_text": clean[s:e], "_num": n, "percent_context": False,
                "section_kind": sent.section_kind, "section_title": sent.section_title,
                "evidence": text.strip(), "evidence_span": [s, e], "block": sent.block,
                "markers": {"bound": bound, "aggregate": agg.group(0).split()[0].lower() if agg else None},
                "caveats": [], "table_ref": table_ref.get(sent.block),
            }
            if met is not None:
                if BASELINE_AFTER.match(clean[e:e + 60]) or COMPARE_BEFORE.search(clean[max(0, s - 30):s]):
                    skipped["text:baseline_value"] += 1     # "compared with 88.7% for the strongest baseline"
                    continue
                if mod is None:
                    skipped["text:no_model"] += 1
                    c = dict(base)                         # kept for recomputed aggregates (arith), not compared
                    c.update({"metric": {"key": met[2], "text": met[3], "how": mhow, **_span_box(sent, met)},
                              "model": None, "dataset": None, "split": None, "conf": 0.7, "role": "absolute_result",
                              "conditions": [], "dataset_multi": False})
                    results.append(c)
                    continue
                if cited and not vocab.is_ours(mod[2]):
                    skipped["text:cited_work"] += 1             # numbers of the papers it cites
                    continue
                conf = 0.85
                caveats = []
                if mhow == "after":
                    conf -= 0.02
                if inherited:
                    conf -= 0.2
                    caveats.append("Mô hình lấy từ câu trước")
                if mod[2] == "__ours__" and V.WE_RESULT_RE.search(mod[3]):
                    conf -= 0.05
                c = dict(base)
                c.update({
                    "metric": {"key": met[2], "text": met[3], "how": mhow, **_span_box(sent, met)},
                    "model": {"key": "__ours__" if vocab.is_ours(mod[2]) else mod[2], "text": mod[3],
                              "ours": vocab.is_ours(mod[2]), "how": "previous_sentence" if inherited else "sentence",
                              "named": mod[2] if mod[2] != "__ours__" else None,
                              **(_span_box(sent, mod) if not inherited else {})},
                    "dataset": {"key": ds[2], "text": ds[3], "how": "sentence", **_span_box(sent, ds)} if ds else None,
                    "dataset_multi": multi_ds and not ds,
                    "split": {"key": spl[2], "text": spl[3], **_span_box(sent, spl)} if spl else None,
                    "conf": round(conf, 3), "caveats": caveats + c["caveats"], "role": "absolute_result",
                    "conditions": [],
                })
                results.append(c)
            else:
                multi = setting_vals[st[2]] >= 2 or bool(SCHEDULE_RE.search(clean))
                if multi:
                    skipped["text:setting_schedule"] += 1
                    continue
                c = dict(base)
                c.update({
                    "metric": {"key": "setting:" + st[2], "text": st[3], "how": "setting", **_span_box(sent, st)},
                    "model": {"key": mod[2], "text": mod[3], "ours": vocab.is_ours(mod[2])} if mod and not inherited else None,
                    "dataset": {"key": ds[2], "text": ds[3], "how": "sentence"} if ds else None,
                    "dataset_multi": multi_ds,
                    "split": None, "conf": 0.7, "role": "setting", "conditions": [],
                })
                settings.append(c)
    return results, settings, skipped, n_numbers


def _span_box(sent: Sentence, mention) -> dict:
    boxes = sent.boxes(mention[0], mention[1])
    if not boxes:
        return {}
    return {"page": boxes[0][0], "bbox": boxes[0][1]}
