# p7_port: TTG study rules ported into the platform checker (2026-11-19)

## Changes
- `numbers.typo_reason`: `near_miss` plus one digit off. It is used by `checker.py` for list alignment and text-table
  near pairs. `one_digit_off` moved from `anchor.py` to `numbers.py`, and `anchor._one_digit_off` is kept as an
  alias.
- `checker._nearest_table` (switch `checker.PAGE_PRIOR`): when a sentence's key matches cells in several tables, no
  table is referenced, and no cell agrees, it keeps only the cells of the table printed on the same page or the next
  one. It does this only when that table is strictly the closest.
- `linker.page_prior`: optional, set by `page_weight` in `linker_config.json`, default 0 (off). No claim_linker model
  is installed here to calibrate it.

## Results (before = p7_before, which equals p6_gate)

| Benchmark | Before | After |
|---|---|---|
| Test_Matcher v2 | caught 6/29, false alarms 0/20 | identical (no case changed) |
| Synthetic | caught 13/145, 39 false positives on clean papers | identical |

On Test_Matcher v2, the new rules fired 15 times: the page prior narrowed the candidates 3 times, and the one-digit
rule recognised a typo 12 times. Neither changed a verdict. On these benchmarks, the misses come earlier in the
pipeline: the value never reaches a text-table pair. The gains measured in research/ttg/runs/rerank_ctx belong to
the learned cell ranker, which the platform does not use yet.
