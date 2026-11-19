"""TTG model + value check: the decision layer PaperGuard would use, evaluated on natural sentences.

For a number in a sentence, the (value-blind) cross-encoder ranks every cell of the paper. Then:
  1. SUPPORTED     a cell among the top-K that agrees with the stated value (rounding, % <-> fraction) -> link it;
  2. CONTRADICTION the best-ranked compatible cell looks like a misprint of the value (numbers.near_miss:
                   off by <= 3 units in the last digit, or two adjacent digits swapped);
  3. REVIEW        the best-ranked compatible cell has the same decimals and differs by <= REL_REVIEW (relative);
  4. UNLINKED      otherwise (no claim either way).
"Compatible" = same number of decimals (a typo keeps the format) or a % <-> fraction pair.

Evaluation on natural mentions (TTG_v1 split, never trained on), three scenarios:
  A. consistent    the sentence value as printed (all evaluation positives equal their gold cell by construction:
                   this scenario is OPTIMISTIC and only checks that nothing false is raised);
  B. injected      the sentence value is perturbed (last digit +-1..3, swap of the last two digits, +-1 on the first
                   decimal) - the masked text the model sees is unchanged; success = flagged on the GOLD cell;
  C. NONE          natural numbers that equal no cell: any CONTRADICTION/REVIEW is a false alarm.
Same decision layer with a lexical ranker as the baseline.

  python value_check.py [--model runs/ce_v2_10ep/model] [--split excluded_v2] [--k 5]
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys
from collections import Counter
from pathlib import Path

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

HERE = Path(__file__).resolve().parent
sys.path.insert(0, os.environ.get("PG_SRC", str(HERE.parents[1] / "platform" / "backend" / "src")))
from paperguard.consistency.anchor import num_agree  # noqa: E402
from paperguard.consistency.numbers import near_miss, parse_number  # noqa: E402

from train_ce import CELLS, DS, build_index, lexical, load, query  # noqa: E402
from train_ce2 import score_cells  # noqa: E402

REL_REVIEW = 0.10


def is_pct(n):
    return "%" in (n.unit or "")


def compatible(n, c):
    if n is None or c is None:
        return False
    if is_pct(n) != is_pct(c) and n.decimals != c.decimals:
        return True                    # 95.2% vs 0.952: the agree / misprint checks handle the scale
    return n.decimals == c.decimals


def one_digit_sub(n, c, fa=1, fc=1):
    """The two numbers have the same digits except one (a typo anywhere in the number, e.g. 85.97 vs 85.07 or
    84.62 vs 84.69). numbers.near_miss only catches small last-digit changes and adjacent swaps."""
    if fa != fc or n.decimals != c.decimals or n.value == c.value:
        return None
    dn, dc = re.sub(r"\D", "", f"{abs(n.value):.{n.decimals}f}"), re.sub(r"\D", "", f"{abs(c.value):.{c.decimals}f}")
    if len(dn) != len(dc) or len(dn) < 2 or (n.value < 0) != (c.value < 0):
        return None
    return "sai một chữ số" if sum(a != b for a, b in zip(dn, dc)) == 1 else None


def misprint(n, c, fa=1, fc=1, one_digit=False):
    """near_miss, optionally extended with one_digit_sub."""
    return near_miss(n, c, fa, fc) or (one_digit_sub(n, c, fa, fc) if one_digit else None)


def factor(n, c):
    if is_pct(n) and not is_pct(c) and c.value <= 1:
        return 1, 100
    if is_pct(c) and not is_pct(n) and n.value <= 1:
        return 100, 1
    return 1, 1


ELSEWHERE_MODES = ("off", "table", "paper")


def table_of_cell(cid):
    return cid.split("#", 1)[1].split(":")[0]


def elsewhere(n, decision, cid, pool, cnum, mode="paper"):
    """Value-elsewhere rule, applied to a flag only. If the stated value is printed (num_agree) in some cell of the
    paper, the sentence most likely reports that cell and the ranker missed it, rather than misprinting the flagged
    cell. mode "paper": drop the flag (SUPPORTED_ELSEWHERE, linked to the equal cell); "table": drop it when an equal
    cell is in the flagged cell's table, otherwise downgrade CONTRADICTION to REVIEW; "off": unchanged.
    Cost: a real misprint that happens to equal another cell is no longer flagged."""
    if mode == "off" or decision not in ("CONTRADICTION", "REVIEW") or not pool:
        return decision, cid
    eq = [x for x in pool if x != cid and cnum.get(x) is not None and num_agree(n, cnum[x])]
    if not eq:
        return decision, cid
    same = [x for x in eq if table_of_cell(x) == table_of_cell(cid)]
    if mode == "paper" or same:
        return "SUPPORTED_ELSEWHERE", (same or eq)[0]
    return "REVIEW", cid


def decide(n, ranked, cnum, k, scan=False, pool=None, mode="off"):
    """ranked: [cell_id] best first. -> (decision, cell_id or None). scan=False: only the best-ranked compatible
    cell is compared; scan=True: the first misprint-like cell in the top-K, then the first close one.
    pool (all cell ids of the paper) + mode: the value-elsewhere rule (see elsewhere())."""
    d, cid = _decide(n, ranked, cnum, k, scan)
    return elsewhere(n, d, cid, pool, cnum, mode)


def _decide(n, ranked, cnum, k, scan=False):
    for cid in ranked[:k]:
        c = cnum.get(cid)
        if c is not None and num_agree(n, c):
            return "SUPPORTED", cid
    if scan:
        comp = [cid for cid in ranked[:k] if compatible(n, cnum.get(cid))]
        for cid in comp:
            c = cnum[cid]
            if near_miss(n, c, *factor(n, c)):
                return "CONTRADICTION", cid
        for cid in comp:
            c = cnum[cid]
            fa, fc = factor(n, c)
            if n.decimals == c.decimals and c.value and abs(n.value * fa - c.value * fc) / abs(c.value * fc) <= REL_REVIEW:
                return "REVIEW", cid
        return "UNLINKED", None
    for cid in ranked[:k]:
        c = cnum.get(cid)
        if not compatible(n, c):
            continue
        fa, fc = factor(n, c)
        if near_miss(n, c, fa, fc):
            return "CONTRADICTION", cid
        vc = c.value * fc
        if n.decimals == c.decimals and vc and abs(n.value * fa - vc) / abs(vc) <= REL_REVIEW:
            return "REVIEW", cid
        return "UNLINKED", None              # the best compatible cell is far: no claim
    return "UNLINKED", None


def perturb(text, rng):
    """A misprint of a printed number, as in the synthetic benchmark."""
    m = re.fullmatch(r"(-?)(\d[\d,]*)(?:\.(\d+))?(.*)", text.strip())
    if not m:
        return None
    sign, ip, dp, rest = m.groups()
    digits = (ip + (dp or "")).replace(",", "")
    kinds = []
    if len(digits) >= 2 and digits[-1] != digits[-2]:
        kinds.append("swap_last_digits")
    kinds.append("last_digit")
    if dp:
        kinds.append("first_decimal")
    kind = rng.choice(kinds)
    if kind == "swap_last_digits":
        new = digits[:-2] + digits[-1] + digits[-2]
    elif kind == "last_digit":
        d = int(digits[-1])
        nd = (d + rng.choice([1, 2, 3, -1, -2])) % 10
        new = digits[:-1] + str(nd)
    else:
        i = len(ip.replace(",", ""))
        d = int(digits[i])
        new = digits[:i] + str((d + rng.choice([1, -1])) % 10) + digits[i + 1:]
    nip = new[:len(ip.replace(",", ""))]
    ndp = new[len(nip):]
    out = sign + nip + ("." + ndp if dp else "") + rest
    return (kind, out) if out != text.strip() else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=str(HERE / "runs" / "ce_v2_10ep" / "model"))
    ap.add_argument("--split", default="excluded_v2")
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--none", type=int, default=120)
    ap.add_argument("--out", default=None)
    ap.add_argument("--elsewhere", choices=ELSEWHERE_MODES, default="off")
    a = ap.parse_args()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    cells = load(DS / "TTG_v1" / CELLS)
    by_pid = build_index(cells)
    cnum = {c["cell_id"]: parse_number(c["value_text"]) for c in cells}
    nat = load(DS / "TTG_v1" / "mentions.jsonl")
    tiers = ("strong", "strong_disamb", "medium") if a.split == "dev" else ("strong", "strong_disamb")
    pos = [m for m in nat if m["split"] == a.split and m["tier"] in tiers]
    neg_all = [m for m in nat if m["split"] == a.split and m["label"] == "NONE"]
    neg = random.Random(11).sample(neg_all, min(a.none, len(neg_all)))
    tok = AutoTokenizer.from_pretrained(a.model)
    model = AutoModelForSequenceClassification.from_pretrained(a.model, num_labels=1).to(device).eval()
    rng = random.Random(5)
    res = {f"{r}_{md}": Counter() for r in ("ce", "lex") for md in ("first", "scan")}
    details = []
    for kind, ms in (("pos", pos), ("none", neg)):
        for m in ms:
            pool = by_pid.get(m["pid"], [])
            if not pool or (kind == "pos" and not any(c["cell_id"] == m["label"] for c in pool)):
                continue
            sc = score_cells(model, tok, m, pool, device)
            q = query(m)
            ranked = {"ce": [pool[j]["cell_id"] for j in sorted(range(len(pool)), key=lambda j: -sc[j])],
                      "lex": [pool[j]["cell_id"] for j in sorted(range(len(pool)), key=lambda j: -lexical(q, pool[j]["text"]))]}
            n = parse_number(m["value_text"])
            pids = [c["cell_id"] for c in pool]
            pert = perturb(m["value_text"], rng) if kind == "pos" else None
            top = sorted(range(len(pool)), key=lambda j: -sc[j])[:10]
            row = {"mention_id": m["mention_id"], "kind": kind, "gold": m["label"], "value": m["value_text"],
                   "perturbed": pert, "top10": ranked["ce"][:10], "top10_scores": [round(sc[j], 4) for j in top]}
            for r, rk, scan in [(f"{x}_{md}", ranked[x], md == "scan") for x in ("ce", "lex") for md in ("first", "scan")]:
                if kind == "pos":
                    d, cid = decide(n, rk, cnum, a.k, scan, pids, a.elsewhere)
                    res[r]["A_" + ("supported_gold" if d == "SUPPORTED" and cid == m["label"] else
                                   "supported_other" if d == "SUPPORTED" else
                                   "supported_elsewhere" if d == "SUPPORTED_ELSEWHERE" else
                                   "false_flag" if d in ("CONTRADICTION", "REVIEW") else "unlinked")] += 1
                    res[r]["A_n"] += 1
                    if pert:
                        d2, cid2 = decide(parse_number(pert[1]), rk, cnum, a.k, scan, pids, a.elsewhere)
                        tag = ("caught_gold" if d2 in ("CONTRADICTION", "REVIEW") and cid2 == m["label"] else
                               "flag_other_cell" if d2 in ("CONTRADICTION", "REVIEW") else
                               "supported_wrongly" if d2 == "SUPPORTED" else "missed")
                        res[r]["B_" + tag] += 1
                        res[r][f"B_{pert[0]}_n"] += 1
                        if tag == "caught_gold":
                            res[r][f"B_{pert[0]}_caught"] += 1
                        if d2 == "CONTRADICTION" and cid2 == m["label"]:
                            res[r]["B_caught_as_contradiction"] += 1
                        res[r]["B_n"] += 1
                        row[f"{r}_B"] = [d2, cid2]
                    row[f"{r}_A"] = [d, cid]
                else:
                    d, cid = decide(n, rk, cnum, a.k, scan, pids, a.elsewhere)
                    res[r]["C_" + ("false_alarm" if d in ("CONTRADICTION", "REVIEW") else
                                   "supported_coincidence" if d == "SUPPORTED" else "silent")] += 1
                    res[r]["C_n"] += 1
                    row[f"{r}_C"] = [d, cid]
            details.append(row)
    summary = {r: dict(sorted(c.items())) for r, c in res.items()}
    print(json.dumps(summary, indent=1))
    out = Path(a.out or HERE / "runs" / "value_check" / f"{a.split}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    json.dump({"args": vars(a), "summary": summary, "details": details}, open(out, "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
