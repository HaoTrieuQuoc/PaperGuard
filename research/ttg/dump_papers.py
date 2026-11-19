"""Dump whole train-split PAPERS whose tables repeat a (model, metric) pair across tables, so written sentences can
target cross-table / same-column disambiguation. Tables already used in written/ are still shown (context) but marked.
  python dump_papers.py <n_papers> <seed> <out>"""
import collections, json, random, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
SEEN = HERE / "written" / ".seen_papers"
seen = {l.strip() for l in open(SEEN, encoding="utf-8")} if SEEN.exists() else set()
used_tabs = set()
for f in (HERE / "written").glob("*.txt"):
    for l in open(f, encoding="utf-8"):
        if l.startswith("#"): used_tabs.add(tuple(l[1:].split()[:2]))
f = lambda t, k: (re.search(k + r": ([^|]*)", t) or [None, ""])[1].strip().lower()
P = collections.defaultdict(lambda: collections.defaultdict(list))
for l in open(HERE.parent / "datasets/TTG_v1/cells.jsonl", encoding="utf-8"):
    c = json.loads(l)
    if c["split"] == "train": P[c["pid"]][c["table_id"]].append(c)
good = []
for pid, tabs in P.items():
    if pid in seen or not (2 <= len(tabs) <= 8): continue
    ok = {t: cs for t, cs in tabs.items() if 2 <= len({c["row"] for c in cs}) <= 30 and len({c["col"] for c in cs}) <= 14
          and sum(c["decimals"] > 0 for c in cs) >= 0.3 * len(cs)}
    if len(ok) < 2: continue
    mm = collections.defaultdict(set)
    for t, cs in ok.items():
        for c in cs:
            if f(c["text"], "model") and f(c["text"], "metric"): mm[(f(c["text"], "model"), f(c["text"], "metric"))].add(t)
    if sum(len(v) > 1 for v in mm.values()) >= 2: good.append(pid)
random.seed(int(sys.argv[2])); pick = random.sample(sorted(good), min(int(sys.argv[1]), len(good)))
with open(SEEN, "a", encoding="utf-8") as sf:
    for p in pick: sf.write(p + "\n")
with open(sys.argv[3], "w", encoding="utf-8") as out:
    for pid in pick:
        out.write(f"######## PAPER {pid}\n")
        for t, cs in sorted(P[pid].items()):
            cs = sorted(cs, key=lambda c: (c["row"], c["col"]))
            mark = " (used before)" if (pid, t) in used_tabs else ""
            out.write(f"# {pid} {t}{mark} | {cs[0]['text'].split('caption: ')[-1][:220]}\n")
            cols = {}
            for c in cs: cols.setdefault(c["col"], " › ".join(c["col_path"]))
            out.write("cols: " + " || ".join(f"C{j}={v}" for j, v in sorted(cols.items())) + "\n")
            byr = collections.defaultdict(list)
            for c in cs: byr[c["row"]].append(c)
            for r, rc in sorted(byr.items())[:30]:
                out.write(f"R{r} [{' › '.join(rc[0]['row_path'])[:90]}]: " + "  ".join(f"C{c['col']}={c['value_text']}" for c in rc) + "\n")
print(len(good))
