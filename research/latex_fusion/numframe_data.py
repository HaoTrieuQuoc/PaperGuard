"""P1: NumFrame training data from the PDF+LaTeX pairs (LaTeX-first: LaTeX sentences, LaTeX table cells).

  python numframe_data.py      -> research/datasets/NumFrame_v1/{train,select}.jsonl, summary.json, samples.txt

Input: the LaTeX-mode dumps of stages.py (LatexPDF_v1/stages/<split>/<pid>.pkl). Dev papers train, val papers
select the checkpoint. Test is never read.

A number of a body sentence (decimal or %) is linked to a LaTeX table cell when (distant, as TTG_latex_v1):
  * exactly one cell holds the value (a short value, < 3 digits, also needs a field of the cell named nearby), or
  * several do and exactly one names the most fields (>= 1) in the sentence or the previous one;
  a value said as a gain only matches signed cells.
The cell's fields are then projected onto the previous sentence + the sentence (numframe.same matching: case,
hyphens, [CITE], arrows ignored), nearest the number first:
  MODEL    the row's method name (semantics) or the row label without citation / parentheses; for a row of the
           proposed method also "ours", "our method", "the proposed approach" ...
  DATASET  the column's dataset, the column groups above the metric, the row groups
  METRIC   the column's metric or its last header
  COND     the row's condition / variant
Every example is written in numframe.frame_input's format with its char spans, so training and inference read the
same text. Only numbers with at least one projected span are kept.
"""
from __future__ import annotations

import json, pickle, random, re, sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "platform" / "backend" / "src"))
from paperguard.consistency import numframe as NF, value_first as VF, ttg_linker as TL        # noqa: E402
from paperguard.consistency.anchor import num_agree, _tokens, _name_of                         # noqa: E402
from paperguard.consistency.vocab import OURS_LABEL_RE                                          # noqa: E402

DUMP = ROOT / "research" / "datasets" / "LatexPDF_v1" / "stages"
OUT = ROOT / "research" / "datasets" / "NumFrame_v1"
TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9\-+.@/']*[A-Za-z0-9+%]|[A-Za-z0-9]")


def nslot(c: dict, W: set) -> int:
    tk = c["tokens"]
    b = _tokens(tk.get("base") or "")
    n = int(bool(b) and b <= W)
    for f in ("dataset", "condition", "variant", "metric"):
        t = tk.get(f) or set()
        n += int(bool(t) and t <= W)
    return n


def fields(c: dict) -> dict:
    hdr = [h for h in (c["col_header"] or []) if h and h.strip()]
    out = {"MODEL": [c["model"], _name_of(NF.clean(c["row_label"] or ""))[0]],
           "DATASET": [c["dataset"]] + hdr[:-1] + list(c["groups"] or []),
           "METRIC": [c["metric"]] + hdr[-1:],
           "COND": [c["condition"], c["variant"]]}
    seen = set()
    for t in ("MODEL", "METRIC", "DATASET", "COND"):
        keep = []
        for x in out[t]:
            x = NF.clean(x or "")
            sq = NF.squash(x)
            if len(sq) < 2 or sq in seen or len(x) > 60:
                continue
            seen.add(sq)
            keep.append(x)
        out[t] = keep
    return out


def find(seg: str, cand: str) -> list[tuple[int, int]]:
    toks = [(m.start(), m.end()) for m in TOKEN.finditer(seg)]
    target = NF.squash(cand)
    n = len(NF.toks(cand)) or 1
    hits = []
    for i in range(len(toks)):
        for w in range(1, min(n + 2, 9)):
            if i + w > len(toks):
                break
            a, b = toks[i][0], toks[i + w - 1][1]
            if NF.squash(seg[a:b]) == target:
                hits.append((a, b))
    return hits


def project(prev: str, sent: str, s: int, e: int, c: dict) -> list[dict]:
    text, p_off, s_off = NF.frame_input(prev, sent, s, e)
    spans, used = [], []
    f = fields(c)
    ours = bool(OURS_LABEL_RE.search(c["row_label"] or "")) or any(OURS_LABEL_RE.search(g or "") for g in c["groups"] or [])
    for typ in ("MODEL", "DATASET", "METRIC", "COND"):
        best = None
        cands = [(x, False) for x in f[typ]]
        if typ == "MODEL" and ours:
            cands.append((None, True))
        for x, is_ours in cands:
            for seg, which in ((sent, "sent"), (prev or "", "prev")):
                hits = [m.span() for m in NF.OURS_PHRASE.finditer(seg)] if is_ours else find(seg, x)
                for a, b in hits:
                    if which == "sent":
                        if not (b <= s or a >= e):
                            continue
                        dist = min(abs(a - e), abs(b - s))
                        ta, tb = NF.map_sent(a, s, e, s_off), NF.map_sent(b, s, e, s_off)
                    else:
                        ma, mb = NF.map_prev(a, prev), NF.map_prev(b, prev)
                        if ma is None or p_off < 0:
                            continue
                        dist = 10_000 + (len(prev) - b)
                        ta, tb = ma + p_off, mb + p_off
                    if any(not (tb <= u or ta >= v) for u, v in used):
                        continue
                    if best is None or dist < best[0]:
                        best = (dist, ta, tb)
        if best:
            used.append((best[1], best[2]))
            spans.append({"type": typ, "start": best[1], "end": best[2], "text": text[best[1]:best[2]]})
    return spans


def ttg_examples(stats: Counter) -> list[dict]:
    """Natural TTG_v1 links (799 LNCS PDFs; tiers strong / strong_disamb / medium; TTG train + dev splits only, never
    its test or excluded_v2 = Test_Matcher papers, never a val / test paper of this study), same projection."""
    ttg = ROOT / "research" / "datasets" / "TTG_v1"
    sp = json.load(open(HERE / "splits.json"))
    hold = set(sp["val"]) | set(sp["test"])
    ment = [json.loads(l) for l in open(ttg / "mentions.jsonl", encoding="utf-8")]
    ment = [m for m in ment if m["tier"] in ("strong", "strong_disamb", "medium") and m["split"] in ("train", "dev")
            and m["pid"] not in hold]
    need = {m["label"] for m in ment}
    cells = {}
    for l in open(ttg / "cells_v2.jsonl", encoding="utf-8"):
        c = json.loads(l)
        if c["cell_id"] in need:
            cells[c["cell_id"]] = c
    out = []
    for m in ment:
        c = cells.get(m["label"])
        if c is None or "[NUM]" not in m["text"]:
            continue
        s = m["text"].index("[NUM]")
        sent = m["text"].replace("[NUM]", m["value_text"], 1)
        e = s + len(m["value_text"])
        if TL.table_like(sent):
            stats["ttg_table_like"] += 1
            continue
        kv = dict(re.findall(r"\| (model|variant|dataset|metric|condition): ([^|]*)", c["text"]))
        rp, cp = c.get("row_path") or [], c.get("col_path") or []
        cell = {"row_label": rp[-1] if rp else "", "groups": rp[:-1], "col_header": cp,
                "model": kv.get("model", "").strip() or None, "dataset": kv.get("dataset", "").strip() or None,
                "metric": kv.get("metric", "").strip() or None, "condition": kv.get("condition", "").strip() or None,
                "variant": kv.get("variant", "").strip() or None, "table_label": c.get("table_label")}
        prev = m.get("prev") or ""
        spans = project(prev, sent, s, e, cell)
        if not spans:
            stats["ttg_no_span"] += 1
            continue
        text, _, _ = NF.frame_input(prev, sent, s, e)
        stats["ttg_examples"] += 1
        for x in spans:
            stats[f"ttg_span_{x['type']}"] += 1
        out.append({"pid": m["pid"], "sent": m["mention_id"], "text": text, "spans": spans, "cell": cell,
                    "source": "ttg_v1_" + m["tier"]})
    return out


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    stats = Counter()
    rows = {"train": [], "select": []}
    for split, part in (("dev", "train"), ("val", "select")):
        for f in sorted((DUMP / split).glob("*.pkl")):
            d = pickle.load(open(f, "rb"))
            cells = list(d["cells"].values())
            if not cells:
                continue
            signed = [bool(VF.SIGNED.match(c["text"])) for c in cells]
            prev = ""
            for j, st in enumerate(d["sents"]):
                if TL.table_like(prev):
                    prev = ""
                if st["section"] in TL.SKIP_SECTIONS or TL.table_like(st["text"]):
                    stats["table_like_sentences"] += 1
                    prev = st["text"]
                    continue
                W = st["words"] | st["words_prev"]
                for s, e, n in st["values"]:
                    if not (n.decimals > 0 or TL.unit_of(n) == "%") or n.bound or n.std:
                        continue
                    stats["numbers"] += 1
                    gain = VF.is_gain(st["text"], s, e)
                    ag = [i for i, c in enumerate(cells) if signed[i] == gain and num_agree(n, c["num"])]
                    if not ag:
                        stats["no_cell"] += 1
                        continue
                    ns = {i: nslot(cells[i], W) for i in ag}
                    short = len(re.sub(r"\D", "", n.text.split("±")[0])) < 3
                    if len(ag) == 1:
                        i = ag[0]
                        if short and ns[i] < 1:
                            stats["skip_short_unnamed"] += 1
                            continue
                    else:
                        best = max(ns.values())
                        top = [i for i in ag if ns[i] == best]
                        if best < 1 or len(top) > 1:
                            stats["skip_ambiguous"] += 1
                            continue
                        i = top[0]
                    spans = project(prev, st["text"], s, e, cells[i])
                    if not spans:
                        stats["linked_no_span"] += 1
                        continue
                    text, _, _ = NF.frame_input(prev, st["text"], s, e)
                    stats[f"{part}_examples"] += 1
                    for sp in spans:
                        stats[f"{part}_span_{sp['type']}"] += 1
                    rows[part].append({"pid": d["pdf_id"], "sent": j, "text": text, "spans": spans,
                                       "cell": {k: cells[i][k] for k in ("table_label", "row_label", "col_header", "model",
                                                                          "dataset", "metric", "condition", "variant")}})
                prev = st["text"]
    rows["train"] += ttg_examples(stats)
    for part, rs in rows.items():
        with open(OUT / f"{part}.jsonl", "w", encoding="utf-8") as fo:
            for r in rs:
                fo.write(json.dumps(r, ensure_ascii=False) + "\n")
    rng = random.Random(1)
    with open(OUT / "samples.txt", "w", encoding="utf-8") as fo:
        for r in rng.sample(rows["train"], min(40, len(rows["train"]))):
            t = r["text"]
            marked = t
            for sp in sorted(r["spans"], key=lambda x: -x["start"]):
                marked = marked[:sp["start"]] + f"[{sp['type']}: " + marked[sp["start"]:sp["end"]] + "]" + marked[sp["end"]:]
            fo.write(marked + "\n   cell: " + json.dumps(r["cell"], ensure_ascii=False) + "\n\n")
    summ = {"stats": dict(stats), "n": {k: len(v) for k, v in rows.items()}, "labels": NF.LABELS}
    (OUT / "summary.json").write_text(json.dumps(summ, indent=1), encoding="utf-8")
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    build()
