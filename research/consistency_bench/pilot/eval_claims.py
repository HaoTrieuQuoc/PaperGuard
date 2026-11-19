"""Benchmark F: claim frames against HUMAN-REVIEWED context_annotations.jsonl (held-out split by default).

  python eval_claims.py [--split heldout|dev] [--pred claim_review.jsonl]

The prediction for a reviewed sentence is the line of claim_review.jsonl (make_claim_review.py, current code) with the
same document_id + text. Metrics (only on lines with review_status approved / corrected):
  claim-type accuracy; observation P / R / F1 (values as printed); exact experiment identity (model, variant,
  evaluation dataset, metric, split: value + status per observation); evidence cell accuracy
  (provenance.evidence vs the proposed alignment); unresolved rate; ambiguity rate.
With no reviewed line the script prints BLOCKED and exits 0: no number is reported.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIELDS = ("model", "model_variant", "evaluation_dataset", "metric", "split")


def ctx(frame, obs):
    c = dict(frame.get("context") or {})
    c.update(obs.get("context") or {})
    return {f: ((c.get(f) or {}).get("value"), (c.get(f) or {}).get("status", "not_reported")) for f in FIELDS}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="heldout", choices=["heldout", "dev"])
    ap.add_argument("--gold", default=str(HERE / "context_annotations.jsonl"))
    ap.add_argument("--pred", default=str(HERE / "claim_review.jsonl"))
    a = ap.parse_args()
    sys.path.insert(0, str(HERE))
    from make_header_roles import split_of
    gold = [json.loads(l) for l in open(a.gold, encoding="utf-8") if l.strip()] if Path(a.gold).exists() else []
    gold = [g for g in gold if g.get("review_status") in ("approved", "corrected")
            and split_of(g["document_id"]) == a.split]
    if not gold:
        print(f"BLOCKED: no human-reviewed claim frames for split={a.split}; no accuracy is reported.")
        return
    pred = {(p["document_id"], p["text"]): p for p in (json.loads(l) for l in open(a.pred, encoding="utf-8"))}
    n = ok_type = tp = n_pred = n_gold = id_ok = id_n = ev_ok = ev_n = unres = amb = 0
    for g in gold:
        p = pred.get((g["document_id"], g["text"]))
        n += 1
        if p is None:
            n_gold += len(g["observations"])
            continue
        ok_type += p["claim_type"] == g["claim_type"]
        gv = [o["text"] for o in g["observations"]]
        pv = [o["text"] for o in p["observations"]]
        n_gold += len(gv)
        n_pred += len(pv)
        tp += len(set(gv) & set(pv))
        pal = {x["source_observation_id"].split(":")[-1]: x["target_evidence_id"] for x in p.get("proposed_alignments", [])}
        amb += len((p.get("comparison") or {}).get("ambiguous", []))
        for go in g["observations"]:
            po = next((o for o in p["observations"] if o["text"] == go["text"]), None)
            if po is None:
                continue
            id_n += 1
            id_ok += ctx(g, go) == ctx(p, po)
            unres += any(st == "unresolved" for _, st in ctx(p, po).values())
            ev = (go.get("provenance") or {}).get("evidence")
            if ev:
                ev_n += 1
                got = pal.get(po["observation_id"].split(":")[-1], "none")
                ev_ok += (got.split(":", 1)[-1] if got != "none" else "none") == (ev.split(":", 1)[-1] if ev != "none"
                                                                                  else "none")
    pr = tp / n_pred if n_pred else 0
    rc = tp / n_gold if n_gold else 0
    print(json.dumps({"split": a.split, "frames": n, "claim_type_accuracy": ok_type / n, "observation_precision": pr,
                      "observation_recall": rc, "observation_f1": 2 * pr * rc / (pr + rc) if pr + rc else 0,
                      "exact_identity_accuracy": id_ok / id_n if id_n else None,
                      "evidence_cell_accuracy": ev_ok / ev_n if ev_n else None,
                      "unresolved_rate": unres / id_n if id_n else None, "ambiguous_observations": amb}, indent=1))


if __name__ == "__main__":
    main()
