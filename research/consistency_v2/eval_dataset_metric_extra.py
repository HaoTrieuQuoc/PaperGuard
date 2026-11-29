"""Dataset-metric check of the deployed FieldCompat on a second, fixed test set: 100 LNCS layout papers drawn
(seed 13) from the 600 that are not part of the 200-paper LaTeX corpus. None of them is in the consistency
dev / val / test splits, and none supplied seen_datasets.json or any training sentence.

Sentences come from the abstract and body-text blocks of the annotated layout pages (data_v2). The deployed
FieldTagger and PA1 linker propose DATASET-METRIC pairs. Labels follow build_pairs.py:
  real pair     COMPATIBLE when the metric belongs to a known family, UNKNOWN otherwise (cost metrics skipped)
  generated     a COMPATIBLE real pair whose metric is replaced by a metric of a task never reported with that
                dataset in this set -> UNUSUAL
Each generated pair is judged with only the real pairs of its paper as context, as in a submitted paper.

  python research/consistency_v2/eval_dataset_metric_extra.py
The first run writes the test set (paper list and labelled pairs) to model2/data/; later runs reuse it.
Output: research/consistency_v2/runs/dataset_metric_extra_<date>.json
"""
from __future__ import annotations

import copy
import gzip
import json
import random
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "platform" / "backend" / "src"))
sys.path.insert(0, str(ROOT / "research" / "consistency_v2" / "model2"))

from paperguard.consistency import fields as F  # noqa: E402
from paperguard.consistency.document import split_sentences  # noqa: E402
import knowledge as KR  # noqa: E402  (labelling rules used for the original pairs_test.jsonl)

DATA = ROOT / "research" / "layoutnet" / "outputs" / "data_v2"
LATEX = ROOT / "research" / "datasets" / "Dataset_200_Latex"
TEXT_LABELS = {0, 2}          # abstract_block, body_text (data_v2 label ids)
SEED = 13
N_PAPERS = 100
DATA_OUT = ROOT / "research" / "consistency_v2" / "model2" / "data"
PAPERS_FILE = DATA_OUT / "dm_extra_test_papers.txt"
PAIRS_FILE = DATA_OUT / "pairs_dm_extra_test.jsonl"


def paper_sentences():
    excluded = {p.stem for p in LATEX.glob("*.pdf")}
    pages = defaultdict(list)
    chosen = None
    if PAPERS_FILE.exists():
        chosen = set(PAPERS_FILE.read_text(encoding="utf-8").split())
    for split in ("train", "val", "test"):
        with gzip.open(DATA / f"{split}.jsonl.gz", "rt", encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                if r["paper"] in excluded or (chosen is not None and r["paper"] not in chosen):
                    continue
                pages[r["paper"]].append(r)
    if chosen is None:
        chosen = set(random.Random(SEED).sample(sorted(pages), N_PAPERS))
        PAPERS_FILE.write_text("\n".join(sorted(chosen)) + "\n", encoding="utf-8")
    out = {}
    for pid, pl in pages.items():
        if pid not in chosen:
            continue
        sents = []
        for r in sorted(pl, key=lambda r: r["page"]):
            for b in r["blocks"]:
                if b["label"] not in TEXT_LABELS:
                    continue
                words = [r["words"][i] for i in b["word_ids"]]
                lines = [r["line_ids"][i] for i in b["word_ids"]]
                parts = []
                for k, w in enumerate(words):
                    if parts and parts[-1].endswith(("-", "‐")) and lines[k] != lines[k - 1] and w[:1].islower():
                        parts[-1] = parts[-1][:-1] + w
                    else:
                        parts.append(w)
                text = " ".join(parts)
                for s, e in split_sentences(text):
                    t = text[s:e].strip()
                    if len(t.split()) >= 6:
                        sents.append(t)
        out[pid] = sents
    return out, len(excluded)


def main():
    t0 = time.time()
    papers, n_excluded = paper_sentences()
    tagger, checker = F.get_engine()
    flat = [(pid, k, t) for pid, ss in papers.items() for k, t in enumerate(ss)]
    preds = tagger([t for _, _, t in flat])

    real = defaultdict(list)
    for (pid, k, text), praw in zip(flat, preds):
        sp = F.clean_spans(text, praw)
        for ty, a, b in F.links(text, sp):
            if ty != "DATASET-METRIC":
                continue
            A, B = text[a["s"]:a["e"]], text[b["s"]:b["e"]]
            fam, _ = KR.metric_family(B)
            if fam == "cost":
                continue
            real[pid].append({"sid": k, "pid": pid, "type": ty, "a": A, "b": B, "text": text,
                              "a_span": (a["s"], a["e"]), "b_span": (b["s"], b["e"]),
                              "marked": F.mark(text, (a["s"], a["e"]), (b["s"], b["e"])),
                              "gold": "COMPATIBLE" if fam else "UNKNOWN", "src": "real"})

    ds_tasks, metrics_by_task = defaultdict(set), defaultdict(set)
    for pl in real.values():
        for p in pl:
            fam, _ = KR.metric_family(p["b"])
            if fam:
                ds_tasks[p["a"]].add(KR.TASK.get(fam, fam))
                metrics_by_task[KR.TASK.get(fam, fam)].add(p["b"])

    rng = random.Random(SEED)
    items = []
    for pid in sorted(real):
        pl = real[pid]
        checker(pl)
        items += pl
        for p in pl:
            if p["gold"] != "COMPATIBLE":
                continue
            other = [t for t in metrics_by_task if t not in ds_tasks.get(p["a"], set())]
            if not other:
                continue
            new = rng.choice(sorted(metrics_by_task[rng.choice(sorted(other))]))
            s, e = p["b_span"]
            text = p["text"][:s] + new + p["text"][e:]
            a_span = p["a_span"] if p["a_span"][0] < s else (p["a_span"][0] + len(new) - (e - s),
                                                             p["a_span"][1] + len(new) - (e - s))
            c = {**{k: v for k, v in p.items() if k not in ("label", "by", "groups")},
                 "b": new, "text": text, "a_span": a_span, "b_span": (s, s + len(new)),
                 "marked": F.mark(text, a_span, (s, s + len(new))), "gold": "UNUSUAL", "src": "generated"}
            ctx = [{k: v for k, v in q.items() if k not in ("label", "by", "groups")} for q in pl]
            items.append(checker(copy.deepcopy(ctx) + [c])[-1])

    with open(PAIRS_FILE, "w", encoding="utf-8") as f:
        for p in items:
            f.write(json.dumps({"pid": p["pid"], "k": p["sid"], "type": "DATASET-METRIC", "a": p["a"], "b": p["b"],
                                "text": p["marked"], "label": p["gold"], "src": p["src"]}, ensure_ascii=False) + "\n")

    seen = checker.seen
    def is_seen(p):
        key = p["a"].strip()
        return bool(seen.get(key) or seen.get(F.DATASET_SPLIT_TAIL.sub("", key).strip()))

    def summary(sub):
        n = len(sub)
        dec = [p for p in sub if p["label"] != "UNKNOWN"]
        return {"n": n, "accuracy": round(sum(p["label"] == p["gold"] for p in sub) / n, 4) if n else None,
                "decided": len(dec),
                "accuracy_on_decided": round(sum(p["label"] == p["gold"] for p in dec) / len(dec), 4) if dec else None,
                "confusion": {f"{g}->{l}": c for (g, l), c in sorted(Counter((p["gold"], p["label"]) for p in sub).items())}}

    res = {
        "date": time.strftime("%Y-%m-%d"),
        "papers_in_test_set": len(papers), "papers_excluded_latex200": n_excluded,
        "papers_with_pairs": len(real), "sentences": len(flat),
        "all": summary(items),
        "real": summary([p for p in items if p["src"] == "real"]),
        "generated": summary([p for p in items if p["src"] == "generated"]),
        "dataset_seen_in_dev": summary([p for p in items if is_seen(p)]),
        "dataset_unseen": summary([p for p in items if not is_seen(p)]),
        "elapsed_s": round(time.time() - t0, 1),
        "pairs": [{k: p[k] for k in ("pid", "sid", "a", "b", "gold", "label", "src")} | {"text": p["text"][:300]}
                  for p in items],
    }
    out = ROOT / "research" / "consistency_v2" / "runs" / f"dataset_metric_extra_{time.strftime('%Y%m%d')}.json"
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "pairs"}, indent=1))


if __name__ == "__main__":
    main()
