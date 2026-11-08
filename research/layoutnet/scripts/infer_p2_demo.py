"""Run the trained PGLayoutNet v2 (P2) on a few test pages and write the model output as JSON.

The page input is the PDF-parser record from data_v2 (words, boxes, fonts, painted regions); the model and feature
code is the inference part of kaggle/p2_pglayoutnet/p2_pglayoutnet.py, unchanged.

    python scripts/infer_p2_demo.py            # -> outputs/demo_p2/predictions.json
    python scripts/infer_p2_demo.py --random 7 # 6 random test pages (seed 7)
"""
import gzip
import json
import os
import re
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from PIL import Image

os.environ.setdefault("USE_TF", "0")  # a broken tensorflow install must not be probed by transformers
from transformers import LayoutLMv3ForTokenClassification, LayoutLMv3ImageProcessor, LayoutLMv3TokenizerFast

ROOT = Path(__file__).resolve().parents[1]
CKPT = ROOT / "outputs/kaggle_runs/v1_pg-p2-pglayoutnet/p2_pglayoutnet/final"
DATA = ROOT / "outputs/data_v2"
IMG_ROOT = ROOT.parent / "datasets" / "Dataset_800"
OUT = ROOT / "outputs/demo_p2"
CLASS_NAMES = json.load(open(DATA / "labels.json"))
MAX_LEN = 512

# ---- features (same constants and rules as training) ----
SIZE_EDGES = [0.7, 0.85, 0.95, 1.05, 1.2, 1.5, 2.0]
N_SIZE = len(SIZE_EDGES) + 2
REGION_EDGES = [0.01, 0.05, 0.15, 0.4]
N_REGION = len(REGION_EDGES) + 3
DOCPOS = ["first", "early", "middle", "late", "last"]
N_DOCPOS = len(DOCPOS) + 1
MAX_BLOCKS = 256
REGION_KINDS = ["none", "rules", "vector", "raster"]
N_RKIND = len(REGION_KINDS) + 1
DENSITY_EDGES = [0.5, 1.5, 3.0]
N_DENSITY = len(DENSITY_EDGES) + 3
MAX_BLOCK_CARRY = 128
THIN_RULES_FRAC = 0.8
FONT_GROUPS = ["regular", "math", "mono", "sans", "unknown"]
N_FONT = len(FONT_GROUPS) + 1
MATH_RE = re.compile(r"CMMI|CMSY|CMEX|CMBSY|CMMIB|MSBM|MSAM|EUFM|EUSM|RSFS|Math|Symbol|STIX|wasy|esint", re.I)
MONO_RE = re.compile(r"CMTT|SFTT|Courier|Mono|Inconsolata|Consolas|txtt", re.I)
SANS_RE = re.compile(r"Arial|Helvetica|DejaVuSans|Calibri|CMSS|SFSS|Verdana|Roboto|Sans", re.I)
UNKNOWN_RE = re.compile(r"^(F\d+|T\d+|Type3)$")
BOLD_RE = re.compile(r"bold|black|heavy|semibold|demi|CMBX|SFBX|CMB\d|CMSSBX|\.B$|-B$|Medi", re.I)
ITALIC_RE = re.compile(r"italic|oblique|CMTI|SFTI|CMSL|SFSL|CMMI", re.I)


def font_group(name):
    if MATH_RE.search(name):
        return 2
    if MONO_RE.search(name):
        return 3
    if SANS_RE.search(name):
        return 4
    if UNKNOWN_RE.match(name):
        return 5
    return 1


def docpos_id(page, n_pages):
    if page == 1:
        return 1
    if page == n_pages:
        return 5
    f = (page - 1) / max(n_pages - 1, 1)
    return 2 if f <= 1 / 3 else (3 if f <= 2 / 3 else 4)


def word_features(r, w, h):
    sizes = np.asarray(r["font_size"], dtype=np.float32)
    body = float(np.median(sizes)) if len(sizes) else 10.0
    size_id = (np.digitize(sizes / max(body, 1e-3), SIZE_EDGES) + 1).astype(np.int8)
    fonts = r["fonts"]
    fid = np.asarray(r["font_id"])
    grp_of_font = np.array([font_group(f) for f in fonts], dtype=np.int8)
    bold_of_font = np.array([bool(BOLD_RE.search(f)) for f in fonts])
    ital_of_font = np.array([bool(ITALIC_RE.search(f)) for f in fonts])
    bold = (np.asarray(r["bold"], dtype=bool) | bold_of_font[fid]).astype(np.int8) + 1
    italic = (np.asarray(r["italic"], dtype=bool) | ital_of_font[fid]).astype(np.int8) + 1
    grp = grp_of_font[fid]
    n = len(sizes)
    region, kind, density = (np.ones(n, dtype=np.int8) for _ in range(3))
    regs = r["regions"]
    if regs:
        rb = np.asarray([g["bbox"] for g in regs], dtype=np.float32)
        area_pt = np.maximum((rb[:, 2] - rb[:, 0]) * (rb[:, 3] - rb[:, 1]), 1.0)
        wb = np.asarray(r["bboxes"], dtype=np.float32)
        cx, cy = (wb[:, 0] + wb[:, 2]) / 2, (wb[:, 1] + wb[:, 3]) / 2
        inside = (cx[:, None] >= rb[None, :, 0]) & (cx[:, None] <= rb[None, :, 2]) & \
                 (cy[:, None] >= rb[None, :, 1]) & (cy[:, None] <= rb[None, :, 3])
        has = inside.any(1)
        smallest = np.where(inside, area_pt[None, :], np.inf).argmin(1)
        reg_kind = np.array([4 if g["n_img"] > 0 else
                             (2 if g["n_path"] > 0 and g["n_thin"] / g["n_path"] >= THIN_RULES_FRAC else 3)
                             for g in regs], dtype=np.int8)
        reg_density = inside.sum(0) / area_pt * 1000.0
        reg_dens_id = (np.digitize(reg_density, DENSITY_EDGES) + 2).astype(np.int8)
        k = smallest[has]
        region[has] = (np.digitize(area_pt[k] / (w * h), REGION_EDGES) + 2).astype(np.int8)
        kind[has] = reg_kind[k]
        density[has] = reg_dens_id[k]
    return np.stack([size_id, bold, italic, grp, region, kind, density], axis=1)


def chunk_page(words, boxes, block_ids, max_tokens=MAX_LEN - 2):
    enc = tok(words, boxes=boxes.tolist(), add_special_tokens=False, truncation=False)
    counts = np.bincount([i for i in enc.word_ids() if i is not None], minlength=len(words))
    cum = np.concatenate([[0], np.cumsum(counts)])
    chunks, start = [], 0
    while start < len(counts):
        end = start
        while end < len(counts) and cum[end + 1] - cum[start] <= max_tokens:
            end += 1
        end = max(end, start + 1)
        if end < len(counts):
            b_start = end
            while b_start > start and block_ids[b_start - 1] == block_ids[end]:
                b_start -= 1
            if b_start > start and cum[end] - cum[b_start] <= MAX_BLOCK_CARRY:
                end = b_start
        chunks.append((start, end))
        start = end
    return chunks


# ---- model (inference part of the training script) ----
def pairwise_geometry(boxes):
    x0, y0, x1, y1 = boxes.unbind(-1)
    w = (x1 - x0).clamp(min=1e-3)
    h = (y1 - y0).clamp(min=1e-3)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    dx = cx[:, None, :] - cx[:, :, None]
    dy = cy[:, None, :] - cy[:, :, None]
    gap_below = y0[:, None, :] - y1[:, :, None]
    gap_above = y0[:, :, None] - y1[:, None, :]
    ov = (torch.minimum(x1[:, :, None], x1[:, None, :]) - torch.maximum(x0[:, :, None], x0[:, None, :])).clamp(min=0)
    hov = ov / torch.minimum(w[:, :, None], w[:, None, :])
    lh = torch.log(h[:, None, :] / h[:, :, None])
    lw = torch.log(w[:, None, :] / w[:, :, None])
    dist = torch.sqrt(dx ** 2 + dy ** 2 + 1e-6)
    return torch.stack([dx, dy, gap_below, gap_above, hov, lh, lw, dist], dim=-1)


class BlockContextHead(nn.Module):
    def __init__(self, hidden, num_labels, n_layers=2, n_heads=8, ff=1024, dropout=0.1, rel_hidden=64):
        super().__init__()
        self.n_heads = n_heads
        self.box_proj = nn.Linear(4, hidden)
        self.docpos_emb = nn.Embedding(N_DOCPOS, hidden)
        self.rel_mlp = nn.Sequential(nn.Linear(8, rel_hidden), nn.GELU(), nn.Linear(rel_hidden, n_heads))
        layer = nn.TransformerEncoderLayer(hidden, n_heads, ff, dropout, batch_first=True, norm_first=True)
        self.encoder = nn.TransformerEncoder(layer, n_layers, enable_nested_tensor=False)
        self.norm = nn.LayerNorm(hidden)
        self.out = nn.Linear(hidden, num_labels)

    def forward(self, seq, block_index, block_boxes, docpos):
        B, L, H = seq.shape
        NB = block_boxes.shape[1]
        onehot = (block_index[:, None, :] == torch.arange(NB, device=seq.device)[None, :, None]).to(seq.dtype)
        count = onehot.sum(-1, keepdim=True)
        valid = count.squeeze(-1) > 0
        x = onehot @ seq / count.clamp(min=1)
        x = x + self.box_proj(block_boxes.to(seq.dtype))
        x = x + self.docpos_emb(docpos)[:, None, :]
        bias = self.rel_mlp(pairwise_geometry(block_boxes.float())).permute(0, 3, 1, 2)
        bias = bias.masked_fill(~valid[:, None, None, :], -1e4)
        x = self.encoder(x, mask=bias.reshape(B * self.n_heads, NB, NB).to(x.dtype))
        block_logits = self.out(self.norm(x))
        token_from_block = torch.einsum("bnl,bnc->blc", onehot, block_logits)
        return block_logits, token_from_block


class PGLayoutNet(LayoutLMv3ForTokenClassification):
    def __init__(self, config):
        super().__init__(config)
        h = config.hidden_size
        self.size_emb = nn.Embedding(N_SIZE, h)
        self.bold_emb = nn.Embedding(3, h)
        self.italic_emb = nn.Embedding(3, h)
        self.font_emb = nn.Embedding(N_FONT, h)
        self.region_emb = nn.Embedding(N_REGION, h)
        self.region_kind_emb = nn.Embedding(N_RKIND, h)
        self.region_dens_emb = nn.Embedding(N_DENSITY, h)
        self.block_head = BlockContextHead(h, config.num_labels)

    def forward(self, input_ids, bbox, attention_mask, pixel_values, style_ids, block_index, block_boxes, docpos):
        emb = self.layoutlmv3.embeddings
        s = style_ids
        inputs_embeds = emb.word_embeddings(input_ids) + self.size_emb(s[..., 0]) + self.bold_emb(s[..., 1]) \
            + self.italic_emb(s[..., 2]) + self.font_emb(s[..., 3]) + self.region_emb(s[..., 4]) \
            + self.region_kind_emb(s[..., 5]) + self.region_dens_emb(s[..., 6])
        position_ids = emb.create_position_ids_from_input_ids(input_ids, emb.padding_idx)
        out = self.layoutlmv3(inputs_embeds=inputs_embeds, position_ids=position_ids, bbox=bbox,
                              attention_mask=attention_mask, pixel_values=pixel_values)
        seq = out[0][:, :input_ids.shape[1]]
        token_logits = self.classifier(self.dropout(seq))
        block_logits, token_from_block = self.block_head(seq, block_index, block_boxes, docpos)
        return token_logits + token_from_block, block_logits


torch.backends.mha.set_fastpath_enabled(False)
# the checkpoint was saved by a newer transformers (processor_config.json); build the two parts directly,
# with the same settings as that file (224x224, mean = std = 0.5)
image_processor = LayoutLMv3ImageProcessor(apply_ocr=False)
tok = LayoutLMv3TokenizerFast.from_pretrained(CKPT)


def block_vote(pred, block_ids):
    out = pred.copy()
    for b in np.unique(block_ids):
        idx = np.where((block_ids == b) & (pred >= 0))[0]
        if len(idx):
            out[block_ids == b] = np.bincount(pred[idx]).argmax()
    return out


@torch.no_grad()
def run_page(model, r, n_pages):
    w, h = r["page_size"]
    b = np.asarray(r["bboxes"], dtype=np.float32) / np.array([w, h, w, h], dtype=np.float32) * 1000
    b = np.clip(np.round(b), 0, 1000).astype(np.int64)
    b[:, 2] = np.maximum(b[:, 2], b[:, 0])
    b[:, 3] = np.maximum(b[:, 3], b[:, 1])
    words, block_ids = r["words"], np.asarray(r["block_ids"])
    feats_w = word_features(r, w, h)
    docpos = docpos_id(r["page"], n_pages)
    img = Image.open(IMG_ROOT / r["image"]).convert("RGB")
    pix = image_processor(img, return_tensors="pt")["pixel_values"]

    n = len(words)
    probs = np.zeros((n, len(CLASS_NAMES)), dtype=np.float32)
    seen = np.zeros(n, dtype=bool)
    chunks = chunk_page(words, b, block_ids)
    block_out = {}  # pdf block id -> softmax of the block head (from the chunk that holds most of its words)
    t0 = time.time()
    for s, e in chunks:
        enc = tok(words[s:e], boxes=b[s:e].tolist(), truncation=True, max_length=MAX_LEN,
                  padding="max_length", return_tensors="pt")
        feats = np.zeros((MAX_LEN, 7), dtype=np.int64)
        block_index = np.full(MAX_LEN, -1, dtype=np.int64)
        block_boxes = np.zeros((MAX_BLOCKS, 4), dtype=np.float32)
        local = {}
        for t, wi in enumerate(enc.word_ids()):
            if wi is None:
                continue
            feats[t] = feats_w[s + wi]
            bid = int(block_ids[s + wi])
            if bid not in local and len(local) < MAX_BLOCKS:
                local[bid] = len(local)
            block_index[t] = local.get(bid, -1)
        for bid, j in local.items():
            ws = np.arange(s, e)[block_ids[s:e] == bid]
            bx = b[ws]
            block_boxes[j] = [bx[:, 0].min(), bx[:, 1].min(), bx[:, 2].max(), bx[:, 3].max()]
        logits, block_logits = model(enc["input_ids"], enc["bbox"], enc["attention_mask"], pix,
                                     torch.from_numpy(feats)[None], torch.from_numpy(block_index)[None],
                                     torch.from_numpy(block_boxes / 1000.0)[None], torch.tensor([docpos]))
        p = torch.softmax(logits[0], -1).numpy()
        pb = torch.softmax(block_logits[0], -1).numpy()
        for t, wi in enumerate(enc.word_ids()):  # first sub-token of each word, as in evaluation
            if wi is None or seen[s + wi]:
                continue
            seen[s + wi] = True
            probs[s + wi] = p[t]
        for bid, j in local.items():
            nw = int((block_ids[s:e] == bid).sum())
            if bid not in block_out or nw > block_out[bid][0]:
                block_out[bid] = (nw, pb[j])
    seconds = time.time() - t0

    raw = probs.argmax(1)
    final = block_vote(raw, block_ids)
    lab = np.asarray(r["word_labels"])
    blocks = []
    for k, blk in enumerate(r["blocks"]):
        ids = np.asarray(blk["word_ids"])
        c = int(final[ids[0]])
        votes = np.bincount(raw[ids], minlength=len(CLASS_NAMES))
        bh = block_out.get(k, (0, np.zeros(len(CLASS_NAMES))))[1]
        top3 = np.argsort(-bh)[:3]
        gt = lab[ids][lab[ids] >= 0]
        blocks.append({
            "block_id": k,
            "label": CLASS_NAMES[c],
            "confidence": round(float(probs[ids, c].mean()), 4),
            "bbox_pt": [round(v, 2) for v in blk["bbox"]],
            "n_words": int(len(ids)),
            "text": " ".join(words[i] for i in ids),
            "word_votes": {CLASS_NAMES[i]: int(v) for i, v in enumerate(votes) if v},
            "block_head_top3": {CLASS_NAMES[i]: round(float(bh[i]), 4) for i in top3},
            "gt_label": CLASS_NAMES[int(np.bincount(gt).argmax())] if len(gt) else None,
        })
    return {
        "id": r["id"], "paper": r["paper"], "page": r["page"], "n_pages_in_paper": n_pages,
        "docpos": DOCPOS[docpos - 1], "image": r["image"],
        "page_size_pt": r["page_size"], "image_size_px": r["image_size"],
        "n_words": n, "n_chunks": len(chunks), "seconds_cpu": round(seconds, 2),
        "blocks": blocks,
        "words": [{"text": words[i], "bbox_pt": [round(v, 2) for v in r["bboxes"][i]], "block_id": int(block_ids[i]),
                   "label_raw": CLASS_NAMES[raw[i]], "label": CLASS_NAMES[final[i]],
                   "confidence": round(float(probs[i, raw[i]]), 4)} for i in range(n)],
    }


def pick_pages(records, want):
    """One page per wanted label (largest share of words with that ground-truth label), distinct papers."""
    chosen, papers = [], set()
    for name in want:
        c = CLASS_NAMES.index(name)
        best = max((r for r in records if r["paper"] not in papers),
                   key=lambda r: (np.asarray(r["word_labels"]) == c).mean() if r["words"] else 0)
        chosen.append(best)
        papers.add(best["paper"])
    return chosen


def main():
    with gzip.open(DATA / "test.jsonl.gz", "rt", encoding="utf-8") as f:
        records = [json.loads(l) for l in f]
    n_pages = {}
    for r in records:
        n_pages[r["paper"]] = max(n_pages.get(r["paper"], 0), r["page"])
    args = sys.argv[1:]
    if args and args[0] == "--random":  # --random [seed]: 6 random pages (≥ 8 blocks) from 6 papers
        seed = int(args[1]) if len(args) > 1 else int(time.time()) % 100000
        rng = np.random.default_rng(seed)
        pages, papers = [], set()
        for k in rng.permutation(len(records)):
            r = records[k]
            if len(r["blocks"]) >= 8 and r["paper"] not in papers:  # skip plain one-column body pages
                pages.append(r)
                papers.add(r["paper"])
            if len(pages) == 6:
                break
        selection = f"6 trang ngẫu nhiên (seed {seed}) có ≥ 8 block, thuộc 6 bài khác nhau"
        print(f"random pages, seed {seed}")
    else:
        want = args or ["title", "table", "figure", "equation", "references_block", "section_heading"]
        pages = pick_pages(records, want)
        selection = "mỗi trang có tỉ lệ cao nhất một nhãn (" + ", ".join(want) + "), thuộc các bài khác nhau"
    model = PGLayoutNet.from_pretrained(CKPT).eval()
    out = []
    for r in pages:
        res = run_page(model, r, n_pages[r["paper"]])
        ok = sum(b["label"] == b["gt_label"] for b in res["blocks"] if b["gt_label"])
        print(f"{r['id'][:40]:40s} p{r['page']:>2} {res['n_words']:4d} words {len(res['blocks']):3d} blocks "
              f"{res['seconds_cpu']:5.1f}s  blocks correct {ok}/{len(res['blocks'])}", flush=True)
        out.append(res)
    OUT.mkdir(parents=True, exist_ok=True)
    meta = {"model": "PGLayoutNet v2 (P2)", "checkpoint": str(CKPT.relative_to(ROOT)).replace("\\", "/"),
            "labels": CLASS_NAMES, "device": "cpu", "selection": selection}
    json.dump({"meta": meta, "pages": out}, open(OUT / "predictions.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(OUT / "predictions.json")


if __name__ == "__main__":
    main()
