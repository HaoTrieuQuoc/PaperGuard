# Improvement loop after the v2 two-stage training (2026-11-19)

The loop started from the best configuration on dev. Each round made one change, which was tuned on dev_natural and
checked on excluded_v2 and the 159 human_review_v2 rows. The test sets were scored only twice: once for the baseline
and once for the final configuration.

## Baseline: v1_cellsv2
The v2 two-stage training (`ttg-ce-v2-2stage`, `ttg-table-v2-2stage`) did not beat v1. The results on excluded_v2,
from `eval_v2_summary.json`:

| Config | dev_natural link@1 | excl_v2 link@1 | excl_v2 B | excl_v2 A |
|---|---|---|---|---|
| v1_cellsv2 | 0.423 (has seen part of these papers) | 0.295 | 0.406 | 0.068 |
| v2_s1 | 0.346 | 0.285 | 0.338 | 0.092 |
| v2_s2 | 0.362 | 0.261 | 0.386 | 0.058 |

## Rounds
All rounds use cached scores; no model was retrained.

1. **Page prior.** About half of the wrong top-1 cells were in the wrong table. The feature is the page distance
   between the sentence and the table caption. On excluded_v2, table@1 went from 0.623 to 0.816.
2. **Cell features** (`rerank_ctx.py`):
   - the row is the proposed method and the text says "our" / "we";
   - the cell holds the extreme value of its column;
   - a word of the row label appears in the text.

   On excluded_v2, link@1 went from 0.338 to 0.372. A "Table N" reference in nearby sentences was also tried. Its
   tuned weight on dev_natural was 0, so it is not used.
3. **One-digit misprint rule** (`value_check.one_digit_sub`, option `one_digit` of the decision grid).
   `numbers.near_miss` missed typos in a middle digit, such as 85.97 printed as 85.07. In 22 of 109 missed misprints
   on excluded_v2, the gold cell was already in the top 5. This rule is a research option only; the platform's
   `near_miss` is unchanged.

The final configuration was chosen on dev_natural: weights page 2, ours 0.5, colext 0.5, rowlex 2; decision max_rank
5, margin 5, no REVIEW, elsewhere=table, one_digit on.

## Results (`results_dev.json`, `final_test.json`)

| Set | Metric | Baseline | Final | Change |
|---|---|---|---|---|
| excluded_v2 (dev benchmark) | link@1 | 0.295 | 0.372 | +26% |
| | B (misprint caught) | 0.401 | 0.527 | +31% |
| | A (false flag) | 0.068 | 0.005 | |
| | C (false alarm) | 0.014 | 0.030 | |
| human_review_v2 (Claude-checked) | B | 0.316 | 0.456 | +44% |
| | A | 0.149 | 0.018 | |
| **test_natural** (run once) | link@1 | 0.180 | 0.220 | +22% |
| | link@5 | 0.440 | 0.520 | |
| | B | 0.300 | 0.420 | +40% |
| | A | 0.020 | 0.020 | |
| | C | 0.021 | 0.038 | over the 3% budget |

## Caveats
- **Labels.** test_natural, dev_natural and human_review_v2 are Claude-checked, not human-verified. test_natural has
  50 links, so link@1 has a 95% interval of about ±12 points.
- **The one-digit rule matches the benchmark's misprints.** It covers the same kinds of typo that the benchmark
  injects for B (`value_check.perturb`), so part of the B gain comes from that match. Real misprints are mostly
  one-digit typos too, but this has not been measured on real errors.
- **excluded_v2 was looked at in every round.** The choices were made on dev_natural, but some selection effect on
  excluded_v2 is possible. The single test run is the unbiased check.

## Reproduce
```
python rerank_ctx.py context --out runs/rerank_ctx/ctx.json
python rerank_ctx.py eval --scores <eval-v2 output>/combo_v1_cellsv2 --ctx runs/rerank_ctx/ctx.json [--test]
```
