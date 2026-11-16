"""Train the LUKE-large NER model (BIO proposer + entity-span classifier).

python -m pg_m2.train_ner --config configs/kaggle.yaml --device cuda:0
"""
import os
from functools import partial

import numpy as np
import torch
import torch.nn.functional as F

from .common import base_args, setup, load_resources, load_split, write_json
from .data import NerTrainSet, collate_ner
from .evaluate import Counter3, eval_ner_paper
from .modeling import PGNerModel, save_model
from .predict import ner_score_paper, decode_entities
from .text_utils import ENT_TYPES
from .tokenization import build_base
from .trainer import fit, log_to, set_seed


def wce(logits, labels, weights):
    C = logits.size(-1)
    ce = F.cross_entropy(logits.reshape(-1, C).float(), labels.reshape(-1), reduction="none", ignore_index=-100)
    w = weights.reshape(-1) * (labels.reshape(-1) != -100).float()
    return (ce * w).sum() / w.sum().clamp(min=1e-6)


def ner_loss(model, b, cfg_ner):
    bio = model.bio_logits(b["input_ids"], b["attention_mask"], b["token_type_ids"])
    l_bio = wce(bio, b["bio"], b["bio_w"])
    sp = model.span_logits(b["input_ids"], b["attention_mask"], b["token_type_ids"], b["ent_pos"], b["ent_mask"],
                           b["span_start"], b["span_end"], b["span_feats"])
    l_span = wce(sp, b["span_label"], b["span_w"])
    loss = cfg_ner["bio_loss_weight"] * l_bio + l_span
    return loss, {"bio": l_bio.detach(), "span": l_span.detach()}


def score_papers(model, papers, wt, cfg, dic, ext, device, mm):
    return {pid: ner_score_paper(model, p, wt, cfg, dic, ext, device, mm) for pid, p in papers.items()}


def ner_f1(papers, scores, thr, band=0.1):
    cnt = Counter3()
    for pid, p in papers.items():
        pred = decode_entities(p, scores[pid], thr, band, cache=True)
        eval_ner_paper(cnt, pid, pred, p["entities"])
    return cnt.report(n_boot=0)


def tune_thresholds(papers, scores, log):
    thr = {t: 0.5 for t in ENT_TYPES}
    grid = [round(x, 2) for x in np.arange(0.05, 0.951, 0.05)]
    for rnd in range(2):
        for t in ENT_TYPES:
            best = (-1, thr[t])
            for g in grid:
                cand = dict(thr)
                cand[t] = g
                rep = ner_f1(papers, scores, cand)
                f = rep.get(t, {}).get("f1", 0.0)
                if f > best[0] + 1e-9:
                    best = (f, g)
            thr[t] = float(best[1])
        log(f"[ner] threshold round {rnd}: {thr}")
    return thr


def main():
    args = base_args("train NER").parse_args()
    cfg, deadline = setup(args)
    cn = cfg["ner"]
    wd = cfg["paths"]["work_dir"]
    log = log_to(os.path.join(wd, "train_ner.log"))
    set_seed(cfg["seed"])
    dic, ext, tok, wt = load_resources(cfg)
    log(f"[ner] DIC {dic.summary()}")
    train = load_split(cfg, "train", need="entities")
    val = load_split(cfg, "val", need="entities")
    log(f"[ner] papers train={len(train)} val={len(val)}")
    device = torch.device(args.device)
    luke = build_base(cn.get("base_model") or cfg["base_model"], tok, grad_ckpt=cn["grad_ckpt"])
    mm = getattr(tok, "max_mention_length", 30) or 30
    wt.set_vocab_size(luke.config.vocab_size)
    model = PGNerModel(luke, cn["dropout"]).to(device)
    ds = NerTrainSet(train, wt, cn, dic, ext, seed=cfg["seed"])
    log(f"[ner] windows: {len(ds)} (with entities {ds.n_pos}, sampled empty {ds.n_neg}); words with special/"
        f"out-of-vocab pieces mapped to <unk>: {wt.n_fixed} e.g. {wt.fixed_examples[:5]}")
    val_eval = dict(list(val.items())[: cn.get("eval_max_papers", 30)])

    def eval_fn(m):
        sc = score_papers(m, val_eval, wt, cfg, dic, ext, device, mm)
        rep = ner_f1(val_eval, sc, {t: 0.5 for t in ENT_TYPES})
        m.train()
        return {"main": rep.get("_micro", {}).get("f1", 0.0),
                "per_type": {t: rep.get(t, {}).get("f1", 0.0) for t in ENT_TYPES}}

    collate = partial(collate_ner, pad_id=wt.pad, max_mention=mm)
    state, hist = fit(model, ds, collate, lambda m, b: ner_loss(m, b, cn), eval_fn if val_eval else None, cn,
                      wd, "ner", device, deadline, log, num_workers=cfg.get("num_workers_loader", 2),
                      seed=cfg["seed"])
    model.load_state_dict(state)
    model.eval()
    # threshold tuning on the full validation split
    thr = {t: 0.5 for t in ENT_TYPES}
    if val:
        sc = score_papers(model, val, wt, cfg, dic, ext, device, mm)
        thr = tune_thresholds(val, sc, log)
        rep = ner_f1(val, sc, thr)
        log(f"[ner] val after tuning: micro={rep.get('_micro')} ")
        write_json({"thresholds": thr, "val_report": rep, "history": hist}, os.path.join(wd, "ner_tuning.json"))
    out = os.path.join(cfg["paths"]["output_dir"], "ner")
    save_model(model, out, tok, "ner", extra={"thresholds": thr, "max_mention_length": mm,
                                              "base_model": cn.get("base_model") or cfg["base_model"]}, dtype=cfg["save_dtype"])
    log(f"[ner] saved to {out}")


if __name__ == "__main__":
    main()
