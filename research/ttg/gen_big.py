"""Big-table coverage sentences from hand-written specs.

A spec (written/big_specs/*.json, list of objects) gives, per table, the clean meaning of each row and column:
  {"pid", "table_id", "ctx": "On Human3.6M under Protocol #2", "what": "a PA-MPJPE", "unit": " mm",
   "rows": {"1": "Moreno", ...}, "cols": {"0": "Directions", ...}, "col_lists": [0, 5]}
Every existing cell of a listed row x listed column is mentioned at least once (row-wise list sentences, chunks of
<= 6 values). Columns in "col_lists" also get column-wise list sentences (cells mentioned a second time in another
context). Values are copied verbatim from the parsed cell. Output: written/batch_big_<spec>.txt (compact format),
validated by convert_written.py like any other batch.
  python gen_big.py written/big_specs/b01.json"""
import json, random, re, sys
from collections import defaultdict
from pathlib import Path
HERE = Path(__file__).resolve().parent
cells = defaultdict(dict)
for l in open(HERE.parent / "datasets/TTG_v1/cells.jsonl", encoding="utf-8"):
    c = json.loads(l)
    cells[(c["pid"], c["table_id"])][(c["row"], c["col"])] = c["value_text"].strip()

def join(xs):
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]

ROW_T = [
    "{ctx}, {row} obtains {what} of {vals}{unit} on {names}, respectively.",
    "{row} reaches {pairs}{tail}.",
    "{ctx}, {row} achieves {pairs}.",
    "{ctx}, the results of {row} are {vals}{unit} for {names}, respectively.",
    "For {row}, we measure {pairs}{tail}.",
]
COL_T = [
    "{ctx}, on {col} we obtain {pairs}.",
    "On {col}, {rowsnames} obtain {vals}{unit}, respectively{tail}.",
]

def tidy(text):
    text = re.sub(r"\.\.$", ".", re.sub(r"\s+", " ", text).strip())
    return text[0].upper() + text[1:]


def main(spec_path):
    rng = random.Random(hash(Path(spec_path).stem) % 1000)
    specs = json.load(open(spec_path, encoding="utf-8"))
    out = HERE / "written" / f"batch_big_{Path(spec_path).stem}.txt"
    lines, n = [], 0
    for s in specs:
        tab = cells[(s["pid"], s["table_id"])]
        unit, ctx, what = s.get("unit", ""), s["ctx"], s["what"]
        tail = f" {ctx[0].lower() + ctx[1:]}" if ctx else ""
        lines.append(f"# {s['pid']} {s['table_id']}")
        rows = {int(k): v for k, v in s["rows"].items()}
        cols = {int(k): v for k, v in s["cols"].items()}
        for r, rname in rows.items():
            present = [c for c in cols if (r, c) in tab]
            for i in range(0, len(present), 6):
                chunk = present[i:i + 6]
                marks = [f"{{{tab[(r, c)]}:r{r}c{c}}}" for c in chunk]
                names = [cols[c] for c in chunk]
                pool = [x for x in ROW_T if (ctx or "{ctx}" not in x) and (what or "{what}" not in x)]
                t = rng.choice(pool if len(chunk) > 1 else ROW_T[1:2])
                if s.get("names_are") == "systems":
                    pairs = join([f"{m}{unit} for {nm}" for m, nm in zip(marks, names)])
                elif s.get("names_are") == "metrics":
                    pairs = join([f"{nm} of {m}{unit}" for m, nm in zip(marks, names)])
                else:
                    pairs = join([f"{m}{unit} on {nm}" for m, nm in zip(marks, names)])
                text = t.format(ctx=ctx, row=rname, what=what, vals=join(marks), unit=unit, names=join(names),
                                pairs=pairs, tail=(" " + ctx[0].lower() + ctx[1:]) if ctx else "")
                lines.append(f"list_row |  | {tidy(text)}")
                n += len(chunk)
        for c in s.get("col_lists", []):
            present = [r for r in rows if (r, c) in tab]
            for i in range(0, len(present), 6):
                chunk = present[i:i + 6]
                marks = [f"{{{tab[(r, c)]}:r{r}c{c}}}" for r in chunk]
                t = rng.choice([x for x in COL_T if ctx or "{ctx}" not in x])
                pairs = join([f"{m}{unit} for {rows[r]}" for m, r in zip(marks, chunk)])
                text = t.format(ctx=ctx, what=what, col=cols[c], pairs=pairs, rowsnames=join([rows[r] for r in chunk]),
                                vals=join(marks), unit=unit, tail=(", " + ctx[0].lower() + ctx[1:]) if ctx else "")
                lines.append(f"list_col |  | {tidy(text)}")
                n += len(chunk)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(out.name, "mentions", n)

if __name__ == "__main__":
    main(sys.argv[1])
