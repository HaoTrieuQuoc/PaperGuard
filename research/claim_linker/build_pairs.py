"""Distant-labelled training queries for the claim ↔ cell linker (paperguard/consistency/linker.py).

  python build_pairs.py <ir_dir> <pdf_dir> <out.jsonl> [--exclude-runs <synth_gt_runs_dir>] [--exclude-ids <tm_ids.txt>]
                        [--jobs <jobs_dir>] [--procs 4]

One query = a value in a body sentence (masked) + its candidate cells (linker.candidate_cells), label:
  * k   the value equals exactly one cell of the paper (same digits) -> that cell
  * 0   NULL: the value equals no cell and is not a likely typo of a candidate (kept for ~35% of such values)
  values equal to several cells are skipped.
Split per paper: "test" = Test_Matcher sources and papers also in the job corpus (never seen in training); the
synthetic benchmark's papers are used except their benchmark sentence; else dev (1 in 10) / train.
A value equal to 2-3 cells gives several positives ("labels").
"""
import argparse
import glob
import hashlib
import io
import json
import contextlib
import os
import re
import sys
import zlib
from multiprocessing import Pool
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2] / "platform" / "backend"
sys.path.insert(0, str(BACKEND / "src"))


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def one(args):
    pid, ir_p, pdf, split, skip_sents = args
    from paperguard.consistency import anchor, linker as L
    from paperguard.consistency.document import attach_labels, sentences, words_from_pdf
    from paperguard.consistency.numbers import near_miss
    from paperguard.consistency.tables import build_tables
    try:
        ir = json.load(open(ir_p, encoding="utf-8"))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            words = words_from_pdf(pdf)
            by_block = attach_labels(ir, words)
            sents = sentences(ir, by_block)
            tables = build_tables(ir, words, pdf)
    except Exception as e:
        return [{"paper": pid, "error": f"{type(e).__name__}: {e}"}]
    if not tables:
        return []
    expand = L.paper_expander(sents)
    abbr = anchor.abbreviations(sents)
    cells =[(t, c) for t in tables for c in t.cells if c.value is not None]
    out = []
    for si, s in enumerate(sents):
        if s.section_kind in L.SKIP_SECTIONS or any(_same_sent(s.text, x) for x in skip_sents):
            continue                                  # the synthetic benchmark's sentence of this paper is never trained on
        for st, en, n in L.eligible_values(s.text):
            if L.in_table_area(s, st, en, tables):
                continue
            cands = L.candidate_cells(n, tables)
            if not cands:
                continue
            equal = [(t, c) for t, c in cells if abs(c.value.value - n.value) < 1e-9 and c.value.decimals == n.decimals
                     and (c.value.sign == "+") == (n.sign == "+")]
            if len(equal) > 3:
                continue                              # a value printed in many cells says nothing about which one
            if equal:
                # an equal number alone is often a coincidence ("10%, 20%, 30% of the data" vs a "20%" cell): the
                # sentence must also share a word with the cell's row label or column header
                sw = anchor._tokens(anchor._expand(s.text, abbr, long=False))
                equal = [(t, c) for t, c in equal
                         if anchor._tokens(expand(f"{c.row_label} {' '.join(c.col_header or [])} {' '.join(c.groups or [])}")) & sw]
                if not equal:
                    continue
            if equal:
                idx = [k for k, (t, c) in enumerate(cands) if any(c is c0 for _, c0 in equal)]
                if len(idx) != len(equal):
                    continue
                label = idx[0] + 1
                labels = [k + 1 for k in idx]
            else:
                if any(near_miss(n, c.value, 1, 1) or anchor._one_digit_off(n, c.value) for _, c in cands):
                    continue                          # maybe a misprint of a cell: not a clean NULL example
                if zlib.crc32(f"{pid}:{si}:{st}".encode()) % 100 >= 35:
                    continue
                label = 0
                labels = [0]
            out.append({"paper": pid, "split": split, "query": L.query_text(s.text, st, en),
                        "value": s.text[st:en], "section": s.section_kind,
                        "cands": [L.cell_text(t, c, expand) for t, c in cands],
                        "cand_vals": [c.text for _, c in cands], "label": label, "labels": labels})
    if split in ("train", "dev") and not skip_sents:   # no template could restate the benchmark's cell
        out += templated(pid, split, tables, sents, expand, L, anchor)
    return out


TEMPLATES = [
    "{row} achieves a {col} of {v}{on}.",
    "On {grp}, {row} obtains {v} {col}.",
    "The {col} of {row}{on} is {v}.",
    "{row} reaches {v} in terms of {col}{on}.",
    "With {row}, we obtain a {col} of {v}{on}.",
    "Compared with the other methods, {row} yields {v} {col}{on}.",
    "As shown in {tab}, {row} attains {v} {col}{on}.",
    "{row} gets {v} ({col}){on}, see {tab}.",
]


def templated(pid, split, tables, sents, expand, L, anchor, per_table=3):
    """Sentences written from a table's own labels ("On CIFAR-10, ResNet-18 obtains [MASK] accuracy."), sometimes
    with the paper's other spelling (long form of an abbreviation, "our method" / the own name for an Ours row)."""
    import random
    rng = random.Random(zlib.crc32(pid.encode()))
    abbr = anchor.abbreviations(sents)
    own = sorted(anchor.own_method_raw(sents))
    out = []
    for t in tables:
        cs = [c for c in t.cells if c.value is not None and (c.value.decimals > 0 or "%" in (c.value.unit or ""))
              and c.row_label and c.col_header and not c.value.std]
        ctx = {}
        for c in cs:                                      # cells whose labels say the same thing are not usable
            ctx.setdefault((c.row_label, tuple(c.col_header), tuple(c.groups)), []).append(c)
        cs = [c for c in cs if len(ctx[(c.row_label, tuple(c.col_header), tuple(c.groups))]) == 1]
        rng.shuffle(cs)
        for c in cs[:per_table]:
            row = anchor._name_of(c.row_label)[0]
            if re.fullmatch(r"(?i)ours?|proposed", row or ""):
                row = rng.choice(own + ["our method", "the proposed method"]) if own else "our method"
            col = next((h for h in reversed(c.col_header) if re.search(r"[A-Za-z]{2}", h)), "")
            if not row or not col:
                continue
            if abbr and rng.random() < 0.4:
                for sf, lf in abbr.items():
                    if re.search(r"(?<![\w-])" + re.escape(sf) + r"(?![\w])", col):
                        col = col.replace(sf, lf)
                    elif re.search(r"(?<![\w-])" + re.escape(sf) + r"(?![\w])", row):
                        row = row.replace(sf, lf)
            grp = " ".join(c.groups) if c.groups else ""
            tpl = rng.choice([x for x in TEMPLATES if grp or "{grp}" not in x])
            q = tpl.format(row=row, col=re.sub(r"[↑↓]", "", col).strip(), v=L.MASK + ("%" if "%" in (c.value.unit or "") else ""),
                           grp=grp, on=(f" on {grp}" if grp else ""), tab=t.label)
            cands = L.candidate_cells(c.value, tables)
            idx = [k for k, (_, x) in enumerate(cands) if x is c]
            if not idx:
                continue
            out.append({"paper": pid, "split": split, "query": q, "value": c.text, "section": "template", "synthetic": True,
                        "cands": [L.cell_text(tt, x, expand) for tt, x in cands],
                        "cand_vals": [x.text for _, x in cands], "label": idx[0] + 1, "labels": [idx[0] + 1]})
    return out


def _same_sent(a, b):
    na, nb = re.sub(r"\W+", "", a.lower()), re.sub(r"\W+", "", b.lower())
    return bool(na) and (na == nb or (len(nb) > 40 and (nb[:60] in na or na[:60] in nb)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ir_dir")
    ap.add_argument("pdf_dir")
    ap.add_argument("out")
    ap.add_argument("--exclude-runs")
    ap.add_argument("--exclude-ids")
    ap.add_argument("--jobs")
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    test = set()
    gt_sent = {}
    if a.exclude_runs:                                # synthetic benchmark: only its sentence is held out
        for p in glob.glob(os.path.join(a.exclude_runs, "*.json")):
            r = json.load(open(p, encoding="utf-8"))
            if "gt" in r:
                gt_sent.setdefault(Path(p).stem, []).append(r["gt"]["sentence"])
    if a.exclude_ids:
        for l in open(a.exclude_ids, encoding="utf-8"):
            m = re.search(r"(978[-\d]+_\d+)_TC", l)
            if m:
                test.add(m.group(1))
    job_sha = set()
    if a.jobs:
        for jp in glob.glob(os.path.join(a.jobs, "*", "job.json")):
            try:
                job_sha.add(json.load(open(jp, encoding="utf-8")).get("sha256"))
            except Exception:
                pass
    tasks = []
    for ir_p in sorted(glob.glob(os.path.join(a.ir_dir, "*.json"))):
        pid = Path(ir_p).stem
        pdf = os.path.join(a.pdf_dir, pid + ".pdf")
        if not os.path.exists(pdf):
            continue
        if pid in test or (job_sha and sha(pdf) in job_sha):
            split = "test"
        else:
            split = "dev" if zlib.crc32(pid.encode()) % 10 == 0 else "train"
        tasks.append((pid, ir_p, pdf, split, gt_sent.get(pid, [])))
    if a.limit:
        tasks = tasks[:a.limit]
    from collections import Counter
    cnt = Counter(t[3] for t in tasks)
    print("papers per split:", dict(cnt), flush=True)
    n_q = Counter()
    with open(a.out, "w", encoding="utf-8") as f, Pool(a.procs) as pool:
        for k, recs in enumerate(pool.imap_unordered(one, tasks, chunksize=2)):
            for r in recs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
                if "error" not in r:
                    n_q[(r["split"], "null" if r["label"] == 0 else "link")] += 1
            if (k + 1) % 25 == 0:
                print(f"[{k + 1}/{len(tasks)}] {dict(n_q)}", flush=True)
    print("done", dict(n_q))


if __name__ == "__main__":
    main()
