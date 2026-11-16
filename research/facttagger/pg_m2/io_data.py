"""Discovery + parsing of the per-paper NER / RE / FACT files into one compact Paper dict."""
import csv
import glob
import hashlib
import json
import os
import pickle
import sys
from collections import defaultdict

import numpy as np

from .text_utils import (layout_group, looks_like_heading, section_kind, safe_float,
                         SKIP_ALL_REGIONS, HEAD_TYPES, ROLES)

csv.field_size_limit(min(sys.maxsize, 2 ** 31 - 1))


# ---------------------------------------------------------------- discovery
def _scan(dirs, suffix):
    out = {}
    for d in dirs or []:
        if not d or not os.path.exists(d):
            continue
        for p in glob.glob(os.path.join(d, "**", f"*{suffix}"), recursive=True):
            pid = os.path.basename(p)[: -len(suffix)]
            out.setdefault(pid, p)
    return out


def discover(paths):
    ner_json = _scan(paths["ner_dirs"], "_ner.json")
    ner_csv = _scan(paths["ner_dirs"], "_ner.csv")
    re_json = _scan(paths["re_dirs"], "_re.json")
    fact_json = _scan(paths["fact_dirs"], "_fact.json")
    papers = {}
    for pid, cp in ner_csv.items():
        papers[pid] = {"paper_id": pid, "ner_csv": cp, "ner_json": ner_json.get(pid),
                       "re_json": re_json.get(pid), "fact_json": fact_json.get(pid)}
    gold = {}
    gd = paths.get("gold_dirs") or []
    if gd:
        g_csv, g_ner = _scan(gd, "_ner.csv"), _scan(gd, "_ner.json")
        g_re, g_fact = _scan(gd, "_re.json"), _scan(gd, "_fact.json")
        for pid, cp in g_csv.items():
            gold[pid] = {"paper_id": pid, "ner_csv": cp, "ner_json": g_ner.get(pid),
                         "re_json": g_re.get(pid), "fact_json": g_fact.get(pid), "gold": True}
    stats = {"ner_csv": len(ner_csv), "ner_json": len(ner_json), "re_json": len(re_json),
             "fact_json": len(fact_json), "papers_usable": len(papers), "gold_papers": len(gold),
             "ner_json_without_csv": len(set(ner_json) - set(ner_csv))}
    return papers, gold, stats


# ---------------------------------------------------------------- words
def read_words(csv_path):
    """Word table (one row per PDF word) -> dict of numpy arrays (compact, fork-friendly).
    Same schema is used for training data and for inference on new papers."""
    rows = []
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            try:
                page = int(float(r.get("page", 0)))
                order = int(float(r.get("order") or r.get("word_index") or 0))
            except ValueError:
                continue
            r["_page"], r["_order"] = page, order
            rows.append(r)
    return words_from_rows(rows)


def words_from_rows(rows):
    rows = sorted(rows, key=lambda r: (r["_page"], r["_order"]))
    n = len(rows)
    W = {
        "page": np.array([r["_page"] for r in rows], dtype=np.int32),
        "order": np.array([r["_order"] for r in rows], dtype=np.int32),
        "text": np.array([str(r.get("text", "") or "") for r in rows], dtype=object),
        "bbox": np.array([[safe_float(r.get(k)) for k in ("x0", "y0", "x1", "y1")] for r in rows],
                         dtype=np.float32).reshape(n, 4),
        "bbox_pdf": np.array([[safe_float(r.get(k)) for k in ("pdf_x0", "pdf_y0", "pdf_x1", "pdf_y1")]
                              for r in rows], dtype=np.float32).reshape(n, 4),
        "block": np.array([int(safe_float(r.get("source_block"), -1)) for r in rows], dtype=np.int32),
        "line": np.array([int(safe_float(r.get("source_line"), -1)) for r in rows], dtype=np.int32),
        "layout": np.array([str(r.get("layout_label", "") or "") for r in rows], dtype=object),
        "region": np.array([str(r.get("region", "") or "body") for r in rows], dtype=object),
        "bio": np.array([str(r.get("bio", "O") or "O") for r in rows], dtype=object),
    }
    W["lgroup"] = np.array([layout_group(a, b) for a, b in zip(W["layout"], W["region"])], dtype=np.int8)
    W["skip"] = np.array([reg in SKIP_ALL_REGIONS for reg in W["region"]], dtype=bool)
    return W


def add_structure(paper):
    """Line ids, block ids, sections (heading lines), page ranges, captions."""
    W = paper["words"]
    n = len(W["text"])
    lkey, bkey = {}, {}
    line_id = np.zeros(n, dtype=np.int32)
    block_id = np.zeros(n, dtype=np.int32)
    for i in range(n):
        p = int(W["page"][i])
        line_id[i] = lkey.setdefault((p, int(W["block"][i]), int(W["line"][i])), len(lkey))
        block_id[i] = bkey.setdefault((p, int(W["block"][i])), len(bkey))
    W["line_id"], W["block_id"] = line_id, block_id
    lines = defaultdict(list)
    for i in range(n):
        lines[int(line_id[i])].append(i)
    sections = []  # (first_word_idx, title, kind)
    for lid in sorted(lines, key=lambda k: lines[k][0]):
        idx = lines[lid]
        i0 = idx[0]
        reg = W["region"][i0]
        if reg in ("header_footer", "author"):
            continue
        text = " ".join(W["text"][i] for i in idx).strip()
        is_head = int(W["lgroup"][i0]) == 3 or reg == "heading"
        if (is_head and looks_like_heading(text)) or (reg == "references" and text.lower().startswith("reference")):
            sections.append((i0, text, section_kind(text)))
    sec_of = np.full(n, -1, dtype=np.int32)
    starts = {st: k for k, (st, _, _) in enumerate(sections)}
    s = -1
    for i in range(n):
        if i in starts:
            s = starts[i]
        sec_of[i] = s
    W["section"] = sec_of
    paper["sections"] = sections
    pr = {}
    for i in range(n):
        p = int(W["page"][i])
        if p not in pr:
            pr[p] = [i, i + 1]
        pr[p][1] = i + 1
    paper["page_range"] = pr
    blocks = defaultdict(list)
    for i in range(n):
        blocks[int(block_id[i])].append(i)
    caps = defaultdict(list)
    for bid, idx in blocks.items():
        if int(W["lgroup"][idx[0]]) == 2:
            caps[int(W["page"][idx[0]])].append(idx)
    paper["captions"] = dict(caps)
    return paper


# ---------------------------------------------------------------- labels
def _span_from_orders(index, page, orders):
    idx = sorted(index[(page, o)] for o in orders if (page, o) in index)
    if not idx:
        return None
    return idx[0], idx[-1] + 1


def entity_weight(e, cfg_ner):
    w = max(0.3, min(1.0, safe_float(e.get("score"), 0.8)))
    if e.get("needs_review"):
        w *= cfg_ner.get("review_needs_weight", 0.6)
    return w


def rejected_weight(reason, cfg_ner):
    r = reason or ""
    if "not_confirmed_by_llm" in r or "gliner_only" in r:
        return 0.5 * cfg_ner.get("rejected_weight", 1.0)
    return cfg_ner.get("rejected_weight", 1.0)


def parse_paper(meta, cfg):
    W = read_words(meta["ner_csv"])
    index = {(int(p), int(o)): i for i, (p, o) in enumerate(zip(W["page"], W["order"]))}
    paper = {"paper_id": meta["paper_id"], "words": W, "gold": bool(meta.get("gold")),
             "entities": [], "rejected": [], "relations": [], "facts": {},
             "has_ner": False, "has_re": False, "has_fact": False}
    add_structure(paper)
    ent_by_id = {}
    if meta.get("ner_json") and os.path.exists(meta["ner_json"]):
        with open(meta["ner_json"], encoding="utf-8") as f:
            js = json.load(f)
        paper["has_ner"] = True
        paper["pdf"] = js.get("pdf") or ""
        for e in js.get("entities", []) or []:
            sp = _span_from_orders(index, e.get("page"), e.get("word_orders") or [])
            if sp is None or e.get("entity") is False:
                continue
            rec = {"id": e.get("entity_id"), "type": e.get("entity_type"), "start": sp[0], "end": sp[1],
                   "text": e.get("text"), "score": safe_float(e.get("score"), 0.8),
                   "needs_review": bool(e.get("needs_review")), "sources": e.get("sources") or [],
                   "w": entity_weight(e, cfg["ner"])}
            paper["entities"].append(rec)
            ent_by_id[rec["id"]] = rec
        for e in js.get("rejected_candidates", []) or []:
            sp = _span_from_orders(index, e.get("page"), e.get("word_orders") or [])
            if sp is None:
                continue
            paper["rejected"].append({"type": e.get("entity_type"), "start": sp[0], "end": sp[1],
                                      "reason": e.get("reject_reason", ""),
                                      "w": rejected_weight(e.get("reject_reason"), cfg["ner"])})
    else:
        # fall back to BIO column of the CSV
        cur = None
        for i, b in enumerate(list(W["bio"])):
            if b.startswith("B-") or (b.startswith("I-") and (cur is None or cur["type"] != b[2:])):
                if cur:
                    paper["entities"].append(cur)
                cur = {"id": f"{meta['paper_id']}::B{i:05d}", "type": b[2:], "start": i, "end": i + 1,
                       "text": W["text"][i], "score": 0.8, "needs_review": False, "sources": ["bio"], "w": 0.8}
            elif b.startswith("I-") and cur:
                cur["end"] = i + 1
            else:
                if cur:
                    paper["entities"].append(cur)
                cur = None
        if cur:
            paper["entities"].append(cur)
        paper["has_ner"] = bool(paper["entities"])
        ent_by_id = {e["id"]: e for e in paper["entities"]}
    span_to_ent = {(e["start"], e["end"]): e for e in paper["entities"]}

    def resolve(node):
        if not node:
            return None
        e = ent_by_id.get(node.get("entity_id"))
        if e is not None:
            return e
        sp = _span_from_orders(index, node.get("page"), node.get("word_indices") or node.get("word_orders") or [])
        return span_to_ent.get(sp) if sp else None

    if meta.get("re_json") and os.path.exists(meta["re_json"]):
        with open(meta["re_json"], encoding="utf-8") as f:
            js = json.load(f)
        paper["has_re"] = True
        # dataset v3: slots without a trustworthy label are not trained (neither a head nor NULL)
        paper["unknown_slots"] = {k: set(v) for k, v in (js.get("unknown_slots") or {}).items()}
        for r in js.get("relations", []) or []:
            if r.get("schema", "core") != "core":
                continue
            h, t = resolve(r.get("head")), resolve(r.get("tail"))
            if h is None or t is None:
                continue
            paper["relations"].append({"type": r.get("relation_type"), "head": h["id"], "tail": t["id"],
                                       "re": bool(r.get("re")), "score": safe_float(r.get("score"), 0.5),
                                       "needs_review": bool(r.get("needs_review"))})
    if meta.get("fact_json") and os.path.exists(meta["fact_json"]):
        with open(meta["fact_json"], encoding="utf-8") as f:
            js = json.load(f)
        paper["has_fact"] = True
        for fc in js.get("facts", []) or []:
            vid = fc.get("value_id")
            if vid not in ent_by_id:
                continue
            slots = {}
            for t in HEAD_TYPES:
                s = (fc.get("slots") or {}).get(t)
                if s is None:
                    slots[t] = {"entity_id": None, "known": True, "conf": 1.0}
                elif s.get("entity_id") and s["entity_id"] in ent_by_id:
                    slots[t] = {"entity_id": s["entity_id"], "known": True, "conf": safe_float(s.get("conf"), 0.5),
                                "source": s.get("source", "")}
                else:
                    # text-only slot (row label / column header) or entity unknown: no target
                    slots[t] = {"entity_id": None, "known": False, "conf": safe_float(s.get("conf"), 0.5),
                                "source": s.get("source", ""), "text": s.get("text")}
            role_probs = ((fc.get("llm") or {}).get("role") or {})
            paper["facts"][vid] = {"role": fc.get("role"), "role_conf": safe_float(fc.get("role_conf"), 0.5),
                                   "role_probs": {k: safe_float(role_probs.get(k), 0.0) for k in ROLES} if role_probs else None,
                                   "status": fc.get("status"), "needs_review": bool(fc.get("needs_review")),
                                   "slots": slots, "value_kind": fc.get("value_kind"),
                                   "key_loose": fc.get("key_loose", ""), "split": fc.get("split")}
    return paper


# ---------------------------------------------------------------- cache + splits
def _hash01(s, seed):
    h = hashlib.md5(f"{seed}:{s}".encode()).hexdigest()
    return int(h[:8], 16) / 0xFFFFFFFF


def make_splits(pids, cfg, gold_pids=()):
    sf = cfg["paths"].get("split_file")
    gold_pids = set(gold_pids)
    if sf and os.path.exists(sf):
        with open(sf, encoding="utf-8") as f:
            sp = json.load(f)
        out = {k: [p for p in sp.get(k, []) if p in pids and p not in gold_pids] for k in ("train", "val", "test")}
    else:
        a, b, _ = cfg["split_ratio"]
        out = {"train": [], "val": [], "test": []}
        for p in sorted(pids):
            if p in gold_pids:
                continue
            u = _hash01(p, cfg["seed"])
            out["train" if u < a else ("val" if u < a + b else "test")].append(p)
    out["gold_test"] = sorted(gold_pids)
    return out


def _work(args):
    meta, cfg, out_dir = args
    try:
        paper = parse_paper(meta, cfg)
        with open(os.path.join(out_dir, meta["paper_id"] + ".pkl"), "wb") as f:
            pickle.dump(paper, f, protocol=pickle.HIGHEST_PROTOCOL)
        from collections import Counter
        dist = {"ent_" + k: v for k, v in Counter(e["type"] for e in paper["entities"]).items()}
        dist.update({"rel_" + k: v for k, v in Counter(r["type"] for r in paper["relations"] if r["re"]).items()})
        dist.update({"status_" + str(k): v for k, v in Counter(f["status"] for f in paper["facts"].values()).items()})
        dist.update({"role_" + str(k): v for k, v in Counter(f["role"] for f in paper["facts"].values()).items()})
        return meta["paper_id"], {"dist": dist, "words": len(paper["words"]["text"]), "entities": len(paper["entities"]),
                                  "rejected": len(paper["rejected"]), "relations": len(paper["relations"]),
                                  "re_true": sum(r["re"] for r in paper["relations"]),
                                  "facts": len(paper["facts"]), "has_re": paper["has_re"],
                                  "has_fact": paper["has_fact"], "gold": paper["gold"]}, None
    except Exception as ex:  # keep going, report
        return meta["paper_id"], None, repr(ex)


def prepare_cache(cfg, log=print):
    from multiprocessing import Pool
    papers, gold, stats = discover(cfg["paths"])
    log(f"[prepare] discovery: {stats}")
    if not papers and not gold:
        raise SystemExit("No *_ner.csv found. Check paths.ner_dirs in the config.")
    items = sorted(papers.values(), key=lambda m: m["paper_id"])
    if cfg.get("max_papers"):
        items = items[: int(cfg["max_papers"])]
    # gold papers override silver ones with the same id
    items = [m for m in items if m["paper_id"] not in gold] + list(gold.values())
    out_dir = os.path.join(cfg["paths"]["work_dir"], "cache")
    os.makedirs(out_dir, exist_ok=True)
    infos, errors = {}, {}
    nw = max(1, int(cfg.get("num_workers_prepare", 4)))
    jobs = [(m, cfg, out_dir) for m in items]
    if nw == 1:
        res = map(_work, jobs)
    else:
        pool = Pool(nw)
        res = pool.imap_unordered(_work, jobs, chunksize=4)
    for pid, info, err in res:
        if err:
            errors[pid] = err
        else:
            infos[pid] = info
    if nw != 1:
        pool.close()
        pool.join()
    gold_ids = [p for p, i in infos.items() if i["gold"]]
    splits = make_splits([p for p, i in infos.items() if not i["gold"]], cfg, gold_ids)
    manifest = {"stats": stats, "papers": infos, "errors": errors, "splits": splits}
    with open(os.path.join(cfg["paths"]["work_dir"], "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1)
    tot = defaultdict(int)
    for i in infos.values():
        for k, v in i.items():
            if isinstance(v, (int, bool)):
                tot[k] += int(v)
    log(f"[prepare] parsed {len(infos)} papers ({len(errors)} errors); totals {dict(tot)}")
    log("[prepare] splits: " + ", ".join(f"{k}={len(v)}" for k, v in splits.items()))
    if errors:
        log(f"[prepare] first errors: {list(errors.items())[:3]}")
    return manifest


def load_manifest(cfg):
    with open(os.path.join(cfg["paths"]["work_dir"], "manifest.json"), encoding="utf-8") as f:
        return json.load(f)


def load_paper(cfg, pid):
    with open(os.path.join(cfg["paths"]["work_dir"], "cache", pid + ".pkl"), "rb") as f:
        return pickle.load(f)
