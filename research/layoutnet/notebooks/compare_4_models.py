# %% [markdown]
# # So sánh 4 model của PGLayoutNet: B1 LiLT · B2 LayoutLMv3 · P1 PGLayoutNet · P2 PGLayoutNet v2
#
# **Phạm vi chấm (giống nhau cho cả 4 model)**
# - Tập **val** (80 bài, 1.454 trang — dùng để chọn checkpoint và phân tích thiết kế) và tập **test**
#   (80 bài, 1.404 trang — chỉ dùng để báo cáo).
# - Đơn vị chấm = **block chữ của PDF** (nhãn GT = nhãn đa số của các word), **11 lớp** (bỏ `ignore`);
#   bỏ vùng figure dạng ảnh không có chữ (ngoài phạm vi MVP).
# - Dự đoán của P1/P2 là bản *raw* (không post-process), để so sánh công bằng với B1/B2.
#
# | Model | Đầu vào | Điểm mới |
# |---|---|---|
# | B1 LiLT | chữ + vị trí | baseline không dùng ảnh |
# | B2 LayoutLMv3 | chữ + vị trí + ảnh | baseline đa phương thức |
# | P1 PGLayoutNet | B2 + font + vùng đồ hoạ + vị trí trang + Block Context Head + focal loss | phiên bản 1 |
# | P2 PGLayoutNet v2 | P1 + đồ hoạ theo **thành phần nét vẽ** + **quan hệ có hướng** giữa các block + chọn checkpoint đúng | phiên bản chốt |

# %%
import json
import sys
import warnings
from collections import Counter
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import binomtest
from sklearn.metrics import balanced_accuracy_score, cohen_kappa_score, matthews_corrcoef, precision_recall_fscore_support

ROOT = Path.cwd()
while not (ROOT / "research/layoutnet").exists():
    ROOT = ROOT.parent
sys.path.insert(0, str(ROOT / "research/layoutnet"))
from pglayoutnet import CLASS_NAMES  # noqa: E402
from pglayoutnet.evaluation import page_group, page_units, predict_from_words, read_jsonl  # noqa: E402

warnings.filterwarnings("ignore", category=UserWarning, module="sklearn")
pd.set_option("display.precision", 4)
plt.rcParams.update({"figure.dpi": 110, "axes.grid": True, "grid.alpha": 0.3})
RUNS = ROOT / "research/layoutnet/outputs/kaggle_runs"
MODELS = {
    "B1 LiLT": dict(dir="v1_pg-b1-lilt", pre="b1", sub="b1_lilt", pred="b1_{s}_predictions.jsonl.gz"),
    "B2 LayoutLMv3": dict(dir="v2_pg-b2-layoutlmv3", pre="b2", sub="b2_layoutlmv3", pred="b2_{s}_predictions.jsonl.gz"),
    "P1 PGLayoutNet": dict(dir="v2_pg-p1-pglayoutnet", pre="p1_pglayoutnet", sub="p1_pglayoutnet",
                           pred="p1_pglayoutnet_{s}_raw_predictions.jsonl.gz"),
    "P2 PGLayoutNet v2": dict(dir="v1_pg-p2-pglayoutnet", pre="p2_pglayoutnet", sub="p2_pglayoutnet",
                              pred="p2_pglayoutnet_{s}_raw_predictions.jsonl.gz"),
}
NAMES = list(MODELS)
COLORS = dict(zip(NAMES, ["tab:orange", "tab:blue", "tab:gray", "tab:green"]))
IGNORE = CLASS_NAMES.index("ignore")
LABELS = [i for i in range(len(CLASS_NAMES)) if i != IGNORE]
LNAMES = [CLASS_NAMES[i] for i in LABELS]

# %% [markdown]
# ## 1. Dữ liệu chấm: mỗi dòng là một block chữ, ghép theo cặp giữa các model

# %%
rows = []
for split in ("val", "test"):
    records = read_jsonl(ROOT / f"research/layoutnet/outputs/data_v1/{split}.jsonl.gz")
    for name, m in MODELS.items():
        preds = {p["id"]: p for p in read_jsonl(RUNS / m["dir"] / m["pred"].format(s=split))}
        for r in records:
            p = preds[r["id"]]
            wp, wc = np.asarray(p["pred"]), np.asarray(p["conf"])
            units = page_units(r)
            for k, (u, pr) in enumerate(zip(units, predict_from_words(units, wp))):
                if u["kind"] != "text" or u["gt"] == IGNORE:
                    continue
                rows.append({"split": split, "model": name, "page_id": r["id"], "paper": r["paper"], "unit": k,
                             "group": page_group(r["page_size"]), "y": u["gt"], "pred": int(pr),
                             "conf": float(wc[u["word_ids"]].mean())})
df = pd.DataFrame(rows)
df["ok"] = df["y"] == df["pred"]
df.groupby(["split", "model"]).size().unstack(0)

# %% [markdown]
# ## 2. Quá trình huấn luyện
# Cả 4 model dùng chung protocol (AdamW, LR 3e-5, cosine + warmup 6%, batch 16 trên 2×T4, tối đa 20 epoch,
# early stopping 5 epoch theo val macro-F1, fp16, không augmentation, giới hạn 10 giờ). P2 thêm LR 1e-4 cho
# module mới. **Đường val của P1 không dùng được**: lỗi `label_names` làm điểm val sai (≈0,45 accuracy) nên
# checkpoint của P1 được chọn sai — được ghi nhận như một hạn chế của P1.

# %%
train_rows, fig, ax = [], *plt.subplots(figsize=(10, 4))
for name, m in MODELS.items():
    d = RUNS / m["dir"]
    met = json.loads((d / f"{m['pre']}_metrics.json").read_text())
    cfg = json.loads((d / f"{m['pre']}_config.json").read_text())
    log = json.loads((d / m["sub"] / "log_history.json").read_text())
    ev = [(x["epoch"], x["eval_macro_f1"]) for x in log if "eval_macro_f1" in x]
    best = max(ev, key=lambda t: t[1])
    sec = met["test"].get("seconds_per_page")
    train_rows.append({"model": name, "epoch đã chạy": round(met["epochs_done"], 1), "epoch chọn": int(best[0]),
                       "giờ train (2×T4)": round(met["train_hours"], 2), "bước/epoch": cfg["steps_per_epoch"],
                       "LR backbone": cfg["learning_rate"], "LR module mới": cfg.get("new_module_lr", "—"),
                       "ms/trang": round(1000 * sec, 0) if sec else None})
    if name != "P1 PGLayoutNet":
        ax.plot([e for e, _ in ev], [f for _, f in ev], "o-", label=name, color=COLORS[name])
ax.set_ylim(0.955, 0.99); ax.set_xlabel("epoch"); ax.set_ylabel("val macro-F1 (token)")
ax.set_title("Đường học trên val (P1 bị bỏ vì điểm val của P1 bị tính sai)"); ax.legend()
plt.tight_layout(); plt.show()
pd.DataFrame(train_rows).set_index("model")

# %% [markdown]
# ## 3. Bảng chỉ số tổng hợp (val và test)

# %%
def summary(d):
    y, p = d["y"].values, d["pred"].values
    page_ok = d.groupby("page_id")["ok"].all()
    grp = d.groupby("page_id")["group"].first()
    return {"Số block sai": int((y != p).sum()), "Accuracy": (y == p).mean(), "Balanced acc.": balanced_accuracy_score(y, p),
            "Macro F1": precision_recall_fscore_support(y, p, labels=LABELS, average="macro", zero_division=0)[2],
            "Weighted F1": precision_recall_fscore_support(y, p, labels=LABELS, average="weighted", zero_division=0)[2],
            "Cohen κ": cohen_kappa_score(y, p), "MCC": matthews_corrcoef(y, p),
            "Trang đúng hoàn toàn": page_ok.mean(), "Trang LNCS đúng h.toàn": page_ok[grp[page_ok.index] == "lncs"].mean(),
            "Bài đúng hoàn toàn": d.groupby("paper")["ok"].all().mean()}


tables = {s: pd.DataFrame({m: summary(df[(df.split == s) & (df.model == m)]) for m in NAMES}) for s in ("val", "test")}
print("VAL"); display(tables["val"])
print("TEST"); display(tables["test"])

# %% [markdown]
# ## 4. Chênh lệch có ý nghĩa thống kê không?
# **McNemar** (chỉ xét block mà hai model bất đồng) và **bootstrap theo bài báo** (lấy mẫu lại 80 bài, 1.000 lần)
# cho chênh lệch P2 − model khác. Khoảng tin cậy 95% không chứa 0 → chênh lệch có ý nghĩa.

# %%
def paired(split, a, b="P2 PGLayoutNet v2"):
    w = df[df.split == split].pivot_table(index=["page_id", "unit"], columns="model", values="ok", aggfunc="first")
    only_b, only_a = int((w[b] & ~w[a]).sum()), int((~w[b] & w[a]).sum())
    return only_b, only_a, binomtest(only_b, only_b + only_a).pvalue


rng = np.random.default_rng(42)


def boot(split, a, b="P2 PGLayoutNet v2", n=1000):
    d = df[df.split == split]
    papers = d["paper"].unique()
    err = d.groupby(["model", "paper"])["ok"].agg(lambda s: (~s).sum()).unstack(0)
    tot = d[d.model == b].groupby("paper").size()
    out = []
    for _ in range(n):
        s = rng.choice(papers, len(papers))
        out.append((err.loc[s, a].sum() - err.loc[s, b].sum()) / tot.loc[s].sum())
    return np.percentile(out, [2.5, 97.5])


sig = []
for split in ("val", "test"):
    for a in NAMES[:3]:
        ob, oa, pv = paired(split, a)
        lo, hi = boot(split, a)
        sig.append({"split": split, "so với": a, "chỉ P2 đúng": ob, f"chỉ model kia đúng": oa, "McNemar p": round(pv, 4),
                    "CI 95% (giảm lỗi/1000 block)": f"[{1000 * lo:.1f}, {1000 * hi:.1f}]",
                    "kết luận": "P2 tốt hơn" if pv < 0.05 and lo > 0 else ("model kia tốt hơn" if pv < 0.05 and hi < 0 else "chưa phân biệt")})
pd.DataFrame(sig)

# %% [markdown]
# ## 5. F1 / precision / recall theo lớp (test)

# %%
per = []
for m in NAMES:
    d = df[(df.split == "test") & (df.model == m)]
    P, R, F, S = precision_recall_fscore_support(d["y"], d["pred"], labels=LABELS, zero_division=0)
    for n, p_, r_, f_, s_ in zip(LNAMES, P, R, F, S):
        per.append({"lớp": n, "model": m, "precision": p_, "recall": r_, "F1": f_, "support": s_})
per = pd.DataFrame(per)
f1 = per.pivot(index="lớp", columns="model", values="F1")[NAMES]
f1["Δ P2 − B2"] = f1["P2 PGLayoutNet v2"] - f1["B2 LayoutLMv3"]
display(f1.sort_values("Δ P2 − B2"))
x = np.arange(len(LNAMES))
fig, ax = plt.subplots(figsize=(14, 4.2))
for k, m in enumerate(NAMES):
    ax.bar(x + (k - 1.5) * 0.2, f1.loc[LNAMES, m], 0.2, label=m, color=COLORS[m])
ax.set_xticks(x, LNAMES, rotation=40, ha="right"); ax.set_ylim(0.93, 1.003); ax.legend(ncol=4)
ax.set_title("F1 theo lớp — test")
plt.tight_layout(); plt.show()

# %% [markdown]
# ## 6. Các nhóm lỗi mà từng thiết kế nhắm tới

# %%
GROUPS = [("table", "figure"), ("figure", "table"), ("figure", "equation"), ("figure", "body_text"),
          ("equation", "body_text"), ("body_text", "equation"), ("section_heading", "body_text"),
          ("caption", "table"), ("body_text", "references_block"), ("references_block", "body_text")]
grp_rows = []
for g, p_ in GROUPS:
    row = {"nhóm lỗi": f"{g} → {p_}"}
    for s in ("val", "test"):
        for m in NAMES:
            d = df[(df.split == s) & (df.model == m)]
            row[(s, m.split()[0])] = int(((d.y == CLASS_NAMES.index(g)) & (d.pred == CLASS_NAMES.index(p_))).sum())
    grp_rows.append(row)
gt = pd.DataFrame(grp_rows).set_index("nhóm lỗi")
gt.columns = pd.MultiIndex.from_tuples(gt.columns)
gt

# %% [markdown]
# ## 7. Confusion matrix của P2 (test)

# %%
d = df[(df.split == "test") & (df.model == "P2 PGLayoutNet v2")]
cm = pd.crosstab(d["y"].map(dict(enumerate(CLASS_NAMES))), d["pred"].map(dict(enumerate(CLASS_NAMES)))).reindex(
    index=LNAMES, columns=LNAMES + ["ignore"], fill_value=0)
norm = cm.values / np.maximum(cm.values.sum(1, keepdims=True), 1)
fig, ax = plt.subplots(figsize=(9, 7.5))
ax.imshow(norm, cmap="Greens", vmin=0, vmax=1)
ax.set_xticks(range(cm.shape[1]), cm.columns, rotation=60, ha="right", fontsize=8)
ax.set_yticks(range(cm.shape[0]), cm.index, fontsize=8)
for i in range(cm.shape[0]):
    for j in range(cm.shape[1]):
        if cm.values[i, j]:
            ax.text(j, i, cm.values[i, j], ha="center", va="center", fontsize=7, color="white" if norm[i, j] > 0.5 else "black")
ax.set_xlabel("dự đoán"); ax.set_ylabel("GT"); ax.grid(False); ax.set_title("P2 — confusion matrix (số block), test")
plt.tight_layout(); plt.show()

# %% [markdown]
# ## 8. Theo định dạng trang và độ tin cậy dự đoán (test)

# %%
def ece(conf, ok, bins=15):
    e, edges = 0.0, np.linspace(0, 1, bins + 1)
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            e += m.mean() * abs(ok[m].mean() - conf[m].mean())
    return e


extra = []
for m in NAMES:
    d = df[(df.split == "test") & (df.model == m)]
    low = d["conf"] < 0.99
    extra.append({"model": m, "lỗi/1000 block — Letter": 1000 * (~d[d.group == "letter"].ok).mean(),
                  "lỗi/1000 block — LNCS": 1000 * (~d[d.group == "lncs"].ok).mean(), "ECE": ece(d["conf"].values, d["ok"].values),
                  "% block conf<0,99": low.mean(), "% lỗi bắt được khi duyệt nhóm đó": (~d.ok & low).sum() / max((~d.ok).sum(), 1)})
pd.DataFrame(extra).set_index("model")

# %% [markdown]
# ## 9. Nhận định
#
# **Kết quả chính (test, 13.747 block chữ, 11 lớp)**
#
# | | B1 | B2 | P1 | **P2** |
# |---|---|---|---|---|
# | Số block sai | 320 | 244 | 252 | **220** |
# | MCC | 0,971 | 0,978 | 0,977 | **0,980** |
# | Trang LNCS đúng hoàn toàn | 0,891 | 0,913 | 0,902 | **0,918** |
#
# 1. **P2 là model tốt nhất trên test** về số lỗi, accuracy, MCC và trang LNCS, và ít lỗi hơn B2 trên **cả val
#    (−14%) lẫn test (−10%)** — một xu hướng nhất quán. Về thống kê: McNemar P2 vs B2 có ý nghĩa trên val
#    (p ≈ 0,006) nhưng không trên test (p ≈ 0,12), và bootstrap theo bài báo chứa 0 ở cả hai tập (lỗi tập trung theo
#    bài nên bootstrap theo bài thận trọng hơn). P2 tốt hơn B1 có ý nghĩa trên test. → Trình bày là *P2 giảm lỗi
#    nhất quán so với baseline mạnh nhất, nhưng chưa đủ mạnh để khẳng định tuyệt đối với 80 bài test*.
# 2. **Các thay đổi của P2 sửa đúng nguyên nhân gốc của P1**: `table → figure` 49 → 2 (test) và 62 → 4 (val) nhờ
#    đồ hoạ theo thành phần nét vẽ; `figure → equation` 29 → 6; `equation → body_text` 62 → 40 (so với B2).
# 3. **Điểm yếu mới của P2**: `body_text → equation` tăng (test 5 → 53, val 22 → 69) — đoạn văn có nhiều ký hiệu
#    toán bị kéo về `equation`. Ranh giới này cũng là nơi nhãn có nhiễu. Đây là hướng cải tiến tiếp theo
#    (giảm ảnh hưởng của font toán ở mức token, đưa thông tin font lên mức block).
# 4. **Macro-F1 gần như bằng nhau** giữa 4 model (0,983–0,986): các lớp hiếm (`abstract`, `keywords`, `title`, 68–83
#    block) làm macro-F1 dao động theo 1–2 block, nên số lỗi, MCC và kiểm định cặp đáng tin hơn.
# 5. **Độ tin cậy dự đoán**: focal loss làm P1/P2 bớt "tự tin" (≈69% block có confidence < 0,99, so với ≈5% ở B2),
#    nhưng confidence vẫn tách lỗi rất tốt: duyệt nhóm confidence thấp bắt được **97,7% lỗi của P2** (B2: 62%).
#    Muốn dùng làm Evidence Gate cần chọn lại ngưỡng (ví dụ theo coverage) thay vì cố định 0,99.
# 6. **Chi phí**: P2 nặng hơn B2 khoảng 6% tham số (≈134M so với 126M) với tốc độ suy luận tương đương (~0,1 s/trang).
#
# **Hạn chế:** checkpoint P1 bị chọn sai do lỗi val; P2 được thiết kế chủ yếu từ val nhưng lỗi `table → figure` của
# P1 được phát hiện trên test trước; mỗi model chỉ train một lần (một seed).
