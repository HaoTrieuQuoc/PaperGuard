"""Feature builders: NER windows (span classification) and VALUE-centric RE/FACT samples."""
import math
import random
from collections import Counter, defaultdict

import numpy as np

from .text_utils import (ENT_TYPES, HEAD_TYPES, CORE_RELS, ROLES, TAG_OF, TAG_TARGET, token_type, norm_key,
                         SKIP_VALUE_REGIONS)

NER_LABELS = ["O"] + [f"{p}-{t}" for t in ENT_TYPES for p in ("B", "I")]
NER_LABEL_ID = {l: i for i, l in enumerate(NER_LABELS)}
SPAN_CLASSES = ["NONE"] + ENT_TYPES
SPAN_CLASS_ID = {c: i for i, c in enumerate(SPAN_CLASSES)}
SECTION_KINDS = ["none", "abstract", "introduction", "related_work", "background", "method", "data", "experiment",
                 "discussion", "conclusion", "references", "appendix", "other"]
SECTION_KIND_ID = {k: i for i, k in enumerate(SECTION_KINDS)}
PAIR_FEAT_SIZES = [4, 4, 2, 2, 2, 2, 2, 2, 6, 12, 22, 2, 2, 2, 2, 5]
SPAN_FEAT_SIZES = [9, 8, 6, 3]           # length, dict tag (7 = generic), layout group, regex tag
VALUE_FEAT_SIZES = [6, len(SECTION_KINDS)]


# =============================================================== per-paper annotation (cached)
def annotate_paper(paper, dic, ext):
    """Dictionary / regex tags for every word + dictionary spans. Computed once per process."""
    if "word_tag" in paper:
        return paper
    W = paper["words"]
    n = len(W["text"])
    word_tag = np.zeros(n, dtype=np.int8)
    rx_tag = np.zeros(n, dtype=np.int8)
    dic_spans = []
    blocks = defaultdict(list)
    for i in range(n):
        if not W["skip"][i]:
            blocks[int(W["block_id"][i])].append(i)
    for bid, idx in blocks.items():
        words = [W["text"][i] for i in idx]
        if dic is not None:
            for (a, b, label, canon, rc) in dic.match_words(words):
                s, e = idx[a], idx[b - 1] + 1
                if e - s != b - a:          # non-contiguous inside block (should not happen)
                    continue
                dic_spans.append((s, e, label, canon))
                for k in range(s, e):
                    if word_tag[k] == 0:
                        word_tag[k] = TAG_OF.get(label, 0)
        for i in idx:
            t = ext.word_tag(W["text"][i]) if ext is not None else None
            if t == "VALUE":
                rx_tag[i] = 1
                if word_tag[i] == 0:
                    word_tag[i] = TAG_OF["VALUE"]
            elif t == "CITATION":
                rx_tag[i] = 2
                if word_tag[i] == 0:
                    word_tag[i] = TAG_OF["CITATION"]
    paper["word_tag"], paper["rx_tag"] = word_tag, rx_tag
    paper["dic_spans"] = dic_spans
    paper["dic_span_label"] = {(s, e): TAG_OF.get(l, 0) for s, e, l, _ in dic_spans}
    return paper


# =============================================================== NER
def ner_windows(paper, wt, max_len, stride_words):
    """Split every page (without reference/header/author words) into token-budgeted windows."""
    W = paper["words"]
    out = []
    budget = max_len - 2
    for page, (a, b) in sorted(paper["page_range"].items()):
        idx = [i for i in range(a, b) if not W["skip"][i]]
        if not idx:
            continue
        lens = [len(wt.word(W["text"][i])) for i in idx]
        s = 0
        while s < len(idx):
            tot, e = 0, s
            while e < len(idx) and tot + lens[e] <= budget:
                tot += lens[e]
                e += 1
            if e == s:          # single over-long word
                e = s + 1
            out.append((page, idx[s:e]))
            if e >= len(idx):
                break
            overlap = min(stride_words, (e - s) // 3)       # never more than 1/3 of the window
            s = max(e - overlap, s + 1)
    return out


def _encode_words(word_idx, W, wt, tags):
    ids = [wt.cls]
    tt = [0]
    starts, ends = [], []
    for i in word_idx:
        p = wt.word(W["text"][i])
        starts.append(len(ids))
        ids.extend(p)
        ends.append(len(ids))
        tt.extend([token_type(int(W["lgroup"][i]), int(tags[i]))] * len(p))
    ids.append(wt.sep)
    tt.append(0)
    return ids, tt, starts, ends


def span_feats(paper, s, e, dic=None):
    W = paper["words"]
    L = min(e - s, 8)
    dtag = int(paper["dic_span_label"].get((s, e), 0))
    if dtag == 0 and dic is not None:
        txt = " ".join(W["text"][s:e])
        if dic.is_generic(txt):
            dtag = 7
    rx = int(paper["rx_tag"][s]) if e - s == 1 else 0
    return [L, dtag, int(W["lgroup"][s]), rx]


def build_ner_example(paper, win_words, wt, cfg_ner, dic, rng=None, train=True, cand_spans=None):
    """One NER window. Train: BIO labels + sampled spans. Inference: cand_spans (global (s,e))."""
    W = paper["words"]
    ids, tt, starts, ends = _encode_words(win_words, W, wt, paper["word_tag"])
    pos = {g: k for k, g in enumerate(win_words)}
    nw = len(win_words)
    ex = {"input_ids": ids, "token_type_ids": tt, "word_starts": starts, "word_ends": ends,
          "win_words": win_words}
    max_span = cfg_ner["max_span_words"]

    def local(s, e):
        if s in pos and (e - 1) in pos and pos[e - 1] - pos[s] == e - 1 - s:
            return pos[s], pos[e - 1] + 1
        return None

    if train:
        bio = [0] * nw
        bio_w = [1.0] * nw
        positives = {}
        for ent in paper["entities"]:
            inside = [k for k in range(ent["start"], ent["end"]) if k in pos]
            if not inside:
                continue
            loc = local(ent["start"], ent["end"])
            if loc is None:                    # crosses window border -> ignore those words
                for k in inside:
                    bio[pos[k]] = -100
                continue
            a, b = loc
            t = ent["type"]
            if t not in TAG_OF:
                continue
            bio[a] = NER_LABEL_ID[f"B-{t}"]
            for k in range(a + 1, b):
                bio[k] = NER_LABEL_ID[f"I-{t}"]
            for k in range(a, b):
                bio_w[k] = ent["w"]
            if b - a <= max_span:
                positives[(a, b)] = (SPAN_CLASS_ID[t], ent["w"])
        spans = {k: v for k, v in positives.items()}
        neg = {}
        for r in paper["rejected"]:
            loc = local(r["start"], r["end"])
            if loc and loc not in spans and loc[1] - loc[0] <= max_span:
                neg[loc] = (0, r["w"])
        for (s, e, _l, _c) in paper["dic_spans"]:
            loc = local(s, e)
            if loc and loc not in spans and loc[1] - loc[0] <= max_span:
                neg[loc] = (0, 1.0)
        for k in range(nw):
            if paper["rx_tag"][win_words[k]] and (k, k + 1) not in spans:
                neg[(k, k + 1)] = (0, 1.0)
        rng = rng or random
        for (a, b) in list(positives):            # boundary-perturbed hard negatives
            for (x, y) in ((a - 1, b), (a + 1, b), (a, b - 1), (a, b + 1)):
                if 0 <= x < y <= nw and (x, y) not in spans and y - x <= max_span and rng.random() < 0.5:
                    neg[(x, y)] = (0, 1.0)
        for _ in range(cfg_ner["random_neg_spans"]):
            a = rng.randrange(nw)
            L = min(nw - a, 1 + int(rng.expovariate(0.6)))
            if (a, a + L) not in spans and L <= max_span:
                neg[(a, a + L)] = (0, 0.5)
        neg_items = list(neg.items())
        rng.shuffle(neg_items)
        cap = cfg_ner["max_entities"]
        pos_items = list(spans.items())[:cap]
        items = pos_items + neg_items[: max(0, cap - len(pos_items))]
        ex["bio"] = bio
        ex["bio_w"] = bio_w
    else:
        items = []
        for (s, e) in cand_spans or []:
            loc = local(s, e)
            if loc and loc[1] - loc[0] <= max_span:
                items.append((loc, (0, 1.0)))
    ex["spans"] = [(a, b) for (a, b), _ in items]
    ex["span_label"] = [c for _, (c, _) in items]
    ex["span_w"] = [w for _, (_, w) in items]
    ex["span_feats"] = [span_feats(paper, win_words[a], win_words[b - 1] + 1, dic) for (a, b), _ in items]
    return ex


# =============================================================== RE / FACT
def _center(b):
    return (b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0


def paper_entity_index(paper, entities):
    """Group candidate head entities by type/page and find paper-level frequent names."""
    W = paper["words"]
    by_type = defaultdict(list)
    freq = defaultdict(Counter)
    first = {}
    for e in entities:
        if e["type"] in HEAD_TYPES:
            by_type[e["type"]].append(e)
            k = norm_key(e.get("text") or " ".join(W["text"][e["start"]:e["end"]]))
            freq[e["type"]][k] += 1
            first.setdefault((e["type"], k), e)
    paper_level = {}
    for t, c in freq.items():
        paper_level[t] = [first[(t, k)] for k, _ in c.most_common(4) if k]
    return {"by_type": by_type, "paper_level": paper_level}


def _ent_box(W, e):
    b = W["bbox"][e["start"]:e["end"]]
    return (float(b[:, 0].min()), float(b[:, 1].min()), float(b[:, 2].max()), float(b[:, 3].max()))


def pair_geometry(W, v, c):
    pv, pc = int(W["page"][v["start"]]), int(W["page"][c["start"]])
    bv, bc = _ent_box(W, v), _ent_box(W, c)
    same_page = pv == pc
    hv, hc = bv[3] - bv[1], bc[3] - bc[1]
    (xv, yv), (xc, yc) = _center(bv), _center(bc)
    same_row = same_page and abs(yv - yc) <= 0.6 * max(hv, hc, 1.0)
    ov = min(bv[2], bc[2]) - max(bv[0], bc[0])
    same_col = same_page and ov > 0.3 * max(1.0, min(bv[2] - bv[0], bc[2] - bc[0]))
    return {
        "page_delta": 0 if same_page else (1 if pc == pv - 1 else (2 if pc == pv + 1 else 3)),
        "same_block": int(W["block_id"][v["start"]] == W["block_id"][c["start"]]),
        "same_line": int(W["line_id"][v["start"]] == W["line_id"][c["start"]]),
        "same_row": int(same_row), "same_col": int(same_col),
        "above": int(same_page and yc < yv - 0.5 * hv), "left": int(same_page and xc < xv),
        "dist": abs(c["start"] - v["start"]),
    }


def _priority(W, v, c, geo):
    lg_c = int(W["lgroup"][c["start"]])
    if geo["same_line"]:
        p = 0
    elif geo["same_block"]:
        p = 1
    elif geo["page_delta"] == 0 and (geo["same_row"] or geo["same_col"]) and int(W["lgroup"][v["start"]]) == 1:
        p = 2
    elif geo["page_delta"] == 0 and lg_c == 2:
        p = 3
    elif geo["page_delta"] == 0:
        p = 4
    else:
        p = 5
    return (p, geo["dist"])


def select_candidates(paper, v, eidx, cfg_re):
    W = paper["words"]
    pv = int(W["page"][v["start"]])
    win = cfg_re["page_window"]
    K = cfg_re["max_cands_per_type"]
    out = []
    for t in HEAD_TYPES:
        pool = []
        for c in eidx["by_type"].get(t, []):
            pc = int(W["page"][c["start"]])
            if abs(pc - pv) > win:
                continue
            g = pair_geometry(W, v, c)
            pool.append((_priority(W, v, c, g), c, g))
        pool.sort(key=lambda x: x[0])
        chosen = pool[:K]
        ids = {c["id"] for _, c, _ in chosen}
        for rank, (_, c, g) in enumerate(chosen):
            out.append({"ent": c, "type": t, "geo": g, "rank": rank, "paper_level": 0})
        n_extra = 0
        for c in eidx["paper_level"].get(t, []):
            if n_extra >= cfg_re["paper_level_cands"]:
                break
            if c["id"] in ids:
                continue
            g = pair_geometry(W, v, c)
            out.append({"ent": c, "type": t, "geo": g, "rank": 21, "paper_level": 1})
            ids.add(c["id"])
            n_extra += 1
    return out


def _row_words(paper, v, limit=40):
    W = paper["words"]
    if int(W["lgroup"][v["start"]]) != 1:
        return []
    a, b = paper["page_range"][int(W["page"][v["start"]])]
    bv = _ent_box(W, v)
    yv, hv = (bv[1] + bv[3]) / 2, max(1.0, bv[3] - bv[1])
    blk = W["block_id"][v["start"]]
    res = []
    for i in range(a, b):
        if W["skip"][i] or not (W["lgroup"][i] == 1 or W["block_id"][i] == blk):
            continue
        y = (W["bbox"][i][1] + W["bbox"][i][3]) / 2
        if abs(y - yv) <= 0.6 * hv:
            res.append(i)
    res.sort(key=lambda i: W["bbox"][i][0])
    return res[:limit]


def _col_header_words(paper, v, limit=16):
    W = paper["words"]
    if int(W["lgroup"][v["start"]]) != 1:
        return []
    a, b = paper["page_range"][int(W["page"][v["start"]])]
    bv = _ent_box(W, v)
    cand = []
    for i in range(a, b):
        if W["skip"][i] or W["lgroup"][i] != 1:
            continue
        bb = W["bbox"][i]
        if bb[3] > bv[1]:
            continue
        ov = min(bb[2], bv[2]) - max(bb[0], bv[0])
        if ov > 0.3 * max(1.0, min(bb[2] - bb[0], bv[2] - bv[0])):
            cand.append(i)
    if not cand:
        return []
    lines = sorted({int(W["line_id"][i]) for i in cand}, key=lambda l: min(W["bbox"][i][1] for i in cand
                                                                          if W["line_id"][i] == l))
    top = set(lines[:3])
    res = [i for i in cand if int(W["line_id"][i]) in top]
    res.sort(key=lambda i: (W["bbox"][i][1], W["bbox"][i][0]))
    return res[:limit]


def _caption_words(paper, v, limit=48):
    W = paper["words"]
    if int(W["lgroup"][v["start"]]) != 1:
        return []
    caps = paper["captions"].get(int(W["page"][v["start"]]), [])
    if not caps:
        return []
    yv = W["bbox"][v["start"]][1]
    best = min(caps, key=lambda idx: abs(W["bbox"][idx[0]][1] - yv))
    return best[:limit]


def build_re_example(paper, v, eidx, wt, cfg_re, targets=None, max_mention=30):
    """One VALUE -> encoder input with the VALUE and all candidate heads as LUKE entities."""
    W = paper["words"]
    budget = cfg_re["max_seq_len"] - 1
    cands = select_candidates(paper, v, eidx, cfg_re)
    tags = np.zeros(len(W["text"]), dtype=np.int8)
    for c in cands:
        for k in range(c["ent"]["start"], c["ent"]["end"]):
            tags[k] = TAG_OF[c["type"]]
    for k in range(v["start"], v["end"]):
        tags[k] = TAG_TARGET
    ids, tt = [wt.cls], [0]
    tokpos = {}                       # word idx -> (tok_start, tok_end)
    seg_of_word = {}

    def add_word(i, seg):
        p = wt.word(W["text"][i])
        if len(ids) + len(p) > budget:
            return False
        tokpos[i] = (len(ids), len(ids) + len(p))
        seg_of_word[i] = seg
        ids.extend(p)
        tt.extend([token_type(int(W["lgroup"][i]), int(tags[i]))] * len(p))
        return True

    def add_sep():
        if len(ids) < budget:
            ids.append(wt.sep)
            tt.append(0)

    # section title (plain text)
    sec = int(W["section"][v["start"]])
    if sec >= 0:
        for w in paper["sections"][sec][1].split()[:12]:
            p = wt.word(w)
            ids.extend(p)
            tt.extend([token_type(3, 0)] * len(p))
        add_sep()
    # main window centered on the value (same page, non-skip words)
    a, b = paper["page_range"][int(W["page"][v["start"]])]
    main_budget = int(cfg_re.get("main_ratio", 0.4) * budget)
    left, right = v["start"] - 1, v["end"]
    chosen = list(range(v["start"], v["end"]))
    cost = sum(len(wt.word(W["text"][i])) for i in chosen)
    turn = 0
    while cost < main_budget and (left >= a or right < b):
        if (turn % 2 == 0 and left >= a) or right >= b:
            i = left
            left -= 1
        else:
            i = right
            right += 1
        turn += 1
        if W["skip"][i]:
            continue
        c = len(wt.word(W["text"][i]))
        if cost + c > main_budget:
            break
        chosen.append(i)
        cost += c
    for i in sorted(chosen):
        add_word(i, 0)
    add_sep()
    for seg_id, fn in ((1, _row_words), (2, _col_header_words), (3, _caption_words)):
        ws = [i for i in fn(paper, v) if i not in tokpos]
        if ws:
            for i in ws:
                if not add_word(i, seg_id):
                    break
            add_sep()
    # candidate snippets (priority order) for candidates not yet visible
    order = sorted(range(len(cands)), key=lambda k: (cands[k]["paper_level"], cands[k]["rank"]))
    for k in order:
        c = cands[k]["ent"]
        if all(i in tokpos for i in range(c["start"], c["end"])):
            continue
        lid = W["line_id"][c["start"]]
        lo, hi = c["start"], c["end"]
        while lo - 1 >= 0 and W["line_id"][lo - 1] == lid and c["start"] - (lo - 1) <= cfg_re.get("snippet_words", 5):
            lo -= 1
        while hi < len(W["text"]) and W["line_id"][hi] == lid and hi - c["end"] < cfg_re.get("snippet_words", 5):
            hi += 1
        ws = [i for i in range(lo, hi) if i not in tokpos]
        need = sum(len(wt.word(W["text"][i])) for i in ws) + 1
        if len(ids) + need > budget:
            continue
        for i in ws:
            add_word(i, 4)
        add_sep()
    if ids[-1] != wt.sep:
        ids.append(wt.sep)
        tt.append(0)

    def positions(e):
        if not all(i in tokpos for i in range(e["start"], e["end"])):
            return None
        p = []
        for i in range(e["start"], e["end"]):
            p.extend(range(*tokpos[i]))
        return p[:max_mention]

    vpos = positions(v)
    if vpos is None:      # value itself did not fit (extremely long) -> keep first token
        vpos = [1]
    ent_pos = [vpos]
    ent_tt = [token_type(0, TAG_TARGET)]
    kept, feats = [], []
    vsec = int(W["section"][v["start"]])
    v_in_table = int(W["lgroup"][v["start"]]) == 1
    for c in cands:
        p = positions(c["ent"])
        if p is None:
            continue
        e = c["ent"]
        g = c["geo"]
        ent_pos.append(p)
        ent_tt.append(token_type(0, TAG_OF[c["type"]]))
        kept.append(c)
        feats.append([
            HEAD_TYPES.index(c["type"]), g["page_delta"], g["same_block"], g["same_line"], g["same_row"],
            g["same_col"], g["above"], g["left"], int(W["lgroup"][e["start"]]),
            min(11, int(math.log2(g["dist"] + 1))), min(21, c["rank"]), c["paper_level"],
            int(bool(e.get("canonical") or paper["dic_span_label"].get((e["start"], e["end"])))),
            int(int(W["section"][e["start"]]) == vsec),
            int(v_in_table and int(W["lgroup"][e["start"]]) == 2 and g["page_delta"] == 0),
            seg_of_word.get(e["start"], 0),
        ])
    kind = paper["sections"][vsec][2] if vsec >= 0 else "none"
    ex = {"input_ids": ids, "token_type_ids": tt, "ent_pos": ent_pos, "ent_tt": ent_tt,
          "pair_feats": feats, "cand_types": [HEAD_TYPES.index(c["type"]) for c in kept],
          "cand_ids": [c["ent"]["id"] for c in kept],
          "value_feats": [int(W["lgroup"][v["start"]]), SECTION_KIND_ID.get(kind, 0)],
          "n_cands_total": len(cands)}
    if targets is not None:
        ex.update(make_targets(kept, targets))
    return ex


def value_targets(paper, cfg_re):
    """For every teacher VALUE: RE head per slot, FACT slot per slot, role distribution."""
    rel_by_tail = defaultdict(list)
    for r in paper["relations"]:
        rel_by_tail[r["tail"]].append(r)
    out = {}
    for e in paper["entities"]:
        if e["type"] != "VALUE":
            continue
        t = {"re": {}, "fact": {}, "role": None, "role_w": 0.0}
        if paper["has_re"]:
            rels = rel_by_tail.get(e["id"], [])
            unknown = paper.get("unknown_slots", {}).get(e["id"], ())
            for T in HEAD_TYPES:
                pos = [r for r in rels if r["type"] == CORE_RELS[T] and r["re"]]
                if not pos and T in unknown:
                    continue                      # v3: no label for this slot -> ignored by the loss
                if pos:
                    best = max(pos, key=lambda r: r["score"])
                    t["re"][T] = (best["head"], cfg_re["review_weight"] if best["needs_review"] else 1.0)
                else:
                    t["re"][T] = (None, 1.0)
        f = paper["facts"].get(e["id"])
        if f is not None:
            for T in HEAD_TYPES:
                s = f["slots"][T]
                if not s["known"] or s["conf"] < cfg_re["min_fact_slot_conf"] and s["entity_id"] is not None:
                    continue
                w = max(0.3, min(1.0, s["conf"]))
                if f.get("needs_review"):
                    w *= cfg_re["review_weight"]
                t["fact"][T] = (s["entity_id"], w)
            if f["role"] in ROLES:
                dist = np.zeros(len(ROLES), dtype=np.float32)
                dist[ROLES.index(f["role"])] = 1.0
                if f.get("role_probs"):
                    pr = np.array([f["role_probs"].get(r, 0.0) for r in ROLES], dtype=np.float32)
                    if pr.sum() > 0:
                        dist = 0.6 * dist + 0.4 * pr / pr.sum()
                t["role"] = dist.tolist()
                t["role_w"] = max(0.3, min(1.0, f.get("role_conf", 0.7)))
        out[e["id"]] = t
    return out


def make_targets(kept, t):
    """Target index per (head set, slot): 0 = NULL, k+1 = candidate k, -100 = ignore."""
    tgt, tw = [], []
    for hs in ("re", "fact"):
        for T in HEAD_TYPES:
            if T not in t[hs]:
                tgt.append(-100)
                tw.append(0.0)
                continue
            eid, w = t[hs][T]
            if eid is None:
                tgt.append(0)
                tw.append(w)
                continue
            k = next((k for k, c in enumerate(kept) if c["ent"]["id"] == eid and c["type"] == T), None)
            if k is None:         # gold head not reachable -> no supervision (do not teach NULL)
                tgt.append(-100)
                tw.append(0.0)
            else:
                tgt.append(k + 1)
                tw.append(w)
    return {"slot_tgt": tgt, "slot_w": tw, "role_tgt": t["role"], "role_w": t["role_w"],
            "_reach": [x != -100 for x in tgt]}


def value_allowed(paper, e):
    """Teacher policy: no VALUE in heading/title/equation/figure-body regions."""
    W = paper["words"]
    return W["region"][e["start"]] not in SKIP_VALUE_REGIONS
