"""Whole-paper hand labelling for Model 1 (one paper at a time) with per-label name dictionaries.

  python paper_label.py export --split test --i 0     -> review/<split>/<NN>_<pid>.txt  (draft of every sentence)
  python paper_label.py import --split test --i 0     -> data/hand_<split>.jsonl (+ dictionary update)
  python paper_label.py status --split test

Draft = silver spans (build_silver.py) + names from the dictionaries, as [span|LABEL] markup.
The labeller reads the whole draft and writes the corrected lines only, into review/<split>/<NN>_<pid>_fix.txt:
    <k> <TAB> <sentence with corrected markup>
Lines not in the fix file keep the draft labels. The plain text of a line must not change.

Dictionaries (dict/<scope>.json: label -> sorted names) grow from every imported paper:
    dict/train.json  from dev + val papers   -> may feed the silver labeller and the model
    dict/test.json   from test papers        -> EVALUATION ONLY: used to draft other test papers, never for dev/val,
                                                 never for the silver labeller, never for training
A test draft uses train + test dictionaries; a dev / val draft uses the train dictionary only.
"""
from __future__ import annotations

import argparse, json, re
from pathlib import Path

import review as RV

HERE = Path(__file__).resolve().parent
DICT = HERE / "dict"
NAMED = ("DATASET", "MODEL", "METRIC", "OPTIMIZER", "HPARAM_NAME")
SCOPE = {"dev": "train", "val": "train", "test": "test"}


def load_rows(split):
    return [json.loads(l) for l in open(RV.DATA / f"silver_{split}.jsonl", encoding="utf-8")]


def papers(rows):
    order, by = [], {}
    for i, r in enumerate(rows):
        if r["pid"] not in by:
            order.append(r["pid"]); by[r["pid"]] = []
        by[r["pid"]].append(i)
    return order, by


def load_dict(scope):
    f = DICT / f"{scope}.json"
    return json.load(open(f, encoding="utf-8")) if f.exists() else {l: [] for l in NAMED}


def dict_spans(text, spans, dicts):
    """add dictionary names (case-sensitive, whole word, >= 3 chars) where no span is yet."""
    taken = [(s["s"], s["e"]) for s in spans]
    for d in dicts:
        for lab, names in d.items():
            for nm in sorted(names, key=len, reverse=True):
                if len(nm) < 3 or nm.islower():          # generic lower-case words ("accuracy") are not drafted
                    continue
                for m in re.finditer(r"(?<![\w-])" + re.escape(nm) + r"(?![\w-]|\.\d)", text):
                    if not any(a < m.end() and m.start() < b for a, b in taken):
                        spans.append({"s": m.start(), "e": m.end(), "label": lab, "src": "dict"})
                        taken.append((m.start(), m.end()))
    return spans


def paths(split, i, pid):
    d = RV.REV / split
    d.mkdir(parents=True, exist_ok=True)
    stem = f"{i:02d}_{pid}"
    return d / f"{stem}.txt", d / f"{stem}_fix.txt"


def export(split, i):
    rows = load_rows(split)
    order, by = papers(rows)
    pid = order[i]
    dicts = [load_dict("train")] + ([load_dict("test")] if split == "test" else [])
    draft, _ = paths(split, i, pid)
    import sys
    sys.path.insert(0, str(HERE.parents[1] / "latex_fusion"))
    import unified as U
    title = json.load(open(U.OUT / "latex" / f"{pid}.json", encoding="utf-8"))["title"]
    with open(draft, "w", encoding="utf-8") as f:
        f.write(f"# {split} paper {i}: {pid} | {title}\n")
        for j in by[pid]:
            r = rows[j]
            spans = dict_spans(r["text"], [dict(s) for s in r["spans"]], dicts)
            f.write(f"{r['k']}\t{RV.mark(r['text'], spans)}\n")
    print(f"{draft.name}: {len(by[pid])} sentences")


def do_import(split, i):
    rows = load_rows(split)
    order, by = papers(rows)
    pid = order[i]
    draft, fix = paths(split, i, pid)
    byk = {rows[j]["k"]: rows[j] for j in by[pid]}
    lines = {}
    for l in open(draft, encoding="utf-8"):
        if not l.startswith("#") and l.strip():
            k, body = l.rstrip("\n").split("\t", 1)
            lines[int(k)] = body
    nfix = 0
    if fix.exists():
        flines = [l.rstrip("\n") for l in open(fix, encoding="utf-8")]
        # paper-wide directives first:  !drop text|LAB   !add text|LAB   !relabel text|OLD|NEW   [@k1,k2,...]
        for l in flines:
            if not l.startswith("!"):
                continue
            cmd, _, arg = l[1:].partition(" ")
            arg, _, at = arg.partition(" @")
            only = {int(x) for x in at.split(",")} if at else None
            parts = arg.rsplit("|", 2 if cmd == "relabel" else 1)   # the text itself may contain "|" (addre)
            for k in lines:
                if only is not None and k not in only:
                    continue
                plain, spans = RV.unmark(lines[k])
                if cmd == "drop":
                    spans = [s for s in spans if not (plain[s["s"]:s["e"]] == parts[0] and s["label"] == parts[1])]
                elif cmd == "relabel":
                    for s in spans:
                        if plain[s["s"]:s["e"]] == parts[0] and s["label"] == parts[1]:
                            s["label"] = parts[2]
                elif cmd in ("add", "addre"):              # addre: the text is a regular expression
                    rx = parts[0] if cmd == "addre" else r"(?<![\w-])" + re.escape(parts[0]) + r"(?![\w-]|\.\d)"
                    for m in re.finditer(rx, plain):
                        spans = [s for s in spans if not (s["s"] < m.end() and m.start() < s["e"])]
                        spans.append({"s": m.start(), "e": m.end(), "label": parts[1]})
                else:
                    raise ValueError(f"{fix.name}: unknown directive {l}")
                lines[k] = RV.mark(plain, spans)
        for l in flines:
            if l.startswith("#") or l.startswith("!") or not l.strip():
                continue
            k, body = l.split("\t", 1)
            assert int(k) in lines, f"{fix.name}: unknown k {k}"
            lines[int(k)] = body; nfix += 1
    out = []
    for k, body in lines.items():
        plain, spans = RV.unmark(body)
        ref = byk[k]["text"].replace("\t", " ").replace("\n", " ")
        assert plain == ref, f"{pid} k {k}: text changed\n{plain}\n{ref}"
        out.append({"pid": pid, "k": k, "section": byk[k]["section"], "text": byk[k]["text"], "spans": spans,
                    "checked_by": "claude"})
    # replace this paper in data/hand_<split>.jsonl
    hf = RV.DATA / f"hand_{split}.jsonl"
    keep = [json.loads(l) for l in open(hf, encoding="utf-8")] if hf.exists() else []
    keep = [x for x in keep if x["pid"] != pid] + out
    with open(hf, "w", encoding="utf-8") as f:
        for x in keep:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    # grow the dictionary of this split's scope
    scope = SCOPE[split]
    d = load_dict(scope)
    new = 0
    for x in out:
        for s in x["spans"]:
            if s["label"] in NAMED:
                nm = x["text"][s["s"]:s["e"]]
                if len(nm) >= 3 and nm not in d[s["label"]]:
                    d[s["label"]].append(nm); new += 1
    DICT.mkdir(exist_ok=True)
    json.dump({l: sorted(v) for l, v in d.items()}, open(DICT / f"{scope}.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=0)
    print(f"{pid}: {len(out)} sentences imported ({nfix} corrected lines), +{new} names -> dict/{scope}.json")


def status(split):
    rows = load_rows(split)
    order, _ = papers(rows)
    hf = RV.DATA / f"hand_{split}.jsonl"
    done = {json.loads(l)["pid"] for l in open(hf, encoding="utf-8")} if hf.exists() else set()
    print(f"{split}: {len(done)}/{len(order)} papers labelled")
    for i, p in enumerate(order):
        print(f"  {i:2d} {p} {'done' if p in done else ''}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["export", "import", "status"])
    ap.add_argument("--split", required=True, choices=["dev", "val", "test"])
    ap.add_argument("--i", type=int, default=0)
    a = ap.parse_args()
    {"export": lambda: export(a.split, a.i), "import": lambda: do_import(a.split, a.i),
     "status": lambda: status(a.split)}[a.cmd]()
