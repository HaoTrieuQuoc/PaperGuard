"""Run Model 2 on new papers -> <out>/<paper_id>/{ner,re,fact}/<paper_id>_{ner,re,fact}.json (+csv).

python -m pg_m2.infer --model_dir /kaggle/input/<model-dataset>/model \
    --inputs /kaggle/input/<words-or-pdfs> --out /kaggle/working/model2_outputs [--model1_dir <dir>]

Inputs (searched recursively): *_ner.csv or *_words.csv word tables (preferred), or *.pdf.
For PDFs, --model1_dir may hold <paper_id>/predictions.json from Model 1 (layout labels).
"""
import argparse
import glob
import json
import os
import time

import torch

from .config import load_config
from .dic import Dictionary, build_extractors
from .modeling import load_model
from .predict import run_paper, write_outputs
from .tokenization import WordTokenizer, load_tokenizer
from .adapters import paper_from_csv, paper_from_pdf


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model_dir", required=True)
    ap.add_argument("--inputs", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--model1_dir", default="")
    ap.add_argument("--device", default="cuda:0" if torch.cuda.is_available() else "cpu")
    ap.add_argument("--set", nargs="*", default=[])
    args = ap.parse_args()
    md = args.model_dir
    cfg_path = os.path.join(md, "pipeline_config.json")
    cfg = load_config(cfg_path if os.path.exists(cfg_path) else None, args.set)
    dic = Dictionary(os.path.join(md, "dic"))
    ext = build_extractors(dic)
    wt = WordTokenizer(load_tokenizer(os.path.join(md, "ner")))
    device = torch.device(args.device)
    ner_m, ner_h = load_model(os.path.join(md, "ner"), device)
    re_m, re_h = load_model(os.path.join(md, "re"), device)
    wt.set_vocab_size(ner_m.luke.config.vocab_size)
    thr = {"ner": ner_h.get("thresholds", {}), "re": re_h.get("thresholds", {})}
    mm = ner_h.get("max_mention_length", 30)
    files = []
    for d in args.inputs:
        if os.path.isfile(d):
            files.append(d)
        else:
            files += glob.glob(os.path.join(d, "**", "*_ner.csv"), recursive=True)
            files += glob.glob(os.path.join(d, "**", "*_words.csv"), recursive=True)
            files += glob.glob(os.path.join(d, "**", "*.pdf"), recursive=True)
    seen = set()
    os.makedirs(args.out, exist_ok=True)
    summary = []
    for fp in sorted(files):
        pid = os.path.basename(fp).rsplit(".", 1)[0].replace("_ner", "").replace("_words", "")
        if pid in seen:
            continue
        seen.add(pid)
        t0 = time.time()
        if fp.endswith(".pdf"):
            m1 = os.path.join(args.model1_dir, pid, "predictions.json") if args.model1_dir else None
            paper = paper_from_pdf(fp, m1, pid)
            src = "pdf" + ("+model1" if m1 and os.path.exists(m1) else "")
        else:
            paper = paper_from_csv(fp, pid)
            src = "word_table_csv"
        recs, rels, facts, groups, _ = run_paper(paper, ner_m, re_m, wt, cfg, dic, ext, thr, device, mm)
        write_outputs(args.out, paper, recs, rels, facts, groups, {"input": os.path.basename(fp), "input_kind": src})
        s = {"paper_id": pid, "entities": len(recs), "relations_true": sum(r["re"] for r in rels),
             "facts_complete": sum(f["status"].startswith("complete") for f in facts),
             "groups_disagree": sum((g["n_facts"] > 1) and not g["values_agree"] for g in groups),
             "seconds": round(time.time() - t0, 1)}
        summary.append(s)
        print(json.dumps(s), flush=True)
    with open(os.path.join(args.out, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=1)


if __name__ == "__main__":
    main()
