"""Check that every '@k' directive in review/<split>/*_fix.txt names sentences that contain its text."""
import re, sys
from pathlib import Path
import review as RV

split = sys.argv[1] if len(sys.argv) > 1 else "test"
bad = 0
for fix in sorted((RV.REV / split).glob("*_fix.txt")):
    draft = fix.with_name(fix.name.replace("_fix.txt", ".txt"))
    lines = {}
    for l in open(draft, encoding="utf-8"):
        if not l.startswith("#") and l.strip():
            k, body = l.rstrip("\n").split("\t", 1)
            lines[int(k)] = RV.unmark(body)[0]
    for l in open(fix, encoding="utf-8"):
        if not l.startswith("!") or " @" not in l:
            continue
        cmd, _, arg = l.strip()[1:].partition(" ")
        arg, _, at = arg.partition(" @")
        text = arg.rsplit("|", 2 if cmd == "relabel" else 1)[0]
        rx = text if cmd == "addre" else r"(?<![\w-])" + re.escape(text) + r"(?![\w-]|\.\d)"
        for k in map(int, at.split(",")):
            if k not in lines or not re.search(rx, lines[k]):
                bad += 1
                print(f"{fix.name}: {l.strip()}  -> k {k} has no match")
print("bad directives:", bad)
