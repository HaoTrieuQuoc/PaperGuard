"""Build TTG_balanced_v1: a balanced training set and fixed evaluation sets for the TTG cross-encoder.

Inputs (unchanged): TTG_v1/{cells,mentions}.jsonl (natural, distant-supervised) and TTG_written_v1/mentions.jsonl.

Training pool (train-split papers only):
  * natural  : TTG_v1 tier strong / strong_disamb (the only natural positives clean enough to train on);
  * written  : hand-written sentences (batch01-65), one or a few values per sentence;
  * table_list : list sentences generated from hand-written table specs (batch_big_*), up to 6 values per sentence;
  * NONE     : natural NONE mentions of train papers + written NONE.

Balancing (all with a fixed seed):
  1. dev_written: 10% of the train-split PAPERS that have written data are held out (all their written and natural
     mentions) to select epochs / thresholds with more signal than the 17 natural dev positives. Never trained on.
  2. table_list is sampled by SENTENCE, at most CAP_TABLE mentions per table, then capped to LIST_SHARE of all
     positives, so templated lists cannot dominate and no single big table dominates.
  3. Any other table keeps at most CAP_TABLE_OTHER positives; any paper at most CAP_PAPER positives.
  4. natural positives are repeated NAT_REPEAT times (they match the evaluation distribution).
  5. NONE mentions are added until they make up NONE_SHARE of the final set.
Evaluation sets are natural only and never touched by balancing (see README).

--version v2 (TTG_balanced_v2) additionally holds out the dev_natural papers (TTG_devnat_v1/papers.txt, train-split
papers without written data) from training and writes dev_natural.jsonl: their hand-checked natural mentions
(TTG_devnat_v1/labels.jsonl, label = checked cell or NONE; "skip" dropped) plus the TTG_v1 natural dev split
(strong, strong_disamb, medium, sampled NONE). Epochs, the table weight and the decision rules are tuned on it.
v2 also adds the hand-checked natural mentions of the remaining train papers (TTG_natlab_v1/labels.jsonl): checked
links become natural positives (repeated NAT_REPEAT_CHECKED times), checked NONE become hard NONE examples (taken
before random natural NONE), and writes train_natural.jsonl (natural positives + natural NONE only) for a second,
natural-only fine-tuning stage. v2 also writes test_natural.jsonl: the hand-checked natural mentions of the test
papers (TTG_testnat_v1/labels.jsonl, same judging rules as dev_natural, "skip" dropped) plus 100 sampled test NONE.
It is never used for tuning. v1 output is unchanged.

  python build_balanced.py [--version v1|v2]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DS = HERE.parent / "datasets"
SEED = 13
CAP_TABLE = 60          # table_list mentions per table
CAP_TABLE_OTHER = 40    # written/natural positives per table
CAP_PAPER = 150         # positives per paper (all groups)
LIST_SHARE = 0.40       # max share of table_list among positives
NAT_REPEAT = 2
NAT_REPEAT_CHECKED = 3   # v2: hand-checked natural positives
NONE_SHARE = 0.20
DEV_PAPER_FRAC = 0.10


def load(p):
    return [json.loads(l) for l in open(p, encoding="utf-8")]


def group(m):
    mid = m["mention_id"]
    if mid.startswith("batch_big"):
        return "table_list"
    if mid.startswith("batch"):
        return "written"
    return "natural"


def sentence_key(m):
    return m["mention_id"].rsplit(":v", 1)[0]


def table_of(m):
    return m["label"].split(":")[0]


def vtype(m):
    v = m["value_text"].strip()
    if "%" in v or m.get("unit") == "%" or "[NUM]%" in m["text"] or "[NUM] %" in m["text"]:
        return "percent"
    if m.get("decimals", 0) == 0:
        return "integer"
    return "decimal_lt1" if v.lstrip("-").startswith("0.") else "decimal"


def dump(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def dev_natural_set(nat, papers):
    """Hand-checked natural mentions of the dev_natural papers + the TTG_v1 natural dev split."""
    by_id = {m["mention_id"]: m for m in nat}
    out = []
    for l in open(DS / "TTG_devnat_v1" / "labels.jsonl", encoding="utf-8"):
        h = json.loads(l)
        if h["label"] == "skip":
            continue
        m = dict(by_id[h["mention_id"]])
        assert m["pid"] in papers
        m["auto_label"], m["label"] = m["label"], h["label"]
        m["tier"] = "checked" if h["label"] != "NONE" else "checked_none"
        m["source"] = "devnat_checked"
        out.append(m)
    dev = [m for m in nat if m["split"] == "dev"]
    pos = [dict(m, source="ttg_v1_dev") for m in dev if m["tier"] in ("strong", "strong_disamb", "medium")]
    none = [m for m in dev if m["label"] == "NONE"]
    out += pos + [dict(m, source="ttg_v1_dev") for m in random.Random(17).sample(none, min(len(none), 100))]
    for m in out:
        m["group"] = "natural"
    return out


def test_natural_set(nat):
    """Hand-checked natural mentions of the test papers + 100 sampled test NONE (same conventions as dev_natural)."""
    by_id = {m["mention_id"]: m for m in nat}
    out = []
    for l in open(DS / "TTG_testnat_v1" / "labels.jsonl", encoding="utf-8"):
        h = json.loads(l)
        if h["label"] == "skip":
            continue
        m = dict(by_id[h["mention_id"]])
        assert m["split"] == "test"
        m["auto_label"], m["label"] = m["label"], h["label"]
        m["tier"] = "checked" if h["label"] != "NONE" else "checked_none"
        m["source"] = "testnat_checked"
        out.append(m)
    none = [m for m in nat if m["split"] == "test" and m["label"] == "NONE"]
    out += [dict(m, source="ttg_v1_test") for m in random.Random(17).sample(none, min(len(none), 100))]
    for m in out:
        m["group"] = "natural"
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", choices=("v1", "v2"), default="v1")
    version = ap.parse_args().version
    OUT = DS / f"TTG_balanced_{version}"
    rng = random.Random(SEED)
    nat = load(DS / "TTG_v1" / "mentions.jsonl")
    wr = load(DS / "TTG_written_v1" / "mentions.jsonl")
    cells = load(DS / "TTG_v1" / "cells.jsonl")
    from_val = defaultdict(set)
    for c in cells:
        from_val[(c["pid"], c["value_text"].strip())].add(c["cell_id"])

    for m in nat:
        m["group"] = "natural"
    for m in wr:
        m["group"] = group(m)

    # 1. dev_written: hold out papers by hash
    wr_papers = sorted({m["pid"] for m in wr})
    dev_papers = {p for p in wr_papers
                  if int(hashlib.sha1(f"{p}:dev_w".encode()).hexdigest(), 16) % 100 < DEV_PAPER_FRAC * 100}
    dev_written = [m for m in wr if m["pid"] in dev_papers]
    dev_written += [m for m in nat if m["split"] == "train" and m["pid"] in dev_papers
                    and (m["tier"] in ("strong", "strong_disamb") or m["label"] == "NONE")]

    # dev_written gets the same per-table cap and NONE share as train (so its metrics are comparable)
    dpos = [m for m in dev_written if m["label"] != "NONE"]
    rng.shuffle(dpos)
    cnt, keep = Counter(), []
    for m in dpos:
        if cnt[table_of(m)] < CAP_TABLE_OTHER:
            cnt[table_of(m)] += 1
            keep.append(m)
    dnone = [m for m in dev_written if m["label"] == "NONE"]
    dnone = rng.sample(dnone, min(len(dnone), int(NONE_SHARE / (1 - NONE_SHARE) * len(keep))))
    dev_written = keep + dnone

    devnat_papers = set()
    if version == "v2":
        devnat_papers = set((DS / "TTG_devnat_v1" / "papers.txt").read_text(encoding="utf-8").split())
        assert not devnat_papers & {m["pid"] for m in wr}, "dev_natural papers must have no written data"
    train_nat = [m for m in nat if m["split"] == "train" and m["pid"] not in dev_papers
                 and m["pid"] not in devnat_papers]
    pos_nat = [m for m in train_nat if m["tier"] in ("strong", "strong_disamb")]
    none_nat = [m for m in train_nat if m["label"] == "NONE"]
    chk_pos, chk_none = [], []
    if version == "v2":
        by_id = {m["mention_id"]: m for m in train_nat}
        for l in open(DS / "TTG_natlab_v1" / "labels.jsonl", encoding="utf-8"):
            h = json.loads(l)
            m = by_id.get(h["mention_id"])
            if m is None or h["label"] == "skip":
                continue
            m = dict(m, auto_label=m["label"], label=h["label"], source="natlab_checked")
            if h["label"] == "NONE":
                chk_none.append(dict(m, tier="checked_none"))
            else:
                chk_pos.append(dict(m, tier="checked"))
        chk_ids = {m["mention_id"] for m in chk_pos + chk_none}
        none_nat = [m for m in none_nat if m["mention_id"] not in chk_ids]
    wr_train = [m for m in wr if m["pid"] not in dev_papers]
    pos_wr = [m for m in wr_train if m["group"] == "written" and m["label"] != "NONE"]
    none_wr = [m for m in wr_train if m["label"] == "NONE"]
    pos_list = [m for m in wr_train if m["group"] == "table_list"]

    # 2. table_list: sample whole sentences, at most CAP_TABLE mentions per table
    by_sent = defaultdict(list)
    for m in pos_list:
        by_sent[sentence_key(m)].append(m)
    sents = list(by_sent.values())
    rng.shuffle(sents)
    per_table, kept_list = Counter(), []
    for s in sents:
        t = table_of(s[0])
        if per_table[t] + len(s) > CAP_TABLE:
            continue
        per_table[t] += len(s)
        kept_list.append(s)
    # 3. other positives: per-table cap
    per_table_o, kept_other = Counter(), []
    others = pos_nat + pos_wr
    rng.shuffle(others)
    for m in others:
        t = table_of(m)
        if per_table_o[t] >= CAP_TABLE_OTHER:
            continue
        per_table_o[t] += 1
        kept_other.append(m)
    n_other = len(kept_other) + (NAT_REPEAT - 1) * sum(m["group"] == "natural" for m in kept_other)         + NAT_REPEAT_CHECKED * len(chk_pos)
    max_list = int(LIST_SHARE / (1 - LIST_SHARE) * n_other)
    flat_list, n = [], 0
    for s in kept_list:
        if n + len(s) > max_list:
            break
        flat_list += s
        n += len(s)
    # paper cap over all positives
    per_paper, positives = Counter(), []
    for m in kept_other + flat_list:
        if per_paper[m["pid"]] >= CAP_PAPER:
            continue
        per_paper[m["pid"]] += 1
        positives.append(m)
    positives += [m for m in positives if m["group"] == "natural"] * (NAT_REPEAT - 1)
    positives += chk_pos * NAT_REPEAT_CHECKED          # v2 only (empty in v1); not subject to the caps

    # 5. NONE share
    n_none = int(NONE_SHARE / (1 - NONE_SHARE) * len(positives))
    nones = none_wr + chk_none + rng.sample(none_nat, max(0, min(len(none_nat), n_none - len(none_wr) - len(chk_none))))
    train = positives + nones
    rng.shuffle(train)

    # evaluation sets (natural only, never balanced or modified)
    ev = {}
    for s in ("dev", "test", "excluded_v2"):
        ms = [m for m in nat if m["split"] == s]
        ev[f"{s}_strong"] = [m for m in ms if m["tier"] in ("strong", "strong_disamb")]
        ev[f"{s}_medium"] = [m for m in ms if m["tier"] == "medium"]
        none = [m for m in ms if m["label"] == "NONE"]
        k = max(len(ev[f"{s}_strong"]) + len(ev[f"{s}_medium"]), 100)
        ev[f"{s}_none"] = random.Random(11).sample(none, min(k, len(none)))

    # difficulty tag: is the stated value also printed in another cell of the paper?
    def ambiguous(m):
        if m["label"] == "NONE":
            return None
        return len(from_val[(m["pid"], m["value_text"].strip())] - {m["label"]}) > 0
    dev_nat = dev_natural_set(nat, devnat_papers) if version == "v2" else []
    test_nat = test_natural_set(nat) if version == "v2" else []
    assert not {m["pid"] for m in train} & {m["pid"] for m in dev_nat if m["source"] == "devnat_checked"}
    for m in train + dev_written + dev_nat + test_nat + [x for v in ev.values() for x in v]:
        m["value_elsewhere"] = ambiguous(m)

    # 6. per-example weight: positives of over-represented (group, value type) cells get < 1, rare ones > 1,
    #    clipped to [0.5, 2]; NONE examples get 1. Training may use it as a loss weight (optional).
    pos = [m for m in train if m["label"] != "NONE"]
    cell = Counter((m["group"], vtype(m)) for m in pos)
    mean = len(pos) / len(cell)
    for m in train:
        m["weight"] = 1.0 if m["label"] == "NONE" else round(min(2.0, max(0.5, mean / cell[(m["group"], vtype(m))])), 3)

    OUT.mkdir(parents=True, exist_ok=True)
    dump(OUT / "train.jsonl", train)
    dump(OUT / "dev_written.jsonl", dev_written)
    if version == "v2":
        # stage-2 set: natural positives (auto strong/strong_disamb + checked) and natural NONE (checked first)
        nat_pos = list({m["mention_id"]: m for m in train if m["group"] == "natural" and m["label"] != "NONE"}.values())
        nat_none = [m for m in train if m["group"] == "natural" and m["label"] == "NONE"]
        train_natural = nat_pos * 2 + nat_none[:len(nat_pos)]
        random.Random(SEED).shuffle(train_natural)
        dump(OUT / "train_natural.jsonl", train_natural)
    if dev_nat:
        dump(OUT / "dev_natural.jsonl", dev_nat)
    if test_nat:
        dump(OUT / "test_natural.jsonl", test_nat)
    for k, v in ev.items():
        dump(OUT / f"eval_{k}.jsonl", v)

    def stats(rows):
        pos = [m for m in rows if m["label"] != "NONE"]
        return {"mentions": len(rows), "positives": len(pos), "none": len(rows) - len(pos),
                "by_group": dict(Counter(m["group"] for m in rows)),
                "papers": len({m["pid"] for m in rows}), "tables": len({table_of(m) for m in pos}),
                "value_elsewhere_share": round(sum(bool(m.get("value_elsewhere")) for m in pos) / max(len(pos), 1), 3),
                "multi_value_sentence_share": round(sum(m["n_values_in_sentence"] > 1 for m in pos) / max(len(pos), 1), 3),
                "max_per_table": max(Counter(table_of(m) for m in pos).values()) if pos else 0,
                "max_per_paper": max(Counter(m["pid"] for m in pos).values()) if pos else 0,
                "value_type": dict(Counter(vtype(m) for m in pos))}
    summary = {"params": {k: v for k, v in globals().items() if k.isupper() and k not in ("DS", "OUT", "HERE")},
               "pool_before_balancing": {"natural_pos": len(pos_nat), "written_pos": len(pos_wr),
                                         "table_list_pos": len(pos_list), "natural_none": len(none_nat),
                                         "written_none": len(none_wr)},
               "train": stats(train),
               "train_weight_by_group_type": {f"{g}/{t}": [n, round(len(pos) / len(cell) / n, 3)] for (g, t), n in cell.items()}, "dev_written": stats(dev_written),
               "dev_papers": len(dev_papers),
               **({"natlab_checked": {"positives": len(chk_pos), "none": len(chk_none)},
                   "train_natural": stats(train_natural)} if version == "v2" else {}),
               **({"dev_natural": stats(dev_nat), "dev_natural_papers_held_out": len(devnat_papers),
                   "dev_natural_by_source": dict(Counter(f"{m['source']}/{'pos' if m['label'] != 'NONE' else 'none'}" for m in dev_nat))}
                  if dev_nat else {}),
               **({"test_natural": stats(test_nat),
                   "test_natural_by_source": dict(Counter(f"{m['source']}/{'pos' if m['label'] != 'NONE' else 'none'}" for m in test_nat))}
                  if test_nat else {}),
               "eval": {k: len(v) for k, v in ev.items()},
               "eval_stats": {k: stats(v) for k, v in ev.items() if not k.endswith("none")}}
    json.dump(summary, open(OUT / "summary.json", "w", encoding="utf-8"), indent=1, default=str)
    print(json.dumps(summary, indent=1, default=str))


if __name__ == "__main__":
    main()
