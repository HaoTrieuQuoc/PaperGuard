"""Pair the arXiv LaTeX sources with the Springer PDFs and split the pairs into dev / val / test.

  python pair_split.py [--out research/datasets/LatexPDF_v1] [--seed 2026]

The LaTeX folders are named by arXiv id and the PDFs by Springer id; nothing maps one to the other. Pairs are found by
TF-IDF cosine over all words: the LaTeX side uses every .tex file, the PDF side uses every page. A pair is kept when it
is the mutual best match, its score is above 0.3, and it is 1.5x the second best.

The arXiv source is not the published version, so each pair also records version drift: the share of decimal numbers
in the PDF body (before References) that occur anywhere in the LaTeX.

Splits (by paper):
  test 40 is drawn from the papers that no tuned component has seen as training or tuning data:
    - TTG ranker training: TTG_balanced_v2 train.jsonl and train_natural.jsonl;
    - TTG re-ranking dev: TTG_devnat_v1;
    - platform tuning: Test_Matcher_v2.
  val 20 is drawn from the other papers outside TTG training (it only selects configurations, so tuning papers may
  be in it). dev takes the rest.
  PGLayoutNet (Dataset_800) and the FactTagger distant labels cover the whole corpus, so no paper is unseen by them;
  this is written to the manifest.

Writes pairs.jsonl, splits.json and orphans.json to --out, and a copy of splits.json next to this script.
"""
import argparse, json, random, re
from pathlib import Path

import fitz
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

ROOT = Path(__file__).resolve().parents[2]
D = ROOT / "research" / "datasets"
LT, PD = D / "Latex", D / "Dataset_200_Latex"
PID = re.compile(r"978-3-0\d{2}-\d{5}-\d_\d+")
NUM = re.compile(r"(?<![\d.])\d+\.\d+(?![\d.])")
SEEN = {   # source -> files whose paper ids count as seen
    "ttg_train": [D / "TTG_balanced_v2" / "train.jsonl", D / "TTG_balanced_v2" / "train_natural.jsonl"],
    "ttg_dev_tuning": [D / "TTG_devnat_v1"],
    "test_matcher_v2": [D / "Test_Matcher_v2" / "gt.jsonl"],
}


def rd(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def tex_text(d: Path) -> str:
    return "\n".join(rd(p) for p in sorted(d.rglob("*.tex")))


def pdf_text(p: Path) -> tuple[str, str, int]:
    """(all text, body text before References, pages)"""
    with fitz.open(p) as doc:
        pages = [pg.get_text("text") for pg in doc]
    body = []
    for t in pages:
        body.append(t)
        if re.search(r"(?m)^\s*References\s*$", t):
            break
    return " ".join(pages), " ".join(body), len(pages)


def ids_in(paths) -> set[str]:
    out = set()
    for p in paths:
        files = [p] if p.is_file() else [f for f in p.rglob("*") if f.is_file()]
        for f in files:
            out |= set(PID.findall(rd(f)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(D / "LatexPDF_v1"))
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--n_test", type=int, default=40)
    ap.add_argument("--n_val", type=int, default=20)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    lat_ids = sorted(x.name for x in LT.iterdir() if x.is_dir())
    pdf_ids = sorted(p.stem for p in PD.glob("*.pdf"))
    lat_raw = [tex_text(LT / x) for x in lat_ids]
    pdfs = [pdf_text(PD / f"{s}.pdf") for s in pdf_ids]
    clean = [re.sub(r"\\[a-zA-Z]+\*?", " ", re.sub(r"(?m)(?<![\\])%.*$", " ", t)) for t in lat_raw]
    vec = TfidfVectorizer(token_pattern=r"[A-Za-z][A-Za-z0-9]{2,}", sublinear_tf=True, max_df=0.5)
    X = vec.fit_transform(clean + [p[0] for p in pdfs])
    S = (X[:len(lat_ids)] @ X[len(lat_ids):].T).toarray()

    pairs, orphan_lat = [], []
    for i, lid in enumerate(lat_ids):
        j = int(S[i].argmax())
        top, second = np.sort(S[i])[::-1][:2]
        if not (int(S[:, j].argmax()) == i and top > 0.3 and top > 1.5 * second):
            orphan_lat.append({"latex": lid, "best_pdf": pdf_ids[j], "score": round(float(top), 3)})
            continue
        pn = set(NUM.findall(pdfs[j][1]))
        ln = set(NUM.findall(lat_raw[i]))
        pairs.append({"pdf_id": pdf_ids[j], "latex_id": lid, "match_score": round(float(top), 3),
                      "second_score": round(float(second), 3), "pdf_pages": pdfs[j][2],
                      "pdf_body_numbers": len(pn),
                      "pdf_numbers_in_latex": round(len(pn & ln) / len(pn), 3) if pn else None})
    paired_pdf = {p["pdf_id"] for p in pairs}
    orphan_pdf = [s for s in pdf_ids if s not in paired_pdf]

    seen = {k: ids_in(v) for k, v in SEEN.items()}
    for p in pairs:
        p["seen_by"] = sorted(k for k, ids in seen.items() if p["pdf_id"] in ids)
        p["drift"] = p["pdf_numbers_in_latex"] is not None and p["pdf_numbers_in_latex"] < 0.7
    pool = sorted(p["pdf_id"] for p in pairs if not p["seen_by"])
    rng = random.Random(a.seed)
    rng.shuffle(pool)
    if len(pool) < a.n_test:
        raise SystemExit(f"only {len(pool)} unseen papers for {a.n_test} test")
    test = sorted(pool[:a.n_test])
    # val only selects configurations, so tuning papers may be in it; papers the ranker was trained on may not
    vpool = sorted(p["pdf_id"] for p in pairs if "ttg_train" not in p["seen_by"] and p["pdf_id"] not in test)
    rng.shuffle(vpool)
    val = sorted(vpool[:a.n_val])
    dev = sorted(paired_pdf - set(test) - set(val))
    split_of = {**{x: "dev" for x in dev}, **{x: "val" for x in val}, **{x: "test" for x in test}}
    for p in pairs:
        p["split"] = split_of[p["pdf_id"]]

    with open(out / "pairs.jsonl", "w", encoding="utf-8") as f:
        for p in sorted(pairs, key=lambda p: p["pdf_id"]):
            f.write(json.dumps(p) + "\n")
    splits = {"seed": a.seed, "unseen_pool": len(pool), "val_pool": len(vpool), "dev": dev, "val": val, "test": test,
              "note": "test: papers unseen by TTG training, TTG dev tuning and Test_Matcher_v2. val: papers not in "
                      "TTG training (may be TTG dev / Test_Matcher papers). PGLayoutNet and FactTagger distant "
                      "labels cover all papers."}
    for dst in (out / "splits.json", Path(__file__).with_name("splits.json")):
        dst.write_text(json.dumps(splits, indent=1), encoding="utf-8")
    (out / "orphans.json").write_text(json.dumps({"latex_without_pdf": orphan_lat, "pdf_without_latex": orphan_pdf},
                                                 indent=1), encoding="utf-8")
    by = {s: [p for p in pairs if p["split"] == s] for s in ("dev", "val", "test")}
    print(f"pairs {len(pairs)} | orphans: latex {len(orphan_lat)}, pdf {len(orphan_pdf)} | unseen pool {len(pool)}")
    for s, ps in by.items():
        print(f"  {s:4s} {len(ps):3d} papers, drift(<70% numbers) {sum(p['drift'] for p in ps)}")


if __name__ == "__main__":
    main()
