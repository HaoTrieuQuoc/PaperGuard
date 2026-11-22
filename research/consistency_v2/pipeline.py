# Consistency v2 pipeline: sentences -> Model 1 (field tagger, hybrid with regex) -> linked field pairs
# -> Model 2 (compatibility checker, hybrid with knowledge rules) -> field card + findings per paper.
#
#   python pipeline.py --split val                 # run on the val papers -> runs/pipeline_val.json
#   python pipeline.py --split val --inject        # end-to-end check: inject errors into val sentences, measure
#                                                  #   detection rate + false alarms on the clean sentences
# Test (--split test) is for the one final benchmark run only.
import argparse, json, random, re, sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE / "model1"), str(HERE / "model2")]
import rules as R                       # noqa: E402  (model1)
from hybrid import combine              # noqa: E402  (model1)
import knowledge as K                   # noqa: E402  (model2)
import build_pairs as BP                # noqa: E402  (model2)

M1_DIR = HERE / "model1" / "runs" / "v1" / "fieldtagger" / "model"
M1_HYBRID = HERE / "model1" / "runs" / "v1" / "hybrid_config.json"
M2_DIR = HERE / "model2" / "runs" / "v2" / "fieldcompat" / "model"
FLAG = ("INCOMPATIBLE", "UNUSUAL")


class FieldTagger:
    """Model 1: SciBERT BIO tagger; STAGE / HPARAM_VALUE come from the regex rules (hybrid_config.json)."""

    def __init__(self, model_dir=M1_DIR, hybrid=M1_HYBRID):
        import torch
        from transformers import AutoModelForTokenClassification, AutoTokenizer
        self.torch = torch
        cfg = json.load(open(Path(model_dir) / "fieldtagger_config.json"))
        self.labels, self.max_len = cfg["labels"], cfg["max_len"]
        self.tok = AutoTokenizer.from_pretrained(model_dir)
        self.model = AutoModelForTokenClassification.from_pretrained(model_dir).eval()
        self.dev = "cuda" if torch.cuda.is_available() else "cpu"
        self.model.to(self.dev)
        self.hybrid = json.load(open(hybrid))["config"] if hybrid else None

    def __call__(self, texts, bs=32):
        out = []
        for i in range(0, len(texts), bs):
            chunk = texts[i:i + bs]
            enc = self.tok(chunk, truncation=True, max_length=self.max_len, padding=True,
                           return_offsets_mapping=True, return_tensors="pt")
            offs = enc.pop("offset_mapping").tolist()
            with self.torch.no_grad():
                pred = self.model(**{k: v.to(self.dev) for k, v in enc.items()}).logits.argmax(-1).cpu().tolist()
            for text, o, p in zip(chunk, offs, pred):
                spans, cur = [], None
                for (a, b), q in zip(o, p):
                    lab = self.labels[q]
                    if a == b or lab == "O":
                        cur = None
                        continue
                    pre, t = lab.split("-", 1)
                    if pre == "B" or cur is None or cur["label"] != t:
                        cur = {"s": a, "e": b, "label": t}
                        spans.append(cur)
                    else:
                        cur["e"] = b
                if self.hybrid:
                    rule = [{"s": s, "e": e, "label": l} for s, e, l in R.find(text) if l in self.hybrid]
                    spans = combine(spans, rule, self.hybrid)
                out.append(spans)
        return out


class CompatChecker:
    """Model 2 hybrid: knowledge rules for HPARAM / OPTIMIZER-HPARAM and for datasets seen in dev;
    the SciBERT pair classifier for METRIC-VALUE and for DATASET-METRIC with an unseen dataset."""

    def __init__(self, model_dir=M2_DIR, unseen_dataset="paper", min_support=1):
        # unseen_dataset: how to judge DATASET-METRIC for a dataset not seen in dev
        #   "unknown"  never judge (UNKNOWN)
        #   "model"    ask the pair classifier
        #   "paper"    infer the dataset's task from the paper itself: the coarse metric groups reported with that
        #              dataset in OTHER sentences of the same paper; a metric outside them is UNUSUAL. Fewer than
        #              min_support other sentences -> UNKNOWN. For seen datasets the paper's groups are added to dev's.
        self.unseen_dataset, self.min_support = unseen_dataset, min_support
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
        self.torch = torch
        cfg = json.load(open(Path(model_dir) / "fieldcompat_config.json"))
        self.labels, self.max_len = cfg["labels"], cfg["max_len"]
        try:
            self.tok = AutoTokenizer.from_pretrained(model_dir)
        except AttributeError:     # tokenizer_config written by a newer transformers: rebuild base + markers
            self.tok = AutoTokenizer.from_pretrained(cfg["base"])
            self.tok.add_special_tokens({"additional_special_tokens": cfg["marks"]})
        assert self.tok.convert_tokens_to_ids(cfg["marks"][0]) == len(self.tok) - len(cfg["marks"])
        self.model = AutoModelForSequenceClassification.from_pretrained(model_dir).eval()
        self.dev = "cuda" if torch.cuda.is_available() else "cpu"
        self.model.to(self.dev)
        self.seen = defaultdict(set)                      # dataset -> coarse metric groups, from dev pairs only
        for l in open(HERE / "model2" / "data" / "pairs_dev.jsonl", encoding="utf-8"):
            r = json.loads(l)
            if r["type"] == "DATASET-METRIC" and r["src"] == "real":
                fam, _ = K.metric_family(r["b"])
                if fam:
                    self.seen[r["a"]].add(K.TASK.get(fam, fam))

    @staticmethod
    def _window(text, n=600):
        i, j = text.find("<"), text.rfind(">")
        s = max(0, min(i - 200, len(text) - n))
        return text[s:max(j + 200, s + n)]

    def _model(self, pairs, bs=32):
        res = []
        for i in range(0, len(pairs), bs):
            chunk = pairs[i:i + bs]
            enc = self.tok([p["type"] + " : " + p["a"] + " | " + p["b"] for p in chunk],
                           [self._window(p["marked"]) for p in chunk], truncation="only_second",
                           max_length=self.max_len, padding=True, return_tensors="pt")
            with self.torch.no_grad():
                res += [self.labels[q] for q in
                        self.model(**{k: v.to(self.dev) for k, v in enc.items()}).logits.argmax(-1).cpu().tolist()]
        return res

    @staticmethod
    def paper_context(pairs):
        """(pid, dataset) -> [(k, coarse group)] from the DATASET-METRIC pairs of the papers"""
        ctx = defaultdict(list)
        for p in pairs:
            if p["type"] == "DATASET-METRIC":
                fam, _ = K.metric_family(p["b"])
                if fam and fam != "cost":
                    ctx[(p["pid"], p["a"].lower())].append((p["k"], K.TASK.get(fam, fam)))
        return ctx

    def __call__(self, pairs, context=None):
        if context is None and self.unseen_dataset == "paper":
            context = self.paper_context(pairs)
        need, out = [], [None] * len(pairs)
        for i, p in enumerate(pairs):
            if p["type"] == "HPARAM":
                out[i], p["by"] = K.judge_hparam(p["a"], p["b"]) or "UNKNOWN", "rule"
            elif p["type"] == "OPTIMIZER-HPARAM":
                out[i], p["by"] = K.judge_optimizer(p["a"], p["b"]) or "UNKNOWN", "rule"
            elif p["type"] == "DATASET-METRIC":
                fam, _ = K.metric_family(p["b"])
                if fam == "cost":
                    out[i], p["by"] = "COMPATIBLE", "rule"
                elif not fam:
                    out[i], p["by"] = "UNKNOWN", "rule"
                elif self.unseen_dataset == "paper":
                    other = [(k, g) for k, g in context.get((p["pid"], p["a"].lower()), []) if k != p["k"]]
                    groups = {g for _, g in other} | self.seen.get(p["a"], set())
                    support = len({k for k, _ in other}) + (self.min_support if p["a"] in self.seen else 0)
                    if support < self.min_support or not groups:
                        out[i], p["by"] = "UNKNOWN", "paper"
                    else:
                        out[i] = "COMPATIBLE" if K.TASK.get(fam, fam) in groups else "UNUSUAL"
                        p["by"] = "rule" if p["a"] in self.seen and not other else "paper"
                elif p["a"] in self.seen:
                    out[i] = "UNUSUAL" if K.TASK.get(fam, fam) not in self.seen[p["a"]] else "COMPATIBLE"
                    p["by"] = "rule"
                elif self.unseen_dataset == "unknown":
                    out[i], p["by"] = "UNKNOWN", "rule"
                else:
                    need.append(i)
            else:
                need.append(i)
        for i, lab in zip(need, self._model([pairs[i] for i in need])):
            out[i], pairs[i]["by"] = lab, "model"
        for p, lab in zip(pairs, out):
            p["label"] = lab
        return pairs


RESPECTIVELY = re.compile(r"(?i)respectively")


def sentence_pairs(row, spans):
    t, pairs = row["text"], []
    resp = bool(RESPECTIVELY.search(t))
    for typ, a, b in BP.links({"text": t, "spans": spans}):
        # "A and B are set to x and y, respectively": nearest-left linking is wrong, keep only adjacent pairs
        if resp and typ in ("HPARAM", "METRIC-VALUE") and a["e"] <= b["s"] and b["s"] - a["e"] > 8:
            continue
        pairs.append({"pid": row["pid"], "k": row["k"], "type": typ, "a": t[a["s"]:a["e"]], "b": t[b["s"]:b["e"]],
                      "a_span": [a["s"], a["e"]], "b_span": [b["s"], b["e"]],
                      "marked": BP.mark(t, (a["s"], a["e"]), (b["s"], b["e"]))})
    return pairs


def field_card(rows, spans):
    card = defaultdict(Counter)
    for r, sp in zip(rows, spans):
        for s in sp:
            card[s["label"]][r["text"][s["s"]:s["e"]]] += 1
    order = ("MODEL", "DATASET", "METRIC", "OPTIMIZER", "STAGE", "HPARAM_NAME", "HPARAM_VALUE", "VALUE")
    return {L: [n for n, _ in card[L].most_common(30)] if card[L] else "NOT_MENTIONED" for L in order}


def run_papers(rows, tagger, checker):
    spans = tagger([r["text"] for r in rows])
    by_pid = defaultdict(list)
    for r, sp in zip(rows, spans):
        by_pid[r["pid"]].append((r, sp))
    pairs = [p for r, sp in zip(rows, spans) for p in sentence_pairs(r, sp)]
    checker(pairs)
    pp = defaultdict(list)
    for p in pairs:
        pp[p["pid"]].append(p)
    out = {}
    for pid, items in by_pid.items():
        ps = pp[pid]
        out[pid] = {"card": field_card([r for r, _ in items], [sp for _, sp in items]),
                    "n_pairs": len(ps), "labels": dict(Counter(p["label"] for p in ps)),
                    "findings": [{k: p[k] for k in ("k", "type", "a", "b", "label", "by")} | {
                        "text": next(r["text"] for r, _ in items if r["k"] == p["k"])}
                        for p in ps if p["label"] in FLAG]}
    return out


# ------------------------------------------------------------------ end-to-end check with injected errors
def inject(rows, seed=5, per_type=150):
    """Corrupt real gold-linked pairs inside val sentences (same corruptions as Model 2 training data)."""
    rng, cases = random.Random(seed), defaultdict(list)
    tasks = defaultdict(set)
    for r in rows:
        for typ, a, b in BP.links(r):
            if typ == "DATASET-METRIC":
                fam, _ = K.metric_family(r["text"][b["s"]:b["e"]])
                if fam and fam != "cost":
                    tasks[K.TASK.get(fam, fam)].add(r["text"][b["s"]:b["e"]])
    for r in rows:
        t = r["text"]
        for typ, a, b in BP.links(r):
            A, B = t[a["s"]:a["e"]], t[b["s"]:b["e"]]
            if typ == "METRIC-VALUE" and K.judge_metric_value(A, B, t, b["s"]) == "COMPATIBLE" \
                    and not K.is_delta(t, b["s"], B):
                for new, lab in BP.corrupt_metric_value(rng, A, B):
                    cases[typ].append((r, (b["s"], b["e"]), new, lab))
            elif typ == "HPARAM" and K.judge_hparam(A, B) == "COMPATIBLE":
                for new, lab in BP.corrupt_hparam(rng, A, B):
                    cases[typ].append((r, (b["s"], b["e"]), new, lab))
            elif typ == "OPTIMIZER-HPARAM" and K.judge_optimizer(A, B) == "COMPATIBLE":
                new = "SGD" if K.ADAM.match(A) else "Adam"
                lab = K.judge_optimizer(new, B)
                if lab in FLAG:
                    cases[typ].append((r, (a["s"], a["e"]), new, lab))
            elif typ == "DATASET-METRIC" and K.metric_family(B)[0] not in (None, "cost"):
                own = K.TASK.get(K.metric_family(B)[0])
                other = sorted(g for g in tasks if g != own)
                if other:
                    new = rng.choice(sorted(tasks[rng.choice(other)]))
                    cases[typ].append((r, (b["s"], b["e"]), new, "UNUSUAL"))
    out = []
    for typ, cs in cases.items():
        rng.shuffle(cs)
        out += [(typ, *c) for c in cs[:per_type]]
    return out


def check_injected(rows, tagger, checker):
    context = None
    if checker.unseen_dataset == "paper":          # paper evidence comes from the clean (uncorrupted) sentences
        clean_spans = tagger([r["text"] for r in rows])
        context = checker.paper_context([p for r, sp in zip(rows, clean_spans) for p in sentence_pairs(r, sp)])
    cases = inject(rows)
    texts, meta = [], []
    for typ, r, (s, e), new, lab in cases:
        texts.append(r["text"][:s] + new + r["text"][e:])
        meta.append((typ, r, (s, s + len(new)), lab))
    spans = tagger(texts)
    res = defaultdict(lambda: {"n": 0, "flagged": 0, "exact_label": 0, "no_pair": 0})
    for text, sp, (typ, r, (s, e), lab) in zip(texts, spans, meta):
        row = {"pid": r["pid"], "k": r["k"], "text": text}
        pairs = checker(sentence_pairs(row, sp), context=context if context is not None else {})
        hit = [p for p in pairs if (p["a_span"][0] < e and s < p["a_span"][1]) or (p["b_span"][0] < e and s < p["b_span"][1])]
        c = res[typ]
        c["n"] += 1
        if not hit:
            c["no_pair"] += 1
        if any(p["label"] in FLAG for p in hit):
            c["flagged"] += 1
        if any(p["label"] == lab for p in hit):
            c["exact_label"] += 1
    return {t: {**v, "detection_rate": round(v["flagged"] / v["n"], 3)} for t, v in res.items()}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="val", choices=["val", "test"])
    ap.add_argument("--inject", action="store_true")
    ap.add_argument("--unseen-dataset", default="paper", choices=["paper", "unknown", "model"])
    ap.add_argument("--min-support", type=int, default=1)
    a = ap.parse_args()
    rows = [json.loads(l) for l in open(HERE / "model1" / "data" / f"hand_{a.split}.jsonl", encoding="utf-8")]
    rows = [{"pid": r["pid"], "k": r["k"], "text": r["text"], "spans": r["spans"]} for r in rows]
    tagger, checker = FieldTagger(), CompatChecker(unseen_dataset=a.unseen_dataset, min_support=a.min_support)
    (HERE / "runs").mkdir(exist_ok=True)
    if a.inject:
        res = check_injected(rows, tagger, checker)
        json.dump(res, open(HERE / "runs" / f"inject_{a.split}_{a.unseen_dataset}{a.min_support}.json", "w"), indent=1)
        print(json.dumps(res, indent=1))
    else:
        clean = [{k: r[k] for k in ("pid", "k", "text")} for r in rows]
        out = run_papers(clean, tagger, checker)
        json.dump(out, open(HERE / "runs" / f"pipeline_{a.split}_{a.unseen_dataset}{a.min_support}.json", "w", encoding="utf-8"), indent=1,
                  ensure_ascii=False)
        tot = Counter()
        for v in out.values():
            tot.update(v["labels"])
        print({"papers": len(out), "pairs": sum(v["n_pairs"] for v in out.values()), "labels": dict(tot),
               "findings_per_paper": round(sum(len(v["findings"]) for v in out.values()) / len(out), 2)})
