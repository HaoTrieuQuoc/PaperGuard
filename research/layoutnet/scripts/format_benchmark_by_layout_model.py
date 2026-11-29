"""Run the PDF format benchmarks with each trained layout model in place of the deployed one.

The deployed pipeline uses PGLayoutNet P2 through ``paperguard.layout.engine.LayoutEngine``. This script adds an
engine with the same ``predict`` interface for B1 (LiLT), B2 (LayoutLMv3) and P1 (PGLayoutNet v1), rebuilt from
their Kaggle training code, and then calls the unchanged benchmark scripts with that engine:

    python research/layoutnet/scripts/format_benchmark_by_layout_model.py --model b2 --suite eval80 --out_dir <dir>
    python research/layoutnet/scripts/format_benchmark_by_layout_model.py --model p2 --suite testset_v2 --out_dir <dir>
    python research/layoutnet/scripts/format_benchmark_by_layout_model.py --model b2 --check 40   # agreement with stored test predictions

B1, B2 and P1 cut each page greedily into chunks of at most 510 sub-tokens, as in their training notebooks; P2 keeps
the deployed engine's block-aware chunking. Every model's word labels go through the same block vote before the
format rules run, as in the deployed pipeline.
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import re
import sys
from pathlib import Path

os.environ.setdefault("USE_TF", "0")

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

REPO = Path(__file__).resolve().parents[3]
BACKEND = REPO / "platform/backend"
sys.path.insert(0, str(BACKEND / "src"))
sys.path.insert(0, str(BACKEND / "scripts"))
RUNS = REPO / "research/layoutnet/outputs/kaggle_runs"
CHECKPOINTS = {
    "b1": RUNS / "v1_pg-b1-lilt/b1_lilt/final",
    "b2": RUNS / "v2_pg-b2-layoutlmv3/b2_layoutlmv3/final",
    "p1": RUNS / "v2_pg-p1-pglayoutnet/p1_pglayoutnet/final",
    "p2": RUNS / "v1_pg-p2-pglayoutnet/p2_pglayoutnet/final",
}
STORED_TEST = {
    "b1": (RUNS / "v1_pg-b1-lilt/b1_test_predictions.jsonl.gz", "data_v1"),
    "b2": (RUNS / "v2_pg-b2-layoutlmv3/b2_test_predictions.jsonl.gz", "data_v1"),
    "p1": (RUNS / "v2_pg-p1-pglayoutnet/p1_pglayoutnet_test_raw_predictions.jsonl.gz", "data_v1"),
    "p2": (RUNS / "v1_pg-p2-pglayoutnet/p2_pglayoutnet_test_raw_predictions.jsonl.gz", "data_v2"),
}
MAX_LEN = 512
N_CLASSES = 12

# ---------------------------------------------------------------- P1 (copied from kaggle/p1_pglayoutnet, cells 4 and 9)
SIZE_EDGES = [0.7, 0.85, 0.95, 1.05, 1.2, 1.5, 2.0]
N_SIZE = len(SIZE_EDGES) + 2
REGION_EDGES = [0.01, 0.05, 0.15, 0.4]
N_REGION = len(REGION_EDGES) + 3
N_DOCPOS = 6
P1_MAX_BLOCKS = 128
N_FONT = 6
MATH_RE = re.compile(r"CMMI|CMSY|CMEX|CMBSY|CMMIB|MSBM|MSAM|EUFM|EUSM|RSFS|Math|Symbol|STIX|wasy|esint", re.I)
MONO_RE = re.compile(r"CMTT|SFTT|Courier|Mono|Inconsolata|Consolas|txtt", re.I)
SANS_RE = re.compile(r"Arial|Helvetica|DejaVuSans|Calibri|CMSS|SFSS|Verdana|Roboto|Sans", re.I)
UNKNOWN_RE = re.compile(r"^(F\d+|T\d+|Type3)$")
BOLD_RE = re.compile(r"bold|black|heavy|semibold|demi|CMBX|SFBX|CMB\d|CMSSBX|\.B$|-B$|Medi", re.I)
ITALIC_RE = re.compile(r"italic|oblique|CMTI|SFTI|CMSL|SFSL|CMMI", re.I)


def p1_font_group(name):
    if MATH_RE.search(name):
        return 2
    if MONO_RE.search(name):
        return 3
    if SANS_RE.search(name):
        return 4
    if UNKNOWN_RE.match(name):
        return 5
    return 1


def p1_docpos(page, n_pages):
    if page == 1:
        return 1
    if page == n_pages:
        return 5
    f = (page - 1) / max(n_pages - 1, 1)
    return 2 if f <= 1 / 3 else (3 if f <= 2 / 3 else 4)


def p1_word_features(r, w, h):
    sizes = np.asarray(r["font_size"], dtype=np.float32)
    body = float(np.median(sizes)) if len(sizes) else 10.0
    size_id = (np.digitize(sizes / max(body, 1e-3), SIZE_EDGES) + 1).astype(np.int8)
    fonts = r["fonts"]
    fid = np.asarray(r["font_id"])
    grp_of_font = np.array([p1_font_group(f) for f in fonts], dtype=np.int8)
    bold_of_font = np.array([bool(BOLD_RE.search(f)) for f in fonts])
    ital_of_font = np.array([bool(ITALIC_RE.search(f)) for f in fonts])
    bold = (np.asarray(r["bold"], dtype=bool) | bold_of_font[fid]).astype(np.int8) + 1
    italic = (np.asarray(r["italic"], dtype=bool) | ital_of_font[fid]).astype(np.int8) + 1
    grp = grp_of_font[fid]
    region = np.ones(len(sizes), dtype=np.int8)
    if r["regions"]:
        rb = np.asarray([g["bbox"] for g in r["regions"]], dtype=np.float32)
        area = (rb[:, 2] - rb[:, 0]) * (rb[:, 3] - rb[:, 1]) / (w * h)
        wb = np.asarray(r["bboxes"], dtype=np.float32)
        cx, cy = (wb[:, 0] + wb[:, 2]) / 2, (wb[:, 1] + wb[:, 3]) / 2
        inside = (cx[:, None] >= rb[None, :, 0]) & (cx[:, None] <= rb[None, :, 2]) & \
                 (cy[:, None] >= rb[None, :, 1]) & (cy[:, None] <= rb[None, :, 3])
        has = inside.any(1)
        smallest = np.where(inside, area[None, :], np.inf).argmin(1)
        region[has] = (np.digitize(area[smallest[has]], REGION_EDGES) + 2).astype(np.int8)
    return np.stack([size_id, bold, italic, grp, region], axis=1)


class BlockContextHead(nn.Module):
    def __init__(self, hidden, num_labels, n_layers=2, n_heads=8, ff=1024, dropout=0.1):
        super().__init__()
        self.n_heads = n_heads
        self.box_proj = nn.Linear(4, hidden)
        layer = nn.TransformerEncoderLayer(hidden, n_heads, ff, dropout, batch_first=True, norm_first=True)
        self.encoder = nn.TransformerEncoder(layer, n_layers, enable_nested_tensor=False)
        self.dist_scale = nn.Parameter(torch.zeros(n_heads))
        self.norm = nn.LayerNorm(hidden)
        self.out = nn.Linear(hidden, num_labels)

    def forward(self, seq, block_index, block_boxes):
        B, L, H = seq.shape
        NB = block_boxes.shape[1]
        onehot = (block_index[:, None, :] == torch.arange(NB, device=seq.device)[None, :, None]).to(seq.dtype)
        count = onehot.sum(-1, keepdim=True)
        valid = count.squeeze(-1) > 0
        x = onehot @ seq / count.clamp(min=1)
        x = x + self.box_proj(block_boxes.to(seq.dtype))
        cx = (block_boxes[..., 0] + block_boxes[..., 2]) / 2
        cy = (block_boxes[..., 1] + block_boxes[..., 3]) / 2
        dist = torch.sqrt((cx[:, :, None] - cx[:, None, :]) ** 2 + (cy[:, :, None] - cy[:, None, :]) ** 2 + 1e-6)
        bias = -F.softplus(self.dist_scale)[None, :, None, None] * dist[:, None]
        bias = bias.masked_fill(~valid[:, None, None, :], -1e4)
        x = self.encoder(x, mask=bias.reshape(B * self.n_heads, NB, NB).to(x.dtype))
        block_logits = self.out(self.norm(x))
        token_from_block = torch.einsum("bnl,bnc->blc", onehot, block_logits)
        return block_logits, token_from_block


def build_p1_class():
    from transformers import LayoutLMv3ForTokenClassification

    class PGLayoutNetV1(LayoutLMv3ForTokenClassification):
        def __init__(self, config):
            super().__init__(config)
            h = config.hidden_size
            self.size_emb = nn.Embedding(N_SIZE, h)
            self.bold_emb = nn.Embedding(3, h)
            self.italic_emb = nn.Embedding(3, h)
            self.font_emb = nn.Embedding(N_FONT, h)
            self.region_emb = nn.Embedding(N_REGION, h)
            self.docpos_emb = nn.Embedding(N_DOCPOS, h)
            self.block_head = BlockContextHead(h, config.num_labels)

        def forward(self, input_ids=None, bbox=None, attention_mask=None, pixel_values=None, style_ids=None,
                    block_index=None, block_boxes=None, **kw):
            cfg = self.config
            emb = self.layoutlmv3.embeddings
            x = emb.word_embeddings(input_ids)
            if cfg.pg_use_style:
                x = x + self.size_emb(style_ids[..., 0]) + self.bold_emb(style_ids[..., 1]) \
                    + self.italic_emb(style_ids[..., 2]) + self.font_emb(style_ids[..., 3])
            if cfg.pg_use_graphic:
                x = x + self.region_emb(style_ids[..., 4])
            if cfg.pg_use_docpos:
                x = x + self.docpos_emb(style_ids[..., 5])
            position_ids = emb.create_position_ids_from_input_ids(input_ids, emb.padding_idx)
            out = self.layoutlmv3(inputs_embeds=x, position_ids=position_ids, bbox=bbox,
                                  attention_mask=attention_mask, pixel_values=pixel_values)
            seq = out[0][:, :input_ids.shape[1]]
            logits = self.classifier(self.dropout(seq))
            if cfg.pg_use_block_head:
                _, token_from_block = self.block_head(seq, block_index, block_boxes)
                logits = logits + token_from_block
            return logits

    return PGLayoutNetV1


# ---------------------------------------------------------------- engine with the LayoutEngine.predict interface
def norm_boxes_0_1000(p):
    w, h = p["page_size"]
    b = np.asarray(p["bboxes"], dtype=np.float32).reshape(-1, 4)
    b = b / np.array([w, h, w, h], dtype=np.float32) * 1000
    b = np.clip(np.round(b), 0, 1000).astype(np.int64)
    b[:, 2] = np.maximum(b[:, 2], b[:, 0])
    b[:, 3] = np.maximum(b[:, 3], b[:, 1])
    return b


class BaselineLayoutEngine:
    """B1 / B2 / P1 inference returning the same structure as paperguard.layout.engine.LayoutEngine.predict."""

    def __init__(self, kind: str, checkpoint: str, device: str = "auto", fp16: bool = True, batch_size: int = 8, **_):
        from transformers import AutoTokenizer

        torch.backends.mha.set_fastpath_enabled(False)
        self.kind = kind
        self.device = torch.device("cuda" if device == "auto" and torch.cuda.is_available() else
                                   ("cpu" if device == "auto" else device))
        self.fp16 = fp16 and self.device.type == "cuda"
        self.batch_size = batch_size
        self.checkpoint = str(checkpoint)
        self.tok = AutoTokenizer.from_pretrained(checkpoint)
        if kind == "b1":
            from transformers import LiltForTokenClassification
            model = LiltForTokenClassification.from_pretrained(checkpoint)
        elif kind == "b2":
            from transformers import LayoutLMv3ForTokenClassification
            model = LayoutLMv3ForTokenClassification.from_pretrained(checkpoint)
        elif kind == "p1":
            model = build_p1_class().from_pretrained(checkpoint)
        else:
            raise ValueError(kind)
        model = model.eval()
        if self.fp16:
            model = model.half()
        self.model = model.to(self.device)

    @property
    def info(self) -> dict:
        return {"backend": f"baseline-{self.kind}", "device": str(self.device), "fp16": self.fp16,
                "checkpoint": Path(self.checkpoint).name}

    def _chunks(self, words, boxes):
        enc = self.tok(words, boxes=boxes.tolist(), add_special_tokens=False, truncation=False)
        counts = np.bincount([i for i in enc.word_ids() if i is not None], minlength=len(words))
        chunks, start, acc = [], 0, 0
        for i, c in enumerate(counts):
            if acc + c > MAX_LEN - 2 and i > start:
                chunks.append((start, i))
                start, acc = i, 0
            acc += c
        chunks.append((start, len(words)))
        return chunks

    @torch.inference_mode()
    def predict(self, pages: list[dict], n_pages: int | None = None) -> dict:
        import time

        t0 = time.time()
        n_pages = n_pages or max((p["page"] for p in pages), default=1)
        items = []                                   # (page index, start, end, encoding, extras)
        for i, p in enumerate(pages):
            if not p["words"]:
                continue
            boxes = norm_boxes_0_1000(p)
            feats = p1_word_features(p, *p["page_size"]) if self.kind == "p1" else None
            blocks = np.asarray(p["block_ids"])
            for s, e in self._chunks(p["words"], boxes):
                enc = self.tok(p["words"][s:e], boxes=boxes[s:e].tolist(), truncation=True, max_length=MAX_LEN,
                               padding="max_length", return_tensors="np")
                wids = [(-1 if w is None else w) for w in enc.word_ids()]
                extra = {}
                if self.kind == "p1":
                    style = np.zeros((MAX_LEN, 6), dtype=np.int64)
                    bidx = np.full(MAX_LEN, -1, dtype=np.int64)
                    bbox_b = np.zeros((P1_MAX_BLOCKS, 4), dtype=np.float32)
                    local = {}
                    dp = p1_docpos(p["page"], n_pages)
                    for t, w in enumerate(wids):
                        if w < 0:
                            continue
                        style[t, :5] = feats[s + w]
                        style[t, 5] = dp
                        bid = int(blocks[s + w])
                        if bid not in local and len(local) < P1_MAX_BLOCKS:
                            local[bid] = len(local)
                        bidx[t] = local.get(bid, -1)
                    for bid, j in local.items():
                        ws = np.arange(s, e)[blocks[s:e] == bid]
                        bx = boxes[ws]
                        bbox_b[j] = [bx[:, 0].min(), bx[:, 1].min(), bx[:, 2].max(), bx[:, 3].max()]
                    extra = {"style_ids": style, "block_index": bidx, "block_boxes": bbox_b / 1000.0}
                items.append((i, s, e, enc, np.asarray(wids), extra))
        t1 = time.time()
        word_probs = [np.zeros((len(p["words"]), N_CLASSES), np.float32) for p in pages]
        fdt = torch.float16 if self.fp16 else torch.float32
        for b0 in range(0, len(items), self.batch_size):
            batch = items[b0:b0 + self.batch_size]
            ids = torch.from_numpy(np.concatenate([it[3]["input_ids"] for it in batch])).to(self.device)
            att = torch.from_numpy(np.concatenate([it[3]["attention_mask"] for it in batch])).to(self.device)
            bbox = torch.from_numpy(np.concatenate([it[3]["bbox"] for it in batch])).to(self.device)
            kw = {"input_ids": ids, "attention_mask": att, "bbox": bbox}
            if self.kind in ("b2", "p1"):
                img = np.stack([pages[it[0]]["image"] for it in batch])
                img_t = torch.from_numpy(img).to(self.device).permute(0, 3, 1, 2).to(fdt)
                kw["pixel_values"] = (img_t / 255.0 - 0.5) / 0.5
            if self.kind == "p1":
                kw["style_ids"] = torch.from_numpy(np.stack([it[5]["style_ids"] for it in batch])).to(self.device)
                kw["block_index"] = torch.from_numpy(np.stack([it[5]["block_index"] for it in batch])).to(self.device)
                kw["block_boxes"] = torch.from_numpy(np.stack([it[5]["block_boxes"] for it in batch])).to(self.device).to(fdt)
            out = self.model(**kw)
            logits = out if torch.is_tensor(out) else out.logits
            probs = torch.softmax(logits.float(), -1).cpu().numpy()
            for k, (i, s, e, _, wids, _) in enumerate(batch):
                seen = set()
                for t, w in enumerate(wids):
                    if w < 0 or w in seen:
                        continue
                    seen.add(w)
                    word_probs[i][s + w] = probs[k, t]
        t2 = time.time()
        out_pages = []
        for i, p in enumerate(pages):
            raw = word_probs[i].argmax(1) if len(p["words"]) else np.zeros(0, np.int64)
            final = raw.copy()
            blocks = np.asarray(p["block_ids"])
            for b in np.unique(blocks):
                m = blocks == b
                final[m] = np.bincount(raw[m], minlength=N_CLASSES).argmax()
            conf = word_probs[i][np.arange(len(raw)), raw] if len(raw) else np.zeros(0)
            out_pages.append({"labels": final.tolist(), "labels_raw": raw.tolist(),
                              "confidence": np.round(conf, 4).tolist(), "label_probs": word_probs[i],
                              "block_probs": {}})
        t3 = time.time()
        return {"pages": out_pages, "timings": {"prepare_ms": round((t1 - t0) * 1000, 1),
                                                "model_ms": round((t2 - t1) * 1000, 1),
                                                "post_ms": round((t3 - t2) * 1000, 1), "chunks": len(items)}}


def make_engine_factory(kind):
    if kind == "p2":
        from paperguard.layout.engine import LayoutEngine
        return lambda checkpoint, **kw: LayoutEngine(str(CHECKPOINTS["p2"]), **kw)
    return lambda checkpoint, **kw: BaselineLayoutEngine(kind, str(CHECKPOINTS[kind]), **kw)


# ---------------------------------------------------------------- agreement check on stored test predictions
def check_agreement(kind, n_pages):
    """Re-predict n test pages from the stored page records and compare raw word labels with the Kaggle output."""
    from PIL import Image

    pred_path, data_name = STORED_TEST[kind]
    data_path = REPO / f"research/layoutnet/outputs/{data_name}/test.jsonl.gz"
    stored = {}
    with gzip.open(pred_path, "rt", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            stored[r["id"]] = r["pred"]
    img_dir = REPO / "research/datasets/Dataset_800/images/test"
    recs = []
    with gzip.open(data_path, "rt", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r["words"] and r["id"] in stored:
                recs.append(r)
    rng = np.random.default_rng(0)
    pick = [recs[i] for i in sorted(rng.choice(len(recs), size=min(n_pages, len(recs)), replace=False))]
    eng = make_engine_factory(kind)(None, device="auto", fp16=True, batch_size=8)
    agree = total = 0
    for r in pick:
        name = Path(r["image"]).name
        img = Image.open(img_dir / name).convert("RGB").resize((224, 224), Image.BILINEAR)
        page = dict(r)
        page["image"] = np.asarray(img, dtype=np.uint8)
        page.setdefault("line_ids", [0] * len(r["words"]))
        n = max(x["page"] for x in recs if x["paper"] == r["paper"])
        out = eng.predict([page], n_pages=n)["pages"][0]["labels_raw"]
        ref = np.asarray(stored[r["id"]])
        got = np.asarray(out)
        m = ref >= 0
        agree += int((ref[m] == got[m]).sum())
        total += int(m.sum())
    print(f"{kind}: {len(pick)} pages, word-label agreement with stored predictions {agree}/{total} = {agree / max(total, 1):.4f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", choices=["b1", "b2", "p1", "p2"], required=True)
    ap.add_argument("--suite", choices=["eval80", "testset_v2"])
    ap.add_argument("--out_dir")
    ap.add_argument("--check", type=int, default=0, help="only compare N stored test pages and exit")
    args = ap.parse_args()
    if args.check:
        check_agreement(args.model, args.check)
        return
    out = Path(args.out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    os.chdir(BACKEND)
    if args.suite == "eval80":
        import run_eval_80 as mod
        argv = ["--out", str(out / f"eval80_{args.model}.md"), "--json", str(out / f"eval80_{args.model}.json")]
    else:
        import run_testset_v2 as mod
        argv = ["--out", str(out / f"testset_v2_{args.model}.md"), "--json", str(out / f"testset_v2_{args.model}.json")]
    mod.LayoutEngine = make_engine_factory(args.model)
    sys.argv = [mod.__file__] + argv
    mod.main()


if __name__ == "__main__":
    main()
