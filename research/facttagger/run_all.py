#!/usr/bin/env python
"""One command for Kaggle: prepare -> train NER (GPU0) || train RE (GPU1) -> evaluate (test once) -> zip.

    python run_all.py --config configs/kaggle.yaml
    python run_all.py --config configs/kaggle.yaml --steps eval,package       # resume later steps
    python run_all.py --config configs/kaggle.yaml --set max_papers=20 ner.epochs=1 re.epochs=1   # smoke test
"""
import argparse
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)


def run(cmd, env, log_path):
    mod = cmd[2] if len(cmd) > 2 and cmd[1] == "-m" else cmd[1]
    print(f"$ {mod}  (log: {log_path})", flush=True)
    with open(log_path, "a", encoding="utf-8") as f:
        return subprocess.Popen(cmd, env=env, stdout=f, stderr=subprocess.STDOUT, cwd=ROOT)


def tail(path, n=3):
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            return "".join(f.readlines()[-n:]).rstrip()
    except FileNotFoundError:
        return ""


def wait_all(procs, logs, every=300):
    last = 0
    reported = set()
    while any(p.poll() is None for p in procs):
        time.sleep(10)
        for k, (p, lp) in enumerate(zip(procs, logs)):
            if p.poll() not in (None, 0) and k not in reported:      # tell the user at once, keep the other running
                reported.add(k)
                print(f"!!! {os.path.basename(lp)} FAILED (code {p.returncode}) – the other process keeps running "
                      f"and saves its model; afterwards re-run with steps 'train,...' to retrain only the failed "
                      f"model.\n{tail(lp, 25)}", flush=True)
        if time.time() - last > every:
            last = time.time()
            for lp in logs:
                print(f"--- {os.path.basename(lp)}\n{tail(lp)}", flush=True)
    failed = [(p, lp) for p, lp in zip(procs, logs) if p.returncode != 0]
    for p, lp in failed:
        print(f"!!! process failed ({p.returncode}); last lines of {lp}:\n{tail(lp, 40)}", flush=True)
    if failed:
        raise SystemExit(failed[0][0].returncode)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=os.path.join(ROOT, "configs", "kaggle.yaml"))
    ap.add_argument("--steps", default="prepare,train,eval,report,package")
    ap.add_argument("--set", nargs="*", default=[])
    args = ap.parse_args()
    from pg_m2.config import load_config, save_config
    cfg = load_config(args.config, args.set)
    wd = cfg["paths"]["work_dir"]
    os.makedirs(wd, exist_ok=True)
    save_config(cfg, os.path.join(wd, "config_used.json"))
    steps = args.steps.split(",")
    t_start = time.time()
    deadline = float(os.environ.get("PG_DEADLINE", t_start + cfg["time_budget_hours"] * 3600))
    env = dict(os.environ, PYTHONPATH=ROOT + os.pathsep + os.environ.get("PYTHONPATH", ""),
               TOKENIZERS_PARALLELISM="false", HF_HUB_DISABLE_PROGRESS_BARS="1",
               TRANSFORMERS_VERBOSITY="error", TRANSFORMERS_NO_ADVISORY_WARNINGS="1")
    common = ["--config", args.config] + (["--set"] + args.set if args.set else [])
    os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
    import torch
    n_gpu = torch.cuda.device_count()
    print(f"GPUs: {n_gpu} {[torch.cuda.get_device_name(i) for i in range(n_gpu)]}", flush=True)

    if "prepare" in steps:
        from pg_m2.io_data import prepare_cache
        prepare_cache(cfg)

    if "train" in steps:
        for bm in {cfg["base_model"], cfg["ner"].get("base_model") or cfg["base_model"],
                   cfg["re"].get("base_model") or cfg["base_model"]}:
            if not os.path.isdir(bm):      # download once, before two processes start
                from huggingface_hub import snapshot_download
                snapshot_download(bm, allow_patterns=["*.json", "*.txt", "*.bin", "*.safetensors"])
        eval_res = 0.12 * (deadline - time.time())          # keep time for test evaluation + zip
        train_deadline = deadline - eval_res
        ln, lr = os.path.join(wd, "train_ner.out"), os.path.join(wd, "train_re.out")
        od = cfg["paths"]["output_dir"]
        need = [t for t in ("ner", "re") if cfg.get("force_retrain")
                or not os.path.exists(os.path.join(od, t, "model.safetensors"))]
        for t in ("ner", "re"):
            if t not in need:
                print(f"[train] {t}: model already in {od}/{t} -> skipped (set force_retrain=true to retrain)",
                      flush=True)
        if not need:
            pass
        elif len(need) == 1:
            dev = "cuda:0" if n_gpu else "cpu"
            t = need[0]
            lg = ln if t == "ner" else lr
            p = run([sys.executable, "-m", f"pg_m2.train_{t}", "--device", dev] + common,
                    dict(env, PG_DEADLINE=str(train_deadline)), lg)
            wait_all([p], [lg])
        elif n_gpu >= 2:
            e0 = dict(env, PG_DEADLINE=str(train_deadline), CUDA_VISIBLE_DEVICES="0")
            e1 = dict(env, PG_DEADLINE=str(train_deadline), CUDA_VISIBLE_DEVICES="1")
            p1 = run([sys.executable, "-m", "pg_m2.train_ner", "--device", "cuda:0"] + common, e0, ln)
            p2 = run([sys.executable, "-m", "pg_m2.train_re", "--device", "cuda:0"] + common, e1, lr)
            wait_all([p1, p2], [ln, lr])
        else:
            dev = "cuda:0" if n_gpu == 1 else "cpu"
            share = 0.45
            mid = time.time() + share * (train_deadline - time.time())
            p = run([sys.executable, "-m", "pg_m2.train_ner", "--device", dev] + common,
                    dict(env, PG_DEADLINE=str(mid)), ln)
            wait_all([p], [ln])
            p = run([sys.executable, "-m", "pg_m2.train_re", "--device", dev] + common,
                    dict(env, PG_DEADLINE=str(train_deadline)), lr)
            wait_all([p], [lr])

    if "eval" in steps:
        le = os.path.join(wd, "evaluate.out")
        dev = "cuda:0" if n_gpu else "cpu"
        p = run([sys.executable, "-m", "pg_m2.evaluate_all", "--device", dev] + common, env, le)
        wait_all([p], [le], every=120)
        md = os.path.join(cfg["paths"]["output_dir"], "metrics", "METRICS.md")
        if os.path.exists(md):
            print(open(md, encoding="utf-8").read(), flush=True)

    if "report" in steps:
        lp = os.path.join(wd, "report.out")
        p = run([sys.executable, "-m", "pg_m2.report"] + common, env, lp)
        wait_all([p], [lp])
        print(tail(lp, 3), flush=True)

    if "package" in steps:
        lp = os.path.join(wd, "package.out")
        p = run([sys.executable, "-m", "pg_m2.package"] + common, env, lp)
        wait_all([p], [lp])
        print(tail(lp, 5), flush=True)
    print(f"total {(time.time() - t_start) / 3600:.2f} h", flush=True)


if __name__ == "__main__":
    main()
