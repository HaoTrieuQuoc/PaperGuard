"""Project Roboflow region labels (YOLO boxes on page images) onto PDF words and regions."""

import numpy as np

from . import NO_LABEL, YOLO_ID_OFFSET


def read_yolo_labels(path, pdf_w, pdf_h):
    """Return a list of (class_id, [x0, y0, x1, y1]) in PDF points; class ids are 0..11."""
    boxes = []
    for line in path.read_text().splitlines():
        parts = line.split()
        if len(parts) < 5:
            continue
        c = int(parts[0]) - YOLO_ID_OFFSET
        if c < 0:
            continue
        cx, cy, w, h = map(float, parts[1:5])
        boxes.append((c, [(cx - w / 2) * pdf_w, (cy - h / 2) * pdf_h,
                          (cx + w / 2) * pdf_w, (cy + h / 2) * pdf_h]))
    return boxes


def _intersection(a, b):
    """Pairwise intersection areas between box arrays a (N,4) and b (M,4)."""
    ix0 = np.maximum(a[:, None, 0], b[None, :, 0])
    iy0 = np.maximum(a[:, None, 1], b[None, :, 1])
    ix1 = np.minimum(a[:, None, 2], b[None, :, 2])
    iy1 = np.minimum(a[:, None, 3], b[None, :, 3])
    return np.clip(ix1 - ix0, 0, None) * np.clip(iy1 - iy0, 0, None)


def _area(b):
    return (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1])


def assign_words(word_boxes, gt_boxes, gt_labels, min_cover=0.5):
    """Label each word by the GT box covering most of it.

    Ties (nested boxes, e.g. an equation inside body text) go to the smaller box, which is the
    more specific annotation. Words covered less than ``min_cover`` stay NO_LABEL.
    Returns (labels, gt_index) arrays.
    """
    n = len(word_boxes)
    if n == 0 or len(gt_boxes) == 0:
        return np.full(n, NO_LABEL), np.full(n, -1)
    w = np.asarray(word_boxes, dtype=np.float64)
    g = np.asarray(gt_boxes, dtype=np.float64)
    cover = _intersection(w, g) / np.maximum(_area(w)[:, None], 1e-6)
    g_area = _area(g)
    score = cover - 1e-9 * g_area[None, :] / g_area.max()
    best = score.argmax(axis=1)
    ok = cover[np.arange(n), best] >= min_cover
    labels = np.where(ok, np.asarray(gt_labels)[best], NO_LABEL)
    return labels, np.where(ok, best, -1)


def assign_regions(region_boxes, gt_boxes, gt_labels, min_iou=0.5):
    """Label visual regions by best-IoU GT box; returns (labels, ious)."""
    n = len(region_boxes)
    if n == 0 or len(gt_boxes) == 0:
        return np.full(n, NO_LABEL), np.zeros(n)
    r = np.asarray(region_boxes, dtype=np.float64)
    g = np.asarray(gt_boxes, dtype=np.float64)
    inter = _intersection(r, g)
    iou = inter / np.maximum(_area(r)[:, None] + _area(g)[None, :] - inter, 1e-6)
    best = iou.argmax(axis=1)
    best_iou = iou[np.arange(n), best]
    labels = np.where(best_iou >= min_iou, np.asarray(gt_labels)[best], NO_LABEL)
    return labels, best_iou


def build_blocks(words, word_labels):
    """Group words by PDF text block; label = majority word label, with purity."""
    groups = {}
    for i, w in enumerate(words):
        groups.setdefault(w["block"], []).append(i)
    blocks = []
    for ids in groups.values():
        labs = [int(word_labels[i]) for i in ids]
        counts = np.bincount([l + 1 for l in labs])  # shift NO_LABEL (-1) to 0
        top = int(counts.argmax()) - 1
        boxes = np.asarray([words[i]["bbox"] for i in ids])
        blocks.append({
            "bbox": [float(boxes[:, 0].min()), float(boxes[:, 1].min()),
                     float(boxes[:, 2].max()), float(boxes[:, 3].max())],
            "word_ids": ids,
            "label": top,
            "purity": float(counts.max() / len(ids)),
        })
    return blocks
