"""Hand labels (labels_raw/*.txt, compact) + candidate sentences -> labels/hand.jsonl (word keys of the v2 word table).

Raw line:  <sid>|<k or *>|<role>|<MODEL>|<DATASET>|<METRIC>|<SPLIT>
  role: R absolute_result, C relative_change, H hyperparameter, D definition (data statistic / description),
        O other, X not a value (citation piece, section/figure number, grant number, product number ...)
  slot: exact words of the sentence; "-" = none in this sentence (trained as NULL); "?" = stated elsewhere (not trained)
Usage: python convert_hand_labels.py <candidates.jsonl> <labels_raw_dir> <out.jsonl>
"""
import glob
import json
import os
import re
import sys

ROLE = {"R": "absolute_result", "C": "relative_change", "H": "hyperparameter", "D": "definition", "O": "other"}
SLOTS = ["MODEL", "DATASET", "METRIC", "SPLIT"]


def norm(w):
    return re.sub(r"^[^\w@+%]+|[^\w@+%]+$", "", w).lower()


def find_span(words, phrase, near):
    toks = [norm(t) for t in phrase.split() if norm(t)]
    ws = [norm(w) for w in words]
    hits = [i for i in range(len(ws) - len(toks) + 1) if toks and ws[i:i + len(toks)] == toks]
    if not hits:
        return None
    i = min(hits, key=lambda i: abs(i - near))
    return i, i + len(toks)


def main():
    cand = {json.loads(l)["sid"]: json.loads(l) for l in open(sys.argv[1], encoding="utf-8")}
    out, miss, n = [], [], 0
    for p in sorted(glob.glob(os.path.join(sys.argv[2], "*.txt"))):
        for line in open(p, encoding="utf-8"):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split("|")
            sid, k, role = parts[0], parts[1], parts[2]
            c = cand.get(sid)
            if c is None:
                miss.append(("no_sentence", sid))
                continue
            ks = range(len(c["values"])) if k == "*" else [int(k)]
            for kk in ks:
                if kk >= len(c["values"]):
                    miss.append(("no_value", sid, kk))
                    continue
                i0, i1, _ = c["values"][kk]
                keys = [[c["page"] if "pages" not in c else c["pages"][i], c["orders"][i]] for i in range(i0, i1)]
                rec = {"paper_id": c["paper_id"], "sid": sid, "k": kk, "sentence": " ".join(c["words"]),
                       "value": {"keys": keys, "text": " ".join(c["words"][i0:i1])}}
                if role == "X":
                    rec["not_value"] = True
                    out.append(rec)
                    n += 1
                    continue
                rec["role"] = ROLE[role]
                rec["slots"] = {}
                for T, s in zip(SLOTS, (parts[3:] + ["-"] * 4)[:4]):
                    s = s.strip()
                    if s in ("", "-"):
                        continue
                    if s == "?":
                        rec["slots"][T] = {"unknown": True}
                        continue
                    sp = find_span(c["words"], s, i0)
                    if sp is None:
                        miss.append(("slot_not_found", sid, kk, T, s))
                        rec["slots"][T] = {"unknown": True}
                        continue
                    rec["slots"][T] = {"keys": [[c["page"] if "pages" not in c else c["pages"][i], c["orders"][i]]
                                                for i in range(*sp)], "text": " ".join(c["words"][sp[0]:sp[1]])}
                out.append(rec)
                n += 1
    with open(sys.argv[3], "w", encoding="utf-8") as f:
        for r in out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(n, "labelled values;", len(miss), "problems")
    for m in miss[:40]:
        print("  ", m)


if __name__ == "__main__":
    main()
