# Phase 2: fine-tune the installed TTG cell ranker (ttg-ce-cellsv2-10ep) on LaTeX-supervised pairs (TTG_latex_v1).
# Inputs: dataset quchotriu/ttg-linking-v1 (code + TTG data), dataset quchotriu/ttg-latex-v1 (TTG_latex_v1),
#         kernel output quchotriu/ttg-ce-cellsv2-10ep (the model to start from).
# Train = TTG_balanced_v2/train.jsonl (replay, sampled) + TTG_latex_v1/train.jsonl (positives x3).
# The epoch is chosen on TTG_latex_v1/select.jsonl (val links, Claude-checked). Test papers are never in any file.
import glob, json, os, random, shutil, subprocess, sys

src = os.path.dirname(glob.glob("/kaggle/input/**/train_ce2.py", recursive=True)[0])
lat = os.path.dirname(glob.glob("/kaggle/input/**/cells_latex.jsonl", recursive=True)[0])
init = os.path.dirname(glob.glob("/kaggle/input/**/ce_cellsv2_10ep/model/config.json", recursive=True)[0])
print("code", src, "| latex data", lat, "| init model", init, flush=True)
work = "/kaggle/working/ttg"
shutil.copytree(src, work, dirs_exist_ok=True)
shutil.copytree(lat, os.path.join(work, "TTG_latex_v1"), dirs_exist_ok=True)
# the LaTeX cells join the cell file the trainer reads (pid "latex:<pid>", no clash with the PDF-built cells)
with open(os.path.join(work, "TTG_v1", "cells_v2.jsonl"), "a", encoding="utf-8") as fo, \
        open(os.path.join(work, "TTG_latex_v1", "cells_latex.jsonl"), encoding="utf-8") as fi:
    shutil.copyfileobj(fi, fo)
rng = random.Random(2026)
old = [json.loads(l) for l in open(os.path.join(work, "TTG_balanced_v2", "train.jsonl"), encoding="utf-8")]
new = [json.loads(l) for l in open(os.path.join(work, "TTG_latex_v1", "train.jsonl"), encoding="utf-8")]
REPLAY = int(os.environ.get("REPLAY", "4000"))
mix = rng.sample(old, min(REPLAY, len(old)))
for m in new:
    mix += [m] * (3 if m["label"] != "NONE" else 1)
rng.shuffle(mix)
with open(os.path.join(work, "mix.jsonl"), "w", encoding="utf-8") as fo:
    for m in mix:
        fo.write(json.dumps(m, ensure_ascii=False) + "\n")
print({"replay": REPLAY, "latex_train": len(new), "mix": len(mix)}, flush=True)
os.environ["TTG_DS"] = work
os.environ["TTG_CELLS"] = "cells_v2.jsonl"
os.chdir(work)
print(subprocess.run(["nvidia-smi"], capture_output=True, text=True).stdout)
out = "/kaggle/working/ce_latex_v3"
r = subprocess.run([sys.executable, "train_ce2.py", "--model", init, "--epochs", "3", "--lr", "1e-5",
                    "--max_len", "224", "--out", out, "--train_file", "mix.jsonl", "--use_weight", "--hard_xtable",
                    "--select_file", "TTG_latex_v1/select.jsonl"])
for d in glob.glob(out + "/ckpt_ep*"):
    shutil.rmtree(d)
shutil.rmtree(work, ignore_errors=True)
sys.exit(r.returncode)
