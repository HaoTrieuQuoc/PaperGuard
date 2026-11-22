# p9: table-parsing fixes in `tables.py` (2026-11-19)

Baseline: p8_ttg_guard (TTG + guards). The only change is in `paperguard/consistency/tables.py`.

## Fixes
1. Split citations ("Count", "[", "6", "]") are joined back into the row label. Before, they became a fake number column.
2. Subscript digits ("S₂-DHCN", "L₂-SP", "VS₀.₅") are joined into the label. A digit is a subscript when it is smaller than the letter before it, with no gap.
3. A leftmost column of distinct integers ("K", "n", "#", "Memory Size") becomes the row label when no text column names the rows.
4. "( +9.27 )" is normalised to "(+9.27)". `STD_RE` matches unsigned values only, so a signed gain stays a data cell.

The fixes were found on dev and natlab cases only, never on test. Four unit tests were added to `tests/test_ttg_port.py`.

## Corpus parse health (`table_parse/parse_stats.py`, 799 papers)

| Metric | before | after6 |
|---|---|---|
| cells | 124,385 | 121,806 |
| decimal / % cells | 104,652 | 104,717 |
| cells without a row label | 22,188 (17.8%) | 16,834 (13.8%) |
| cells without a column header | 20,763 | 17,454 |
| labels cut at a bracket | 7,777 | 241 |
| integers in the label column | 3,485 | 2,433 |
| tables without a header | 417 | 391 |

The cell count falls because bogus citation and subscript cells are gone. The 46 decimal cells that were lost were checked by hand: all came from a staircase garbage table or from "VS 0 . 5".

## Benchmarks

| Benchmark | p8_ttg_guard | p9_tables |
|---|---|---|
| Test_Matcher v2: inconsistent caught | 12/29 | 13/29 (TM2-048 newly caught) |
| Test_Matcher v2: consistent false alarms | 0/20 | 0/20 |
| Test_Matcher v2: consistent verified | 14 | 14 |
| Synthetic: caught (value + cell) | 39/145 (26.9%) | 40/145 (27.6%) |
| Synthetic: findings on clean papers | 54 | 54 |
| Synthetic: unrelated findings on injected papers | 53 | 51 |

Test_Matcher v2 is a development benchmark. Its labels are human-checked, but the fixes were not tuned on it.

## Not fixed yet
- "58.3/66.5" slash pairs in one cell.
- "±" printed on its own line under the value.
- Tables truncated at the page edge: the PDF has no words for the missing part.
- Inline tables inside paragraphs.
