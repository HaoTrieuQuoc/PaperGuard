"""Report: metric tables (pandas), figures (matplotlib PNG) and demo tables for the notebook / REPORT.md.

python -m pg_m2.report --config ...      (also called by run_all.py after evaluation)
"""
import csv
import glob
import json
import os

import numpy as np

from .text_utils import ENT_TYPES, HEAD_TYPES

# reference categorical palette (fixed order = entity identity), surfaces and ink
TYPE_COLOR = {"MODEL": "#2a78d6", "DATASET": "#eb6834", "METRIC": "#1baf7a", "VALUE": "#eda100",
              "SPLIT": "#e87ba4", "CITATION": "#008300"}
SURFACE, INK, INK2, MUTED, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#8a8984", "#e4e3df"
BLUE, ORANGE = "#2a78d6", "#eb6834"
SEQ_BLUE = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
TARGET = 0.80

TASK_ROWS = [("ner_strict", "NER", "strict span + type"),
             ("ner_word_overlap", "NER", "word overlap"),
             ("re_reference_entities", "RE", "reference entities"),
             ("re_end_to_end", "RE", "end-to-end"),
             ("fact_slots_reference_entities", "FACT slots", "reference entities"),
             ("fact_exact_reference_entities", "FACT exact", "reference entities"),
             ("fact_exact_end_to_end", "FACT exact", "end-to-end"),
             ("fact_exact_end_to_end_accepted", "FACT exact", "end-to-end, accepted only")]


def _plt():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({
        "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
        "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
        "text.color": INK, "axes.titlecolor": INK, "axes.titleweight": "bold", "axes.titlesize": 11,
        "axes.titlelocation": "left", "font.size": 9.5, "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
        "legend.frameon": False, "figure.dpi": 110})
    return plt


def _read(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ================================================================ tables
def load_all(model_dir, work_dir=None):
    md = os.path.join(model_dir, "metrics")
    out = {"test": _read(os.path.join(md, "test_metrics.json"), {}),
           "ner_tuning": _read(os.path.join(md, "ner_tuning.json")) or _read(os.path.join(work_dir or "", "ner_tuning.json")),
           "re_tuning": _read(os.path.join(md, "re_tuning.json")) or _read(os.path.join(work_dir or "", "re_tuning.json")),
           "manifest": _read(os.path.join(work_dir or "", "manifest.json")) or _read(os.path.join(md, "manifest.json")),
           "ner_hist": _read(os.path.join(work_dir or "", "ner_history.json")) or _read(os.path.join(model_dir, "logs", "ner_history.json")),
           "re_hist": _read(os.path.join(work_dir or "", "re_history.json")) or _read(os.path.join(model_dir, "logs", "re_history.json"))}
    return out


def _md(df):
    """DataFrame -> GitHub markdown table (no tabulate dependency)."""
    if df is None or not len(df):
        return ""
    cols = list(df.columns)
    out = ["| " + " | ".join(str(c) for c in cols) + " |", "|" + "---|" * len(cols)]
    for _, row in df.iterrows():
        out.append("| " + " | ".join("" if v is None or (isinstance(v, float) and np.isnan(v)) else str(v)
                                     for v in row.tolist()) + " |")
    return "\n".join(out)


def _ci(m):
    ci = m.get("ci95")
    return f"[{ci[0]:.3f}, {ci[1]:.3f}]" if ci else ""


def summary_table(rep):
    import pandas as pd
    rows = []
    for key, task, setting in TASK_ROWS:
        m = rep.get(key, {}).get("_micro")
        if not m:
            continue
        rows.append({"Task": task, "Setting": setting, "Precision": m["p"], "Recall": m["r"], "F1": m["f1"],
                     "95% CI (F1)": _ci(m), "TP": m["tp"], "FP": m["fp"], "FN": m["fn"],
                     f"F1 ≥ {TARGET:.2f}": "✓" if m["f1"] >= TARGET else "✗"})
    role = rep.get("fact_role_reference_entities") or {}
    if role:
        rows.append({"Task": "Value role", "Setting": "reference entities", "Precision": None, "Recall": None,
                     "F1": role.get("macro_f1"), "95% CI (F1)": f"accuracy {role.get('accuracy')}", "TP": None,
                     "FP": None, "FN": None, f"F1 ≥ {TARGET:.2f}": "✓" if (role.get("macro_f1") or 0) >= TARGET else "✗"})
    df = pd.DataFrame(rows)
    for c in ("TP", "FP", "FN"):
        if c in df:
            df[c] = df[c].astype("Int64")
    return df


def per_type_table(rep, key):
    import pandas as pd
    rows = []
    for t, m in rep.get(key, {}).items():
        if t.startswith("_"):
            continue
        rows.append({"Type": t, "Precision": m["p"], "Recall": m["r"], "F1": m["f1"], "95% CI (F1)": _ci(m),
                     "Support (reference)": m["tp"] + m["fn"], "Predicted": m["tp"] + m["fp"]})
    return pd.DataFrame(rows)


def thresholds_table(model_dir):
    import pandas as pd
    rows = []
    for sub in ("ner", "re"):
        h = _read(os.path.join(model_dir, sub, "head_config.json"), {}) or {}
        for k, v in (h.get("thresholds") or {}).items():
            rows.append({"Model": sub, "Threshold": k, "Value": v})
    return pd.DataFrame(rows)


def data_table(manifest):
    import pandas as pd
    if not manifest:
        return pd.DataFrame()
    rows = []
    for split, ids in manifest["splits"].items():
        if not ids:
            continue
        agg = {}
        for pid in ids:
            for k, v in (manifest["papers"].get(pid, {}).get("dist") or {}).items():
                agg[k] = agg.get(k, 0) + v
        row = {"Split": split, "Papers": len(ids)}
        row.update({t: agg.get("ent_" + t, 0) for t in ENT_TYPES})
        row["RE true"] = sum(v for k, v in agg.items() if k.startswith("rel_"))
        row["FACT complete"] = agg.get("status_complete", 0) + agg.get("status_complete_inherited", 0)
        rows.append(row)
    return pd.DataFrame(rows)


# ================================================================ figures
def _save(fig, path):
    if path:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        fig.savefig(path, bbox_inches="tight", dpi=130)
    return fig


def _hbar(ax, labels, vals, cis, title, color=BLUE, empty=None):
    y = np.arange(len(labels))[::-1]
    empty = empty or [False] * len(labels)
    ax.barh(y, vals, height=0.56, color=color, edgecolor=SURFACE, linewidth=2, zorder=2)
    for yi, v, ci, e in zip(y, vals, cis, empty):
        if ci and not e:
            ax.plot([ci[0], ci[1]], [yi, yi], color=INK, lw=1.2, zorder=3)
        x_lab = max(v, ci[1] if (ci and not e) else v) + 0.02
        ax.text(x_lab, yi, "n/a" if e else f"{v:.2f}", va="center", ha="left", fontsize=8.5,
                color=MUTED if e else INK)
    ax.axvline(TARGET, color=INK2, lw=1, ls=(0, (4, 3)), zorder=1)
    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    ax.set_xlim(0, 1.12)
    ax.set_xticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.grid(axis="y", visible=False)
    ax.set_title(title)


def fig_summary(rep, path=None):
    plt = _plt()
    labels, vals, cis = [], [], []
    for key, task, setting in TASK_ROWS:
        m = rep.get(key, {}).get("_micro")
        if m:
            labels.append(f"{task} · {setting}")
            vals.append(m["f1"])
            cis.append(m.get("ci95"))
    fig, ax = plt.subplots(figsize=(8.2, 0.42 * len(labels) + 1.0))
    _hbar(ax, labels, vals, cis, "Micro F1 by task")
    ax.set_xlabel(f"F1   (whisker = 95% bootstrap CI over papers, dashed = target {TARGET:.2f})")
    return _save(fig, path)


def fig_per_type(rep, path=None):
    plt = _plt()
    panels = [("ner_strict", "NER · per entity type", ENT_TYPES),
              ("re_reference_entities", "RE · per relation (reference entities)", [f"{t}_VALUE" for t in HEAD_TYPES]),
              ("fact_slots_reference_entities", "FACT · per slot (reference entities)", HEAD_TYPES)]
    fig, axes = plt.subplots(1, 3, figsize=(14, 3.6))
    for ax, (key, title, order) in zip(axes, panels):
        d = rep.get(key, {})
        labs = [t for t in order if t in d]
        _hbar(ax, [f"{t}  (n={d[t]['tp'] + d[t]['fn']})" for t in labs], [d[t]["f1"] for t in labs],
              [d[t].get("ci95") for t in labs], title, empty=[d[t]["tp"] + d[t]["fn"] + d[t]["fp"] == 0 for t in labs])
        ax.set_xlabel(f"F1   (dashed = target {TARGET:.2f})")
    fig.tight_layout()
    return _save(fig, path)


def fig_training(ner_hist, re_hist, path=None):
    plt = _plt()
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 3.6))
    for ax, h, name in ((axes[0], ner_hist, "NER"), (axes[1], re_hist, "RE + FACT")):
        if not h:
            ax.set_title(f"{name}: no history")
            continue
        lc = h.get("loss_curve", []) if isinstance(h, dict) else []
        if lc:
            ax.plot([r["step"] for r in lc], [r["loss"] for r in lc], color=BLUE, lw=2, label="train loss")
            spe = h.get("steps_per_epoch") or 0
            for e in range(1, int(h.get("planned_epochs") or 0)):
                ax.axvline(e * spe, color=GRID, lw=1)
        ax.set_xlabel("optimizer step")
        ax.set_ylabel("loss")
        ep = h.get("epochs", h) if isinstance(h, dict) else h
        ttl = f"{name} · training loss"
        if ep:
            ttl += "   val main per epoch: " + ", ".join(f"{e.get('main', 0):.3f}" for e in ep)
        ax.set_title(ttl)
    fig.tight_layout()
    return _save(fig, path)


def fig_role_confusion(rep, path=None):
    plt = _plt()
    from matplotlib.colors import LinearSegmentedColormap
    role = rep.get("fact_role_reference_entities") or {}
    if not role.get("confusion"):
        return None
    labels, M = role["labels"], np.array(role["confusion"], dtype=float)
    norm = M / np.maximum(M.sum(1, keepdims=True), 1)
    cmap = LinearSegmentedColormap.from_list("seqblue", [SURFACE] + SEQ_BLUE)
    fig, ax = plt.subplots(figsize=(1.0 * len(labels) + 2.6, 0.8 * len(labels) + 1.4))
    ax.imshow(norm, cmap=cmap, vmin=0, vmax=1)
    for i in range(len(labels)):
        for j in range(len(labels)):
            ax.text(j, i, f"{int(M[i, j])}", ha="center", va="center", fontsize=8.5,
                    color=SURFACE if norm[i, j] > 0.55 else INK)
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=30, ha="right")
    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels)
    ax.set_xlabel("predicted role")
    ax.set_ylabel("reference role")
    ax.grid(False)
    ax.set_title("Value role · confusion (row-normalised colour, counts)")
    return _save(fig, path)


def fig_complete_curve(re_tuning, path=None):
    plt = _plt()
    rows = (re_tuning or {}).get("complete_curve") or []
    if not rows:
        return None
    chosen = (re_tuning.get("thresholds") or {}).get("complete_min_conf")
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    x = [r["coverage_recall"] for r in rows]
    y = [r["precision"] for r in rows]
    ax.plot(x, y, color=BLUE, lw=2, marker="o", ms=4)
    for r in rows:
        if chosen is not None and abs(r["complete_min_conf"] - chosen) < 1e-9:
            ax.plot([r["coverage_recall"]], [r["precision"]], marker="o", ms=10, color=ORANGE,
                    markeredgecolor=SURFACE, markeredgewidth=2, zorder=5)
            ax.annotate(f"chosen min conf = {chosen:.2f}\nP={r['precision']:.2f}, R={r['coverage_recall']:.2f}",
                        (r["coverage_recall"], r["precision"]), textcoords="offset points",
                        xytext=(12, 14) if r["precision"] < 0.6 else (12, -34),
                        fontsize=8.5, color=INK)
    ax.axhline(0.95, color=INK2, lw=1, ls=(0, (4, 3)))
    ax.text(1.0, 0.96, "target precision 0.95", ha="right", va="bottom", fontsize=8, color=INK2)
    ax.set_xlim(-0.02, 1.02)
    ax.set_xlabel("recall of complete facts (validation)")
    ax.set_ylabel("precision of accepted facts")
    ax.set_title("FACT · precision vs coverage of auto-accepted facts")
    ax.set_ylim(0, 1.03)
    return _save(fig, path)


def fig_data(manifest, path=None):
    plt = _plt()
    if not manifest:
        return None
    agg = {}
    for pid in manifest["splits"].get("train", []):
        for k, v in (manifest["papers"].get(pid, {}).get("dist") or {}).items():
            agg[k] = agg.get(k, 0) + v
    panels = [("ent_", "Train · entities by type", ENT_TYPES),
              ("rel_", "Train · true core relations", [f"{t}_VALUE" for t in HEAD_TYPES]),
              ("status_", "Train · FACT status", ["complete", "complete_inherited", "incomplete", "rejected"])]
    fig, axes = plt.subplots(1, 3, figsize=(14, 3.4))
    for ax, (pre, title, order) in zip(axes, panels):
        vals = [agg.get(pre + o, 0) for o in order]
        cols = [TYPE_COLOR.get(o, BLUE) for o in order] if pre == "ent_" else [BLUE] * len(order)
        y = np.arange(len(order))[::-1]
        ax.barh(y, vals, color=cols, height=0.56, edgecolor=SURFACE, linewidth=2)
        for yi, v in zip(y, vals):
            ax.text(v, yi, f" {v:,}", va="center", fontsize=8.5, color=INK)
        ax.set_yticks(y)
        ax.set_yticklabels(order)
        ax.grid(axis="y", visible=False)
        ax.set_xlim(0, max(vals + [1]) * 1.18)
        ax.set_title(title)
    fig.tight_layout()
    return _save(fig, path)


def fig_paper_f1(rep, path=None):
    plt = _plt()
    pp = (rep.get("ner_strict", {}).get("_micro") or {}).get("per_paper_f1") or {}
    pf = (rep.get("fact_exact_end_to_end", {}).get("_micro") or {}).get("per_paper_f1") or {}
    if not pp:
        return None
    fig, ax = plt.subplots(figsize=(7.5, 2.6))
    rng = np.random.default_rng(0)
    for k, (vals, name) in enumerate(((list(pp.values()), "NER strict"), (list(pf.values()), "FACT exact e2e"))):
        if not vals:
            continue
        ax.scatter(vals, k + rng.uniform(-0.15, 0.15, len(vals)), s=26, color=BLUE, alpha=0.75,
                   edgecolor=SURFACE, linewidth=1)
        ax.plot([np.median(vals)] * 2, [k - 0.3, k + 0.3], color=INK, lw=2)
    ax.set_yticks([0, 1])
    ax.set_yticklabels(["NER strict", "FACT exact e2e"])
    ax.set_xlim(-0.02, 1.02)
    ax.set_xlabel("F1 per paper (bar = median)")
    ax.set_title("Spread across test papers")
    return _save(fig, path)


# ================================================================ demo (one paper)
def _sample_paths(model_dir, split=None):
    base = os.path.join(model_dir, "samples")
    splits = [split] if split else sorted(os.listdir(base)) if os.path.isdir(base) else []
    out = {}
    for s in splits:
        for d in sorted(glob.glob(os.path.join(base, s, "*"))):
            if os.path.isdir(d):
                out[os.path.basename(d)] = d
    return out


def _load_outputs(d):
    pid = os.path.basename(d)
    js = {k: _read(os.path.join(d, k, f"{pid}_{k}.json"), {}) for k in ("ner", "re", "fact")}
    words = []
    p = os.path.join(d, "ner", f"{pid}_ner.csv")
    if os.path.exists(p):
        with open(p, encoding="utf-8-sig") as f:
            words = list(csv.DictReader(f))
    return pid, js, words


def _reference_keys(work_dir, pid):
    """Teacher facts keyed by word positions, to mark predicted facts as matching / not matching."""
    import pickle
    pk = os.path.join(work_dir or "", "cache", pid + ".pkl")
    if not os.path.exists(pk):
        return None
    with open(pk, "rb") as f:
        P = pickle.load(f)
    W = P["words"]
    pos = {e["id"]: (int(W["page"][e["start"]]), tuple(int(x) for x in W["order"][e["start"]:e["end"]]))
           for e in P["entities"]}
    keys = set()
    for vid, fc in P["facts"].items():
        if fc["status"] not in ("complete", "complete_inherited"):
            continue
        s = fc["slots"]
        if all(s[t]["entity_id"] for t in ("MODEL", "DATASET", "METRIC")):
            keys.add(tuple(pos.get(x) for x in (vid, s["MODEL"]["entity_id"], s["DATASET"]["entity_id"],
                                                s["METRIC"]["entity_id"])))
    return keys


def demo_tables(model_dir, pid=None, work_dir=None, max_rows=25):
    import pandas as pd
    paths = _sample_paths(model_dir)
    if not paths:
        return None
    pid = pid if pid in paths else next(iter(paths))
    pid, js, _ = _load_outputs(paths[pid])
    ents = js["ner"].get("entities", [])
    epos = {e["entity_id"]: (e["page"], tuple(e["word_orders"])) for e in ents}
    ref = _reference_keys(work_dir, pid)
    rows = []
    for fc in js["fact"].get("facts", []):
        s = fc["slots"]

        def g(t):
            return s[t]["canonical"] if s.get(t) else "—"
        match = ""
        if ref is not None and fc["status"].startswith("complete"):
            key = tuple(epos.get(x) for x in (fc["value_id"], s["MODEL"]["entity_id"], s["DATASET"]["entity_id"],
                                               s["METRIC"]["entity_id"]))
            match = "✓" if key in ref else "✗"
        rows.append({"page": fc["page"], "value": fc["value_text"], "model": g("MODEL"), "dataset": g("DATASET"),
                     "metric": g("METRIC"), "split": fc["split"], "role": fc["role"], "status": fc["status"],
                     "review": "yes" if fc["needs_review"] else "", "min slot conf": round(min(
                         [s[t]["conf"] for t in ("MODEL", "DATASET", "METRIC") if s.get(t)] or [0]), 3),
                     "= reference": match, "section": fc["location"].get("section", "")[:40]})
    facts = pd.DataFrame(rows)
    if len(facts):
        facts = facts.sort_values(["status", "page"], key=lambda c: c.map(
            {"complete": 0, "complete_inherited": 1, "incomplete": 2, "rejected": 3}) if c.name == "status" else c)
    ent_df = pd.DataFrame([{"page": e["page"], "type": e["entity_type"], "text": e["text"],
                            "canonical": e.get("canonical", ""), "score": e["score"],
                            "review": "yes" if e["needs_review"] else "", "context": e["context"][:90]}
                           for e in ents])
    groups = pd.DataFrame([{"key (model|dataset|metric|kind|split)": g["key"], "n": g["n_facts"],
                            "values": ", ".join(g["values"]), "values agree": "yes" if g["values_agree"] else "NO"}
                           for g in js["fact"].get("groups", []) if g["n_facts"] > 1])
    counts = pd.DataFrame([{"type": t, "predicted": sum(e["entity_type"] == t for e in ents)} for t in ENT_TYPES])
    return {"paper_id": pid, "facts": facts.head(max_rows) if len(facts) else facts, "facts_all": facts,
            "entities": ent_df.head(max_rows), "entity_counts": counts, "groups": groups,
            "stats": {"ner": js["ner"].get("stats"), "re": js["re"].get("stats"), "fact": js["fact"].get("stats")}}


def fig_page(model_dir, pid=None, page=None, path=None, pdf_dirs=()):
    """Page view: PDF (if reachable) or word boxes, entity boxes by type, VALUE->slot links of complete facts."""
    plt = _plt()
    from matplotlib.patches import Rectangle
    paths = _sample_paths(model_dir)
    if not paths:
        return None
    pid = pid if pid in paths else next(iter(paths))
    pid, js, words = _load_outputs(paths[pid])
    ents = js["ner"].get("entities", [])
    facts = [f for f in js["fact"].get("facts", []) if f["status"].startswith("complete")]
    if page is None:
        cnt = {}
        for f in facts:
            cnt[f["page"]] = cnt.get(f["page"], 0) + 1
        page = max(cnt, key=cnt.get) if cnt else (ents[0]["page"] if ents else 1)
    fig, ax = plt.subplots(figsize=(7.2, 9.6))
    bg = None
    pdf = js["ner"].get("pdf") or ""
    cands = [pdf] + [os.path.join(d, os.path.basename(pdf) or pid + ".pdf") for d in pdf_dirs if d]
    for c in cands:
        if c and os.path.exists(c):
            try:
                try:
                    import pymupdf as fitz
                except ImportError:
                    import fitz
                doc = fitz.open(c)
                pg = doc[page - 1]
                pix = pg.get_pixmap(dpi=110)
                bg = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[..., :3]
                break
            except Exception:
                bg = None
    if bg is not None:
        ax.imshow(bg, extent=(0, 1000, 1000, 0), alpha=0.9)
    else:
        for w in words:
            if int(w["page"]) == page:
                x0, y0, x1, y1 = (float(w[k]) for k in ("x0", "y0", "x1", "y1"))
                ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, facecolor=GRID, edgecolor="none"))
    by_id = {e["entity_id"]: e for e in ents}
    for e in ents:
        if e["page"] != page:
            continue
        x0, y0, x1, y1 = e["bbox"]
        c = TYPE_COLOR.get(e["entity_type"], BLUE)
        ax.add_patch(Rectangle((x0 - 2, y0 - 2), x1 - x0 + 4, y1 - y0 + 4, facecolor=c + "33", edgecolor=c, lw=1.4))
    for f in facts:
        if f["page"] != page:
            continue
        v = by_id.get(f["value_id"])
        if not v:
            continue
        vx, vy = (v["bbox"][0] + v["bbox"][2]) / 2, (v["bbox"][1] + v["bbox"][3]) / 2
        for t in ("MODEL", "DATASET", "METRIC"):
            s = f["slots"].get(t)
            if s and s["page"] == page:
                hx, hy = (s["bbox"][0] + s["bbox"][2]) / 2, (s["bbox"][1] + s["bbox"][3]) / 2
                ax.plot([vx, hx], [vy, hy], color=INK2, lw=0.7, alpha=0.55)
    ax.set_xlim(0, 1000)
    ax.set_ylim(1000, 0)
    ax.set_aspect((bg.shape[0] / bg.shape[1]) if bg is not None else 1.414, adjustable="box")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.grid(False)
    for sp in ax.spines.values():
        sp.set_visible(False)
    handles = [Rectangle((0, 0), 1, 1, facecolor=TYPE_COLOR[t] + "33", edgecolor=TYPE_COLOR[t]) for t in ENT_TYPES]
    ax.legend(handles, ENT_TYPES, loc="upper center", bbox_to_anchor=(0.5, -0.01), ncol=6, fontsize=8.5)
    ax.set_title(f"{pid} · page {page}: entities by type, lines = VALUE → MODEL/DATASET/METRIC of complete facts",
                 fontsize=9.5)
    return _save(fig, path)


# ================================================================ full report
def build_report(model_dir, work_dir=None, pdf_dirs=()):
    figs_dir = os.path.join(model_dir, "metrics", "figures")
    A = load_all(model_dir, work_dir)
    test = A["test"] or {}
    split = "test" if "test" in test else (next(iter(test)) if test else None)
    rep = test.get(split, {}) if split else {}
    made = {}

    def mk(name, fn, *a):
        try:
            f = fn(*a, os.path.join(figs_dir, name + ".png"))
            if f is not None:
                made[name] = os.path.join("figures", name + ".png")
                import matplotlib.pyplot as plt
                plt.close(f)
        except Exception as ex:  # a missing input must never break packaging
            print(f"[report] {name} skipped: {ex!r}")
    if rep:
        mk("summary_f1", fig_summary, rep)
        mk("per_type_f1", fig_per_type, rep)
        mk("role_confusion", fig_role_confusion, rep)
        mk("per_paper_f1", fig_paper_f1, rep)
    mk("training_curves", fig_training, A["ner_hist"], A["re_hist"])
    mk("complete_curve", fig_complete_curve, A["re_tuning"])
    mk("label_distribution", fig_data, A["manifest"])
    mk("demo_page", lambda p: fig_page(model_dir, None, None, p, pdf_dirs))
    L = ["# PaperGuard Model 2 (LUKE-large) – report", ""]
    if rep:
        L += [f"Evaluation split: **{split}** ({rep.get('n_papers')} papers, "
              f"~{rep.get('sec_per_paper')} s/paper end-to-end). Reference = auto-labeling pipeline unless split is "
              "`gold_test`.", "", _md(summary_table(rep)), "",
              "## NER per type", "", _md(per_type_table(rep, "ner_strict")), "",
              "## RE per relation (reference entities)", "",
              _md(per_type_table(rep, "re_reference_entities")), "",
              "## FACT slots (reference entities)", "",
              _md(per_type_table(rep, "fact_slots_reference_entities")), ""]
    dt = data_table(A["manifest"])
    if len(dt):
        L += ["## Data", "", _md(dt), ""]
    tt = thresholds_table(model_dir)
    if len(tt):
        L += ["## Thresholds (chosen on validation)", "", _md(tt), ""]
    demo = demo_tables(model_dir, None, work_dir)
    if demo:
        L += [f"## Demo – {demo['paper_id']}", "", _md(demo["facts"]), ""]
    for name, rel in made.items():
        L += [f"![{name}]({rel})", ""]
    with open(os.path.join(model_dir, "metrics", "REPORT.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    return made


def main():
    from .common import base_args, setup
    ap = base_args("report")
    ap.add_argument("--pdf_dirs", nargs="*", default=[])
    args = ap.parse_args()
    cfg, _ = setup(args)
    made = build_report(cfg["paths"]["output_dir"], cfg["paths"]["work_dir"], args.pdf_dirs or cfg["paths"].get("pdf_dirs", []))
    print(f"[report] figures: {list(made)}")


if __name__ == "__main__":
    main()
