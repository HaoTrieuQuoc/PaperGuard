"""Consistency with FactTagger on existing jobs (no re-upload): words -> FactTagger(model_dir) -> check_paper.
Usage: python bench_facttagger.py <model_dir> <out_dir> <job_id> [<job_id> ...]   (one model per process)
Writes <out_dir>/<job_id>.json (the consistency report). Resumable."""
import contextlib
import io
import json
import shutil
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[3] / "platform" / "backend"
sys.path.insert(0, str(BACKEND / "src"))
from paperguard.config import load_settings  # noqa: E402
from paperguard.pipeline import run_consistency  # noqa: E402

model_dir, out = sys.argv[1], Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
cfg = dict(load_settings().get("consistency") or {})
cfg["facttagger"] = dict(cfg.get("facttagger") or {}, enabled=True, background=False, model_dir=str(Path(model_dir).resolve()))
cfg["source"] = "auto"
for jid in sys.argv[3:]:
    dst = out / f"{jid}.json"
    if dst.exists():
        continue
    jd = BACKEND / "data" / "jobs" / jid
    r = json.load(open(jd / "result.json", encoding="utf-8"))
    if (r.get("format") or {}).get("rejected"):
        rep = {"rejected": True, "findings": []}
    else:
        work = out / "_work" / jid
        shutil.rmtree(work, ignore_errors=True)
        with contextlib.redirect_stdout(io.StringIO()):
            rep = run_consistency(r["paper"], jd / "input.pdf", None, work, cfg, use_facttagger=True)
    dst.write_text(json.dumps(rep, ensure_ascii=False), encoding="utf-8")
    print(jid, (rep.get("summary") or {}).get("n_contradiction"), rep.get("source"), rep.get("error"), flush=True)
