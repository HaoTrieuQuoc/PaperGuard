"""FactTagger dataset v3 builder.

Input per paper: the v2 silver files (*_ner.csv / *_ner.json / *_re.json / *_fact.json), the current LayoutNet PaperIR
(build_distant.py), table-agreement facts (build_distant.py) and hand labels (labels/*.jsonl).
Output: the same file layout the trainer reads, plus `unknown_slots` (slots with no trustworthy label: not trained).

What changes from v2 (see README.md):
  1. layout_label / region of every word re-derived from the current LayoutNet (v2 had 56% of words as "ignore").
  2. NER: no MODEL/DATASET/METRIC inside equations; lower-case one-word MODEL/DATASET dropped (dictionary hits on
     common words: "concrete", "fidelity"); value-like numbers of body text become VALUE (v2: 5% of them were).
  3. RE: core relations the v2 pipeline itself flagged (needs_review, AUDIT "do not use as gold", derived) are not
     trained, and their slot is marked unknown instead of NULL (the trainer would otherwise learn "no model").
  4. Text values get labels from (a) a table of the same paper that holds the same value (row = method, column =
     metric, group = dataset), (b) hand labels. A slot with no label is unknown, never NULL, except in hand labels.
  5. Roles of text values from rules (hyper-parameter / change / result), hand labels override.

Usage: python build_v3.py --v2 C:/tmp/kaggle_m2 --ir C:/tmp/m2v3/distant --labels labels --out <out_dir> [--gold_list gold.txt]
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import os
import re
import sys
from pathlib import Path

csv.field_size_limit(10 ** 9)
HEAD_TYPES = ["MODEL", "DATASET", "METRIC", "SPLIT"]
CORE = {"MODEL": "MODEL_VALUE", "DATASET": "DATASET_VALUE", "METRIC": "METRIC_VALUE", "SPLIT": "SPLIT_VALUE"}
REGION_OF = {"references_block": "references", "author_block": "author", "title": "title", "section_heading": "heading",
             "equation": "equation_line", "figure": "figure_body"}
TEXT_LABELS = {"body_text", "abstract_block", "caption", "keywords_block", "list", "footnote"}
NUM = re.compile(r"^[(\[]?[-+−±~≈]?\$?\d+(?:[.,]\d+)*(?:%|×|x|k|K|M|B|ms|s|h|dB|pp|GB|MB)?[)\],;:.]*$")
REF_WORD = re.compile(r"^\(?(?:Sec(?:t(?:ion)?)?s?\.?|Fig(?:ure)?s?\.?|Tab(?:le)?s?\.?|Eq(?:uation)?s?\.?|Alg(?:orithm)?\.?|"
                      r"Theorem|Lemma|Appendix|Def(?:inition)?\.?|Prop(?:osition)?\.?|Corollary|Chapter|Step|Line|"
                      r"Ref\.?|Part|Phase|Stage|Case|Example|Remark|Property|Assumption|Claim|Rule|Task|Thm\.?|Cor\.?|Lem\.?|"
                      r"Terms?|Layers?|Lines?|Rows?|Columns?|Grant|No\.?|LNCS|Vol\.?|Version|v\.?|Attribution|"
                      r"Chap\.?|Supp\.?|Listing|Box|Panel|Block|Stage)$", re.I)
HYPER = re.compile(r"(?:learning[\s-]rate|\blr\b|batch[\s-]size|weight[\s-]decay|momentum|dropout(?:\s+rate)?|"
                   r"temperature|warm-?up|\bepochs?\b|\biterations?\b|\bseeds?\b|kernel\s+size|stride|patch\s+size|"
                   r"hidden\s+(?:size|dimension|units)|embedding\s+(?:size|dimension)|\bset\s+(?:to|as)\b|"
                   r"\binitiali[sz]ed\s+(?:to|with|as)\b|\bbeam\s+size|\brank\b)[^.;]{0,20}$", re.I)
HYPER_AFTER = re.compile(r"^\s*(?:epochs?|iterations?|steps|seeds?|runs|layers|heads|warm-?up)\b", re.I)
CHANGE = re.compile(r"(?:improv\w*\s+(?:of|by)|gains?\s+of|increase\s+of|decrease\s+of|reduc\w*\s+by|"
                    r"(?:improv|increas|decreas|drop|boost|outperform)\w*(?:\s+[\w-]+){0,4}\s+by|higher\s+by|lower\s+by)\s*"
                    r"(?:about\s+|around\s+|nearly\s+|over\s+)?$", re.I)
CHANGE_AFTER = re.compile(r"^\s*(?:%\s*)?(?:higher|lower|better|worse|improvement|gain|increase|decrease|drop|"
                          r"reduction|faster|slower|speed-?up)\b", re.I)
RESULT_VERB = re.compile(r"\b(?:achiev\w*|obtain\w*|reach\w*|attain\w*|yield\w*|scor\w*|records?|recorded|gets?|got)\b"
                         r"(?:\s+[\w-]+){0,4}\s*(?:of|at|=|:)?\s*$", re.I)
METRIC_NEAR = re.compile(r"\b(?:accuracy|F1(?:-score)?|AUC|BLEU|PSNR|SSIM|mAP|mIoU|IoU|error|recall|precision|MSE|RMSE|MAE|"
                         r"top-?[15])\s*(?:of|=|:|is|was)?\s*$", re.I)
RESULT = re.compile(r"(?:achiev\w*|obtain\w*|reach\w*|attain\w*|yield\w*|scor\w*|report\w*|record\w*|records|gets?|"
                    r"accuracy|F1|AUC|BLEU|PSNR|SSIM|mAP|mIoU|IoU|error|recall|precision|loss|MSE|RMSE|MAE|top-?[15])\b"
                    r"[^.]{0,40}$", re.I)


# ------------------------------------------------------------------------------------------------ io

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

def read_csv(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f)
        rows = list(rd)
        return rd.fieldnames, rows


def write_csv(p, fields, rows):
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def jload(p):
    return json.load(open(p, encoding="utf-8")) if p and os.path.exists(p) else None


def jdump(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    json.dump(obj, open(p, "w", encoding="utf-8"), ensure_ascii=False)


def fnum(x, d=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


# ------------------------------------------------------------------------------------------------ layout
def relabel_layout(rows, ir):
    """layout_label / region of each word from the current LayoutNet blocks (PDF coordinates)."""
    if not ir:
        return 0
    by_page = collections.defaultdict(list)
    for b in ir.get("blocks") or []:
        x0, y0, x1, y1 = b["bbox"]
        by_page[int(b["page"])].append(((x1 - x0) * (y1 - y0), b))
    changed = 0
    for r in rows:
        p = int(fnum(r["page"]))
        cx = (fnum(r["pdf_x0"]) + fnum(r["pdf_x1"])) / 2
        cy = (fnum(r["pdf_y0"]) + fnum(r["pdf_y1"])) / 2
        hit = [b for a, b in sorted(by_page.get(p, []), key=lambda t: t[0])
               if b["bbox"][0] - 1 <= cx <= b["bbox"][2] + 1 and b["bbox"][1] - 1 <= cy <= b["bbox"][3] + 1]
        if not hit:
            continue
        lab = hit[0]["label"]
        if r["region"] == "header_footer":
            continue                                    # running heads / page numbers: keep v2 (y-band rule)
        if lab != r["layout_label"]:
            changed += 1
        r["layout_label_v2"] = r["layout_label"]
        r["layout_label"] = lab
        r["layout_confidence"] = hit[0].get("confidence", r.get("layout_confidence"))
        r["region"] = REGION_OF.get(lab, "body")
    return changed


# ------------------------------------------------------------------------------------------------ helpers
LIGA = str.maketrans({"ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl"})
ALGO = re.compile(r"\b(?:end\s+for|end\s+while|end\s+if|return|←|do\b|Input:|Output:|Require:|Ensure:)", re.I)


def is_value_word(words, i, sentence=""):
    words = [x.translate(LIGA) for x in words]
    w = words[i]
    prev = words[i - 1] if i > 0 else ""
    if re.fullmatch(r"\d{1,3}:", w) or re.fullmatch(r"\d{1,2}\)", w):
        return False                                   # algorithm line "9:", list item "2)"
    if re.fullmatch(r"\d{1,2}\.", w) and (re.search(r"[.)]$", prev) or not prev):
        return False                                   # "5. the white mushrooms. 6. the bell peppers."
    if sentence and ALGO.search(sentence) and re.fullmatch(r"\d{1,2}[.:]?", w):
        return False                                   # numbered lines of pseudo-code
    if prev in ("and", "or", "-", "–", ",", "to") and i > 1 and re.search(r"\d", words[i - 2]) and i > 2             and REF_WORD.match(words[i - 3]):
        return False                                   # "terms 3 and 4", "Sec. 5.2 - 5.3"
    if re.fullmatch(r"\(?\d{5,}\)?[.,;)]*", w) and not re.search(r"[%×]", w):
        return False                                   # grant / project numbers
    if not NUM.match(w) or re.fullmatch(r"\[\d+(?:[,–-]\d+)*\][.,;]?", w):
        return False
    core = re.sub(r"[^\d.]", "", re.sub(r"[)\],;:.]+$", "", w))
    if re.fullmatch(r"(?:19|20)\d\d", core):
        return False                                   # years, also "2018)." at the end of a citation
    if i > 0 and REF_WORD.match(prev):
        return False
    if re.fullmatch(r"\(\d{1,3}\)[.,;:]?", w):
        return False                                   # "(2)": an equation number
    nxt = words[i + 1] if i + 1 < len(words) else ""
    if re.fullmatch(r"\d{1,2}[.)]", w) and nxt[:1].isupper():
        return False                                   # "1. Quantize ...": a list item
    return True


def rule_role(left, right, small_int=False):
    """Role of a text value from the words around it (no model): (role, confidence) or (None, 0)."""
    if HYPER.search(left[-45:]) or HYPER_AFTER.match(right):
        return "hyperparameter", 0.8
    if CHANGE.search(left[-50:]) or CHANGE_AFTER.match(right[:30]):
        return "relative_change", 0.8
    if small_int:
        return None, 0.0                               # "1 bit", "α = 1": not a reported result
    if RESULT_VERB.search(left[-45:]) or METRIC_NEAR.search(left[-18:]) or             re.match(r"^\s*%?\s*(?:accuracy|F1|AUC|mAP|mIoU|PSNR|dB|BLEU|top-?1)\b", right, re.I):
        return "absolute_result", 0.65
    return None, 0.0


class Paper:
    def __init__(self, pid, rows, ner, re_js, fact):
        self.pid, self.rows, self.ner, self.re, self.fact = pid, rows, ner, re_js, fact
        self.idx = {(int(fnum(r["page"])), int(fnum(r["order"]))): k for k, r in enumerate(rows)}
        self.ents = {e["entity_id"]: e for e in ner["entities"] if e.get("entity", True)}
        self.unknown = collections.defaultdict(set)     # value id -> slots not to train
        self.roles = {}                                 # value id -> (role, conf, source)
        self.new_rel = []
        self.n_new = 0
        self.stats = collections.Counter()

    def orders_of(self, e):
        return [(int(e["page"]), int(o)) for o in e.get("word_orders") or []]

    def covered(self):
        cov = {}
        for e in self.ents.values():
            for k in self.orders_of(e):
                cov[k] = e["entity_id"]
        return cov

    def new_entity(self, typ, keys, source, score=0.95):
        keys = sorted(keys)
        rws = [self.rows[self.idx[k]] for k in keys if k in self.idx]
        if not rws:
            return None
        self.n_new += 1
        eid = f"{self.pid}::V3E{self.n_new:05d}"
        e = {"entity_id": eid, "text": " ".join(r["text"] for r in rws), "entity_type": typ, "entity": True,
             "page": keys[0][0], "word_orders": [k[1] for k in keys], "n_words": len(keys),
             "bbox_pdf": [min(fnum(r["pdf_x0"]) for r in rws), min(fnum(r["pdf_y0"]) for r in rws),
                          max(fnum(r["pdf_x1"]) for r in rws), max(fnum(r["pdf_y1"]) for r in rws)],
             "score": score, "needs_review": False, "sources": [source]}
        self.ents[eid] = e
        return eid

    def entity_at(self, typ, keys, source, score=0.95):
        """The entity of exactly these words (re-typed if needed); overlapping entities are removed."""
        keys = set(keys)
        for e in list(self.ents.values()):
            ek = set(self.orders_of(e))
            if ek == keys:
                if e["entity_type"] != typ:
                    self.stats[f"retyped_{e['entity_type']}_to_{typ}"] += 1
                    e["entity_type"] = typ
                    e.setdefault("sources", []).append(source)
                return e["entity_id"]
            if ek & keys:
                self.reject(e, f"v3:overlaps_{source}")
        return self.new_entity(typ, keys, source, score)

    def reject(self, e, why):
        self.ents.pop(e["entity_id"], None)
        self.ner.setdefault("rejected_candidates", []).append(
            {k: e.get(k) for k in ("text", "entity_type", "page", "word_orders")} | {"reject_reason": why, "entity": False})
        self.stats["rejected:" + why.split(":")[1]] += 1


def keys_from_words(paper, words):
    """Distant / hand label words (page, pdf bbox) -> word keys of the v2 word table."""
    out = []
    for w in words:
        p = int(w["page"])
        bx = w["bbox"]
        best, bo = None, 0.0
        for (pp, o), k in paper.idx.items():
            if pp != p:
                continue
            r = paper.rows[k]
            ix = max(0.0, min(bx[2], fnum(r["pdf_x1"])) - max(bx[0], fnum(r["pdf_x0"])))
            iy = max(0.0, min(bx[3], fnum(r["pdf_y1"])) - max(bx[1], fnum(r["pdf_y0"])))
            ov = ix * iy
            if ov > bo:
                best, bo = (pp, o), ov
        if best:
            out.append(best)
    return sorted(set(out))


def _keys(paper, node):
    """Word keys of a labelled span: given directly (hand labels) or by PDF word boxes (table agreement)."""
    if node.get("keys"):
        return sorted({(int(p), int(o)) for p, o in node["keys"] if (int(p), int(o)) in paper.idx})
    return keys_from_words(paper, node.get("words") or [])


# ------------------------------------------------------------------------------------------------ steps
def clean_ner(paper):
    lab = {(int(fnum(r["page"])), int(fnum(r["order"]))): r["layout_label"] for r in paper.rows}
    for e in list(paper.ents.values()):
        t = e["entity_type"]
        ks = paper.orders_of(e)
        if t in ("MODEL", "DATASET", "METRIC") and ks and all(lab.get(k) == "equation" for k in ks):
            paper.reject(e, "v3:in_equation")
            continue
        txt = (e.get("text") or "").strip()
        if t in ("MODEL", "DATASET") and re.fullmatch(r"[a-z][a-z\-]{3,}", txt) and \
                set(s.split(":")[0] for s in e.get("sources") or []) <= {"dic", "dic_variant", "doc_propagation", "gliner"}:
            paper.reject(e, "v3:common_word")
            continue
        if t == "METRIC" and txt.lower() in {"fidelity", "high-fidelity", "quality", "performance", "efficiency",
                                             "robustness", "scalability"}:
            paper.reject(e, "v3:generic_metric")
            continue
        if t == "METRIC" and txt == "MAP" and "posteriori" in (e.get("context") or "").lower():
            paper.reject(e, "v3:map_posteriori")


def add_text_values(paper):
    """Value-like numbers of body text that v2 left unlabelled become VALUE (slots unknown, role from rules)."""
    cov = paper.covered()
    seq = [r for r in paper.rows if r["layout_label"] in TEXT_LABELS and r["region"] not in ("references", "header_footer")]
    words = [r["text"] for r in seq]
    cit = in_citation(words)
    for i, r in enumerate(seq):
        k = (int(fnum(r["page"])), int(fnum(r["order"])))
        ctx = " ".join(words[max(0, i - 15):i + 15])
        if k in cov or cit[i] or not is_value_word(words, i, ctx):
            continue
        eid = paper.new_entity("VALUE", [k], "v3:rule_text_value", 0.85)
        paper.stats["text_value_added"] += 1
        paper.unknown[eid] |= set(HEAD_TYPES)
        left = " ".join(words[max(0, i - 12):i]) + " "
        right = " " + " ".join(words[i + 1:i + 6])
        small = bool(re.fullmatch(r"\d", re.sub(r"[^\d.%]", "", words[i])))
        role, conf = rule_role(left, right, small)
        if role == "absolute_result" and not re.search(r"\d[.,]\d|%", words[i]):
            role = None                                 # an integer is a count or a setting more often than a result
        if role:
            paper.roles[eid] = (role, conf, "v3:rule")
            paper.stats["rule_role:" + role] += 1


def clean_re(paper):
    """Core relations of v2: keep the clean positives; flagged ones are dropped and their slot marked unknown."""
    keep = []
    for r in paper.re.get("relations", []) if paper.re else []:
        if r.get("schema", "core") != "core":
            continue
        tail = (r.get("tail") or {}).get("entity_id")
        if tail not in paper.ents or (r.get("head") or {}).get("entity_id") not in paper.ents:
            continue
        slot = next(k for k, v in CORE.items() if v == r["relation_type"])
        bad = r.get("needs_review") or any("AUDIT" in str(x) for x in r.get("reasons") or []) \
            or "derived_from_core" in (r.get("sources") or [])
        if r.get("re") and bad:
            paper.unknown[tail].add(slot)
            paper.stats["re_dropped_flagged"] += 1
            continue
        keep.append(r)
    paper.re_keep = keep


NAME_SHAPE = re.compile(r"[a-z][A-Z]|[A-Z]{2,}|\d|[+@_]|^[A-Z][a-z]+[A-Z-]")


def distant_ok(f):
    """Table-agreement facts kept for training: a decimal or percent value (an integer that equals some cell is
    too often a coincidence: counts, '0 .' of a broken '0.98'); the method slot must be a name."""
    v = f["value"]["text"]
    if not re.search(r"\d[.,]\d|\d\s*%", v):
        return False
    m = (f.get("slots") or {}).get("MODEL")
    if m and not NAME_SHAPE.search(m["text"]):
        f["slots"].pop("MODEL")                         # "adversarial" from "Min-PRv1 (adversarial label)"
    return True


def add_labelled(paper, facts, source, all_known):
    """Text facts (distant or hand): VALUE + slot words -> entities, positive relations, roles, known/unknown."""
    if source == "table_agreement":
        seen = set()
        facts = [f for f in facts if distant_ok(f) and not (f["page"], f["sentence"], f["value"]["span"][0]) in seen
                 and not seen.add((f["page"], f["sentence"], f["value"]["span"][0]))]
    for f in facts:
        vkeys = _keys(paper, f["value"])
        if f.get("not_value"):                          # hand label: a citation piece, a section number ...
            for e in list(paper.ents.values()):
                if e["entity_type"] == "VALUE" and set(paper.orders_of(e)) & set(vkeys):
                    paper.reject(e, "v3:hand_not_value")
            paper.stats["hand_not_value"] += 1
            continue
        if not vkeys:
            paper.stats[f"{source}_unaligned"] += 1
            continue
        vid = paper.entity_at("VALUE", vkeys, f"v3:{source}")
        if vid is None:
            continue
        paper.unknown.pop(vid, None)
        paper.re_keep = [r for r in paper.re_keep if (r.get("tail") or {}).get("entity_id") != vid]
        for T in HEAD_TYPES:
            s = (f.get("slots") or {}).get(T)
            if not s or s.get("unknown"):
                if not all_known or (s and s.get("unknown")):
                    paper.unknown[vid].add(T)
                continue
            hk = _keys(paper, s)
            if not hk or set(hk) & set(vkeys):
                paper.unknown[vid].add(T)
                continue
            hid = paper.entity_at(T, hk, f"v3:{source}")
            if hid is None:
                paper.unknown[vid].add(T)
                continue
            h, t = paper.ents[hid], paper.ents[vid]
            paper.new_rel.append({
                "relation_id": f"{paper.pid}::V3R{len(paper.new_rel):05d}", "relation_type": CORE[T], "schema": "core",
                "re": True, "score": 1.0 if all_known else 0.95, "needs_review": False,
                "head": {"entity_id": hid, "text": h["text"], "type": T, "page": h["page"]},
                "tail": {"entity_id": vid, "text": t["text"], "type": "VALUE", "page": t["page"]},
                "record": {"kind": "text", "page": t["page"]}, "sources": [f"v3:{source}"]})
            paper.stats[f"{source}_rel_{T}"] += 1
        role = f.get("role") or ("absolute_result" if source == "table_agreement" else None)
        if role:
            paper.roles[vid] = (role, 1.0 if all_known else 0.9, f"v3:{source}")
        paper.stats[f"{source}_values"] += 1


def build_facts(paper):
    rels = collections.defaultdict(dict)
    for r in paper.re_keep + paper.new_rel:
        if r.get("re"):
            rels[r["tail"]["entity_id"]][r["head"]["type"]] = r["head"]["entity_id"]
    old = {f["value_id"]: f for f in (paper.fact or {}).get("facts", [])}
    facts = []
    for vid, e in paper.ents.items():
        if e["entity_type"] != "VALUE":
            continue
        o = old.get(vid) or {}
        slots = {}
        for T in HEAD_TYPES:
            if T in rels[vid]:
                hid = rels[vid][T]
                slots[T] = {"entity_id": hid, "text": paper.ents[hid]["text"], "conf": 0.95, "source": "v3:relation"}
            elif T in paper.unknown.get(vid, ()):
                slots[T] = {"entity_id": None, "text": None, "conf": 0.0, "source": "v3:unknown"}   # known = False
            else:
                os_ = (o.get("slots") or {}).get(T)
                slots[T] = os_ if os_ and not os_.get("entity_id") else None
        if vid in paper.roles:
            role, rc, rs = paper.roles[vid]
        else:
            role, rc, rs = o.get("role"), fnum(o.get("role_conf"), 0.5), "v2"
        facts.append({"fact_id": f"{vid}::F", "value_id": vid, "value_text": e["text"], "page": e["page"],
                      "slots": slots, "role": role, "role_conf": rc, "role_source": rs,
                      "status": o.get("status") or ("complete" if all(slots.get(T) and slots[T].get("entity_id")
                                                                      for T in ("MODEL", "METRIC")) else "incomplete"),
                      "needs_review": False, "value_kind": o.get("value_kind"), "split": o.get("split"),
                      "llm": {"role": (o.get("llm") or {}).get("role")} if rs == "v2" else {}})
    return facts


def write_bio(paper, fields):
    for r in paper.rows:
        r["entity"], r["entity_type"], r["bio"], r["entity_id"], r["entity_text"] = "False", "", "O", "", ""
    for e in paper.ents.values():
        ks = sorted(paper.orders_of(e))
        for j, k in enumerate(ks):
            if k not in paper.idx:
                continue
            r = paper.rows[paper.idx[k]]
            r["entity"], r["entity_type"], r["entity_id"], r["entity_text"] = "True", e["entity_type"], e["entity_id"], e["text"]
            r["bio"] = ("B-" if j == 0 else "I-") + e["entity_type"]
    return fields + [f for f in ("layout_label_v2",) if f not in fields]


def process(pid, a, hand):
    v2 = Path(a.v2)
    cp = v2 / "output_ner_repaired" / "output_ner" / pid / "ner" / f"{pid}_ner.csv"
    if not cp.exists():
        return None
    fields, rows = read_csv(cp)
    ner = jload(cp.with_suffix(".json"))
    re_js = jload(v2 / "re_output_RE_AUDITED" / "re_output" / pid / "re" / f"{pid}_re.json")
    fact = jload(v2 / "fact_output (2)" / "fact_output" / pid / "fact" / f"{pid}_fact.json")
    if not ner:
        return None
    paper = Paper(pid, rows, ner, re_js, fact)
    ir = jload(Path(a.ir) / "ir" / f"{pid}.json")
    paper.stats["layout_relabelled_words"] = relabel_layout(rows, ir)
    paper.stats["has_ir"] = int(ir is not None)
    clean_ner(paper)
    clean_re(paper)
    add_text_values(paper)
    dist = jload(Path(a.ir) / f"{pid}.json") or {}
    add_labelled(paper, dist.get("facts") or [], "table_agreement", all_known=False)
    if pid in hand:
        add_labelled(paper, hand[pid], "hand", all_known=True)
    alive = lambda r: (r.get("head") or {}).get("entity_id") in paper.ents and (r.get("tail") or {}).get("entity_id") in paper.ents
    paper.re_keep = [r for r in paper.re_keep if alive(r)]           # entities removed after the RE pass
    paper.new_rel = [r for r in paper.new_rel if alive(r)]
    facts = build_facts(paper)
    gold = pid in a.gold
    root = Path(a.out) / ("gold" if gold else "train")
    fields = write_bio(paper, fields)
    write_csv(root / "ner" / pid / f"{pid}_ner.csv", fields, rows)
    ner["entities"] = list(paper.ents.values())
    ner["v3"] = {"version": "v3", "stats": dict(paper.stats)}
    ner["models"] = dict(ner.get("models") or {}, layout="PaperGuard LayoutNet (current)", v3="build_v3.py")
    jdump(root / "ner" / pid / f"{pid}_ner.json", ner)
    rj = {k: v for k, v in (re_js or {}).items() if k != "relations"}
    rj["relations"] = paper.re_keep + paper.new_rel
    rj["unknown_slots"] = {k: sorted(v) for k, v in paper.unknown.items() if v and k in paper.ents}
    rj["v3"] = {"note": "core relations only; flagged v2 relations removed; unknown_slots are not trained"}
    jdump(root / "re" / pid / f"{pid}_re.json", rj)
    fj = {k: v for k, v in (fact or {}).items() if k not in ("facts", "groups")}
    fj["facts"] = facts
    jdump(root / "fact" / pid / f"{pid}_fact.json", fj)
    return paper.stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--v2", required=True)
    ap.add_argument("--ir", required=True)
    ap.add_argument("--labels", default=str(Path(__file__).parent / "labels"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--gold_list", default=str(Path(__file__).parent / "gold_papers.txt"))
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    a.gold = set(Path(a.gold_list).read_text().split()) if os.path.exists(a.gold_list) else set()
    hand = collections.defaultdict(list)
    for p in sorted(Path(a.labels).glob("*.jsonl")) if os.path.isdir(a.labels) else []:
        for line in open(p, encoding="utf-8"):
            if line.strip():
                f = json.loads(line)
                hand[f["paper_id"]].append(f)
    pids = a.only or sorted(os.listdir(Path(a.v2) / "output_ner_repaired" / "output_ner"))
    tot = collections.Counter()
    n = 0
    for pid in pids:
        if pid.startswith("_"):
            continue
        st = process(pid, a, hand)
        if st is None:
            continue
        n += 1
        tot.update(st)
        if n % 50 == 0:
            print(n, "papers", flush=True)
    tot["papers"] = n
    tot["gold_papers"] = len([p for p in pids if p in a.gold])
    jdump(Path(a.out) / "build_stats.json", dict(tot))
    print(json.dumps(dict(tot), indent=1))


if __name__ == "__main__":
    main()
