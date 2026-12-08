"""The text of a Model 3 (FieldCompat) finding: a one-line message, why it was flagged and what a plausible value or wording looks
like, from the same field knowledge (knowledge.py) the checker uses. Text only: it never changes a label.
Vietnamese sentences, technical terms in English (model, dataset, metric, hyperparameter, learning rate…).

    explain(finding) -> {"message": str, "why": str, "fix": str}
"""
from __future__ import annotations

from . import knowledge as K

METRIC_VI = {
    "accuracy": "metric dạng tỉ lệ (accuracy)", "detection": "metric dạng tỉ lệ (AP, mAP)",
    "overlap": "metric dạng tỉ lệ (IoU, Dice, PCK)", "prf": "metric dạng tỉ lệ (precision, recall, F1, AUC)",
    "clip": "CLIP score", "ssim": "metric SSIM", "lpips": "metric LPIPS", "psnr": "metric PSNR (đơn vị dB)",
    "fid": "metric đo khoảng cách phân phối (FID, KID, FVD)", "is": "Inception Score",
    "error": "metric đo error (MAE, RMSE, EPE…)", "text": "metric so khớp văn bản (BLEU, ROUGE, CIDEr…)",
    "cost": "chi phí tính toán (FLOPs, params, latency…)"}
HPARAM_VI = {
    "lr": "learning rate", "batch": "batch size", "epochs": "số epoch", "steps": "số step / iteration",
    "dims": "kích thước (hidden size, rank, số head…)", "wd": "weight decay", "momentum": "momentum",
    "beta": "hệ số β của Adam", "ema": "EMA decay", "ratio": "tỉ lệ (dropout, mask ratio, probability…)",
    "temperature": "temperature", "guidance": "guidance scale"}
GROUP_VI = {
    "recognition": "recognition (classification, detection, segmentation: accuracy, mAP, IoU, F1…)",
    "image": "image generation / restoration (PSNR, SSIM, LPIPS, FID…)",
    "geometry": "geometry / regression (EPE, RMSE, Chamfer distance…)",
    "text": "text generation (BLEU, ROUGE, CIDEr…)"}
LABEL_VI = {"INCOMPATIBLE": "không hợp lệ", "UNUSUAL": "bất thường"}


def num(x: float) -> str:
    if x and abs(x) < 1e-3:
        return f"{x:.0e}".replace("e-0", "e-")
    if x == int(x):
        return f"{int(x):,}".replace(",", " ")
    return f"{x:g}"


def message(f: dict) -> str:
    a, b, bad = f["a"], f["b"], f["label"] == "INCOMPATIBLE"
    if f["type"] == "METRIC-VALUE":
        return f"Giá trị {b} {'không hợp lệ' if bad else 'bất thường'} với metric {a}."
    if f["type"] == "HPARAM":
        return f"Giá trị {b} {'không hợp lệ' if bad else 'bất thường'} với hyperparameter {a}."
    if f["type"] == "OPTIMIZER-HPARAM":
        return f"Optimizer {a} không có hyperparameter {b}." if bad else f"Hyperparameter {b} ít khi đi với optimizer {a}."
    return f"Metric {b} không khớp với loại bài toán mà bài báo dùng dataset {a}."


def explain(f: dict) -> dict:
    """`f` needs type, label, a, b; uses sentence, by and groups (DATASET-METRIC) when present."""
    try:
        out = {"METRIC-VALUE": _metric_value, "HPARAM": _hparam, "OPTIMIZER-HPARAM": _optimizer,
               "DATASET-METRIC": _dataset_metric}[f["type"]](f)
    except Exception:                                  # never break the report over an explanation
        out = None
    out = out or {"why": f"Model 3 đánh giá cặp {f.get('a')} – {f.get('b')} là {LABEL_VI.get(f.get('label'), 'bất thường')}.",
                  "fix": "Kiểm tra lại câu này và đối chiếu với bảng kết quả hoặc phần cài đặt thí nghiệm."}
    try:
        return {"message": message(f), **out}
    except KeyError:
        return out


def add_explanations(rep: dict) -> dict:
    """Recompute message / why / fix of every finding, so reports saved earlier read like new ones (no model rerun)."""
    for f in rep.get("findings") or []:
        f.update(explain(f))
    return rep


def _metric_value(f):
    a, b, label = f["a"], f["b"], f["label"]
    fam, spec = K.metric_family(a)
    x, unit = K.parse_value(b)
    model = f.get("by") == "model"
    if fam is not None and K.is_nonfinite(b):
        return {"why": f"{a} là {METRIC_VI[fam]}; “{b}” không phải một số hữu hạn nên không thể là kết quả đo.",
                "fix": f"Thay “{b}” bằng số đo thật của {a}, hoặc kiểm tra lỗi khi xuất số liệu (NaN/Inf thường do "
                       f"chia cho 0 hoặc lỗi định dạng)."}
    if fam is None or x is None:
        return {"why": f"Bảng kiến thức chưa có khoảng giá trị cho “{a}”, nên đây là đánh giá riêng của Model 3 (SciBERT) "
                       f"dựa trên ngữ cảnh câu. Thường gặp khi Model 2 nhận nhầm một cụm từ là metric hoặc ghép nhầm số.",
                "fix": f"Nếu “{a}” đúng là metric thì đối chiếu {b} với bảng kết quả; nếu không phải metric thì có thể bỏ qua."}
    s = f.get("sentence") or ""
    delta = bool(s) and K.is_delta(s, max(s.find(b), 0), b)
    what = METRIC_VI[fam]
    kind = spec[1]
    if kind in ("bounded", "unit01"):
        rng = "từ 0 đến 100 (%) hoặc từ 0 đến 1" if kind == "bounded" else "từ 0 đến 1 (hoặc 0–100 nếu ghi bằng %)"
        cap = 100 if kind == "bounded" or unit == "%" else 1
        if x < 0 and not delta:
            why = f"{a} là {what}, không thể âm. Giá trị hợp lệ {rng}."
        elif abs(x) > cap:
            why = (f"{a} là {what}, chỉ nhận giá trị {rng}. {b} lớn hơn {num(cap)}"
                   + (", kể cả khi hiểu là mức thay đổi." if delta else ", nên không thể là điểm của metric này."))
        else:
            why = (f"{b} vẫn nằm trong khoảng hợp lệ của {a} ({rng}); Model 3 (SciBERT) đánh giá {LABEL_VI[label]} "
                   f"dựa trên ngữ cảnh câu, ví dụ số này có thể thuộc một metric khác trong cùng câu hoặc là mức thay đổi."
                   if model else f"{b} không khớp với khoảng hợp lệ của {a} ({rng}).")
        fix = (f"Điểm {a} hợp lý nằm {rng}. Kiểm tra lỗi gõ (thừa hay sai chữ số, nhầm dấu thập phân) hoặc số của "
               f"metric khác bị ghép vào {a}"
               + (f"; nếu {b} là mức cải thiện thì viết rõ, ví dụ “tăng {b} điểm”." if abs(x) <= cap else "."))
        return {"why": why, "fix": fix}
    lo, hi = spec[2], spec[3]
    if x < 0:
        why = f"{a} là {what}, không thể âm."
    elif not (lo <= x <= hi):
        why = f"{a} là {what}, trong các bài báo thường nằm khoảng {num(lo)}–{num(hi)}; {b} nằm ngoài khoảng này."
    else:
        why = (f"{b} nằm trong khoảng thường gặp của {a} ({num(lo)}–{num(hi)}); Model 3 (SciBERT) đánh giá "
               f"{LABEL_VI[label]} dựa trên ngữ cảnh câu.")
    return {"why": why,
            "fix": f"Giá trị thường gặp của {a}: {num(lo)}–{num(hi)}. Kiểm tra đơn vị (dB, ms, M, G…) và số liệu; "
                   "nếu đúng là kết quả khác thường thì nên giải thích trong bài."}


def _hparam(f):
    a, b = f["a"], f["b"]
    fam, spec = K.hparam_family(a)
    x, _ = K.parse_hvalue(b)
    if fam is None or x is None:
        return None
    kind, lo, hi = spec[1], spec[2], spec[3]
    what = HPARAM_VI[fam]
    typical = f"{num(lo)}–{num(hi)}" + (" (số nguyên)" if kind == "count" else "")
    if kind == "count" and (x <= 0 or x != int(x)):
        why = f"{a} là {what}, phải là số nguyên dương; {b} không phải."
    elif kind == "unit" and not 0 <= x <= 1:
        why = f"{a} là {what}, phải nằm trong 0–1; {b} nằm ngoài."
    elif kind == "lr" and x <= 0:
        why = f"{a} là {what}, phải là số dương."
    elif x < 0:
        why = f"{a} là {what}, không thể âm."
    else:
        why = f"{a} là {what}, thường nằm khoảng {typical}; {b} nằm ngoài khoảng thường gặp."
    return {"why": why,
            "fix": f"Giá trị thường gặp của {a}: {typical}. Kiểm tra lỗi gõ (dấu thập phân, số mũ như 1e-4 viết thành "
                   "1e4) hoặc giải thích trong bài nếu cố ý dùng giá trị này."}


def _optimizer(f):
    a, b = f["a"].strip(), f["b"].strip()
    adam = bool(K.ADAM.match(a))
    if K.ADAM_ONLY.search(b) and not adam:
        return {"why": f"{b} là hyperparameter riêng của họ optimizer Adam (β₁, β₂, ε); {a} không có hyperparameter này.",
                "fix": f"Nếu bài thực sự dùng Adam hay AdamW thì sửa tên optimizer; nếu dùng {a} thì bỏ {b} "
                       "(SGD dùng momentum)."}
    if K.SGD_ONLY.search(b) and adam:
        return {"why": f"Nesterov là tuỳ chọn của SGD; {a} không có hyperparameter này.",
                "fix": "Dùng SGD với Nesterov momentum, hoặc NAdam nếu muốn Adam có Nesterov; kiểm tra lại tên optimizer."}
    if adam and "momentum" in b.lower():
        return {"why": f"{a} không có hyperparameter “momentum” như SGD; vai trò tương tự là β₁ (thường 0.9).",
                "fix": f"Ghi β₁ thay cho momentum, hoặc kiểm tra optimizer có thật là {a} không."}
    return None


def _dataset_metric(f):
    a, b = f["a"], f["b"]
    fam, _ = K.metric_family(b)
    g = K.TASK.get(fam, fam)
    if g not in GROUP_VI:
        return None
    other = [GROUP_VI[x] for x in f.get("groups") or [] if x in GROUP_VI and x != g]
    where = (f"ở những chỗ khác trong bài (hoặc trong dữ liệu đã học) được đánh giá bằng metric của bài toán {'; '.join(other)}"
             if other else "thường được đánh giá bằng metric của một loại bài toán khác")
    return {"why": f"{b} là metric của bài toán {GROUP_VI[g]}, còn dataset {a} {where}.",
            "fix": f"Kiểm tra {b} có thật sự được đo trên {a} không (có thể nhầm tên dataset hay metric); nếu đây là "
                   "một thí nghiệm khác loại thì nên nói rõ trong câu."}
