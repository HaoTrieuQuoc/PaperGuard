"""Machine-proposed claim frames for human review (Level 2-3). Proposals only: NOT ground truth.

  python make_claim_review.py <testset_dir> <ir_dir> <pdf_dir> [--min-values 2] [--out claim_review.jsonl]

For every Test_Matcher v2 paper, every body sentence with >= --min-values result numbers gets one line: the frame the
current pipeline builds (claim type, observations, context with status + source, aligned cells), with
review_status = "pending" and the paper's dev / heldout split (the same split as header_roles.jsonl).

The reviewer copies a line to context_annotations.jsonl after correcting it (CLAIMFRAME_GUIDELINE.md), setting
"review_status": "approved" (prediction right) or "corrected". Only such lines are ground truth. Held-out lines are
reviewed but never looked at while changing rules.
"""
import argparse
import contextlib
import io
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2] / "platform" / "backend" / "src"))
import paperguard.consistency as C                                   # noqa: E402
from paperguard.consistency import claim_frames as CF, schema as S   # noqa: E402
from make_header_roles import split_of                               # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("testset")
    ap.add_argument("ir_dir")
    ap.add_argument("pdf_dir")
    ap.add_argument("--min-values", type=int, default=2)
    ap.add_argument("--out", default=str(HERE / "claim_review.jsonl"))
    a = ap.parse_args()
    pids = sorted({json.loads(l)["paper_id"] for l in open(Path(a.testset) / "gt.jsonl", encoding="utf-8")})
    keep = {}
    orig = CF.frame_claims

    def spy(*x, **k):
        r = orig(*x, **k)
        keep["frames"] = r[0]
        return r
    CF.frame_claims = spy
    n = 0
    with open(a.out, "w", encoding="utf-8") as out:
        for pid in pids:
            ir = json.load(open(Path(a.ir_dir) / f"{pid}.json", encoding="utf-8"))
            with contextlib.redirect_stdout(io.StringIO()):
                C.check_paper(ir, pdf_path=str(Path(a.pdf_dir) / f"{pid}.pdf"), source="rules", use_linker=False)
            for f in keep.get("frames", []):
                if len(f.observations) < a.min_values:
                    continue
                d = S.to_dict(f)
                d["document_id"] = pid
                d["proposed_alignments"] = [S.to_dict(x) for x in getattr(f, "_alignments", [])]
                d["split"] = split_of(pid)
                d["review_status"] = "pending"
                d["review_note"] = None
                out.write(json.dumps(d, ensure_ascii=False) + "\n")
                n += 1
            print(pid, n, file=sys.stderr)
    print(f"{n} proposed frames from {len(pids)} papers -> {a.out}")


if __name__ == "__main__":
    main()
