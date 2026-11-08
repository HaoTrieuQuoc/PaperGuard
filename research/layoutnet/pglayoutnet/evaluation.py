"""Shared block-level evaluation for every layout model (YOLO, LayoutLMv3, PGLayoutNet).

Evaluation units of a page, independent of the model:
  * text units  - PDF text blocks from the parser; GT = majority label of their words.
  * visual units - GT boxes that contain no PDF word (mostly raster figures); a model must
                   output a box overlapping it (IoU >= 0.5) to get credit.
Each model's output is mapped onto these units, so all models are scored on the same items.
A unit with no prediction counts as a miss (false negative), never as a false positive.
"""

import gzip
import json

import numpy as np

from . import CLASS_NAMES, NO_LABEL

IGNORE_ID = CLASS_NAMES.index("ignore")


def read_jsonl(path):
    path = str(path)
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def page_group(page_size):
    w, h = page_size
    if abs(w - 612) < 5 and abs(h - 792) < 5:
        return "letter"
    if abs(w - 595) < 5 and abs(h - 842) < 5:
        return "a4"
    return "lncs" if w < 500 else "other"


def page_units(rec):
    units = []
    for b in rec["blocks"]:
        if b["label"] != NO_LABEL:
            units.append({"kind": "text", "gt": b["label"], "word_ids": b["word_ids"], "bbox": b["bbox"]})
    for g in rec["gt"]:
        if g["n_words"] == 0:
            units.append({"kind": "visual", "gt": g["label"], "word_ids": [], "bbox": g["bbox"]})
    return units


def _area(b):
    return max(b[2] - b[0], 0) * max(b[3] - b[1], 0)


def _inter(a, b):
    return max(min(a[2], b[2]) - max(a[0], b[0]), 0) * max(min(a[3], b[3]) - max(a[1], b[1]), 0)


def _iou(a, b):
    i = _inter(a, b)
    return i / max(_area(a) + _area(b) - i, 1e-6)


def _majority(labels):
    labels = [l for l in labels if l != NO_LABEL]
    return int(np.bincount(labels).argmax()) if labels else NO_LABEL


def _best_box(boxes, overlap, thr):
    """Label of the highest-scoring box with ``overlap(box) >= thr`` (ties -> larger overlap)."""
    best, best_key = NO_LABEL, None
    for b in boxes:
        ov = overlap(b)
        if ov >= thr and (best_key is None or (b["score"], ov) > best_key):
            best, best_key = b["label"], (b["score"], ov)
    return best


def predict_from_boxes(rec, units, boxes, min_cover=0.5, min_iou=0.5):
    """Detector output (boxes in PDF points) -> unit and word labels."""
    unit_pred = []
    for u in units:
        if u["kind"] == "text":
            area = max(_area(u["bbox"]), 1e-6)
            unit_pred.append(_best_box(boxes, lambda b: _inter(u["bbox"], b["bbox"]) / area, min_cover))
        else:
            unit_pred.append(_best_box(boxes, lambda b: _iou(u["bbox"], b["bbox"]), min_iou))
    word_pred = []
    for wb in rec["bboxes"]:
        area = max(_area(wb), 1e-6)
        word_pred.append(_best_box(boxes, lambda b: _inter(wb, b["bbox"]) / area, min_cover))
    return unit_pred, word_pred


def predict_from_words(units, word_pred, visual_boxes=(), min_iou=0.5):
    """Token-classifier output (one label per PDF word) -> unit labels by majority vote.
    Optional ``visual_boxes`` (models with a region branch) cover visual units."""
    unit_pred = []
    for u in units:
        if u["kind"] == "text":
            unit_pred.append(_majority([word_pred[i] for i in u["word_ids"]]))
        else:
            unit_pred.append(_best_box(visual_boxes, lambda b: _iou(u["bbox"], b["bbox"]), min_iou))
    return unit_pred


def prf_report(y_true, y_pred):
    """Per-class P/R/F1 where y_pred may be NO_LABEL (a miss). Macro-F1 excludes `ignore`."""
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    rep = {}
    for c, name in enumerate(CLASS_NAMES):
        tp = int(((y_pred == c) & (y_true == c)).sum())
        fp = int(((y_pred == c) & (y_true != c)).sum())
        fn = int(((y_pred != c) & (y_true == c)).sum())
        p = tp / (tp + fp) if tp + fp else 0.0
        r = tp / (tp + fn) if tp + fn else 0.0
        rep[name] = {"precision": round(p, 4), "recall": round(r, 4),
                     "f1": round(2 * p * r / (p + r), 4) if p + r else 0.0, "support": tp + fn}
    scored = [n for i, n in enumerate(CLASS_NAMES) if i != IGNORE_ID and rep[n]["support"] > 0]
    rep["macro_f1"] = round(float(np.mean([rep[n]["f1"] for n in scored])), 4) if scored else 0.0
    rep["accuracy"] = round(float((y_true == y_pred).mean()), 4) if len(y_true) else 0.0
    rep["missed"] = int((y_pred == NO_LABEL).sum())
    rep["n"] = int(len(y_true))
    return rep


def confusion(y_true, y_pred):
    """Rows: GT class; columns: predicted class, last column = no prediction."""
    k = len(CLASS_NAMES)
    m = np.zeros((k, k + 1), dtype=np.int64)
    for t, p in zip(y_true, y_pred):
        m[t, p if p != NO_LABEL else k] += 1
    return m


def evaluate(records, predictions, fmt, score_thr=0.25):
    """Score one model.

    fmt:
      "yolo"   - {"id", "boxes_xyxyn", "labels", "scores"} (normalised to the page image)
      "words"  - {"id", "pred": [label per word], optional "visual_boxes"}
      "blocks" - {"id", "block_pred": [label per record block], optional "visual_boxes"}
      "gt", "gt_boxes" - sanity checks built from the ground truth itself
    """
    pred_by_id = {p["id"]: p for p in predictions}
    acc = {"unit_true": [], "unit_pred": [], "unit_kind": [], "unit_group": [],
           "word_true": [], "word_pred": [], "missing_pages": 0}
    for rec in records:
        units = page_units(rec)
        pw, ph = rec["page_size"]
        word_true = rec["word_labels"]
        if fmt == "gt":
            unit_pred = [u["gt"] for u in units]
            word_pred = list(word_true)
        elif fmt == "gt_boxes":
            boxes = [{"bbox": g["bbox"], "label": g["label"], "score": 1.0} for g in rec["gt"]]
            unit_pred, word_pred = predict_from_boxes(rec, units, boxes)
        else:
            p = pred_by_id.get(rec["id"])
            if p is None:
                acc["missing_pages"] += 1
                unit_pred = [NO_LABEL] * len(units)
                word_pred = [NO_LABEL] * len(word_true)
            elif fmt == "yolo":
                boxes = [{"bbox": [b[0] * pw, b[1] * ph, b[2] * pw, b[3] * ph], "label": l, "score": s}
                         for b, l, s in zip(p["boxes_xyxyn"], p["labels"], p["scores"]) if s >= score_thr]
                unit_pred, word_pred = predict_from_boxes(rec, units, boxes)
            elif fmt == "words":
                word_pred = p["pred"]
                unit_pred = predict_from_words(units, word_pred, p.get("visual_boxes", []))
            elif fmt == "blocks":
                label_of_block = {}
                for b, lab in zip(rec["blocks"], p["block_pred"]):
                    label_of_block[tuple(b["word_ids"])] = lab
                visual = p.get("visual_boxes", [])
                unit_pred = [label_of_block.get(tuple(u["word_ids"]), NO_LABEL) if u["kind"] == "text"
                             else _best_box(visual, lambda b: _iou(u["bbox"], b["bbox"]), 0.5) for u in units]
                word_pred = [NO_LABEL] * len(word_true)
                for b, lab in zip(rec["blocks"], p["block_pred"]):
                    for i in b["word_ids"]:
                        word_pred[i] = lab
            else:
                raise ValueError(f"unknown format {fmt}")
        group = page_group(rec["page_size"])
        for u, up in zip(units, unit_pred):
            acc["unit_true"].append(u["gt"])
            acc["unit_pred"].append(up)
            acc["unit_kind"].append(u["kind"])
            acc["unit_group"].append(group)
        for t, wp in zip(word_true, word_pred):
            if t != NO_LABEL:
                acc["word_true"].append(t)
                acc["word_pred"].append(wp)

    ut, up = np.asarray(acc["unit_true"]), np.asarray(acc["unit_pred"])
    kind, group = np.asarray(acc["unit_kind"]), np.asarray(acc["unit_group"])
    report = {
        "format": fmt,
        "pages": len(records),
        "pages_without_prediction": acc["missing_pages"],
        "block_level": prf_report(ut, up),
        "word_level": prf_report(acc["word_true"], acc["word_pred"]),
        "by_unit_kind": {k: prf_report(ut[kind == k], up[kind == k]) for k in ("text", "visual")},
        "by_page_group": {g: prf_report(ut[group == g], up[group == g]) for g in sorted(set(group))},
    }
    return report, confusion(ut, up)
