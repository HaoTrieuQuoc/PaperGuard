"""Candidate sentences for hand labelling: body sentences of a paper's word table (the dataset's own *_ner.csv, so
labels map 1:1 onto the training words) that contain at least one value-like number.

Usage: python make_candidates.py <ner_root> <out.jsonl> <paper_id> [<paper_id> ...]
Each line: {"sid", "paper_id", "page", "orders": [...], "words": [...], "values": [[i0, i1, text], ...]}
"""
import csv
import glob
import json
import os
import re
import sys

csv.field_size_limit(10 ** 9)
SKIP_REGION = {"references", "header_footer", "author", "title"}
TEXT_LAYOUT = {"body_text", "list", "abstract", "abstract_block", "caption", "footnote", "keywords_block", "ignore", ""}
NUM = re.compile(r"^[(\[]?[-+−±~≈]?\$?\d+(?:[.,]\d+)*(?:%|×|x|k|K|M|B|ms|s|h|dB|pp|GB|MB)?[)\],;:.]*$")
REF_WORD = re.compile(r"^\(?(?:Sec(?:t(?:ion)?)?s?\.?|Fig(?:ure)?s?\.?|Tab(?:le)?s?\.?|Eq(?:uation)?s?\.?|Alg(?:orithm)?\.?|"
                      r"Theorem|Lemma|Appendix|Def(?:inition)?\.?|Prop(?:osition)?\.?|Corollary|Chapter|Step|Line|Ref\.?)$", re.I)



def in_citation(words):
    """Per word: inside a bracketed citation that spans several words ("[14,", "34,", "47]")."""
    out, depth = [], False
    for w in words:
        start = "[" in w and "]" not in w.split("[")[-1]
        out.append(depth or "[" in w and re.search(r"\[\s*\d", w) is not None and not re.search(r"\]\s*$", w.split("[")[-1] + "x") or depth)
        if start and re.search(r"\[\s*\d", w):
            depth = True
        if depth and "]" in w:
            out[-1] = True
            depth = False
    return out

def sentences(rows):
    """Split the body words into sentences (period / ? / ! at word end, followed by an upper-case word or a line end)."""
    cur = []
    for k, r in enumerate(rows):
        cur.append(r)
        t = r["text"]
        nxt = rows[k + 1]["text"] if k + 1 < len(rows) else ""
        end = re.search(r"[.?!]$", t) and not re.match(r"^(?:e\.g|i\.e|et al|Fig|Tab|Sect|Eq|vs|resp|cf|approx|Ref)\.$", t, re.I) \
            and not re.match(r"^\d+\.$", t) and (not nxt or nxt[:1].isupper() or nxt[:1] in "([")
        block_change = k + 1 < len(rows) and (rows[k + 1]["page"], rows[k + 1]["source_block"]) != (r["page"], r["source_block"]) \
            and rows[k + 1]["layout_label"] != r["layout_label"]
        if end or block_change or len(cur) > 80:
            yield cur
            cur = []
    if cur:
        yield cur


def value_spans(words):
    out = []
    cit = in_citation(words)
    for i, w in enumerate(words):
        if cit[i] or not NUM.match(w) or re.fullmatch(r"\[\d+(?:[,–-]\d+)*\][.,;]?", w):
            continue
        core = re.sub(r"[^\d.]", "", w)
        if re.fullmatch(r"(?:19|20)\d\d", core) and "." not in w:
            continue                                            # years
        if i > 0 and REF_WORD.match(words[i - 1]):
            continue                                            # "Table 2", "Sect. 3"
        if re.fullmatch(r"\(\d{1,3}\)[.,;:]?", w):
            continue                                            # equation number
        nxt = words[i + 1] if i + 1 < len(words) else ""
        if re.fullmatch(r"\d{1,2}[.)]", w) and nxt[:1].isupper():
            continue                                            # list item
        out.append([i, i + 1, w])
    return out


def main():
    root, out = sys.argv[1], sys.argv[2]
    n = 0
    with open(out, "w", encoding="utf-8") as fo:
        for pid in sys.argv[3:]:
            path = os.path.join(root, "output_ner", pid, "ner", f"{pid}_ner.csv")
            if not os.path.exists(path):
                print("missing", pid); continue
            with open(path, encoding="utf-8-sig") as f:
                rows = [r for r in csv.DictReader(f) if r["region"] not in SKIP_REGION and r["layout_label"] in TEXT_LAYOUT]
            rows.sort(key=lambda r: (int(r["page"]), int(r["order"])))
            for k, s in enumerate(sentences(rows)):
                words = [r["text"] for r in s]
                vals = value_spans(words)
                if not vals or len(words) < 5:
                    continue
                fo.write(json.dumps({"sid": f"{pid}#{k}", "paper_id": pid, "page": int(s[0]["page"]),
                                     "orders": [int(r["order"]) for r in s], "pages": [int(r["page"]) for r in s], "layout": s[0]["layout_label"],
                                     "words": words, "values": vals}, ensure_ascii=False) + "\n")
                n += 1
    print(n, "candidate sentences")


if __name__ == "__main__":
    main()
