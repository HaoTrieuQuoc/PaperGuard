"""Dump large, cleanly parsed train-split tables (many cells) so that sentences can cover EVERY cell.
  python dump_big.py <n> <seed> <out>      (marks the tables in written/.seen_big)
  python dump_big.py --coverage            per-table share of cells linked by written sentences (big tables)"""
import collections, json, random, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
SEEN = HERE / "written" / ".seen_big"
T = collections.defaultdict(list)
for l in open(HERE.parent / "datasets/TTG_v1/cells.jsonl", encoding="utf-8"):
    c = json.loads(l)
    if c["split"] == "train": T[(c["pid"], c["table_id"])].append(c)
NUM = re.compile(r"-?\d[\d,]*(\.\d+)?%?")
def clean(cs):
    rows = {c["row"] for c in cs}; cols = {c["col"] for c in cs}
    if len(cs) < 36 or len(rows) < 5 or len(cols) < 4: return False
    if sum(bool(NUM.fullmatch(c["value_text"].strip())) for c in cs) < 0.95 * len(cs): return False
    if sum(bool(c["row_path"] and c["row_path"][-1].strip()) for c in cs) < 0.95 * len(cs): return False
    if sum(bool("".join(c["col_path"]).strip()) for c in cs) < 0.95 * len(cs): return False
    return True
if sys.argv[1] == "--coverage":
    lab = collections.Counter(); 
    for l in open(HERE.parent / "datasets/TTG_written_v1/mentions.jsonl", encoding="utf-8"):
        m = json.loads(l)
        if m["label"] != "NONE": lab[m["label"]] += 1
    seen = [tuple(l.split()) for l in open(SEEN, encoding="utf-8")] if SEEN.exists() else []
    tot = cov = 0
    for k in seen:
        cs = T[k]; n = sum(lab[c["cell_id"]] > 0 for c in cs); tot += len(cs); cov += n
        print(f"{k[0]} {k[1]}: {n}/{len(cs)}")
    print("overall", cov, "/", tot)
    sys.exit()
seen = {tuple(l.split()) for l in open(SEEN, encoding="utf-8")} if SEEN.exists() else set()
good = sorted(k for k, cs in T.items() if k not in seen and clean(cs))
random.seed(int(sys.argv[2])); pick = random.sample(good, min(int(sys.argv[1]), len(good)))
with open(SEEN, "a", encoding="utf-8") as sf:
    for k in pick: sf.write(f"{k[0]} {k[1]}\n")
with open(sys.argv[3], "w", encoding="utf-8") as out:
    for k in pick:
        cs = sorted(T[k], key=lambda c: (c["row"], c["col"]))
        out.write(f"# {k[0]} {k[1]} | {cs[0]['text'].split('caption: ')[-1][:200]}\n")
        cols = {}
        for c in cs: cols.setdefault(c["col"], " > ".join(c["col_path"]))
        out.write("cols: " + " || ".join(f"C{j}={v}" for j, v in sorted(cols.items())) + "\n")
        byr = collections.defaultdict(list)
        for c in cs: byr[c["row"]].append(c)
        for r, rc in sorted(byr.items()):
            vals = "  ".join(f"C{c['col']}={c['value_text']}" for c in rc)
            if "--labels" in sys.argv:   # row label, present columns and the first value only (enough for a spec)
                vals = f"cols={','.join(str(c['col']) for c in rc)} first={rc[0]['value_text']}"
            out.write(f"R{r} [{' > '.join(rc[0]['row_path'])[:80]}]: " + vals + "\n")
print(len(good), "eligible")
