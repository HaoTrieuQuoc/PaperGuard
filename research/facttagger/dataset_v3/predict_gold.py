"""Run one FactTagger model (PaperGuard engine, fp16 GPU) on the gold papers' word tables.
Usage: python predict_gold.py <model_dir> <v3_root> <out_dir>"""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "platform" / "backend" / "src"))
from paperguard.consistency.facttagger_engine import FactTaggerEngine  # noqa: E402

model_dir, root, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
gold = (Path(__file__).parent / "gold_papers.txt").read_text().split()
eng = FactTaggerEngine(model_dir, "auto", True)
for pid in gold:
    csv_p = root / "gold" / "ner" / pid / f"{pid}_ner.csv"
    t = time.time()
    eng.predict(str(csv_p), str(out / pid), pid)
    print(pid, f"{time.time() - t:.1f}s", flush=True)
