# %% [markdown]
# # So sánh 2 baseline: B1 LiLT (text + layout) vs B2 LayoutLMv3 (text + layout + ảnh)
#
# **Phạm vi đánh giá**
# - Tập **test**: 80 bài, 1.404 trang — không dùng trong train/chọn model.
# - Chỉ **block chữ của PDF** (bỏ 228 vùng figure dạng ảnh không có chữ: nằm ngoài phạm vi MVP,
#   và cả hai model đều không thể dự đoán chúng).
# - **11 lớp** (bỏ `ignore` — header/footer/số trang không dùng cho downstream). Block có GT `ignore`
#   bị loại; nếu model dự đoán `ignore` cho block thuộc 11 lớp thì tính là **sai**.
# - Nhãn block = nhãn đa số của các word (cả hai model đều phân loại từng word).
#
# **Hai model được train theo cùng protocol** (`configs/train_protocol.json`): cùng dữ liệu, cùng cách chia
# đoạn 512 token, AdamW 3e-5, cosine, batch 16, tối đa 20 epoch, early stopping 5, fp16, không augmentation.
# Khác biệt duy nhất: **B2 nhìn thêm ảnh trang**.

# %%
import json
import sys
import warnings
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import binomtest
from sklearn.metrics import (balanced_accuracy_score, cohen_kappa_score, confusion_matrix, matthews_corrcoef,
                             precision_recall_fscore_support)

ROOT = Path.cwd()
while not (ROOT / "research/layoutnet").exists():
    ROOT = ROOT.parent
sys.path.insert(0, str(ROOT / "research/layoutnet"))

from pglayoutnet import CLASS_NAMES  # noqa: E402
from pglayoutnet.evaluation import page_group, page_units, predict_from_words, read_jsonl  # noqa: E402

RUNS = ROOT / "research/layoutnet/outputs/kaggle_runs"
MODELS = {
    "B1 LiLT": {"dir": RUNS / "v1_pg-b1-lilt", "prefix": "b1", "sub": "b1_lilt"},
    "B2 LayoutLMv3": {"dir": RUNS / "v2_pg-b2-layoutlmv3", "prefix": "b2", "sub": "b2_layoutlmv3"},
}
IGNORE = CLASS_NAMES.index("ignore")
LABELS = [i for i in range(len(CLASS_NAMES)) if i != IGNORE]           # 11 scored classes
NAMES = [CLASS_NAMES[i] for i in LABELS]
warnings.filterwarnings("ignore", category=UserWarning, module="sklearn")  # "y_pred contains classes not in y_true" (predicted `ignore`)
pd.set_option("display.precision", 4)
plt.rcParams.update({"figure.dpi": 110, "axes.grid": True, "grid.alpha": 0.3})
COLORS = {"B1 LiLT": "tab:orange", "B2 LayoutLMv3": "tab:blue"}

records = read_jsonl(ROOT / "research/layoutnet/outputs/data_v1/test.jsonl.gz")
print(f"test: {len(records)} trang, {len({r['paper'] for r in records})} bài")

# %% [markdown]
# ## 1. Dữ liệu đánh giá: mỗi dòng là một block chữ (GT thuộc 11 lớp)

# %%
rows = []
for name, m in MODELS.items():
    preds = {p["id"]: p for p in read_jsonl(m["dir"] / f"{m['prefix']}_test_predictions.jsonl.gz")}
    for r in records:
        p = preds[r["id"]]
        wp, wc = np.asarray(p["pred"]), np.asarray(p["conf"])
        units = page_units(r)
        up = predict_from_words(units, wp)
        for k, (u, pr) in enumerate(zip(units, up)):
            if u["kind"] != "text" or u["gt"] == IGNORE:
                continue
            rows.append({"model": name, "page_id": r["id"], "paper": r["paper"], "page": r["page"],
                         "group": page_group(r["page_size"]), "unit": k, "gt": u["gt"], "pred": int(pr),
                         "n_words": len(u["word_ids"]), "conf": float(wc[u["word_ids"]].mean())})
df = pd.DataFrame(rows)
df["correct"] = df["gt"] == df["pred"]
wide = df.pivot_table(index=["page_id", "unit"], columns="model", values="correct", aggfunc="first")
print(df.groupby("model").size().rename("số block").to_frame())
print("\nPhân bố GT (block):")
print(df[df.model == "B2 LayoutLMv3"]["gt"].map(lambda i: CLASS_NAMES[i]).value_counts().to_frame("số block").T)

# %% [markdown]
# ## 2. Bảng chỉ số tổng hợp
# Nhiều góc nhìn khác nhau, mỗi chỉ số trả lời một câu hỏi riêng:
#
# | Chỉ số | Ý nghĩa |
# |---|---|
# | Accuracy | Tỉ lệ block đúng — bị chi phối bởi lớp đông (`body_text`, `figure`, `equation`) |
# | Balanced accuracy | Trung bình recall của 11 lớp — mọi lớp nặng như nhau |
# | Macro P / R / F1 | Trung bình không trọng số theo lớp — nhạy với lớp hiếm |
# | Weighted F1 | Trung bình F1 theo số block của từng lớp |
# | Cohen's κ | Mức đồng thuận với GT sau khi trừ phần "đúng do may mắn" |
# | MCC | Tương quan giữa dự đoán và GT, ổn định khi lớp mất cân bằng |
# | Số block sai | Khối lượng công việc sửa tay thực tế |
# | Trang / bài đúng hoàn toàn | Điều Format Engine cần: một block sai là đủ gây báo lỗi oan |

# %%
def summarise(d):
    y, p = d["gt"].values, d["pred"].values
    P, R, F, S = precision_recall_fscore_support(y, p, labels=LABELS, zero_division=0)
    Pm, Rm, Fm, _ = precision_recall_fscore_support(y, p, labels=LABELS, average="macro", zero_division=0)
    _, _, Fw, _ = precision_recall_fscore_support(y, p, labels=LABELS, average="weighted", zero_division=0)
    page_ok = d.groupby("page_id")["correct"].all()
    paper_ok = d.groupby("paper")["correct"].all()
    grp = d.groupby("page_id")["group"].first()
    return {
        "Accuracy": (y == p).mean(),
        "Balanced accuracy": balanced_accuracy_score(y, p),
        "Macro precision": Pm, "Macro recall": Rm, "Macro F1": Fm,
        "Weighted F1": Fw,
        "Min F1 (lớp yếu nhất)": F.min(),
        "Cohen's kappa": cohen_kappa_score(y, p),
        "MCC": matthews_corrcoef(y, p),
        "Số block sai": int((y != p).sum()),
        "Trang đúng hoàn toàn": page_ok.mean(),
        "  — trang Letter": page_ok[grp[page_ok.index] == "letter"].mean(),
        "  — trang LNCS": page_ok[grp[page_ok.index] == "lncs"].mean(),
        "Bài đúng hoàn toàn": paper_ok.mean(),
        "Lỗi trung bình / bài": d.groupby("paper")["correct"].apply(lambda s: (~s).sum()).mean(),
    }


summary = pd.DataFrame({m: summarise(df[df.model == m]) for m in MODELS})
summary["Δ (B2 − B1)"] = summary["B2 LayoutLMv3"] - summary["B1 LiLT"]
summary

# %% [markdown]
# ## 3. Độ tin cậy của chênh lệch
#
# **(a) Bootstrap theo bài báo** — lấy mẫu lại 80 bài (có hoàn lại) 2.000 lần, tính chênh lệch chỉ số
# B2 − B1 trên cùng mẫu. Khoảng 95% chứa 0 → chênh lệch **không có ý nghĩa thống kê**.
#
# **(b) McNemar** — chỉ xét các block mà hai model **bất đồng** (một đúng, một sai): nếu hai model ngang
# nhau, số block "chỉ B1 đúng" và "chỉ B2 đúng" phải xấp xỉ bằng nhau.

# %%
rng = np.random.default_rng(42)
papers = df["paper"].unique()
by_paper = {m: {pp: g for pp, g in df[df.model == m].groupby("paper")} for m in MODELS}


def metric_set(d):
    y, p = d["gt"].values, d["pred"].values
    return np.array([(y == p).mean(),
                     precision_recall_fscore_support(y, p, labels=LABELS, average="macro", zero_division=0)[2],
                     balanced_accuracy_score(y, p), matthews_corrcoef(y, p),
                     d.groupby("page_id")["correct"].all().mean()])


boot = []
for _ in range(2000):
    sample = rng.choice(papers, len(papers), replace=True)
    vals = {m: metric_set(pd.concat([by_paper[m][pp] for pp in sample])) for m in MODELS}
    boot.append(vals["B2 LayoutLMv3"] - vals["B1 LiLT"])
boot = np.array(boot)
names = ["Accuracy", "Macro F1", "Balanced accuracy", "MCC", "Trang đúng hoàn toàn"]
ci = pd.DataFrame({"Δ trung bình (B2 − B1)": boot.mean(0), "CI 2.5%": np.percentile(boot, 2.5, 0),
                   "CI 97.5%": np.percentile(boot, 97.5, 0), "P(B2 > B1)": (boot > 0).mean(0)}, index=names)
ci["kết luận"] = np.where(ci["CI 2.5%"] > 0, "B2 tốt hơn", np.where(ci["CI 97.5%"] < 0, "B1 tốt hơn", "chưa phân biệt"))
ci

# %%
only_b1 = int((wide["B1 LiLT"] & ~wide["B2 LayoutLMv3"]).sum())
only_b2 = int((~wide["B1 LiLT"] & wide["B2 LayoutLMv3"]).sum())
both_ok = int((wide["B1 LiLT"] & wide["B2 LayoutLMv3"]).sum())
both_bad = int((~wide["B1 LiLT"] & ~wide["B2 LayoutLMv3"]).sum())
mcn = binomtest(only_b2, only_b1 + only_b2, 0.5)
pd.Series({"cả hai đúng": both_ok, "chỉ B1 đúng": only_b1, "chỉ B2 đúng": only_b2, "cả hai sai": both_bad,
           "McNemar p-value": round(mcn.pvalue, 6),
           "Oracle accuracy (đúng nếu ≥1 model đúng)": round(1 - both_bad / len(wide), 4)}, name="block").to_frame()

# %% [markdown]
# ## 4. Chỉ số theo từng lớp

# %%
per = []
for m in MODELS:
    d = df[df.model == m]
    P, R, F, S = precision_recall_fscore_support(d["gt"], d["pred"], labels=LABELS, zero_division=0)
    for n, p_, r_, f_, s_ in zip(NAMES, P, R, F, S):
        per.append({"lớp": n, "model": m, "precision": p_, "recall": r_, "F1": f_, "support": s_,
                    "số block sai": int(((d["gt"] == CLASS_NAMES.index(n)) & ~d["correct"]).sum())})
per = pd.DataFrame(per)
tab = per.pivot(index="lớp", columns="model", values=["precision", "recall", "F1", "số block sai"])
tab[("F1", "Δ (B2 − B1)")] = tab[("F1", "B2 LayoutLMv3")] - tab[("F1", "B1 LiLT")]
tab.insert(0, ("support", ""), per[per.model == "B2 LayoutLMv3"].set_index("lớp")["support"])
tab.sort_values(("F1", "Δ (B2 − B1)"))

# %%
fig, axes = plt.subplots(1, 3, figsize=(17, 4.5), sharey=True)
x = np.arange(len(NAMES))
for ax, metric in zip(axes, ("precision", "recall", "F1")):
    for k, m in enumerate(MODELS):
        v = per[per.model == m].set_index("lớp").loc[NAMES, metric]
        ax.bar(x + (k - 0.5) * 0.4, v, 0.4, label=m, color=COLORS[m])
    ax.set_xticks(x, NAMES, rotation=55, ha="right"); ax.set_title(metric); ax.set_ylim(0.85, 1.005)
axes[0].legend()
plt.suptitle("Precision / Recall / F1 theo lớp — tập test, block chữ, 11 lớp")
plt.tight_layout(); plt.show()

# %% [markdown]
# ## 5. Confusion matrix (chuẩn hoá theo hàng) và các cặp nhầm lẫn chính

# %%
labels_all = LABELS + [IGNORE]                     # predicted `ignore` shown as its own column
cols = NAMES + ["→ ignore"]
fig, axes = plt.subplots(1, 2, figsize=(18, 7.5))
cms = {}
for ax, m in zip(axes, MODELS):
    d = df[df.model == m]
    cm = confusion_matrix(d["gt"], d["pred"], labels=labels_all)[:len(LABELS)]
    cms[m] = cm
    norm = cm / np.maximum(cm.sum(1, keepdims=True), 1)
    ax.imshow(norm, cmap="Blues", vmin=0, vmax=1)
    ax.set_xticks(range(len(cols)), cols, rotation=60, ha="right", fontsize=8)
    ax.set_yticks(range(len(NAMES)), NAMES, fontsize=8)
    for i in range(norm.shape[0]):
        for j in range(norm.shape[1]):
            if cm[i, j] and i != j:
                ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=7, color="crimson")
            elif i == j:
                ax.text(j, i, f"{norm[i, j]:.3f}", ha="center", va="center", fontsize=6.5, color="white")
    ax.set_title(f"{m} (số đỏ = số block nhầm)"); ax.set_xlabel("dự đoán"); ax.set_ylabel("GT"); ax.grid(False)
plt.tight_layout(); plt.show()

conf_rows = []
for m in MODELS:
    cm = cms[m]
    for i, g in enumerate(NAMES):
        for j, p_ in enumerate(cols):
            if i != j and cm[i, j]:
                conf_rows.append({"GT": g, "dự đoán": p_, "model": m, "n": int(cm[i, j])})
conf = pd.DataFrame(conf_rows).pivot_table(index=["GT", "dự đoán"], columns="model", values="n", fill_value=0)
conf["tổng"] = conf.sum(axis=1)
conf.sort_values("tổng", ascending=False).head(12)

# %% [markdown]
# ## 6. Theo định dạng trang: Letter (bản tác giả ECCV/ECML) vs LNCS (bản Springer — định dạng mục tiêu)

# %%
grp_rows = []
for m in MODELS:
    for g in ("letter", "lncs"):
        d = df[(df.model == m) & (df.group == g)]
        y, p = d["gt"], d["pred"]
        grp_rows.append({"model": m, "trang": g, "số block": len(d), "accuracy": (y == p).mean(),
                         "macro F1": precision_recall_fscore_support(y, p, labels=LABELS, average="macro",
                                                                     zero_division=0)[2],
                         "MCC": matthews_corrcoef(y, p), "block sai / 1000": 1000 * (y != p).mean()})
pd.DataFrame(grp_rows).set_index(["trang", "model"])

# %% [markdown]
# ## 7. Lỗi theo bài: lỗi tập trung hay rải rác?

# %%
err_paper = df.groupby(["model", "paper"])["correct"].apply(lambda s: (~s).sum()).unstack(0)
fig, ax = plt.subplots(figsize=(10, 3.5))
bins = np.arange(0, err_paper.values.max() + 2)
for m in MODELS:
    ax.hist(err_paper[m], bins=bins, alpha=0.55, label=f"{m} (trung vị {err_paper[m].median():.0f})", color=COLORS[m])
ax.set_xlabel("số block sai trong một bài"); ax.set_ylabel("số bài"); ax.legend()
ax.set_title("Phân bố lỗi theo bài (80 bài test)")
plt.tight_layout(); plt.show()


def top_share(s, k=5):
    return s.sort_values(ascending=False).head(k).sum() / s.sum()


pd.DataFrame({m: {"bài không lỗi": int((err_paper[m] == 0).sum()), "trung vị lỗi/bài": err_paper[m].median(),
                  "tối đa": int(err_paper[m].max()), "5 bài tệ nhất chiếm % lỗi": top_share(err_paper[m]),
                  "tương quan lỗi/bài giữa 2 model": err_paper["B1 LiLT"].corr(err_paper["B2 LayoutLMv3"])}
              for m in MODELS}).T

# %% [markdown]
# ## 8. Độ tin cậy dự đoán (calibration)
# ECE (Expected Calibration Error): sai lệch trung bình giữa confidence và accuracy thực tế (càng nhỏ càng
# tốt). Kèm hiệu quả "gửi block confidence thấp cho người kiểm tra".

# %%
def ece(conf, correct, n_bins=15):
    edges = np.linspace(0, 1, n_bins + 1)
    e = 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            e += m.mean() * abs(correct[m].mean() - conf[m].mean())
    return e


cal = {}
fig, ax = plt.subplots(figsize=(7, 4))
for m in MODELS:
    d = df[df.model == m]
    c, ok = d["conf"].values, d["correct"].values
    low = c < 0.99
    cal[m] = {"ECE": ece(c, ok), "% block conf < 0.99": low.mean(),
              "% lỗi nằm trong nhóm conf < 0.99": (~ok & low).sum() / max((~ok).sum(), 1)}
    thr = np.linspace(0.5, 0.999, 60)
    ax.plot([(c >= t).mean() for t in thr], [ok[c >= t].mean() for t in thr], label=m, color=COLORS[m])
ax.set_xlabel("tỉ lệ block được giữ (coverage)"); ax.set_ylabel("accuracy trên block được giữ")
ax.set_title("Coverage – accuracy khi lọc theo confidence"); ax.legend()
plt.tight_layout(); plt.show()
pd.DataFrame(cal).T

# %% [markdown]
# ## 9. Huấn luyện và chi phí

# %%
cost = {}
fig, ax = plt.subplots(figsize=(9, 3.8))
for m, info in MODELS.items():
    met = json.loads((info["dir"] / f"{info['prefix']}_metrics.json").read_text())
    log = json.loads((info["dir"] / info["sub"] / "log_history.json").read_text())
    ev = [(x["epoch"], x["eval_macro_f1"], x["eval_loss"]) for x in log if "eval_macro_f1" in x]
    best = max(ev, key=lambda t: t[1])
    size = (info["dir"] / info["sub"] / "final/model.safetensors").stat().st_size / 2**20
    cost[m] = {"epoch đã chạy": int(met["epochs_done"]), "epoch tốt nhất": int(best[0]),
               "best val macro-F1 (token)": met["best_val_macro_f1"], "giờ train (2×T4)": met["train_hours"],
               "ms / trang (suy luận)": 1000 * met["test"]["seconds_per_page"], "kích thước model (MB)": size}
    ax.plot([e for e, _, _ in ev], [f for _, f, _ in ev], "o-", label=m, color=COLORS[m])
    ax.axvline(best[0], color=COLORS[m], ls=":", alpha=0.7)
ax.set_xlabel("epoch"); ax.set_ylabel("val macro-F1 (token)"); ax.set_title("Đường học trên tập val"); ax.legend()
plt.tight_layout(); plt.show()
pd.DataFrame(cost).T

# %% [markdown]
# ## 10. Nhận định
#
# ### 10.1 Kết luận tổng quát
#
# **B2 (có ảnh) tốt hơn B1 một cách có ý nghĩa thống kê về số lỗi, nhưng hai model ngang nhau ở các chỉ số
# trung bình theo lớp.**
#
# | Câu hỏi | Chỉ số | B1 LiLT | B2 LayoutLMv3 | Kết luận |
# |---|---|---|---|---|
# | Sai bao nhiêu block? | Số block sai | 320 | **244** | B2 ít hơn **24%**; McNemar p < 0,0001 (chỉ B2 đúng: 135 block, chỉ B1 đúng: 59) |
# | Đúng bao nhiêu block? | Accuracy / MCC / κ | 0,9767 / 0,9706 / 0,9705 | **0,9823 / 0,9776 / 0,9775** | B2 tốt hơn, khoảng tin cậy bootstrap không chứa 0 |
# | Mọi lớp quan trọng như nhau? | Macro-F1 / Balanced acc. | **0,9847 / 0,9855** | 0,9829 / 0,9829 | **Chưa phân biệt được** (CI chứa 0) — B1 nhỉnh hơn nhờ 1–2 lớp nhỏ |
# | Định dạng mục tiêu LNCS? | Block sai / 1.000 | 31,1 | **24,8** | B2 tốt hơn; trang LNCS đúng hoàn toàn 91,3% vs 89,1% |
# | Cả bài đúng? | Bài đúng hoàn toàn | **47,5%** (38/80) | 40,0% (32/80) | B1 nhỉnh hơn, nhưng chỉ chênh 6 bài trên 80 → độ tin cậy thấp |
# | Confidence có dùng được? | ECE / % lỗi bắt được khi duyệt block conf < 0,99 | 0,021 / 27% | **0,014 / 62%** | B2 hiệu chỉnh tốt hơn; B1 **quá tự tin** khi sai |
# | Chi phí | ms / trang | **43** | 91 | B1 nhanh gấp ~2 lần (không xử lý ảnh) |
#
# → Vì macro-F1 lệch theo vài lớp có rất ít mẫu (`abstract_block` chỉ 83 block), **accuracy, MCC và số block
# sai phản ánh chất lượng tổng thể đáng tin hơn**, và cả ba đều nghiêng về B2.
#
# ### 10.2 Ảnh trang giúp ở đâu (B2 > B1)
#
# | Lớp | ΔF1 (B2 − B1) | Lỗi giảm nhờ ảnh |
# |---|---|---|
# | `table` | **+1,75** | B1 gán nhầm chữ trong figure thành table **52** lần (B2: 15) → precision `table` 0,931 → 0,973 |
# | `equation` | +1,00 | `body_text → equation` 35 → 5, `equation → table` 16 → 1 |
# | `caption` | +0,70 | precision 0,976 → 0,990 |
# | `figure` (chữ trong hình vector) | +0,64 | số block sai 114 → 78 |
#
# Đây là các lớp cần **nhìn hình dạng**: đường kẻ bảng, công thức canh giữa, vùng hình vẽ. Text + vị trí
# không đủ để phân biệt chữ nằm trong biểu đồ với chữ nằm trong bảng.
#
# ### 10.3 Text + layout đủ tốt ở đâu (B1 ≥ B2)
#
# | Lớp | ΔF1 (B2 − B1) | Nguyên nhân |
# |---|---|---|
# | `abstract_block` | **−4,60** | B2 precision chỉ 0,911: gán nhầm block khác thành abstract (B1 precision 0,988) |
# | `references_block` | −1,07 | B2 nhầm 11 mục tham khảo thành `body_text` (B1: 3) |
# | `keywords_block` | −0,74 | 1 block |
#
# Các lớp này được nhận ra chủ yếu nhờ **nội dung chữ và vị trí trong trang** ("Abstract.", "Keywords:",
# "[12] A. Author…"). Có thể ảnh trang 224×224 làm nhiễu tín hiệu này ở B2.
#
# ### 10.4 Lỗi chung — không model nào giải quyết được
#
# - **185 block cả hai cùng sai** (57,8% lỗi của B1, 75,8% lỗi của B2). Lỗi theo bài tương quan 0,78:
#   bài khó với model này cũng khó với model kia.
# - Nhóm lớn nhất: **`equation → body_text`** (58 / 62 block) và **`section_heading → body_text`** (22 / 19).
#   Thêm ảnh (B2) **không** cải thiện hai nhóm này → thông tin còn thiếu là **font** (font toán học, in đậm),
#   không phải hình ảnh.
# - **Oracle** (đúng nếu ít nhất một model đúng) đạt accuracy 0,9865 so với 0,9823 của B2 → kết hợp điểm
#   mạnh của hai hướng còn dư địa, nhưng phần lỗi chung cần thông tin mới.
#
# ### 10.5 Hệ quả cho PGLayoutNet
#
# 1. **Xây trên B2** (giữ ảnh): ảnh giúp có ý nghĩa ở `table`, `equation`, `figure`, `caption` và trên trang LNCS;
#    confidence của B2 cũng đáng tin hơn cho Evidence Gate.
# 2. **Style Embedding** (font toán, in đậm, cỡ chữ) nhắm vào nhóm lỗi chung lớn nhất (`equation → body`,
#    `heading → body`) — nơi cả text, layout lẫn ảnh đều chưa đủ.
# 3. **Graphic-Context Embedding** củng cố ranh giới figure / table / equation mà ảnh 224×224 chỉ thấy mờ.
# 4. **Cần theo dõi `abstract_block` và `references_block`** — điểm yếu riêng của B2. Focal loss và tín hiệu
#    font/vị trí được kỳ vọng giúp; nếu không, đây là chỗ cần cải tiến tiếp.
# 5. **Chỉ số báo cáo chính:** số block sai, accuracy, MCC (có ý nghĩa thống kê) + macro-F1, trang LNCS đúng
#    hoàn toàn, F1 các lớp cấu trúc. Mọi so sánh với PGLayoutNet nên kèm bootstrap CI và McNemar như ở mục 3.
#
# **Giới hạn:** tập test 80 bài; các lớp hiếm (`title`, `keywords_block`, `abstract_block`: 68–83 block) có
# phương sai lớn — chênh lệch 1–2 block làm F1 thay đổi 1–3 điểm.
