# Claim ↔ cell linker

A small cross-encoder that answers one question for the Consistency module: **which table cell does this sentence
value report?** It replaces nothing in the rule matcher (`consistency/anchor.py`). It runs only on the sentence values
the rules left unpinned (no row named, no column named, several cells fit), and only produces review-level findings.

Why a learned linker: tracing the 96 errors of the old Test_Matcher (since removed; replaced by Test_Matcher v2) showed
that most misses are not NER or relation errors (FactTagger), but sentences that name the row or the column in a
different way from the table: "the Waymo-trained baseline", "NonLinCTFA with linear regression" for the row
"NonLinCTFA + LR", "sum of top-1 recalls" for the column "RSUM".

## Model

* Input: `[CLS] sentence with the value replaced by [MASK] [SEP] Table N. row: … column: … group: … caption: … [SEP]`.
  The cell value is never shown, so a misprinted value links to its cell exactly like a correct one.
* One extra candidate, `no table cell` (NULL), stands for "this value is not from a table".
* Listwise softmax over NULL + candidates; several positives allowed (a value printed in 2–3 cells).
* Candidates (`linker.candidate_cells`): cells of the same kind (change vs level) within a factor 3 of the value
  (fraction ↔ percent allowed), closest first, at most 48.
* Base: `distilbert-base-uncased` (fits a 4 GB GPU; swap `--base` for SciBERT / DeBERTa-v3 when available).

The candidate generation and text formats live in `platform/backend/src/paperguard/consistency/linker.py` and are
shared by training and inference.

## Data (distant labels, no hand labelling)

`build_pairs.py` reads the 800 LNCS papers (PaperIR from LayoutNet + PDFs):

* **link**: a body-sentence value equal to 1–3 cells of the paper (same digits) → those cells;
* **NULL**: a value equal to no cell and not a likely misprint of a candidate (35% kept);
* **template**: sentences written from a table's own labels ("On CIFAR-10, ResNet-18 obtains [MASK] accuracy."),
  sometimes with the paper's long form of an abbreviation or the own-method name for an "Ours" row.

Split per paper: Test_Matcher sources and papers that are also in the job corpus are **test** (never trained on);
the synthetic benchmark's papers are used except their benchmark sentence; the rest is train / dev (1 in 10).

## Run

```bash
python build_pairs.py <ir_dir> <pdf_dir> pairs.jsonl --exclude-runs <synth_gt_runs> --exclude-ids <tm_ids.txt> --jobs <jobs_dir>
python train_linker.py pairs.jsonl <model_dir>
```

## Results (2026-11-16) — not installed

Held-out test = real sentences of the Test_Matcher source papers and of papers also in the job corpus (183 linked,
79 NULL). "Right cell" ignores NULL. The word-overlap baseline picks the cell sharing most words with the sentence,
ties broken at random (breaking ties by candidate order leaks the answer: candidates are sorted by value closeness).

| run | training data | right cell | NULL right |
|---|---|---|---|
| word overlap | — | 15% | — |
| v1 distilbert | raw distant labels + templates | 7.5% | 86% |
| v2 distilbert | cleaned labels + templates | 22% | 67% |
| **SciBERT** (`allenai/scibert_scivocab_uncased`) | cleaned labels, real sentences only (301 links), epoch 2 of 6 | **26%** | 81% |

Threshold sweep with SciBERT on the benchmarks (`sweep_linker.py`, decisions on the values the rules left unpinned):

| p_link / margin | Test_Matcher errors added | other Test_Matcher alarms | corpus alarms (208 papers) |
|---|---|---|---|
| 0.5 / 0.0 | 3 | 21 | 36 |
| 0.8 / 0.0 | 1 | 5 | 8 |
| 0.9 / 0.9 | 1 (TC044) | 0 | 0 |

The linker's top cell is the right one for 14 of the missed Test_Matcher errors, but mostly at p = 0.2–0.6 where it
is also wrong on many correct sentences. Too few clean real examples; most sentences fit several cells equally well.
Next: hand-checked links, more papers, or use the linker only to rank cells the rules already short-listed.

Install a model by copying `<model_dir>` to `platform/backend/models/claim_linker/` (git-ignored weights) or by
setting `PAPERGUARD_LINKER_DIR`. `linker_config.json` holds `max_len` and the decision thresholds `p_link`, `margin`.
Without a model the Consistency module runs as before.
