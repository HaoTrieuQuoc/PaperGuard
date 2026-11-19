"""Check the human annotations and report what can be evaluated. Run before any accuracy number is reported.

  python validate_annotations.py [--pilot-dir .]

Checks
  header_review.csv          review_status in {pending, approved, corrected, skip}; corrected lines have a human_role
                             from schema.COLUMN_ROLES; split matches header_roles.jsonl (document-level split)
  context_annotations.jsonl  every line parses as schema.ClaimFrame and validates (status/source rules); has
                             review_status approved|corrected; split equals the paper's split; observation spans
                             point at their text; provenance.evidence is "none" or "<table_id>:rRcC";
                             provenance.verdict in schema.VERDICTS when present
Reports per split how many reviewed items exist and which evaluations are BLOCKED (no reviewed held-out data).
Exit code 1 when an annotation is invalid.
"""
import argparse
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2] / "platform" / "backend" / "src"))
from paperguard.consistency import schema as S     # noqa: E402
from make_header_roles import split_of              # noqa: E402

STATUSES = {"pending", "approved", "corrected", "skip"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pilot-dir", default=str(HERE))
    a = ap.parse_args()
    d = Path(a.pilot_dir)
    errors, report = [], {}

    # ---- header roles
    hr = d / "header_review.csv"
    counts = Counter()
    if hr.exists():
        with open(hr, encoding="utf-8-sig") as f:
            for i, row in enumerate(csv.DictReader(f), start=2):
                st = (row.get("review_status") or "").strip()
                if st not in STATUSES:
                    errors.append(f"header_review.csv:{i}: review_status {st!r}")
                if st == "corrected" and (row.get("human_role") or "").strip() not in S.COLUMN_ROLES:
                    errors.append(f"header_review.csv:{i}: corrected without a valid human_role")
                if row.get("split") and row["split"] != split_of(row["paper_id"]):
                    errors.append(f"header_review.csv:{i}: split {row['split']} != {split_of(row['paper_id'])}")
                counts[(split_of(row["paper_id"]), st)] += 1
    report["header_roles"] = {f"{sp}/{st}": k for (sp, st), k in sorted(counts.items())}

    # ---- claim frames
    ca = d / "context_annotations.jsonl"
    ccount = Counter()
    if ca.exists():
        for i, line in enumerate(open(ca, encoding="utf-8"), start=1):
            if not line.strip():
                continue
            try:
                raw = json.loads(line)
            except json.JSONDecodeError as e:
                errors.append(f"context_annotations.jsonl:{i}: not JSON ({e})")
                continue
            st = raw.get("review_status")
            if st not in ("approved", "corrected"):
                errors.append(f"context_annotations.jsonl:{i}: review_status must be approved/corrected (got {st!r})")
            sp = split_of(raw.get("document_id", ""))
            if raw.get("split") and raw["split"] != sp:
                errors.append(f"context_annotations.jsonl:{i}: split {raw['split']} != {sp}")
            body = {k: v for k, v in raw.items() if k not in ("review_status", "review_note", "split", "_comment",
                                                               "proposed_alignments")}
            body.setdefault("_type", "ClaimFrame")
            try:
                fr = S.from_dict(body)
            except Exception as e:                                  # noqa: BLE001
                errors.append(f"context_annotations.jsonl:{i}: not a ClaimFrame ({type(e).__name__}: {e})")
                continue
            errors += [f"context_annotations.jsonl:{i}: {e}" for e in fr.validate()]
            for o in fr.observations:
                span = o.provenance.get("span")
                if span and fr.text[span[0]:span[1]] != o.text:
                    errors.append(f"context_annotations.jsonl:{i}: {o.observation_id} span does not hold {o.text!r}")
                ev = o.provenance.get("evidence")
                if ev and ev != "none" and not re.fullmatch(r"[\w-]+:r\d+c\d+", ev):
                    errors.append(f"context_annotations.jsonl:{i}: {o.observation_id} evidence {ev!r}")
                vd = o.provenance.get("verdict")
                if vd and vd not in S.VERDICTS:
                    errors.append(f"context_annotations.jsonl:{i}: {o.observation_id} verdict {vd!r}")
            ccount[(sp, st)] += 1
    report["claim_frames"] = {f"{sp}/{st}": k for (sp, st), k in sorted(ccount.items())}

    reviewed_heldout_h = sum(k for (sp, st), k in counts.items() if sp == "heldout" and st in ("approved", "corrected"))
    reviewed_heldout_c = sum(k for (sp, st), k in ccount.items() if sp == "heldout" and st in ("approved", "corrected"))
    report["blocked"] = {
        "header_role_accuracy": reviewed_heldout_h == 0,
        "claim_type / observation / identity / evidence accuracy (F)": reviewed_heldout_c == 0}
    print(json.dumps(report, indent=1, ensure_ascii=False))
    if errors:
        print(f"\n{len(errors)} INVALID annotation(s):")
        for e in errors[:50]:
            print("  " + e)
        sys.exit(1)
    print("\nall annotations valid")


if __name__ == "__main__":
    main()
