"""Why a Model 2 finding was flagged and what a plausible value or wording looks like, from the same field knowledge
(knowledge.py) the checker uses. Text only: it never changes a label.

    explain(finding) -> {"why": str, "fix": str}
"""
from __future__ import annotations

from . import knowledge as K

METRIC_VI = {
    "accuracy": "độ chính xác (tỉ lệ đúng)", "detection": "độ chính xác phát hiện (AP)",
    "overlap": "một tỉ lệ chồng lấn hay tỉ lệ điểm đúng (như IoU, Dice, PCK)", "prf": "một tỉ lệ (precision, recall, F1, AUC…)",
    "clip": "điểm CLIP", "ssim": "chỉ số tương đồng cấu trúc", "lpips": "khoảng cách cảm nhận LPIPS",
    "psnr": "tỉ số tín hiệu trên nhiễu (dB)", "fid": "khoảng cách giữa hai phân phối ảnh", "is": "Inception Score",
    "error": "một sai số", "text": "điểm so khớp văn bản", "cost": "chi phí tính toán"}
HPARAM_VI = {
    "lr": "tốc độ học", "batch": "kích thước batch", "epochs": "số epoch", "steps": "số bước / vòng lặp",
    "dims": "một kích thước hay số lượng (chiều ẩn, rank, số head…)", "wd": "weight decay", "momentum": "momentum",
    "beta": "hệ số β của Adam", "ema": "hệ số EMA", "ratio": "một tỉ lệ / xác suất", "temperature": "temperature",
    "guidance": "hệ số guidance"}
GROUP_VI = {
    "recognition": "nhận dạng, phân loại, phát hiện hay phân đoạn (accuracy, mAP, IoU, F1…)",
    "image": "chất lượng ảnh sinh hay khôi phục (PSNR, SSIM, LPIPS, FID…)",
    "geometry": "sai số hình học hay hồi quy (EPE, RMSE, Chamfer…)",
    "text": "sinh văn bản (BLEU, ROUGE, CIDEr…)"}
LABEL_VI = {"INCOMPATIBLE": "không hợp lệ", "UNUSUAL": "bất thường"}


def num(x: float) -> str:
    if x and abs(x) < 1e-3:
        return f"{x:.0e}".replace("e-0", "e-")
    if x == int(x):
        return f"{int(x):,}".replace(",", " ")
    return f"{x:g}"


def explain(f: dict) -> dict:
    """`f` needs type, label, a, b; uses sentence, by and groups (DATASET-METRIC) when present."""
    try:
        out = {"METRIC-VALUE": _metric_value, "HPARAM": _hparam, "OPTIMIZER-HPARAM": _optimizer,
               "DATASET-METRIC": _dataset_metric}[f["type"]](f)
    except Exception:                                  # never break the report over an explanation
        out = None
    return out or {"why": f"Model 2 đánh giá cặp {f.get('a')} – {f.get('b')} là {LABEL_VI.get(f.get('label'), 'bất thường')}.",
                   "fix": "Kiểm tra lại câu này và đối chiếu với bảng kết quả hoặc phần cài đặt thí nghiệm."}


def add_explanations(rep: dict) -> dict:
    """Fill in why/fix for reports saved before explanations existed (no model rerun)."""
    for f in rep.get("findings") or []:
        if "why" not in f:
            f.update(explain(f))
    return rep


def _metric_value(f):
    a, b, label = f["a"], f["b"], f["label"]
    fam, spec = K.metric_family(a)
    x, unit = K.parse_value(b)
    model = f.get("by") == "model"
    if fam is None or x is None:
        return {"why": f"Model 2 (SciBERT) đánh giá {b} là {LABEL_VI[label]} với {a} trong ngữ cảnh câu này; "
                       f"bảng kiến thức chưa có khoảng giá trị cho {a}.",
                "fix": f"Đối chiếu {b} với bảng kết quả, kiểm tra đơn vị và lỗi gõ."}
    s = f.get("sentence") or ""
    delta = bool(s) and K.is_delta(s, max(s.find(b), 0), b)
    what = METRIC_VI[fam]
    kind = spec[1]
    if kind in ("bounded", "unit01"):
        rng = "từ 0 đến 100 (%) hoặc từ 0 đến 1" if kind == "bounded" else "từ 0 đến 1 (hoặc 0–100 nếu ghi bằng %)"
        cap = 100 if kind == "bounded" or unit == "%" else 1
        if x < 0 and not delta:
            why = f"{a} là {what} nên không thể âm; giá trị hợp lệ {rng}."
        elif abs(x) > cap:
            why = (f"{a} là {what} nên chỉ nhận giá trị {rng}; {b} vượt quá {num(cap)}"
                   + (", kể cả khi hiểu là mức thay đổi." if delta else "."))
        else:
            why = (f"{b} vẫn nằm trong khoảng hợp lệ của {a} ({rng}), nhưng Model 2 (SciBERT) đánh giá là "
                   f"{LABEL_VI[label]} trong ngữ cảnh câu, ví dụ số này có thể thuộc một đại lượng khác." if model
                   else f"{b} không khớp với khoảng hợp lệ của {a} ({rng}).")
        fix = (f"Giá trị hợp lý của {a} nằm {rng}. Kiểm tra lỗi gõ (thừa hay sai chữ số, nhầm dấu thập phân) hoặc "
               f"số của đại lượng khác bị ghép vào {a}"
               + (f"; nếu {b} là mức cải thiện thì viết rõ, ví dụ “tăng {b} điểm”." if abs(x) <= cap else "."))
        return {"why": why, "fix": fix}
    lo, hi = spec[2], spec[3]
    if x < 0:
        why = f"{a} là {what} nên không thể âm."
    elif not (lo <= x <= hi):
        why = f"{a} là {what}, trong các bài báo thường nằm khoảng {num(lo)}–{num(hi)}; {b} nằm ngoài khoảng đó."
    else:
        why = (f"{b} nằm trong khoảng thường gặp của {a} ({num(lo)}–{num(hi)}), nhưng Model 2 (SciBERT) đánh giá là "
               f"{LABEL_VI[label]} trong ngữ cảnh câu.")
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
        return {"why": f"{b} là tham số riêng của họ Adam (β₁, β₂, ε); {a} không có tham số này.",
                "fix": f"Nếu bài thực sự dùng Adam hay AdamW thì sửa tên optimizer; nếu dùng {a} thì bỏ {b} "
                       "(SGD dùng momentum)."}
    if K.SGD_ONLY.search(b) and adam:
        return {"why": f"Nesterov là tuỳ chọn của SGD; {a} không có tham số này.",
                "fix": f"Dùng SGD với Nesterov momentum, hoặc NAdam nếu muốn Adam có Nesterov; kiểm tra lại tên optimizer."}
    if adam and "momentum" in b.lower():
        return {"why": f"{a} không có tham số “momentum” như SGD; vai trò tương tự là β₁ (thường 0.9).",
                "fix": f"Ghi β₁ thay cho momentum, hoặc kiểm tra optimizer có thật là {a} không."}
    return None


def _dataset_metric(f):
    a, b = f["a"], f["b"]
    fam, _ = K.metric_family(b)
    g = K.TASK.get(fam, fam)
    if g not in GROUP_VI:
        return None
    other = [GROUP_VI[x] for x in f.get("groups") or [] if x in GROUP_VI and x != g]
    where = (f"ở những chỗ khác trong bài (hoặc trong dữ liệu đã học) được đánh giá bằng metric về {'; '.join(other)}"
             if other else "thường được đánh giá bằng metric của một nhóm bài toán khác")
    return {"why": f"{b} là metric cho bài toán {GROUP_VI[g]}, còn {a} {where}.",
            "fix": f"Kiểm tra {b} có thật sự được đo trên {a} không (có thể nhầm tên dataset hay metric); nếu đây là "
                   "một thí nghiệm khác loại thì nên nói rõ trong câu."}
