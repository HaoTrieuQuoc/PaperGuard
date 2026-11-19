"""Dump clean train-split tables (compact view) to write sentences from. python dump_tables.py <n> <seed> <out>"""
import collections, json, random, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
used = set()
for f in (HERE / "written").glob("*"):
    for l in open(f, encoding="utf-8"):
        if l.startswith("#"): used.add(tuple(l[1:].split()[:2]))
        elif l.startswith("{"):
            d = json.loads(l); used.add((d["pid"], d["table_id"]))
SEEN = HERE / "written" / ".seen_tables"
if SEEN.exists():
    used |= {tuple(l.split()[:2]) for l in open(SEEN, encoding="utf-8") if l.strip()}
T = collections.defaultdict(list)
for l in open(HERE.parent / "datasets/TTG_v1/cells.jsonl", encoding="utf-8"):
    c = json.loads(l)
    if c["split"] == "train": T[(c["pid"], c["table_id"])].append(c)
good = []
for k, cs in T.items():
    if k in used: continue
    rows = {c["row"] for c in cs}; cols = {c["col"] for c in cs}
    if not (2 <= len(rows) <= 25 and 2 <= len(cols) <= 12): continue
    if any(re.search(r"\d \. \d", c["value_text"]) for c in cs): continue
    if sum(c["decimals"] > 0 for c in cs) < 0.4 * len(cs): continue
    if sum(bool(c["row_path"] and c["row_path"][-1].strip()) for c in cs) < 0.8 * len(cs): continue
    if sum(bool(c["col_path"] and "".join(c["col_path"]).strip()) for c in cs) < 0.7 * len(cs): continue
    good.append(k)
random.seed(int(sys.argv[2])); pick = random.sample(sorted(good), min(int(sys.argv[1]), len(good)))
with open(SEEN, "a", encoding="utf-8") as sf:
    for k in pick:
        sf.write(f"{k[0]} {k[1]}" + chr(10))
with open(sys.argv[3], "w", encoding="utf-8") as out:
    for k in pick:
        cs = sorted(T[k], key=lambda c: (c["row"], c["col"]))
        out.write(f"# {k[0]} {k[1]} | {cs[0]['text'].split('caption: ')[-1][:200]}\n")
        cols = {}
        for c in cs: cols.setdefault(c["col"], " › ".join(c["col_path"]))
        out.write("cols: " + " || ".join(f"C{j}={v}" for j, v in sorted(cols.items())) + "\n")
        byr = collections.defaultdict(list)
        for c in cs: byr[c["row"]].append(c)
        for r, rc in sorted(byr.items()):
            out.write(f"R{r} [{' › '.join(rc[0]['row_path'])[:90]}]: " + "  ".join(f"C{c['col']}={c['value_text']}" for c in rc) + "\n")
print(len(good))
