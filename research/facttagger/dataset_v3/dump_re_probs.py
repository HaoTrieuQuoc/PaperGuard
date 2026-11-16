"""Run a FactTagger model on the hand-labelled papers and keep, for every text VALUE, the RE slot distributions
(top candidates with probabilities) next to the predicted entities. Output: one JSON per paper.
Usage: python dump_re_probs.py <model_dir> <v3_root> <out_dir>"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "platform" / "backend" / "src"))
from paperguard.consistency.facttagger_engine import FactTaggerEngine  # noqa: E402

model_dir, root, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
out.mkdir(parents=True, exist_ok=True)
here = Path(__file__).parent
hand = {json.loads(l)["paper_id"] for l in open(here / "labels" / "hand.jsonl", encoding="utf-8")}
gold = set((here / "gold_papers.txt").read_text().split())
eng = FactTaggerEngine(model_dir, "auto", True)
import pg_m2.predict as P  # noqa: E402  (importable once the engine put the model code on sys.path)

CAP = {}
orig_link = P.link_slots


def spy_link(re_res, thresholds):
    CAP["re_res"] = re_res
    return orig_link(re_res, thresholds)


P.link_slots = spy_link
for pid in sorted(hand):
    sub = "gold" if pid in gold else "train"
    csv_p = root / sub / "ner" / pid / f"{pid}_ner.csv"
    CAP.clear()
    eng.predict(str(csv_p), str(out / "pred" / pid), pid)
    ner = json.load(open(next((out / "pred" / pid).rglob("*_ner.json")), encoding="utf-8"))
    res = {vid: {"re": {t: {"alts": d["alts"], "p_null": d["p_null"]} for t, d in r["re"].items()}}
           for vid, r in (CAP.get("re_res") or {}).items()}
    json.dump({"paper_id": pid, "split": sub, "entities": ner["entities"], "re_res": res},
              open(out / f"{pid}.json", "w", encoding="utf-8"))
    print(pid, sub, len(res), flush=True)
