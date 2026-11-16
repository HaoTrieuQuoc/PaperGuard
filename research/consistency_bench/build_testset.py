"""Test_Matcher v2: a balanced Consistency test set built from the LNCS papers (no claim matcher involved).

  python build_testset.py <ir_dir> <pdf_dir> <out_dir> [--per-bucket 30] [--seed 7]

Five buckets, one case per paper:
  A text→table  inconsistent   a sentence value equal to exactly one table cell; the sentence value is edited
  B table→text  inconsistent   same kind of pair; the table cell is edited
  C text↔table  consistent     same kind of pair, nothing edited
  D text↔text   inconsistent   a result value written in two sentences (different blocks), one of them edited
  E text↔text   consistent     same kind of pair, nothing edited
Every case carries the fact on both sides: MODEL, METRIC, DATASET, SPLIT and the value (from the cell's row /
column / group / caption for table sides, from the sentence words for text sides).
Writes <out_dir>/gt.jsonl, <out_dir>/pdfs/<case>.pdf (the edited PDF, or the original for consistent cases) and
<out_dir>/README.md. Evaluation: eval_testset.py.
"""
import argparse
import contextlib
import glob
import io
import json
import os
import random
import re
import sys
import zlib
from collections import Counter
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2] / "platform" / "backend"
sys.path.insert(0, str(BACKEND / "src"))

from paperguard.consistency import anchor, extract                                   # noqa: E402
from paperguard.consistency import vocab as V                                        # noqa: E402
from paperguard.consistency.document import attach_labels, sentences, words_from_pdf  # noqa: E402
from paperguard.consistency.numbers import find_numbers                              # noqa: E402
from paperguard.consistency.tables import build_tables                               # noqa: E402

BUCKETS = ["A", "B", "C", "D", "E"]
SKIP = ("related_work", "references", "back")


def digits(s):
    return re.sub(r"\D", "", s)


def perturb(txt, rng, forbidden):
    """'92.31' -> '92.13' / '92.32' / '92.41'; never a value in `forbidden`."""
    m = re.search(r"\d+\.\d+|\d+", txt)
    num = m.group(0)
    cands = []
    if len(num) >= 2 and num[-1] != num[-2] and num[-2].isdigit():
        cands.append(num[:-2] + num[-1] + num[-2])
    for d in (1, 2, 3):
        cands.append(num[:-1] + str((int(num[-1]) + d) % 10))
    if "." in num:
        i = num.index(".") + 1
        cands.append(num[:i] + str((int(num[i]) + rng.choice((1, 2, 3))) % 10) + num[i + 1:])
    rng.shuffle(cands)
    for new in cands:
        try:
            if float(new) in forbidden or float(new) == float(num):
                continue
        except ValueError:
            continue
        return txt[:m.start()] + new + txt[m.end():], num, new
    return None


def load(ir_p, pdf):
    ir = json.load(open(ir_p, encoding="utf-8"))
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        words = words_from_pdf(pdf)
        by_block = attach_labels(ir, words)
        sents = sentences(ir, by_block)
        tables = build_tables(ir, words, pdf)
    vocab = extract.PaperVocab()
    front = " ".join(s.text for s in sents if s.section_kind in ("abstract", "introduction", "front"))
    extract.learn_proposed(vocab, front)
    extract.learn_from_tables(tables, vocab)
    extract.learn_acronyms(sents, vocab)
    extract.learn_text_names(sents, vocab, front)
    return ir, words, sents, tables, vocab


def in_table(w, tables):
    cx, cy = (w.bbox[0] + w.bbox[2]) / 2, (w.bbox[1] + w.bbox[3]) / 2
    return w.label in ("table", "figure", "caption", "equation") or any(
        t.page == w.page and t.bbox[0] - 2 <= cx <= t.bbox[2] + 2 and t.bbox[1] - 2 <= cy <= t.bbox[3] + 2 for t in tables)


def value_words(s, st, en):
    return [w for a, b, w in s.spans if a < en and b > st]


def first(lst):
    return lst[0][3] if lst else None


def cell_fact(t, c, vocab):
    ctx = " ".join([c.row_label or ""] + list(c.groups or []) + list(c.col_header or []) + [t.caption or ""])
    header = next((h for h in reversed(c.col_header or []) if re.search(r"[A-Za-z]{2}", h)), "")
    return {"MODEL": anchor._name_of(c.row_label or "")[0] or None, "METRIC": header or None,
            "DATASET": " / ".join(c.groups) if c.groups else first(vocab.dataset_mentions(ctx)),
            "SPLIT": first(V.split_mentions(ctx)), "VALUE": c.text}


def text_fact(s, st, en, vocab, model=None):
    t = s.text
    win = t[max(0, st - 120):en + 60]
    mm = vocab.metric_mentions(win)
    mods = vocab.model_mentions(t)
    return {"MODEL": model or first(mods), "METRIC": first(mm), "DATASET": first(vocab.dataset_mentions(t)),
            "SPLIT": first(V.split_mentions(t)), "VALUE": t[st:en].strip()}


def text_table_pairs(sents, tables, vocab):
    cells = [(t, c) for t in tables for c in t.cells if c.value is not None]
    seen = Counter(s.text[st:en].strip() for s in sents for st, en, _ in find_numbers(s.text))
    out = []
    for s in sents:
        if s.section_kind in SKIP or len(find_numbers(s.text)) > 6:
            continue
        for st, en, n in find_numbers(s.text):
            vt = s.text[st:en].strip()
            if n.decimals < 1 or len(digits(vt)) < 3 or seen[vt] != 1 or "±" in vt or relative_at(s.text, st, en):
                continue
            same = [(t, c) for t, c in cells if abs(c.value.value - n.value) < 1e-12 and c.value.decimals == n.decimals]
            if len(same) != 1:
                continue
            t, c = same[0]
            if not (c.row_label and c.col_header) or c.value.std or (c.value.sign == "+") != (n.sign == "+"):
                continue
            header = next((h for h in reversed(c.col_header) if re.search(r"[A-Za-z]{2}", h)), "")
            if not clean_metric(header, vocab) or not clean_model(anchor._name_of(c.row_label)[0]):
                continue                                  # the fact needs a real metric column and a named method row
            ws = value_words(s, st, en)
            if len(ws) != 1 or digits(vt) not in digits(ws[0].text) or in_table(ws[0], tables):
                continue
            cw = [w for w in c.words] if hasattr(c, "words") else []
            out.append({"s": s, "st": st, "en": en, "n": n, "word": ws[0], "t": t, "c": c})
    return out


def clean_metric(h, vocab) -> bool:
    h = re.sub(r"[↑↓]", "", h or "").strip()
    if not h or len(h) > 30 or len(h.split()) > 4:
        return False
    ms = list(V.metric_mentions(h, header=True)) + list(vocab.metric_mentions(h))
    return bool(ms)


def clean_model(name) -> bool:
    name = re.sub(r"\s*[\[(]\s*$", "", (name or "").strip())
    return 3 <= len(name) <= 40 and anchor._name_regex(name) is not None and not re.search(r"[\[\]()]|\bours?\b", name, re.I)


def relative_at(text, st, en) -> bool:
    return bool(anchor.RELATIVE.search(text[max(0, st - 40):st]) or anchor.RELATIVE_AFTER.match(text[en:en + 40]))


def text_text_pairs(sents, tables, vocab):
    """The same result value in two sentences of different blocks, both naming a model and a metric."""
    occ = {}
    for s in sents:
        if s.section_kind in SKIP or len(find_numbers(s.text)) > 6:
            continue
        for st, en, n in find_numbers(s.text):
            vt = s.text[st:en].strip()
            if n.decimals < 1 or len(digits(vt)) < 3 or "±" in vt:
                continue
            ws = value_words(s, st, en)
            if len(ws) != 1 or digits(vt) not in digits(ws[0].text) or in_table(ws[0], tables) or relative_at(s.text, st, en):
                continue
            if not vocab.metric_mentions(s.text):
                continue                                  # the value's metric is said next to it
            occ.setdefault((n.value, n.decimals), []).append((s, st, en, n, ws[0]))
    cells = [(t, c) for t in tables for c in t.cells if c.value is not None]
    out = []
    for key, lst in occ.items():
        pair = []
        for x in lst:                                     # the first two mentions in different blocks
            if not pair or x[0].block != pair[0][0].block:
                pair.append(x)
            if len(pair) == 2:
                break
        if len(pair) < 2:
            continue
        (s1, a1, b1, n1, w1), (s2, a2, b2, n2, w2) = pair
        if not (vocab.metric_mentions(s1.text) or vocab.metric_mentions(s2.text)):
            continue
        k1 = {m[2]: m[3] for m in vocab.model_mentions(s1.text)}
        shared = [m[3] for m in vocab.model_mentions(s2.text) if m[2] in k1]
        cell = next(((t, c) for t, c in cells if abs(c.value.value - n1.value) < 1e-12 and c.value.decimals == n1.decimals), None)
        out.append({"a": pair[0], "b": pair[1], "model": shared[0] if shared else None, "cell": cell})
    return out


def loc_text(s):
    return f"{s.section_title or s.section_kind} (p.{s.page})"


def build_case(pid, bucket, cand, vocab, rng, tables):
    if bucket in "ABC":
        s, st, en, n, w, t, c = (cand[k] for k in ("s", "st", "en", "n", "word", "t", "c"))
        cf, tf = cell_fact(t, c, vocab), text_fact(s, st, en, vocab, anchor._name_of(c.row_label or "")[0])
        if not tf["METRIC"]:
            tf["METRIC"], tf["METRIC_from"] = cf["METRIC"], "table"     # the sentence leaves the metric implicit
        if not tf["DATASET"] and cf["DATASET"]:
            tf["DATASET"], tf["DATASET_from"] = cf["DATASET"], "table"
        case = {"comparison": "text-table", "label": "consistent" if bucket == "C" else "inconsistent",
                "text": {"page": w.page, "bbox": [round(v, 2) for v in w.bbox], "value": s.text[st:en].strip(),
                         "sentence": s.text, "location": loc_text(s), "fact": tf},
                "table": {"page": t.page, "bbox": [round(v, 2) for v in c.bbox], "value": c.text, "table": t.label,
                          "row": c.row_label, "column": " / ".join(c.col_header or []), "group": " / ".join(c.groups or []),
                          "fact": cf}}
        forb = {x.value.value for x in t.cells if x.value is not None}
        if bucket == "A":
            p = perturb(w.text, rng, forb)
            if not p:
                return None
            case["edit"] = {"side": "text", "page": w.page, "bbox": case["text"]["bbox"], "old": p[1], "new": p[2], "word_old": w.text, "word_new": p[0]}
        elif bucket == "B":
            cw = min((x for x in c.words), key=lambda x: -len(digits(x.text))) if getattr(c, "words", None) else None
            p = perturb(c.text, rng, forb | {n.value})
            if not p:
                return None
            case["edit"] = {"side": "table", "page": t.page, "bbox": case["table"]["bbox"], "old": p[1], "new": p[2],
                            "word_old": c.text, "word_new": p[0]}
        return case
    (s1, a1, b1, n1, w1), (s2, a2, b2, n2, w2) = cand["a"], cand["b"]
    case = {"comparison": "text-text", "label": "consistent" if bucket == "E" else "inconsistent",
            "text": {"page": w2.page, "bbox": [round(v, 2) for v in w2.bbox], "value": s2.text[a2:b2].strip(),
                     "sentence": s2.text, "location": loc_text(s2), "fact": text_fact(s2, a2, b2, vocab, cand["model"])},
            "other_text": {"page": w1.page, "bbox": [round(v, 2) for v in w1.bbox], "value": s1.text[a1:b1].strip(),
                           "sentence": s1.text, "location": loc_text(s1), "fact": text_fact(s1, a1, b1, vocab, cand["model"])}}
    f1, f2 = case["other_text"]["fact"], case["text"]["fact"]
    cf = cell_fact(*cand["cell"], vocab) if cand.get("cell") else {}
    for k in ("MODEL", "METRIC", "DATASET", "SPLIT"):
        for f, g in ((f1, f2), (f2, f1)):
            if not f.get(k) and g.get(k) and not g.get(k + "_from"):
                f[k], f[k + "_from"] = g[k], "other sentence"
            elif not f.get(k) and cf.get(k):
                f[k], f[k + "_from"] = cf[k], "table"
    if not (f1.get("MODEL") and f1.get("METRIC") and f2.get("MODEL") and f2.get("METRIC")):
        return None                                       # a fact needs at least the model and the metric
    if bucket == "D":
        p = perturb(w2.text, rng, {n1.value})
        if not p:
            return None
        case["edit"] = {"side": "text", "page": w2.page, "bbox": case["text"]["bbox"], "old": p[1], "new": p[2],
                        "word_old": w2.text, "word_new": p[0]}
    return case


def edit_pdf(src, dst, edit):
    """Replace the value in the PDF: white box over the old word, the new text at the same place and size."""
    import fitz
    doc = fitz.open(src)
    if edit:
        pg = doc[edit["page"] - 1]
        x0, y0, x1, y1 = edit["bbox"]
        r = fitz.Rect(x0, y0, x1, y1)
        hits = [h for h in pg.search_for(edit["old"], clip=fitz.Rect(x0 - 2, y0 - 2, x1 + 2, y1 + 2))]
        box = hits[0] if hits else r
        size = max(5.0, (box.y1 - box.y0) * 0.88)
        pix = pg.get_pixmap(clip=fitz.Rect(box.x0 - 1.5, box.y0, box.x0 - 0.5, box.y0 + 1))   # cell shading
        bg = tuple(v / 255 for v in pix.pixel(0, 0)[:3]) if pix.width and pix.height else (1, 1, 1)
        pg.add_redact_annot(box, fill=bg)
        pg.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE)
        pg.insert_text((box.x0, box.y1 - 0.22 * (box.y1 - box.y0)), edit["new"], fontsize=size, fontname="Times-Roman")
    doc.save(dst)
    doc.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ir_dir")
    ap.add_argument("pdf_dir")
    ap.add_argument("out")
    ap.add_argument("--per-bucket", default="A=20,B=20,C=20,D=30,E=30",
                    help="cases per bucket; the text-table (A+B+C) and text-text (D+E) totals are kept equal")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--exclude", default="")
    a = ap.parse_args()
    out = Path(a.out)
    (out / "pdfs").mkdir(parents=True, exist_ok=True)
    excl = {l.strip() for l in open(a.exclude)} if a.exclude else set()
    irs = sorted(glob.glob(os.path.join(a.ir_dir, "*.json")))
    random.Random(a.seed).shuffle(irs)
    need = Counter({k: int(v) for k, v in (x.split("=") for x in a.per_bucket.split(","))})
    gt = []
    for ir_p in irs:
        if not +need:
            break
        pid = Path(ir_p).stem
        pdf = os.path.join(a.pdf_dir, pid + ".pdf")
        if pid in excl or not os.path.exists(pdf):
            continue
        try:
            ir, words, sents, tables, vocab = load(ir_p, pdf)
        except Exception as e:
            print(pid, "error", e, flush=True)
            continue
        rng = random.Random(zlib.crc32(f"{a.seed}:{pid}".encode()))
        tt = text_table_pairs(sents, tables, vocab) if tables else []
        xx = text_text_pairs(sents, tables, vocab)
        options = [b for b in BUCKETS if need[b] > 0 and ((b in "ABC" and tt) or (b in "DE" and xx))]
        if not options:
            continue
        picks = []
        if any(b in "ABC" for b in options) and tt:
            picks.append(max([b for b in options if b in "ABC"], key=lambda b: (need[b], rng.random())))
        if any(b in "DE" for b in options) and xx:
            picks.append(max([b for b in options if b in "DE"], key=lambda b: (need[b], rng.random())))
        for bucket in picks:                               # at most one text-table and one text-text case per paper
            cand = rng.choice(tt if bucket in "ABC" else xx)
            case = build_case(pid, bucket, cand, vocab, rng, tables)
            if case is None:
                continue
            cid = f"TM2-{len(gt) + 1:03d}"
            case = {"id": cid, "paper_id": pid, "bucket": bucket, **case}
            edit_pdf(pdf, str(out / "pdfs" / f"{cid}_{pid}.pdf"), case.get("edit"))
            gt.append(case)
            need[bucket] -= 1
            print(cid, pid, bucket, case["comparison"], case["label"], flush=True)
    with open(out / "gt.jsonl", "w", encoding="utf-8") as f:
        for c in gt:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    print("cases", len(gt), Counter(c["bucket"] for c in gt))
    write_review(out, gt)


def write_review(out, gt):
    names = {"A": "text→table, số trong câu bị sửa", "B": "table→text, số trong ô bảng bị sửa",
             "C": "text↔table, nhất quán", "D": "text↔text, một câu bị sửa", "E": "text↔text, nhất quán"}
    cnt = Counter(c["bucket"] for c in gt)
    lines = ["# Test_Matcher v2", "",
             f"{len(gt)} case, mỗi case một bài LNCS. text↔table: {cnt['A'] + cnt['B'] + cnt['C']}, "
             f"text↔text: {cnt['D'] + cnt['E']}; không nhất quán: {cnt['A'] + cnt['B'] + cnt['D']}, "
             f"nhất quán: {cnt['C'] + cnt['E']}.", "",
             "| Nhóm | Ý nghĩa | Số case |", "|---|---|---|"]
    lines += [f"| {b} | {names[b]} | {cnt[b]} |" for b in BUCKETS]
    lines += ["", "Fact = MODEL · METRIC · DATASET · SPLIT · VALUE. `(bảng)` / `(câu kia)` = câu này không nêu, lấy từ bảng / từ câu còn lại.", ""]
    def fact(f):
        def g(k):
            v = f.get(k) or "—"
            src = {"table": "bảng", "other sentence": "câu kia"}.get(f.get(k + "_from"))
            return f"{v} ({src})" if src else v
        return " · ".join(g(k) for k in ("MODEL", "METRIC", "DATASET", "SPLIT")) + f" · **{f.get('VALUE')}**"
    for c in gt:
        o = c.get("table") or c.get("other_text")
        e = c.get("edit")
        lines += [f"## {c['id']} · nhóm {c['bucket']} · {c['comparison']} · {c['label']}", "",
                  f"- Bài: `{c['paper_id']}` → `pdfs/{c['id']}_{c['paper_id']}.pdf`",
                  f"- Text (tr.{c['text']['page']}, {c['text']['location']}): “{c['text']['sentence'][:300]}”",
                  f"  - Fact: {fact(c['text']['fact'])}"]
        if c.get("table"):
            lines += [f"- Bảng: {o['table']} (tr.{o['page']}), hàng “{o['row']}”, cột “{o['column']}”"
                      + (f", nhóm “{o['group']}”" if o.get("group") else ""), f"  - Fact: {fact(o['fact'])}"]
        else:
            lines += [f"- Text khác (tr.{o['page']}, {o['location']}): “{o['sentence'][:300]}”", f"  - Fact: {fact(o['fact'])}"]
        if e:
            lines.append(f"- Sửa ({'câu' if e['side'] == 'text' else 'ô bảng'}, tr.{e['page']}): {e['old']} → **{e['new']}**")
        lines.append("")
    (out / "README.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
