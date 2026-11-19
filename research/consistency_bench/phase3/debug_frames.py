"""Show the claim frame built for a Test_Matcher v2 case sentence and what its alignment found.

  python debug_frames.py <ir_dir> <pdf_dir> TM2-045 [TM2-049 ...]
"""
import contextlib
import io
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parents[2] / "platform" / "backend" / "src"))
import eval_testset as E                                  # noqa: E402
from paperguard.consistency import claim_frames as CF     # noqa: E402

ir_dir, pdf_dir = sys.argv[1:3]
cases = {json.loads(l)["id"]: json.loads(l) for l in open(HERE.parent.parent / "datasets" / "Test_Matcher_v2" / "gt.jsonl",
                                                           encoding="utf-8")}
orig = CF.frame_claims
KEEP = {}


def spy(*a, **k):
    r = orig(*a, **k)
    KEEP["r"] = r
    return r


CF.frame_claims = spy
for cid in sys.argv[3:]:
    c = cases[cid]
    with contextlib.redirect_stdout(io.StringIO()):
        rep = E.run(c, ir_dir, pdf_dir)
    frames, ft, _, sk = KEEP["r"]
    key = c["text"]["sentence"][:50]
    print(f"== {cid} {c['bucket']} result={E.score_case(c, rep)}")
    for f in frames:
        if key in f.text or (c.get("other_text") and c["other_text"]["sentence"][:50] in f.text):
            print("  ", f.claim_type, f.comparison, {k: (v.value, v.status, v.candidates[:3]) for k, v in f.context.items()})
            for o in f.observations:
                print("     ", o.text, {k: v.value for k, v in o.context.items()}, o.mapping_source)
            print("     aligned:", [(a.source_observation_id.split(":")[-1], a.target_evidence_id, a.matching_method)
                                    for a in getattr(f, "_alignments", [])])
    print("   pinned:", [(t["value_text"], t["_verdict"]) for t in ft if t["evidence"][:50] in (key,)
                         or key in t["evidence"]])
