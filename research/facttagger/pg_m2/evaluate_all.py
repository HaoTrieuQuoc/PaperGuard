"""Final evaluation on the held-out test split (and gold_test if provided), run ONCE after training.

Reports agreement with the reference labels:
  NER (strict span+type, plus word-overlap), RE with reference entities, RE end-to-end,
  FACT slots / role / exact facts (reference entities and end-to-end), accepted-fact precision.
Writes metrics/test_metrics.json + metrics/METRICS.md and sample outputs.
"""
import os
import time

import torch

from .common import base_args, setup, load_resources, load_split, write_json, read_json
from .evaluate import (Counter3, eval_ner_paper, gold_relations, pred_relations, eval_re_paper, gold_facts,
                       pred_facts, id_map_by_span, role_and_slot_stats, summarize_role)
from .modeling import load_model
from .predict import run_paper, write_outputs
from .text_utils import HEAD_TYPES
from .train_re import gold_entity_list, slot_sets
from .trainer import log_to


def evaluate_split(papers, ner_m, re_m, wt, cfg, dic, ext, thresholds, device, mm, log, sample_dir=None,
                   n_samples=5):
    c_ner, c_ner_w = Counter3(), Counter3()
    c_re_g, c_re_e = Counter3(), Counter3()
    c_slot = Counter3()
    c_fact_g, c_fact_e, c_fact_acc = Counter3(), Counter3(), Counter3()
    acc = {"role_pairs": []} | {f"slot_{t}": [] for t in HEAD_TYPES}
    t0 = time.time()
    t_e2e = 0.0
    samples = []
    # papers with the most teacher facts first, so the demo samples are informative
    order = sorted(papers, key=lambda pid: -len(papers[pid]["facts"]))
    for k, pid in enumerate(order):
        p = papers[pid]
        # end-to-end
        t1 = time.time()
        recs, rels, facts, groups, raw = run_paper(p, ner_m, re_m, wt, cfg, dic, ext, thresholds, device, mm)
        t_e2e += time.time() - t1
        pred_ents = raw["ents"]
        eval_ner_paper(c_ner, pid, pred_ents, p["entities"], c_ner_w)
        idm = id_map_by_span(pred_ents, p["entities"])
        if p["has_re"]:
            eval_re_paper(c_re_e, pid, pred_relations(raw["links"], "re"), gold_relations(p), idm)
        if p["has_fact"]:
            gf = gold_facts(p)
            c_fact_e.add(pid, "fact_exact", pred_facts(facts, idm), gf)
            c_fact_acc.add(pid, "fact_exact_accepted", pred_facts(facts, idm, accepted_only=True), gf)
        if sample_dir and k < n_samples:
            write_outputs(sample_dir, p, recs, rels, facts, groups, {"note": "end-to-end sample",
                                                                    "pdf": p.get("pdf", "")})
            samples.append(pid)
        # reference entities (isolates RE/FACT quality from NER errors)
        g_recs, g_rels, g_facts, _, g_raw = run_paper(p, ner_m, re_m, wt, cfg, dic, ext, thresholds, device, mm,
                                                      gold_entities=gold_entity_list(p))
        if p["has_re"]:
            eval_re_paper(c_re_g, pid, pred_relations(g_raw["links"], "re"), gold_relations(p))
        if p["has_fact"]:
            c_fact_g.add(pid, "fact_exact", pred_facts(g_facts), gold_facts(p))
            ps, gs = slot_sets(p, g_raw["links"])
            for t in HEAD_TYPES:
                c_slot.add(pid, t, {x for x in ps if x[2] == t}, {x for x in gs if x[2] == t})
            role_and_slot_stats(p, g_raw["links"], acc)
        if (k + 1) % 10 == 0:
            log(f"[eval] {k + 1}/{len(papers)} papers ({(time.time() - t0) / (k + 1):.1f}s/paper)")
    nb = cfg["eval"]["bootstrap"]
    return {
        "n_papers": len(papers), "sample_papers": samples,
        "sec_per_paper": round(t_e2e / max(1, len(papers)), 2),
        "ner_strict": c_ner.report(nb), "ner_word_overlap": c_ner_w.report(nb),
        "re_reference_entities": c_re_g.report(nb), "re_end_to_end": c_re_e.report(nb),
        "fact_slots_reference_entities": c_slot.report(nb),
        "fact_role_reference_entities": summarize_role(acc["role_pairs"]),
        "fact_exact_reference_entities": c_fact_g.report(nb), "fact_exact_end_to_end": c_fact_e.report(nb),
        "fact_exact_end_to_end_accepted": c_fact_acc.report(nb),
    }


def to_markdown(all_rep, label_note):
    L = ["# PaperGuard Model 2 (LUKE-large) – test metrics", "", label_note, ""]
    for split, rep in all_rep.items():
        L += [f"## {split} ({rep['n_papers']} papers, ~{rep['sec_per_paper']} s/paper end-to-end on one T4)", "",
              "| Metric | P | R | F1 | 95% CI (F1, bootstrap by paper) |", "|---|---|---|---|---|"]
        for key, title in (("ner_strict", "NER strict (span+type)"), ("ner_word_overlap", "NER word overlap"),
                           ("re_reference_entities", "RE, reference entities"), ("re_end_to_end", "RE end-to-end"),
                           ("fact_slots_reference_entities", "FACT slots, reference entities"),
                           ("fact_exact_reference_entities", "FACT exact, reference entities"),
                           ("fact_exact_end_to_end", "FACT exact end-to-end"),
                           ("fact_exact_end_to_end_accepted", "FACT exact end-to-end, accepted only")):
            m = rep.get(key, {}).get("_micro")
            if m:
                L.append(f"| {title} | {m['p']} | {m['r']} | {m['f1']} | {m.get('ci95')} |")
        L += ["", "Per type (NER strict F1): " + ", ".join(
            f"{t}={v['f1']}" for t, v in rep["ner_strict"].items() if not t.startswith("_")),
              "", "Per relation (RE reference entities F1): " + ", ".join(
            f"{t}={v['f1']}" for t, v in rep["re_reference_entities"].items() if not t.startswith("_")),
              "", "Value role: " + str({k: v for k, v in rep['fact_role_reference_entities'].items()
                                         if k in ("accuracy", "macro_f1", "n")}), ""]
    return "\n".join(L)


def main():
    ap = base_args("final evaluation")
    ap.add_argument("--max_papers", type=int, default=0)
    args = ap.parse_args()
    cfg, _ = setup(args)
    wd = cfg["paths"]["work_dir"]
    od = cfg["paths"]["output_dir"]
    log = log_to(os.path.join(wd, "evaluate.log"))
    device = torch.device(args.device)
    dic, ext, tok, wt = load_resources(cfg, tokenizer_src=os.path.join(od, "ner"))
    ner_m, ner_h = load_model(os.path.join(od, "ner"), device)
    re_m, re_h = load_model(os.path.join(od, "re"), device)
    wt.set_vocab_size(ner_m.luke.config.vocab_size)
    thresholds = {"ner": ner_h.get("thresholds", {}), "re": re_h.get("thresholds", {})}
    mm = ner_h.get("max_mention_length", 30)
    all_rep = {}
    splits = ["test", "gold_test"]
    if not load_split(cfg, "test", max_n=1, need="entities"):
        log("[eval] test split is empty (small run) -> evaluating on val instead (optimistic: thresholds tuned there)")
        splits = ["val", "gold_test"]
    for split in splits:
        papers = load_split(cfg, split, max_n=args.max_papers, need="entities")
        if not papers:
            continue
        log(f"[eval] {split}: {len(papers)} papers")
        all_rep[split] = evaluate_split(papers, ner_m, re_m, wt, cfg, dic, ext, thresholds, device, mm, log,
                                        sample_dir=os.path.join(od, "samples", split))
        log(f"[eval] {split} NER={all_rep[split]['ner_strict'].get('_micro')} "
            f"RE(ref)={all_rep[split]['re_reference_entities'].get('_micro')} "
            f"FACT(e2e)={all_rep[split]['fact_exact_end_to_end'].get('_micro')}")
    note = ("Labels of the `test` split are the auto-labeling pipeline (DIC + rules + GLiNER + Qwen), i.e. these "
            "numbers measure agreement with that teacher, not human accuracy. `gold_test` (if present) is human-"
            "reviewed. Thresholds were chosen on `val` only; test was evaluated once.")
    write_json(all_rep, os.path.join(od, "metrics", "test_metrics.json"))
    for name in ("ner_tuning.json", "re_tuning.json", "manifest.json"):
        js = read_json(os.path.join(wd, name))
        if js is not None:
            if name == "manifest.json":
                js = {"stats": js["stats"], "splits": {k: len(v) for k, v in js["splits"].items()},
                      "split_ids": js["splits"], "n_errors": len(js["errors"])}
            write_json(js, os.path.join(od, "metrics", name))
    with open(os.path.join(od, "metrics", "METRICS.md"), "w", encoding="utf-8") as f:
        f.write(to_markdown(all_rep, note))
    log("[eval] done")


if __name__ == "__main__":
    main()
