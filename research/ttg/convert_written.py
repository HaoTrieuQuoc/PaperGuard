"""Written sentences (research/ttg/written/*.jsonl) -> TTG mentions, validated against the real cells.

Each input line: {pid, table_id, style, prev, text, mentions: [{value, cell: "r<row>c<col>" | null}]}.
Checks: every value is found in the text (in order), the labelled cell exists in TTG_v1/cells.jsonl and its
printed value agrees with the stated one (num_agree: rounding of the printed digits). A failing line is reported
and dropped, never fixed silently. Output: one record per mention, value masked as [NUM] (same shape as TTG_v1).

  python convert_written.py [--cells ../datasets/TTG_v1/cells.jsonl] [--out ../datasets/TTG_written_v1]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "platform" / "backend" / "src"))

from paperguard.consistency.anchor import num_agree  # noqa: E402
from paperguard.consistency.numbers import parse_number  # noqa: E402


MARK = re.compile(r"\{([^{}:]+):(r\d+c\d+|-)\}")


def iter_written(d: Path):
    """(file, line no, record) from *.jsonl and the compact *.txt format:
        # <pid> <table_id>
        <style> | <previous sentence or empty> | <text with {value:r3c0} or {value:-} marks>"""
    for f in sorted(d.glob("*.jsonl")):
        for ln, line in enumerate(open(f, encoding="utf-8"), 1):
            if line.strip():
                yield f, ln, json.loads(line)
    for f in sorted(d.glob("*.txt")):
        pid = tid = None
        for ln, line in enumerate(open(f, encoding="utf-8"), 1):
            line = line.strip()
            if not line:
                continue
            if line.startswith("#"):
                pid, tid = line[1:].split()[:2]
                continue
            parts = [x.strip() for x in line.split("|", 2)]
            style, prev, text = parts if len(parts) == 3 else (parts[0], "", parts[-1])
            ments, clean, last = [], "", 0
            for m in MARK.finditer(text):           # exact spans of the marked values in the unmarked text
                clean += text[last:m.start()]
                ments.append({"value": m.group(1), "cell": None if m.group(2) == "-" else m.group(2),
                              "span": (len(clean), len(clean) + len(m.group(1)))})
                clean += m.group(1)
                last = m.end()
            clean += text[last:]
            yield f, ln, {"pid": pid, "table_id": tid, "style": style, "prev": prev, "text": clean, "mentions": ments}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cells", default=str(HERE.parent / "datasets" / "TTG_v1" / "cells.jsonl"))
    ap.add_argument("--out", default=str(HERE.parent / "datasets" / "TTG_written_v1"))
    a = ap.parse_args()
    cells = {}
    for l in open(a.cells, encoding="utf-8"):
        c = json.loads(l)
        cells[c["cell_id"]] = c
    split_of = {c["pid"]: c["split"] for c in cells.values()}
    vals_of = {}
    for c in cells.values():
        vals_of.setdefault(c["pid"], []).append(parse_number(c["value_text"]))
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    stats, errors, recs = Counter(), [], []
    for f, ln, s in iter_written(HERE / "written"):
        if True:
            where = f"{f.name}:{ln}"
            text, pos, spans, ok = s["text"], 0, [], True
            for m in s["mentions"]:
                i = m["span"][0] if "span" in m else text.find(m["value"], pos)
                if i < 0:
                    errors.append(f"{where}: value {m['value']!r} not found in order")
                    ok = False
                    break
                spans.append((i, i + len(m["value"])))
                pos = i + len(m["value"])
                if m["cell"] is None:
                    v = parse_number(m["value"])
                    if v is not None and any(x is not None and num_agree(v, x) for x in vals_of.get(s["pid"], [])):
                        errors.append(f"{where}: NONE value {m['value']} equals a cell of this paper")
                        ok = False
                        break
                if m["cell"] is not None:
                    cid = f"{s['pid']}#{s['table_id']}:{m['cell']}"
                    c = cells.get(cid)
                    if c is None:
                        errors.append(f"{where}: no cell {cid}")
                        ok = False
                        break
                    if not num_agree(parse_number(m["value"]), parse_number(c["value_text"])):
                        errors.append(f"{where}: {m['value']} != cell {cid} = {c['value_text']}")
                        ok = False
                        break
            if ok and "{" in (s.get("prev") or ""):
                errors.append(f"{where}: value mark inside the previous sentence")
                ok = False
            if ok and split_of.get(s["pid"]) != "train":
                errors.append(f"{where}: paper {s['pid']} is not in the train split")
                ok = False
            if not ok:
                stats["sentences_rejected"] += 1
                continue
            stats["sentences"] += 1
            split = next((c["split"] for c in cells.values() if c["pid"] == s["pid"]), None) \
                if not recs or recs[-1]["pid"] != s["pid"] else recs[-1]["split"]
            for k, (m, (b, e)) in enumerate(zip(s["mentions"], spans)):
                n = parse_number(m["value"])
                label = f"{s['pid']}#{s['table_id']}:{m['cell']}" if m["cell"] else "NONE"
                stats["positives" if m["cell"] else "none"] += 1
                recs.append({"pid": s["pid"], "split": split, "mention_id": f"{f.stem}:{ln}:v{k}",
                             "style": s["style"], "section": "experiments",
                             "text": text[:b] + "[NUM]" + ("%" if "%" in (n.unit or "") else "") + text[e:],
                             "prev": s.get("prev", ""), "value_text": m["value"],
                             "unit": "%" if "%" in (n.unit or "") else "", "decimals": n.decimals,
                             "n_values_in_sentence": len(s["mentions"]), "value_index": k,
                             "label": label, "tier": "written" if m["cell"] else None, "candidates": []})
    with open(out_dir / "mentions.jsonl", "w", encoding="utf-8") as fo:
        for r in recs:
            fo.write(json.dumps(r, ensure_ascii=False) + "\n")
    summary = {"stats": dict(stats), "styles": dict(Counter(r["style"] for r in recs)),
               "splits": dict(Counter(r["split"] for r in recs)), "errors": errors}
    json.dump(summary, open(out_dir / "summary.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(json.dumps(summary, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
