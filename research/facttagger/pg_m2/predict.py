"""Inference: NER (proposal + LUKE span classification), RE/FACT (VALUE-centric), output assembly."""
import csv
import json
import os
from collections import defaultdict

import numpy as np
import torch

from . import SCHEMA, __version__
from .data import collate_ner, collate_re
from .features import (annotate_paper, ner_windows, build_ner_example, paper_entity_index, build_re_example,
                       NER_LABELS, SPAN_CLASSES, value_allowed)
from .text_utils import (ENT_TYPES, HEAD_TYPES, CORE_RELS, ROLES, clean_entity_text, parse_numeric,
                         is_single_number, norm_key)

B_IDX = {t: NER_LABELS.index(f"B-{t}") for t in ENT_TYPES}
I_IDX = {t: NER_LABELS.index(f"I-{t}") for t in ENT_TYPES}


def _to(batch, device):
    return {k: v.to(device) for k, v in batch.items()}


def _autocast(device):
    if str(device).startswith("cuda"):
        return torch.autocast("cuda", dtype=torch.float16)
    return torch.autocast("cpu", enabled=False)


# =============================================================== NER
@torch.no_grad()
def ner_score_paper(model, paper, wt, cfg, dic, ext, device, max_mention=30):
    """Return {(s,e): probs over SPAN_CLASSES} for all candidate spans (global word idx)."""
    cn = cfg["ner"]
    annotate_paper(paper, dic, ext)
    wins = ner_windows(paper, wt, cn["max_seq_len"], cn["window_stride_words"])
    bs = cn["infer_batch_size"]
    max_span = cn["max_span_words"]
    tau = cn["proposal_min_prob"]
    mix = cn.get("bio_mix", 0.25)
    scores = {}
    for i0 in range(0, len(wins), bs):
        chunk = wins[i0:i0 + bs]
        exs = [build_ner_example(paper, ws, wt, cn, dic, train=False, cand_spans=[]) for _, ws in chunk]
        batch = collate_ner(exs, wt.pad, max_mention, with_labels=False)
        with _autocast(device):
            bio = model.bio_logits(batch["input_ids"].to(device), batch["attention_mask"].to(device),
                                   batch["token_type_ids"].to(device)).float().softmax(-1).cpu().numpy()
        # proposals
        all_items = []
        for k, ((_, ws), ex) in enumerate(zip(chunk, exs)):
            pw = bio[k][ex["word_starts"]]                     # (n_words, n_labels)
            nw = len(ws)
            pB = sum(pw[:, B_IDX[t]] for t in ENT_TYPES)
            pI = sum(pw[:, I_IDX[t]] for t in ENT_TYPES)
            cand = {}
            for a in range(nw):
                if pB[a] < tau:
                    continue
                for b in range(a + 1, min(nw, a + max_span) + 1):
                    if b > a + 1 and pI[b - 1] < tau:
                        break
                    typed = np.array([pw[a, B_IDX[t]] * np.prod(pw[a + 1:b, I_IDX[t]]) if b > a + 1 else pw[a, B_IDX[t]]
                                      for t in ENT_TYPES])
                    cand[(ws[a], ws[b - 1] + 1)] = typed
            wset = set(ws)
            for (s, e, _l, _c) in paper["dic_spans"]:
                if s in wset and (e - 1) in wset and e - s <= max_span:
                    cand.setdefault((s, e), np.zeros(len(ENT_TYPES)))
            for g in ws:
                if paper["rx_tag"][g]:
                    cand.setdefault((g, g + 1), np.zeros(len(ENT_TYPES)))
            items = sorted(cand.items(), key=lambda kv: -kv[1].max())[: cn["max_candidates_per_window"]]
            for j in range(0, len(items), cn["max_entities"]):
                all_items.append((k, items[j:j + cn["max_entities"]]))
        # span classification in batches of windows x candidate-chunks
        for j0 in range(0, len(all_items), bs):
            sub = all_items[j0:j0 + bs]
            exs2 = [build_ner_example(paper, chunk[k][1], wt, cn, dic, train=False,
                                      cand_spans=[se for se, _ in items]) for k, items in sub]
            batch = _to(collate_ner(exs2, wt.pad, max_mention, with_labels=False), device)
            with _autocast(device):
                lg = model.span_logits(batch["input_ids"], batch["attention_mask"], batch["token_type_ids"],
                                       batch["ent_pos"], batch["ent_mask"], batch["span_start"], batch["span_end"],
                                       batch["span_feats"]).float().softmax(-1).cpu().numpy()
            for r, ((k, items), ex) in enumerate(zip(sub, exs2)):
                ws = chunk[k][1]
                bio_typed = {se: t for se, t in items}
                for q, (a, b) in enumerate(ex["spans"]):
                    se = (ws[a], ws[b - 1] + 1)
                    p = lg[r, q].copy()
                    bt = bio_typed.get(se)
                    if bt is not None and mix > 0:
                        pt = np.concatenate([[max(0.0, 1.0 - bt.sum())], bt])
                        p = (1 - mix) * p + mix * pt
                    old = scores.get(se)
                    scores[se] = p if old is None else np.maximum(old, p)
    return scores


_DECODE_CACHE = {}


def _span_table(scores, cache=False):
    """(prob, s, e, type) of the best non-NONE class for every scored span (optionally cached)."""
    key = id(scores)
    hit = _DECODE_CACHE.get(key) if cache else None
    if hit is not None and hit[0] is scores:
        return hit[1]
    rows = []
    for (s, e), p in scores.items():
        k = int(np.argmax(p[1:])) + 1
        rows.append((float(p[k]), s, e, SPAN_CLASSES[k]))
    rows.sort(key=lambda x: -x[0])
    if cache:
        if len(_DECODE_CACHE) > 1024:
            _DECODE_CACHE.clear()
        _DECODE_CACHE[key] = (scores, rows)
    return rows


def decode_entities(paper, scores, thresholds, review_band=0.1, cache=False):
    """Greedy non-overlapping decoding with per-type thresholds + teacher region policy."""
    W = paper["words"]
    used = np.zeros(len(W["text"]), dtype=bool)
    out = []
    for sc, s, e, t in _span_table(scores, cache):
        thr = thresholds.get(t, 0.5)
        if sc < thr or W["skip"][s]:
            continue
        if t == "VALUE" and W["region"][s] in ("heading", "title", "equation_line", "figure_body"):
            continue
        if used[s:e].any():
            continue
        used[s:e] = True
        out.append({"start": s, "end": e, "type": t, "score": sc, "needs_review": sc < thr + review_band})
    out.sort(key=lambda x: x["start"])
    return out


# =============================================================== RE / FACT
@torch.no_grad()
def re_score_paper(model, paper, entities, wt, cfg, dic, ext, device, max_mention=30):
    """entities: list with id/type/start/end. Returns {value_id: {...}}."""
    cr = cfg["re"]
    annotate_paper(paper, dic, ext)
    eidx = paper_entity_index(paper, entities)
    values = [e for e in entities if e["type"] == "VALUE" and value_allowed(paper, e)]
    res = {}
    bs = cr["infer_batch_size"]
    T = len(HEAD_TYPES)
    for i0 in range(0, len(values), bs):
        vs = values[i0:i0 + bs]
        exs = [build_re_example(paper, v, eidx, wt, cr, targets=None, max_mention=max_mention) for v in vs]
        batch = _to(collate_re(exs, wt.pad, max_mention, with_labels=False), device)
        with _autocast(device):
            logits, role = model(**batch)
        probs = logits.float().softmax(-1).cpu().numpy()      # (B, S*T, 1+C)
        rp = role.float().softmax(-1).cpu().numpy()
        for k, (v, ex) in enumerate(zip(vs, exs)):
            r = {"cand_ids": ex["cand_ids"], "cand_types": ex["cand_types"], "role": rp[k].tolist(),
                 "n_cands_total": ex["n_cands_total"]}
            for s_i, hs in enumerate(("re", "fact")):
                r[hs] = {}
                for t_i, t in enumerate(HEAD_TYPES):
                    pr = probs[k, s_i * T + t_i, :1 + len(ex["cand_ids"])]
                    order = np.argsort(-pr)
                    best = int(order[0])
                    alts = [(ex["cand_ids"][j - 1], float(pr[j])) for j in order[:4] if j > 0]
                    r[hs][t] = {"best": None if best == 0 else ex["cand_ids"][best - 1], "p_best": float(pr[best]),
                                "p_null": float(pr[0]), "alts": alts}
            res[v["id"]] = r
    return res


def link_slots(re_res, thresholds):
    """Turn slot distributions into links: {value_id: {set: {T: (head_id|None, prob)}}}."""
    out = {}
    for vid, r in re_res.items():
        o = {}
        for hs in ("re", "fact"):
            o[hs] = {}
            for t in HEAD_TYPES:
                d = r[hs][t]
                thr = thresholds.get(f"{hs}:{t}", 0.5)
                if d["alts"] and d["alts"][0][1] >= thr:
                    o[hs][t] = (d["alts"][0][0], d["alts"][0][1])
                else:
                    o[hs][t] = (None, d["p_null"])
        o["role"] = r["role"]
        out[vid] = o
    return out


# =============================================================== output assembly
def _union(boxes):
    b = np.asarray(boxes, dtype=float)
    return [round(float(b[:, 0].min()), 2), round(float(b[:, 1].min()), 2), round(float(b[:, 2].max()), 2),
            round(float(b[:, 3].max()), 2)]


def _context(paper, s, e, chars=240):
    W = paper["words"]
    lo, hi = max(0, s - 30), min(len(W["text"]), e + 30)
    left = " ".join(W["text"][lo:s])[-chars // 2:]
    right = " ".join(W["text"][e:hi])[:chars // 2]
    return (left + " " + " ".join(W["text"][s:e]) + " " + right).strip()


def make_entity_records(paper, ents, ext, dic, prefix="E"):
    W = paper["words"]
    pid = paper["paper_id"]
    out = []
    for k, e in enumerate(ents):
        s, t = e["start"], e["end"]
        words_text = " ".join(W["text"][s:t])
        text = e.get("text") or clean_entity_text(e["type"], words_text, ext)
        rec = {"entity_id": e.get("id") or f"{pid}::{prefix}{k:05d}", "text": text, "entity_type": e["type"],
               "entity": True, "page": int(W["page"][s]), "word_orders": [int(x) for x in W["order"][s:t]],
               "words_text": words_text, "n_words": t - s,
               "bbox": _union(W["bbox"][s:t]), "bbox_pdf": _union(W["bbox_pdf"][s:t]),
               "line_bboxes": [_union(W["bbox"][[i for i in range(s, t) if W["line_id"][i] == l]])
                               for l in sorted(set(int(x) for x in W["line_id"][s:t]))],
               "score": round(float(e.get("score", 1.0)), 4), "needs_review": bool(e.get("needs_review", False)),
               "sources": e.get("sources") or ["luke"], "evidence": ["pg-model2-luke"],
               "context": _context(paper, s, t)}
        if dic is not None and e["type"] in HEAD_TYPES:
            rec["canonical"] = dic.canonical(e["type"], text) or text
        rec["region"] = str(W["region"][s])
        rec["layout_label"] = str(W["layout"][s])
        e["id"] = rec["entity_id"]
        e["text"] = text
        out.append(rec)
    return out


def _ent_node(rec):
    return {k: rec[k] for k in ("entity_id", "text", "page", "bbox", "bbox_pdf")} | {
        "type": rec["entity_type"], "word_indices": rec["word_orders"]}


def assemble(paper, ent_recs, links, re_res, cfg, thresholds, dic):
    """Build re.json relations + fact.json facts/groups (teacher-compatible field names)."""
    pid = paper["paper_id"]
    W = paper["words"]
    by_id = {r["entity_id"]: r for r in ent_recs}
    band = cfg["fact"]["review_band"]
    result_roles = set(cfg["fact"]["result_roles"])
    relations, facts = [], []
    rid = 0

    def rel(rtype, schema, h, t, ok, score, review, sources):
        nonlocal rid
        r = {"relation_id": f"{pid}::R{rid:06d}", "relation_type": rtype, "schema": schema, "re": bool(ok),
             "score": round(float(score), 4), "needs_review": bool(review), "head": _ent_node(by_id[h]),
             "tail": _ent_node(by_id[t]), "record": {"page": by_id[t]["page"], "layout": by_id[t]["layout_label"]},
             "sources": sources}
        rid += 1
        relations.append(r)
        return r["relation_id"]

    for vid, lk in links.items():
        if vid not in by_id:
            continue
        rr = re_res[vid]
        rel_ids = {}
        for t in HEAD_TYPES:
            head, p = lk["re"][t]
            thr = thresholds.get(f"re:{t}", 0.5)
            if head is not None:
                rel_ids[t] = rel(CORE_RELS[t], "core", head, vid, True, p, p < thr + band, ["luke_re"])
            for alt, pa in rr["re"][t]["alts"]:
                if alt != head and pa >= 0.05:
                    rel(CORE_RELS[t], "core", alt, vid, False, pa, False, ["luke_re"])
        linked = {t: lk["re"][t][0] for t in HEAD_TYPES if lk["re"][t][0]}
        ts = [t for t in HEAD_TYPES if t in linked]
        for i in range(len(ts)):
            for j in range(i + 1, len(ts)):
                rel(f"{ts[i]}_{ts[j]}", "extended", linked[ts[i]], linked[ts[j]], True,
                    min(lk["re"][ts[i]][1], lk["re"][ts[j]][1]), False, ["derived_from_core"])
        # ---------------- FACT
        vrec = by_id[vid]
        role_p = np.array(lk["role"])
        role = ROLES[int(role_p.argmax())]
        role_conf = float(role_p.max())
        num = parse_numeric(vrec["text"])
        slots, reasons, flags = {}, [], []
        inherited = False
        review = role_conf < thresholds.get("role_review", 0.6)
        for t in HEAD_TYPES:
            head, p = lk["fact"][t]
            thr = thresholds.get(f"fact:{t}", 0.5)
            if head is None:
                slots[t] = None
                continue
            h = by_id[head]
            src = "direct_re" if lk["re"][t][0] == head else "inherited"
            inherited |= src == "inherited"
            slots[t] = {"entity_id": head, "text": h["text"], "canonical": h.get("canonical", h["text"]),
                        "page": h["page"], "bbox": h["bbox"], "source": src, "conf": round(float(p), 4),
                        "relation_id": rel_ids.get(t) if src == "direct_re" else None, "note": ""}
            if p < thr + band:
                review = True
        missing = [t for t in ("MODEL", "DATASET", "METRIC") if slots[t] is None]
        if role not in result_roles:
            status = "rejected"
            reasons.append(f"role:{role}")
        elif not is_single_number(vrec["text"]) or num["value"] is None:
            status = "rejected"
            reasons.append("not a single number")
        elif missing:
            status = "incomplete"
            reasons.append("missing " + "+".join(missing))
            review = True
        else:
            status = "complete_inherited" if inherited else "complete"
            conf = min([slots[t]["conf"] for t in ("MODEL", "DATASET", "METRIC")] + [role_conf])
            if conf < thresholds.get("complete_min_conf", 0.5):
                review = True
                flags.append("low_confidence_complete")
        kind = {"absolute_result": "absolute", "relative_change": "relative"}.get(role)
        split = slots["SPLIT"]["canonical"] if slots.get("SPLIT") else "unspecified"
        sec = int(W["section"][paper_word_index(paper, vrec)])
        sec_title = paper["sections"][sec][1] if sec >= 0 else ""
        sec_kind = paper["sections"][sec][2] if sec >= 0 else "none"

        def nk(t):
            return norm_key(slots[t]["canonical"]) if slots.get(t) else ""
        key_loose = "|".join([nk("MODEL"), nk("DATASET"), nk("METRIC"), kind or ""]) if status.startswith("complete") else ""
        key_strict = key_loose + f"|{norm_key(split) or 'unspecified'}|" if key_loose else ""
        facts.append({
            "fact_id": f"{pid}::F{len(facts):05d}", "value_id": vid, "value_text": vrec["text"],
            "page": vrec["page"], "bbox": vrec["bbox"], "bbox_pdf": vrec["bbox_pdf"], "status": status,
            "reasons": reasons, "needs_review": bool(review and status != "rejected"), "flags": flags,
            "role": role, "role_conf": round(role_conf, 4), "role_source": "luke_re",
            "role_probs": {r: round(float(x), 4) for r, x in zip(ROLES, role_p)},
            "value_kind": kind, "numeric": num, "slots": slots, "split": split, "conditions": [],
            "location": {"record_kind": "table" if vrec["layout_label"] and "table" in vrec["layout_label"] else "text",
                         "layout": vrec["layout_label"], "region": vrec["region"], "section": sec_title,
                         "section_kind": sec_kind},
            "evidence": vrec["context"],
            "relation_ids": [x for x in rel_ids.values()],
            "key_loose": key_loose, "key_strict": key_strict, "group_id": None, "group_size": 0})
    # groups (same key -> values should agree within rounding tolerance)
    groups = []
    by_key = defaultdict(list)
    for f in facts:
        if f["key_strict"]:
            by_key[f["key_strict"]].append(f)
    for key, fs in by_key.items():
        gid = f"{pid}::G{len(groups):04d}"
        vals = [f["numeric"]["normalized"] for f in fs]
        tol = max((f["numeric"]["tolerance"] or 0) for f in fs)
        agree = all(v is not None for v in vals) and (max(vals) - min(vals) <= 2 * tol + 1e-12)
        for f in fs:
            f["group_id"], f["group_size"] = gid, len(fs)
        groups.append({"group_id": gid, "key": key, "n_facts": len(fs), "fact_ids": [f["fact_id"] for f in fs],
                       "values": [f["value_text"] for f in fs],
                       "locations": [f"p{f['page']}:{f['location']['record_kind']}:{f['location']['section']}" for f in fs],
                       "values_agree": bool(agree)})
    return relations, facts, groups


def paper_word_index(paper, rec):
    W = paper["words"]
    a, b = paper["page_range"][rec["page"]]
    o = rec["word_orders"][0]
    for i in range(a, b):
        if int(W["order"][i]) == o:
            return i
    return a


# =============================================================== writers
def write_outputs(out_dir, paper, ent_recs, relations, facts, groups, meta):
    pid = paper["paper_id"]
    base = os.path.join(out_dir, pid)
    for sub in ("ner", "re", "fact"):
        os.makedirs(os.path.join(base, sub), exist_ok=True)
    by_type = defaultdict(int)
    for e in ent_recs:
        by_type[e["entity_type"]] += 1
    head = {"paper_id": pid, "schema": SCHEMA, "producer": f"pg-model2-luke {__version__}"} | meta
    ner = head | {"labels": ENT_TYPES, "stats": {"n_words": len(paper["words"]["text"]), "n_entities": len(ent_recs),
                                                 "by_type": dict(by_type),
                                                 "n_needs_review": sum(e["needs_review"] for e in ent_recs)},
                  "entities": ent_recs}
    rel_stats = defaultdict(int)
    for r in relations:
        if r["re"]:
            rel_stats[r["relation_type"]] += 1
    re_js = head | {"entity_source": "pg-model2-luke-ner", "direction": "head -> tail (core: component -> VALUE)",
                    "stats": {"n_relations": len(relations), "n_true": sum(r["re"] for r in relations),
                              "true_by_type": dict(rel_stats)}, "relations": relations}
    st = defaultdict(int)
    for f in facts:
        st[f["status"]] += 1
    fact_js = head | {"definition": "one fact = one reported VALUE whose role is a result + MODEL, DATASET, METRIC "
                                    "(required), SPLIT (optional); every slot has source and confidence",
                      "stats": {"n_values": len(facts), "by_status": dict(st),
                                "n_facts": st["complete"] + st["complete_inherited"],
                                "n_needs_review": sum(f["needs_review"] for f in facts),
                                "n_groups_multi": sum(g["n_facts"] > 1 for g in groups),
                                "n_groups_disagree": sum((g["n_facts"] > 1) and not g["values_agree"] for g in groups)},
                      "facts": facts, "groups": groups}
    for sub, js in (("ner", ner), ("re", re_js), ("fact", fact_js)):
        with open(os.path.join(base, sub, f"{pid}_{sub}.json"), "w", encoding="utf-8") as f:
            json.dump(js, f, ensure_ascii=False, indent=1)
    # flat CSVs
    W = paper["words"]
    tag = {}
    for e in ent_recs:
        s = paper_word_index(paper, e)
        for k in range(e["n_words"]):
            tag[s + k] = ("B-" if k == 0 else "I-") + e["entity_type"], e["entity_id"]
    with open(os.path.join(base, "ner", f"{pid}_ner.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["paper_id", "page", "order", "text", "x0", "y0", "x1", "y1", "layout_label", "region", "bio",
                    "entity_id"])
        for i in range(len(W["text"])):
            b, eid = tag.get(i, ("O", ""))
            w.writerow([pid, int(W["page"][i]), int(W["order"][i]), W["text"][i], *[round(float(x), 2) for x in W["bbox"][i]],
                        W["layout"][i], W["region"][i], b, eid])
    with open(os.path.join(base, "re", f"{pid}_re.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["paper_id", "relation_id", "relation_type", "schema", "re", "score", "needs_review", "head_id",
                    "head_type", "head_text", "tail_id", "tail_type", "tail_text", "page"])
        for r in relations:
            w.writerow([pid, r["relation_id"], r["relation_type"], r["schema"], r["re"], r["score"], r["needs_review"],
                        r["head"]["entity_id"], r["head"]["type"], r["head"]["text"], r["tail"]["entity_id"],
                        r["tail"]["type"], r["tail"]["text"], r["record"]["page"]])
    with open(os.path.join(base, "fact", f"{pid}_fact.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        cols = ["paper_id", "fact_id", "value_id", "status", "needs_review", "role", "role_conf", "value_text",
                "numeric_value", "unit", "std", "scale", "value_kind", "model", "model_canonical", "model_conf",
                "dataset", "dataset_canonical", "dataset_conf", "metric", "metric_canonical", "metric_conf", "split",
                "page", "section", "key_strict", "group_id", "group_size", "bbox"]
        w.writerow(cols)
        for fc in facts:
            s = fc["slots"]

            def g(t, k):
                return s[t][k] if s.get(t) else ""
            w.writerow([pid, fc["fact_id"], fc["value_id"], fc["status"], fc["needs_review"], fc["role"],
                        fc["role_conf"], fc["value_text"], fc["numeric"]["value"], fc["numeric"]["unit"],
                        fc["numeric"]["std"], fc["numeric"]["scale"], fc["value_kind"],
                        g("MODEL", "text"), g("MODEL", "canonical"), g("MODEL", "conf"),
                        g("DATASET", "text"), g("DATASET", "canonical"), g("DATASET", "conf"),
                        g("METRIC", "text"), g("METRIC", "canonical"), g("METRIC", "conf"), fc["split"], fc["page"],
                        fc["location"]["section"], fc["key_strict"], fc["group_id"], fc["group_size"], fc["bbox"]])


def run_paper(paper, ner_model, re_model, wt, cfg, dic, ext, thresholds, device, max_mention=30, gold_entities=None):
    """Full Model-2 pipeline on one parsed paper. Returns (ent_recs, relations, facts, groups, raw)."""
    if gold_entities is None:
        scores = ner_score_paper(ner_model, paper, wt, cfg, dic, ext, device, max_mention)
        ents = decode_entities(paper, scores, thresholds.get("ner", {}), cfg["ner"].get("review_band", 0.1))
        for e in ents:
            e["sources"] = ["luke_ner"]
    else:
        ents = [dict(e) for e in gold_entities]
    ent_recs = make_entity_records(paper, ents, ext, dic)
    re_res = re_score_paper(re_model, paper, ents, wt, cfg, dic, ext, device, max_mention)
    links = link_slots(re_res, thresholds.get("re", {}))
    relations, facts, groups = assemble(paper, ent_recs, links, re_res, cfg, thresholds.get("re", {}), dic)
    return ent_recs, relations, facts, groups, {"ents": ents, "re_res": re_res, "links": links}
