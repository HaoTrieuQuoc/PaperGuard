"""Run a benchmark script with the pipeline switches set (ablation without editing code).

  python run_ablation.py <semantics 0|1> <candidate_fixes 0|1> [frames=E,O,P] [set=mod.FLAG=0|1 ...] <script.py> [args]

  frames=E,O,P        claim_frames.ENABLED / ORDERED / PREV_CONTEXT (default frames=0,0,0 = Phase 2b pipeline)
  set=mod.FLAG=v      any other switch of paperguard.consistency.<mod>, e.g.
                      set=claim_frames.VARIANTS=0 set=crosstext.ENABLED=0 set=table_semantics.REFINE=0
                      set=table_semantics.IDENTITY=0 set=document.SEG_FIX=0
  Switches not named keep their code default.

e.g.  python run_ablation.py 1 0 frames=1,1,1 eval_testset.py ../datasets/Test_Matcher_v2 <ir> <pdf> --out r.json
"""
import importlib
import runpy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "platform" / "backend" / "src"))
from paperguard.consistency import anchor, claim_frames  # noqa: E402

anchor.SEMANTICS = sys.argv[1] == "1"
anchor.CANDIDATE_FIXES = sys.argv[2] == "1"
rest = sys.argv[3:]
e = o = p = "0"
sets = []
while rest and (rest[0].startswith("frames=") or rest[0].startswith("set=")):
    a = rest.pop(0)
    if a.startswith("frames="):
        e, o, p = a.split("=", 1)[1].split(",")
    else:
        mod, val = a[4:].rsplit("=", 1)
        mname, flag = mod.rsplit(".", 1)
        m = importlib.import_module(f"paperguard.consistency.{mname}")
        setattr(m, flag, val == "1")
        sets.append(f"{mod}={val}")
claim_frames.ENABLED, claim_frames.ORDERED, claim_frames.PREV_CONTEXT = e == "1", o == "1", p == "1"
script = rest[0]
sys.argv = [script] + rest[1:]
sys.path.insert(0, str(Path(script).resolve().parent))
print(f"[ablation] SEMANTICS={anchor.SEMANTICS} CANDIDATE_FIXES={anchor.CANDIDATE_FIXES} "
      f"FRAMES={claim_frames.ENABLED} ORDERED={claim_frames.ORDERED} PREV={claim_frames.PREV_CONTEXT} {' '.join(sets)}",
      file=sys.stderr)
runpy.run_path(script, run_name="__main__")
