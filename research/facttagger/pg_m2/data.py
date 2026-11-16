"""Torch datasets (features built on the fly -> fresh negative sampling every epoch) + collate."""
import random
from collections import defaultdict

import torch
from torch.utils.data import Dataset, Sampler

from .features import (annotate_paper, ner_windows, build_ner_example, paper_entity_index, value_targets,
                       build_re_example)


class NerTrainSet(Dataset):
    def __init__(self, papers, wt, cfg_ner, dic, ext, seed=0, neg_window_keep=None):
        self.papers = papers
        self.wt, self.cfg, self.dic = wt, cfg_ner, dic
        self.items = []
        keep = cfg_ner["neg_window_keep"] if neg_window_keep is None else neg_window_keep
        rng = random.Random(seed)
        self.n_pos = self.n_neg = 0
        for pid, p in papers.items():
            annotate_paper(p, dic, ext)
            ent_words = set()
            for e in p["entities"]:
                ent_words.update(range(e["start"], e["end"]))
            for page, ws in ner_windows(p, wt, cfg_ner["max_seq_len"], cfg_ner["window_stride_words"]):
                has = any(w in ent_words for w in ws)
                if has or rng.random() < keep:
                    self.items.append((pid, ws))
                    self.n_pos += int(has)
                    self.n_neg += int(not has)
        self.rng = random.Random(seed + 1)

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        pid, ws = self.items[i]
        return build_ner_example(self.papers[pid], ws, self.wt, self.cfg, self.dic, rng=self.rng, train=True)


class ReTrainSet(Dataset):
    def __init__(self, papers, wt, cfg_re, dic, ext, max_mention=30):
        self.papers = papers
        self.wt, self.cfg, self.mm = wt, cfg_re, max_mention
        self.items = []
        self.positive = []
        self.eidx, self.targets = {}, {}
        for pid, p in papers.items():
            if not (p["has_re"] or p["has_fact"]):
                continue
            annotate_paper(p, dic, ext)
            self.eidx[pid] = paper_entity_index(p, p["entities"])
            tg = value_targets(p, cfg_re)
            self.targets[pid] = tg
            for vid, t in tg.items():
                if t["re"] or t["fact"] or t["role"] is not None:
                    has_head = any(v[0] is not None for v in list(t["re"].values()) + list(t["fact"].values()))
                    self.items.append((pid, vid))
                    self.positive.append(has_head)
        self.ent_by_id = {pid: {e["id"]: e for e in p["entities"]} for pid, p in papers.items()}

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        pid, vid = self.items[i]
        p = self.papers[pid]
        v = self.ent_by_id[pid][vid]
        return build_re_example(p, v, self.eidx[pid], self.wt, self.cfg, targets=self.targets[pid][vid],
                                max_mention=self.mm)


def _pad(seqs, val):
    L = max(len(s) for s in seqs)
    return torch.tensor([list(s) + [val] * (L - len(s)) for s in seqs], dtype=torch.long)


def collate_ner(batch, pad_id, max_mention, with_labels=True):
    ids = _pad([b["input_ids"] for b in batch], pad_id)
    tt = _pad([b["token_type_ids"] for b in batch], 0)
    am = (ids != pad_id).long()
    for k, b in enumerate(batch):            # pad id may legitimately appear? no: pad never in text
        am[k, :len(b["input_ids"])] = 1
    B, T = ids.shape
    out = {"input_ids": ids, "attention_mask": am, "token_type_ids": tt}
    if with_labels:
        bio = torch.full((B, T), -100, dtype=torch.long)
        bio_w = torch.zeros((B, T), dtype=torch.float)
        for k, b in enumerate(batch):
            for j, s in enumerate(b["word_starts"]):
                bio[k, s] = b["bio"][j]
                bio_w[k, s] = b["bio_w"][j]
        out["bio"], out["bio_w"] = bio, bio_w
    E = max(1, max(len(b["spans"]) for b in batch))
    ent_pos = torch.full((B, E, max_mention), -1, dtype=torch.long)
    ent_mask = torch.zeros((B, E), dtype=torch.long)
    s_start = torch.zeros((B, E), dtype=torch.long)
    s_end = torch.zeros((B, E), dtype=torch.long)
    s_feats = torch.zeros((B, E, 4), dtype=torch.long)
    s_lab = torch.full((B, E), -100, dtype=torch.long)
    s_w = torch.zeros((B, E), dtype=torch.float)
    for k, b in enumerate(batch):
        for j, (a, e) in enumerate(b["spans"]):
            ts, te = b["word_starts"][a], b["word_ends"][e - 1]
            pos = list(range(ts, te))[:max_mention]
            ent_pos[k, j, :len(pos)] = torch.tensor(pos)
            ent_mask[k, j] = 1
            s_start[k, j], s_end[k, j] = ts, te - 1
            s_feats[k, j] = torch.tensor(b["span_feats"][j])
            if with_labels:
                s_lab[k, j] = b["span_label"][j]
                s_w[k, j] = b["span_w"][j]
    out.update(ent_pos=ent_pos, ent_mask=ent_mask, span_start=s_start, span_end=s_end, span_feats=s_feats)
    if with_labels:
        out.update(span_label=s_lab, span_w=s_w)
    return out


def collate_re(batch, pad_id, max_mention, with_labels=True):
    ids = _pad([b["input_ids"] for b in batch], pad_id)
    tt = _pad([b["token_type_ids"] for b in batch], 0)
    am = torch.zeros_like(ids)
    for k, b in enumerate(batch):
        am[k, :len(b["input_ids"])] = 1
    B = len(batch)
    E = max(len(b["ent_pos"]) for b in batch)
    C = E - 1
    ent_pos = torch.full((B, E, max_mention), -1, dtype=torch.long)
    ent_mask = torch.zeros((B, E), dtype=torch.long)
    ent_tt = torch.zeros((B, E), dtype=torch.long)
    pf = torch.zeros((B, C, 16), dtype=torch.long)
    ctype = torch.full((B, C), -1, dtype=torch.long)
    vf = torch.zeros((B, 2), dtype=torch.long)
    for k, b in enumerate(batch):
        for j, pos in enumerate(b["ent_pos"]):
            pos = pos[:max_mention]
            ent_pos[k, j, :len(pos)] = torch.tensor(pos)
            ent_mask[k, j] = 1
            ent_tt[k, j] = b["ent_tt"][j]
        for j, f in enumerate(b["pair_feats"]):
            pf[k, j] = torch.tensor(f)
            ctype[k, j] = b["cand_types"][j]
        vf[k] = torch.tensor(b["value_feats"])
    out = {"input_ids": ids, "attention_mask": am, "token_type_ids": tt, "ent_pos": ent_pos, "ent_mask": ent_mask,
           "ent_tt": ent_tt, "pair_feats": pf, "cand_types": ctype, "value_feats": vf}
    if with_labels:
        out["slot_tgt"] = torch.tensor([b["slot_tgt"] for b in batch], dtype=torch.long)
        out["slot_w"] = torch.tensor([b["slot_w"] for b in batch], dtype=torch.float)
        out["role_tgt"] = torch.tensor([b["role_tgt"] if b["role_tgt"] is not None else [0.0] * 6 for b in batch],
                                       dtype=torch.float)
        out["role_w"] = torch.tensor([b["role_w"] if b["role_tgt"] is not None else 0.0 for b in batch],
                                     dtype=torch.float)
    return out


class CappedPaperSampler(Sampler):
    """Each epoch: at most `cap` VALUEs per paper (75% drawn from VALUEs that have a head, rest from the
    others), freshly re-sampled every epoch, then shuffled. Keeps tables with hundreds of numbers from
    dominating an epoch and makes one epoch affordable on a T4 while all values are seen across epochs."""

    def __init__(self, items, positive, cap, seed=0):
        self.cap = int(cap or 0)
        self.seed = seed
        self.epoch = 0
        self.by_paper = defaultdict(lambda: ([], []))
        for i, ((pid, _), pos) in enumerate(zip(items, positive)):
            self.by_paper[pid][0 if pos else 1].append(i)
        self.n = len(items) if not self.cap else sum(min(len(a) + len(b), self.cap) for a, b in self.by_paper.values())

    def set_epoch(self, e):
        self.epoch = e

    def __len__(self):
        return self.n

    def __iter__(self):
        rng = random.Random(self.seed * 1000 + self.epoch)
        out = []
        for pid in sorted(self.by_paper):
            pos, neg = self.by_paper[pid]
            if not self.cap or len(pos) + len(neg) <= self.cap:
                out += pos + neg
                continue
            k_pos = min(len(pos), max(int(0.75 * self.cap), self.cap - len(neg)))
            k_neg = min(len(neg), self.cap - k_pos)
            out += rng.sample(pos, k_pos) + rng.sample(neg, k_neg)
        rng.shuffle(out)
        return iter(out)
