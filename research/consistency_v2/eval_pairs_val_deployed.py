"""Deployed FieldCompat on the 536 validation pairs, scored like eval_full_test.py [3B]."""
import json, sys
sys.path.insert(0, "research/consistency_v2")
import eval_full_test as E
from paperguard.consistency import fields as F
E.PAIRS_TEST_PATH = E.ROOT / "research/consistency_v2/model2/data/pairs_val.jsonl"
_, checker = F.get_engine()
r = E.eval_model3_pairs(checker)
print(json.dumps({k: r[k] for k in ("n_pairs", "accuracy", "macro_f1", "per_type_acc")})); json.dump(r, open("research/consistency_v2/runs/pairs_val_deployed_20261128.json", "w"), indent=1)
print(round(r["accuracy"] * r["n_pairs"]))
