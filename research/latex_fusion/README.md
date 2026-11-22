# latex_fusion: PDF + LaTeX for PaperGuard (step 1: data and PGLaTeXParser)

The plan is to process each paper twice and then merge the results:

```
PDF   -> PGLayoutNet -> text, layout, tables (platform)  \
                                                          > alignment -> unified document -> FactTagger -> ClaimMatcher -> consistency
LaTeX -> PGLaTeXParser -> sections, tables, captions, eq. /
```

Three experiments compare the inputs: E1 uses the PDF only (the current baseline), E2 the LaTeX only, and E3 both.
Each reports three scores: fact extraction F1, claim-to-cell F1 and consistency detection F1.

This folder holds step 1 (pairs, splits, LaTeX parser) and step 2 (alignment). The unified document and the experiments are not built yet.

## Data

- `research/datasets/Latex/`: 200 arXiv sources, one folder per arXiv id.
- `research/datasets/Dataset_200_Latex/`: 200 Springer PDFs.

No file maps the arXiv ids to the Springer ids.

### Pairing (`pair_split.py`)

Pairs are matched by TF-IDF cosine over all words: every `.tex` file on one side, every PDF page on the other.

- A pair is kept only when it is the mutual best match, its score is above 0.3, and it is at least 1.5× the second-best score.
- **199 pairs** are kept.
- The remaining two items have no partner in the other set:
  - `arXiv-2404.01580v1` ("Learning Temporal Cues by Predicting Objects Move…") has no PDF in the set.
  - `978-3-031-72658-3_21` (VisionTrap) has no LaTeX.

**The arXiv source is not the published version.** For each pair, `pairs.jsonl` records `pdf_numbers_in_latex`: the share of decimal numbers in the PDF body (before References) that occur anywhere in the `.tex`.

- The median is 0.904.
- 23 pairs are below 0.7, and those have `drift = true`.
- The LaTeX also holds supplementary tables that the PDF lacks.
- **The PDF is the source of truth for values.** The LaTeX gives structure only (rows, columns, headers, captions).

### Splits (`splits.json`, seed 2026)

| split | papers | drawn from |
|---|---|---|
| test | 40 | the 46 papers unseen by TTG ranker training (`TTG_balanced_v2` train / train_natural), TTG re-ranking dev (`TTG_devnat_v1`) and platform tuning (`Test_Matcher_v2`) |
| val | 20 | papers outside TTG training (11 are TTG dev or Test_Matcher papers; val only selects configurations) |
| dev | 139 | the rest (115 are in TTG training) |

Two models have seen every paper, including the test papers:

- PGLayoutNet (`Dataset_800`);
- the FactTagger distant labels, which cover all 800 papers except its 15 gold papers.

A test score for these components is therefore not a score on unseen papers.

## PGLaTeXParser (`pglatex.py`, no LLM)

`parse_source(dir)` returns a dict with these keys:

- `title`
- `sections`: with numbers, e.g. "3.2", and "A.1" in the appendix
- `sentences`: each with `src` = file:line
- `tables`
- `figures`: captions only
- `equations`
- `labels`

Each table has:

- `number` (subtables get "2a"), `caption`, `sub_caption`, `label` and `in_appendix`;
- `src`;
- `grid`;
- `cells`.

Each cell carries `text`, `value`, `row_label`, `label_parts`, `group`, `col_header` (top to bottom), `bold`, `underline`, and `part` / `delta`.

What it handles:

- **Main file and flattening**
  - Rebuttal, supplementary and response files lose to the paper when the main file is picked.
  - `\input`, `\include`, `\subimport` and `\import` are flattened.
  - Comments, `\iffalse` blocks and `comment` environments are removed.
  - Every offset maps back to file:line.
- **Macros:** `\newcommand`, `\renewcommand`, `\providecommand`, `\DeclareRobustCommand`, `\def` and `\DeclareMathOperator` are expanded. Inside a tabular they are expanded before rows are split, so `\shline` acts as a rule.
- **Table environments**
  - Floats: `table`, `table*`, `wraptable`, `sidewaystable`, and `\captionof{table}` inside a figure or minipage.
  - Tabulars: `tabular*`, `tabularx`, `tabulary`, `tabu`, `longtable`, `NiceTabular` and `tblr`.
  - A tabular whose cells hold data tabulars is split into parts. A tabular used only to stack a label in a cell is not.
- **Grid:** `\multicolumn` and `\multirow` are placed on the grid, and a multirow label fills the rows below it. Rules are read, and the header ends at the last rule before the first data row. Group rows (e.g. `\multicolumn{4}{c}{Supervised}`) are kept as groups.
- **siunitx:** `S[table-format=2.2, fixed-exponent=-2, drop-exponent]` columns, `\sisetup{table-auto-round}` and `\num[...]` print as the PDF does. On one checked table, all 15 values (e.g. 30.99, 29.38) match the PDF exactly.
- **Cell values**
  - Values are parsed with the platform's `tables._is_number_cell`, so both sides read "85.2 ± 0.3" the same way.
  - "0.375$^{\pm .005}$" is read with its spread.
  - "56.3/71.0" and "21.14 / 0.682 / 0.213" become 2 or 3 values, and the header "(f1/acc)" or "PSNR / SSIM / LPIPS" names each one.
  - "64.2 ↓1.4" becomes a value plus its change.
  - Integer pairs such as "96/96" stay labels.

## Coverage on the 199 pairs (`run_parse.py`, no labels needed)

| | |
|---|---|
| parsed without error | 199 / 199 (median 0.14 s per paper) |
| tables / cells / sentences | 1,489 (520 in the appendix) / 71,490 / 51,397 |
| cells without a row label / column header | 7.3% / 2.3% (PDF parser: 13.8% / 14.3%) |
| PDF table cells whose number is a LaTeX cell (median per paper) | 1.00; 7 papers below 0.8 |
| PDF body numbers found in LaTeX cells + sentences (median) | 0.886 (ceiling from raw `.tex`: 0.904) |
| main-body table count equal to the PDF's table captions | 145 / 199 |

The 7 low papers are mostly version drift:

- `2312.00438v1`: the arXiv tables differ from the published ones.
- Others draw their tables with pgf or colour macros such as `\spdupgrad{23.0}`.

## Files

- `pair_split.py`: writes `pairs.jsonl`, `splits.json` and `orphans.json` to `research/datasets/LatexPDF_v1/` (git-ignored), and a copy of `splits.json` here.
- `pglatex.py`: the parser.
- `run_parse.py`: writes `LatexPDF_v1/latex/<pdf_id>.json` and `parse_stats.json`.
- `tests/test_pglatex.py`: 10 tests on hand-written sources.
- `align.py`: the alignment (step 2).
- `tests/test_align.py`: 6 tests.

## Step 2: Document alignment (`align.py`, no labels needed)

`python align.py [--split dev]` writes `LatexPDF_v1/align/<pdf_id>.json` (tables, cells, sentences) and
`align_stats_<split>.json`. The PDF side is the platform's parse (`document.sentences`, `tables.build_tables`).

### Tables

The tabular parts of one LaTeX float form one table. A (LaTeX, PDF) pair is scored on three things:

- **Containment of the value multisets:** the numbers as printed, e.g. "51 . 55" becomes "51.55".
- **Caption token Jaccard.**
- **Same table number.**

Pairs are taken greedily by score. A pair is `aligned` when containment is at least 0.3 and the tables share at least 3 values. It is `caption_only` when the captions agree but the values do not. Tables left over are `latex_only` or `pdf_only`.

### Cells

1. **`exact_unique`:** the value occurs once in each table.
2. **`exact_struct`:** a value that repeats is resolved by row and column maps. The maps are voted from the anchors in step 1.
3. **`position`:** the maps point at a LaTeX cell whose value differs. These are reported as `value_differs` and never used as matches.

### Sentences

Each LaTeX sentence is matched to its best PDF sentence.

- Candidates must share a word 4-gram.
- The score is difflib's ratio after removing citations.
- A score of at least 0.85 counts as aligned; 0.6–0.85 counts as fuzzy.

### Results on all 199 pairs

| | all | dev | val | test |
|---|---|---|---|---|
| PDF tables | 942 | 647 | 95 | 200 |
| aligned / caption_only / pdf_only | 799 / 51 / 92 | 559 / 31 / 57 | 69 / 7 / 19 | 171 / 13 / 16 |
| PDF table cells with an exact LaTeX twin | 86.6% | 86.0% | 88.3% | 87.9% |
| cells placed by the maps whose value differs | 219 | 169 | 7 | 43 |
| PDF sentences with an aligned LaTeX sentence | 82.2% | 82.4% | 81.5% | 81.8% |

What is left unaligned:

- **`pdf_only`:**
  - text-only tables with no numbers;
  - subtables that the PDF parser splits ("Table 3a" … "3d") while the LaTeX keeps them as one float;
  - a few drift papers.
- **`caption_only`:** mostly tables without numbers on both sides, where the caption pairing is still right.
- **`none` cells:** mostly PDF parse errors that the alignment exposes. For example, in 978-3-031-72627-9_27 the PDF's Table 2 region also holds the 176 cells of Table 3.

**Hand check (Claude, not human-verified):** 35 random dev matches (20 `exact_struct`, 15 `exact_unique`) were read with both row and column contexts. All 35 point to the same table cell.

### Silver structure agreement

For exact cells, PDF parse vs LaTeX parse:

- Row label: mean token F1 0.766 (64.8% of cells have F1 ≥ 0.8).
- Column header: mean token F1 0.716 (58.1% have F1 ≥ 0.8).

In the checked samples, most disagreements are an empty PDF row label or header where the LaTeX has one. The rest are group labels that the LaTeX folds into the row label. This is a silver reference for the PDF table parser, not ground truth.

### LaTeX parser fixes found through the alignment

- Supplementary material without `\appendix`: a "Supplementary …" section, or an `\input` file named `supp*` or `appendix*`.
- The old `\multirow{2}*{text}` syntax.
- Ablation mark columns become "with A, B; without C", as on the PDF side.

## Step 3: Unified pipeline and E1/E2/E3 (`unified.py`)

`run_mode(pid, mode)` runs the platform `check_paper` on one paper in one of three modes. The rule engine, FactTagger and TTG are the same in all three.

| Mode | Sentences come from | Tables come from |
|---|---|---|
| E1 `pdf` | the PDF | the PDF |
| E2 `latex` | the LaTeX parse | the LaTeX parse |
| E3 `fused` | the PDF | the PDF tables after `fuse_tables` |

In `fused` mode, `fuse_tables` keeps the PDF values and adds LaTeX row labels, headers and groups where the cell aligned exactly.

## Step 4: Consistency by error injection (`eval_consistency.py`)

**What is injected.** One error is injected at a time, into a value that is present in both the PDF and the LaTeX:
- in the PDF words (E1, E3) or the LaTeX parse (E2);
- the same site and the same new value in all three modes;
- the new value is not printed anywhere in the paper.

**Error kinds.**
- `table`: a cell that a sentence reports is changed.
- `text`: a sentence value that a cell reports is changed.
- `text_text`: a value repeated in two sentences is changed.

**Outcome of each injection.**
- `caught`: a finding holds both the new value and the original value.
- `value_only`: a finding holds only the new value.
- `missed`: no finding holds the new value.

**False alarms.** Findings on the clean paper count as false alarms. All 49 such findings on the test set were judged false alarms by Claude (`checked_by = claude`, not human-verified).

To run:
- `python eval_consistency.py run --split test --out results/test_v1`
- outputs: `results/test_v1/summary.json` and `consistency_scores.json`

## Step 5: Ground truth for fact extraction and claim-to-cell (`build_gold.py`, `make_labels.py`, `score_gold.py`)

**Mentions.** A mention is a decimal number in a body sentence that also appears, in the same occurrence, in the aligned LaTeX sentence. It must not be in related work, the references or the back matter, not in a table or figure region, and not a section reference.
- `build_gold.py` lists, for each mention, candidate cells with the same value.
- Candidate cells are the PDF cells, plus the LaTeX main-body cells that have no PDF twin.

**Labels** are in `labels/<split>_labels.txt`; `make_labels.py` turns them into `LatexPDF_v1/gold/<split>/labels.jsonl`.
- Each mention gets a fact label: `R` = result (a performance or efficiency number of a method, including gains) or `O` = other (setting, threshold, size, data statistic, section number …).
- Each mention also gets the cell(s) it reports. Any of them counts as correct, since the same result can be printed in several tables. An empty list means no cell.
- **All labels are `checked_by = claude`: silver, not human-verified.**
- Counts:

| Split | Mentions | Results | Linked to a cell |
|---|---|---|---|
| val | 187 | 160 | 85 |
| test | 274 | 146 | 48 |

**Scoring.** `score_gold.py predict` hooks `checker.check` and `checker._blocks` on a clean run, and records every text claim and the cell it was compared with. In E2, LaTeX sentences and cells are mapped back to PDF ones through the alignment, so all three modes are scored on the same mentions and the same cells.
- **Claim-to-cell:** P = correct cells / mentions with a predicted cell; R = correct cells / mentions with a gold cell.
- **Fact (result detection):** a prediction is a result text claim (model and metric found) at the mention; it is compared with gold `fact == result`.

## Results on the 40 test pairs (run once, frozen configuration; nothing was tuned on test)

| | Fact P | Fact R | **Fact F1** | C2C P | C2C R | **Claim-to-Cell F1** | Cons. P | Cons. R | **Consistency F1** |
|---|---|---|---|---|---|---|---|---|---|
| E1 pdf | 0.743 | 0.356 | 0.481 | 0.575 | 0.479 | 0.523 | 0.200 | 0.121 | 0.151 |
| E2 latex | 0.758 | 0.322 | 0.452 | 0.704 | 0.396 | 0.507 | 0.200 | 0.121 | 0.151 |
| E3 fused | 0.771 | 0.370 | **0.500** | 0.622 | 0.479 | **0.541** | 0.261 | 0.182 | **0.214** |

Raw counts:
- **Fact** (gold = 146 results): TP / predictions are 52/70 (pdf), 47/62 (latex), 54/70 (fused).
- **Claim-to-cell** (gold = 48 linked mentions): TP / predicted cells are 23/40, 19/27 and 23/37.
- **Consistency:**
  - 33 injected errors (6 `table`, 20 `text`, 7 `text_text`), on only 13 of the 40 papers. The other 27 papers had no usable site.
  - Errors caught: 4 (pdf), 4 (latex), 6 (fused). One extra `value_only` in latex.
  - False alarms on the clean papers: 16, 16 and 17.
  - 24 of the 33 errors are missed by all three modes. No mode catches any `text_text` error.

Val (20 pairs, 187 mentions), for reference:
- Fact F1: 0.535 / 0.531 / 0.502 (pdf / latex / fused).
- Claim-to-cell F1: 0.629 / 0.667 / 0.621.

**What can be said.** E3 fused is the best of the three on all three test metrics, but the gaps are a few items:
- Claim-to-cell: 23 vs 23 vs 19 correct.
- Consistency: 6 vs 4 vs 4 errors caught.
- On val, E2 leads on claim-to-cell.

None of these differences is statistically meaningful at this size. The clear finding is low recall for all inputs: about two thirds of result mentions get no result claim, and most injected errors are missed. The input source is not the bottleneck; the claim builder and the linker are.

**Caveats.**
- The injected errors are synthetic: ground truth by construction, not real paper errors.
- The fact and cell labels, and the false-alarm judgements, are Claude-checked silver labels, not human-verified.
- PGLayoutNet and FactTagger were trained on data that includes these papers.
- Mentions are decimals only, and only those present in both the PDF and the LaTeX.
- Fusion does not add a LaTeX table when the PDF table parser finds no cells. This happens in 0/40 test papers and 3/20 val papers; there all modes except latex build no claim.
- TTG on CPU makes some papers slow: 72989-8_10 takes 2.5 h, because of 18 `check_paper` calls × (mentions × cells) cross-encoder scores.

## Next steps

1. A human reviews `labels/test_labels.txt` (274 lines) and the 49 clean findings. Only then are the numbers above human-verified.
2. To get a meaningful E1/E2/E3 comparison, use more injection sites. For example, relax the "present in both sources" rule on the injection side, or inject several errors per paper on dev/val first.

## Phase 1 (table-first): value-first linking at the TTG stage (val and dev only; test not run)

**Why.** On val, 61% of the result mentions got no claim at all. Once a claim existed, it linked to the right cell in 42 of 51 cases. The bottleneck was building the claim, not comparing it.

**What changed.** The new decision is in `platform/.../consistency/value_first.py`. It is switched on by `ttg_linker.VALUE_FIRST`, which is **off by default**. Every decimal or % value of the prose that no earlier stage pinned goes through it:

- **Match.** The candidates are the cells that hold the value. The best one is chosen by `TTG score + 0.5 × slot`. The match is kept when that cell is the only one, beats the others by 2, or is in the TTG top 5.
  - A value with fewer than 3 digits also needs at least one named field.
- **Slot score.** It counts the fields of the cell (method, dataset, condition, variant, metric) that the sentence or the previous one names:
  - +0.5 when the sentence cites the cell's table;
  - −1.5 when it names another dataset or condition of the same method.
- **Flag.** When no cell holds the value, the best typo-compatible cell is flagged if:
  - it is in the TTG top `max_rank` (the original rule), or
  - it names ≥ 2 fields and ranks in the top 10.
- **Gains and speed-ups.** A value said as a difference ("by 2.1", "a 3.4% gain") is compared only with signed cells. A speed-up ("4.5×") is compared only with × cells.

**How it was chosen.**
- Scripts: `phase1.py capture` and `phase1_sim.py`. The TTG ranker is value-blind, so the cell scores are computed once per paper, and the decision rules and simulated misprints run offline.
- The rules were chosen on val (Claude-checked silver labels) and confirmed on dev: 38 papers, 151 distant labels (a mention whose value is in exactly one cell; this is right 94% of the time on val).
- A "single typo cell in the top 20" flag added +2 pt recall but 3 false flags on dev, so it is off.
- A table↔table check (same row label and column path in two tables) was dropped: on val, 593 such pairs differ (different experiments), and 42 would be typo-like false alarms.

**Results, full pipeline, val, fused (run 2026-11-20):**

| | Claim→Cell P | R | F1 | Fact P | R | F1 | Misprints caught (29 injected) | Clean findings |
|---|---|---|---|---|---|---|---|---|
| Baseline | 0.872 | 0.482 | 0.621 | 0.889 | 0.350 | 0.502 | 9 (+2 value_only) | 4 |
| Value-first | 0.843 | 0.694 | **0.761** | 0.925 | 0.463 | **0.617** | **10** (+1 value_only) | **3** |

On dev, at the TTG stage only:
- Claim→cell: 54 → 100 of 151 correct.
- Precision: 0.95 → 0.97.
- Simulated misprints caught: 29.8% → 29.4%.
- Clean flags: 9 → 9.

**Reading.** Linking and result detection improve a lot; misprint detection barely moves.
- The misprints that are still missed are cases where the sentence names no field of the cell (TTG rank 6–42, slot 0–1), or where the same result is printed in two tables.
- That is the job of phase 2: a span tagger for Model / Dataset / Metric / Split on the text side, trained on Kaggle with labels projected from the LaTeX headers.
- The val clean findings are counted, not judged. All of this is silver: val labels are Claude-checked, and dev labels are distant.

## Phase 2 (LaTeX-supervised TTG ranker) — not used

- `phase2_data.py` built TTG_latex_v1 from the dev pairs, and Kaggle kernel `quchotriu/ttg-ce-latex-v3` retrained the cross-encoder.
- On val, the full pipeline's claim-to-cell F1 went from 0.764 to 0.761 (`results/phase2_rank_{base,v3}`).
- The original `models/ttg_ranker` stays in use. The v3 weights were removed locally on 2026-11-21 (Recycle Bin); the Kaggle kernel output still has them.

## Stage funnel (val, LaTeX mode; `stages.py` → `results/stages_val.json`)

Of 83 linked result mentions:

| Stage | Result |
|---|---|
| S1 table | The gold cell is present in 83/83, and its value agrees in 81/83. |
| S2 mention | — |
| S3 slots | **This is the weakest stage.** Only 27/83 sentences name ≥ 2 fields of their cell, and the model is named in 21/59. 32/83 values are held by several cells. |
| S4 link | The gold cell ranks best in 60/83. |

The PDF parser leaves 165 LaTeX cells unaligned.

## P1–P3: NumFrame, a context tagger for the fields of a number (no LLM)

**What it does.** For one number in a sentence, NumFrame tags the spans that say which MODEL, DATASET, METRIC and COND (split/setting) the number belongs to. It also reads the previous sentence, so "It outperforms Faster R-CNN (68.4 AP vs 43.9 AP)" links 43.9 to Faster R-CNN, while 68.4 goes to the method named in the sentence before.

**Model.**
- SciBERT token classifier with 9 BIO labels.
- Input: `prev [SEP] sentence`, with `<num> v </num>` around the target number (`numframe.frame_input`).
- Code: `platform/.../consistency/numframe.py`. Model files: `platform/backend/models/numframe` (git-ignored; override with `PAPERGUARD_NUMFRAME_DIR`).

**P1 data (`numframe_data.py` → `research/datasets/NumFrame_v1`).**
- Distant links:
  - when exactly one LaTeX cell holds the value, it is the link;
  - when several cells hold it, the link is the cell whose fields the text names most.
- The cell's fields (row method, column metric/dataset, row group, condition) are projected onto the text. "Our method" is projected onto the row marked as ours.
- Sizes:
  - train: 516 examples (220 from dev LaTeX pairs, 296 from TTG_v1 train/dev natural links);
  - select: 81 examples (val pairs).
- Test papers are in no file.

**P2 training.**
- Kaggle kernel `quchotriu/numframe-tagger-v1` (T4): 20 epochs, lr 3e-5, checkpoint chosen on select.
- Best epoch is 13. Span overlap F1 is 0.335 (P 0.376, R 0.30). Per type: MODEL 0.36, METRIC 0.42, DATASET 0.20, COND 0.
- Labels are distant, so this is a lower bound on quality. The training set is small.

**P3 integration.**
- `ttg_linker.USE_NUMFRAME = True`, read inside the value-first decision (`value_first.Cells.slots`).
- A tagged span that matches the cell's field counts as a named field.
- A tagged span that names a rival (another row of the same table for MODEL, another column for METRIC, another dataset/condition of the same family) counts as a conflict, but only when the bag-of-words slot also finds no match.
- So the frame only adds evidence: with precision 0.38, it must not break links that already work.

**Other fixes in the same frozen config.**
- `[CITE]` is now stripped from model names (3 regexes).
- `table_like` drops LaTeX table rows that leaked into the prose.
- A value at the start of a sentence is no longer read as a "+" gain.

## Final test run (frozen config, run once 2026-11-21; nothing tuned on test)

Config: VALUE_FIRST + NumFrame, original TTG ranker (see `CHECKPOINT.md`). Outputs:
- `gold/test/scores_final.json` and `results/gold_scores_test_final.txt`;
- `results/test_final/{summary,consistency_scores}.json`.

| Test (40 pairs) | Fact P | R | **F1** | C2C P | R | **F1** | Cons. P | R | **F1** |
|---|---|---|---|---|---|---|---|---|---|
| E2 latex, step 3 | 0.758 | 0.322 | 0.452 | 0.704 | 0.396 | 0.507 | 0.200 | 0.121 | 0.151 |
| **latex, final** | 0.655 | 0.377 | **0.478** | 0.560 | 0.583 | **0.571** | 0.250 | 0.152 | **0.189** |
| E3 fused, step 3 | 0.771 | 0.370 | 0.500 | 0.622 | 0.479 | 0.541 | 0.261 | 0.182 | 0.214 |
| **fused, final** | 0.732 | 0.486 | **0.584** | 0.529 | 0.771 | **0.627** | 0.280 | 0.212 | **0.241** |

Raw counts:
- **Fact** (gold 146): TP / predictions 55/84 (latex) and 71/97 (fused); in step 3, 47/62 and 54/70.
- **Claim-to-cell** (gold 48 linked): TP / predictions 28/50 and 37/70; in step 3, 19/27 and 23/37.
  - Of the 33 fused false positives, 32 are mentions the silver labels mark as "no link"; only 1 is a wrong cell.
- **Consistency** (33 injected):
  - caught 5 (+1 value_only) for latex and 7 for fused, against 4 and 6 in step 3;
  - clean findings 15 and 18, against 16 and 17.
  - All 3 clean findings that are new are false alarms (Claude-checked):
    - 72949-2_26: "pp" gains compared with the cells of another comparison;
    - 72992-8_5: momentum = 0.9 compared with an α cell;
    - 72664-4_22: a relative 12.5% compared with an absolute value of another row.

**Reading.**
- Recall rises clearly. The final config finds the right cell for 37/48 linked mentions in fused mode, against 23/48 before.
- Precision falls because more mentions get a link. Almost all extra false positives are mentions the silver test labels call "no link". The test labels mark fewer links (48/274) than val (85/187), so some of these may be label misses. Only a human review of `labels/test_labels.txt` can tell; the labels were **not** changed after seeing these predictions.
- Misprint detection moves by one error per mode (latex 4 → 5, fused 6 → 7), which is not meaningful at n = 33.
- `text_text` errors are still never caught: 7 of 7 missed in both modes.

Same caveats as above:
- the errors are synthetic;
- labels and false-alarm judgements are Claude-checked silver, not human-verified;
- test was run once.
