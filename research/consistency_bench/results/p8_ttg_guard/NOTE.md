# p8: TTG cell ranker wired into the platform (2026-11-19)

## What runs
`paperguard/consistency/ttg_linker.py` runs after the anchored rules and the claim_linker, on the values neither of
them pinned. The model files are in `platform/backend/models/ttg_ranker`, which is git-ignored:
- `ce_cellsv2_10ep/model` from the Kaggle kernel `quchotriu/ttg-ce-cellsv2-10ep`;
- `ttg_config.json`, which holds max_len 224, the re-ranking weights, the decision parameters and the dataset names.

Each value goes through the TTG pipeline: cells_v2 texts → cross-encoder → z-score + features (page, ours, colext,
rowlex) → decision on the top 5. The decision uses `numbers.typo_reason`, so the one-digit rule applies. Every
mismatch is reported as tier B (needs_review). Two platform guards then apply:
- `STRICT_ELSEWHERE`: drop a flag when the value is printed in any cell.
- `REQUIRE_LABELS`: drop a flag on a cell that has neither a row label nor a column header.

The platform texts were checked against the training data:
- Cell texts and masked sentences are identical on 6 papers (1,260 cells, 135 mentions).
- On 25 excluded_v2 mentions, the local GPU logits are within 0.02 of the Kaggle scores, with the same top-1.

## Results

| Benchmark | p7_port (no TTG) | p8_ttg (TTG, no guards) | p8_ttg_guard (TTG + guards) |
|---|---|---|---|
| Test_Matcher v2: inconsistent caught | 6/29 | 13/29 | 12/29 |
| Test_Matcher v2: consistent false alarms | 0/20 | 2/20 | 0/20 |
| Test_Matcher v2: consistent verified | 7 | 14 | 14 |
| Synthetic: caught (value + cell) | 13/145 (9.0%) | 50/145 (34.5%) | 39/145 (26.9%) |
| Synthetic: findings on clean papers | 39 | 77 | 54 |
| Synthetic: unrelated findings on injected papers | 37 | 71 | 53 |

## Caveats
- The guards were chosen after looking at the two Test_Matcher false alarms (TM2-001, TM2-013). Test_Matcher v2 is
  a development benchmark, so its 12/29 and 0/20 are not unbiased. Its papers are the excluded_v2 papers, which were
  also looked at in every round of the TTG loop.
- 89 of the 145 synthetic papers are TTG train papers, so the ranker saw their natural mentions in training. The
  synthetic gain is therefore optimistic. The synthetic misprints are the same kinds the one-digit rule targets.
- False positives on clean synthetic papers rose from 39 to 54. All TTG findings are tier B (needs_review), not
  contradictions.
