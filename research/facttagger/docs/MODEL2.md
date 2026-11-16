# PaperGuard Model 2 (LUKE-large): reference for developers and AI assistants

Code version 4.0.0 · output schema `pg-model2-luke-2.2` · package `pg_m2`

## 1. Summary

Model 2 reads one scientific paper and returns the reported numbers it contains, each linked to the model,
dataset, metric and split it refers to. It has two fine-tuned `studio-ousia/luke-large` encoders:

1. **NER model** (`ner/`): finds spans of 6 types: MODEL, DATASET, METRIC, VALUE, SPLIT, CITATION.
2. **RE model** (`re/`): for every VALUE, picks one head per slot (MODEL, DATASET, METRIC, SPLIT) or NULL,
   predicts the value role and whether the VALUE forms a complete fact.

Rules then assemble one **fact** per VALUE and group facts with the same key. A group whose numbers disagree
(`values_agree = false`) is a candidate inconsistency that **Model 3** checks.

Model 2 does not judge inconsistencies, format rules or references. Those belong to Model 3, the format engine
and the references module.

## 2. Place in the PaperGuard pipeline

```
PDF ──► PyMuPDF words ──► Model 1 PGLayoutNet (layout label per region)
                              │
                              ▼
                    Model 2 (this package)  ──►  ner.json  re.json  fact.json  (per paper)
                              │
                              ▼
                    Model 3 consistency checker (reads fact.json groups) ──► findings in the web UI
```

## 3. Quick facts

| Item | Value |
|---|---|
| Base encoder | `studio-ousia/luke-large` (two copies, fine-tuned separately) |
| Entity types | MODEL, DATASET, METRIC, VALUE, SPLIT, CITATION |
| Core relations | MODEL_VALUE, DATASET_VALUE, METRIC_VALUE, SPLIT_VALUE (head → VALUE) |
| Extended relations | MODEL_DATASET, MODEL_METRIC, DATASET_METRIC, ... derived when two heads link to the same VALUE |
| Value roles | absolute_result, relative_change, hyperparameter, definition, pagination, other |
| Fact status | complete, complete_inherited, incomplete, rejected |
| Fact key | `key_loose = model|dataset|metric|kind`, `key_strict = key_loose|split|` (normalized canonical names) |
| Training labels | silver labels from the auto-labeling pipeline (DIC + rules + GLiNER-large + Qwen2.5-7B) |
| Training data | 800 Springer LNCS AI papers, split by paper id: 649 train / 79 val / 72 test |
| Hardware | Kaggle 2 × T4: NER on GPU 0 and RE on GPU 1 in parallel, about 8 h |
| Inference speed | about 9 s per paper on one T4 |

## 4. Repository map (`research/model2_luke/`)

| Path | Responsibility |
|---|---|
| `run_all.py` | Orchestrates steps: prepare → train (NER ‖ RE) → eval → report → package. Skips models that already exist unless `force_retrain=true`. |
| `configs/kaggle.yaml` | Training config; the notebook overrides paths with `--set key=value`. |
| `notebooks/pg_model2_luke_kaggle.ipynb` | Kaggle notebook: config, train, metric tables, figures, demo, benchmark, output files. |
| `pg_m2/config.py` | `DEFAULTS` and config loading (`load_config`, dotted `--set` overrides). |
| `pg_m2/io_data.py` | Finds label files, parses papers (word table, entities, relations, facts), caches them, makes splits. |
| `pg_m2/adapters.py` | Builds word tables from Model-1 `predictions.json` or a PDF (heuristic layout labels without Model 1). |
| `pg_m2/text_utils.py` | Constants (`ENT_TYPES`, `HEAD_TYPES`, `CORE_RELS`, `ROLES`, `STATUSES`), token-type ids, normalization, regex extractors. |
| `pg_m2/dic.py` | Dictionary of known models/datasets/metrics/splits; canonical names. |
| `pg_m2/tokenization.py` | Word-level wrapper over the LUKE tokenizer; maps special and unknown ids to `<unk>`. |
| `pg_m2/features.py` | NER windows, RE examples (VALUE + candidates + table pseudo-candidates), training targets. |
| `pg_m2/data.py` | Datasets, collate functions, `CappedPaperSampler` (≤ 48 VALUEs per paper per epoch). |
| `pg_m2/modeling.py` | `PGNerModel`, `PGReModel`, save/load (`model.safetensors` + `head_config.json`). |
| `pg_m2/trainer.py` | Generic training loop: AdamW with layer-wise LR decay, warmup, fp16, time budget, resume. |
| `pg_m2/train_ner.py` | NER loss, per-type threshold tuning, NER training entry point. |
| `pg_m2/train_re.py` | RE loss, threshold / mention-pick / status / acceptance tuning, RE training entry point. |
| `pg_m2/predict.py` | Inference: NER scoring and decoding, RE scoring, slot decoding, fact assembly, writing outputs. |
| `pg_m2/evaluate.py`, `evaluate_all.py` | Metric functions and the test evaluation that writes `metrics/test_metrics.json` and `METRICS.md`. |
| `pg_m2/report.py` | Tables and figures for the notebook and `metrics/REPORT.md`. |
| `pg_m2/package.py` | Builds the `model/` folder, writes `MODEL2_CONTRACT.md` and `README.md`, zips. |
| `pg_m2/infer.py` | CLI for new papers. |
| `pg_m2/benchmark.py` | Injected-inconsistency benchmark: `inject` and `score`. |
| `benchmarks/consistency_v1/` | Ground truth (`groundtruth.md/json`) and manual review (`review.json`) of the benchmark. |
| `tests/` | Unit tests (`python -m pytest -q tests`). |

## 5. Trained model folder (output of one Kaggle run)

Location in the worktree: `research/model2_luke/outputs/kaggle_runs/<run>/` (not in git).

| Path | Content | Needed for inference |
|---|---|---|
| `ner/model.safetensors` | NER weights (fp16, about 870 MB) | yes |
| `ner/config.json`, `tokenizer.json`, `tokenizer_config.json` | LUKE config and tokenizer | yes |
| `ner/head_config.json` | label lists, per-type thresholds `{"MODEL": .., "VALUE": .., ...}` | yes |
| `re/model.safetensors` | RE weights (fp16, about 870 MB) | yes |
| `re/head_config.json` | thresholds: `re:<SLOT>`, `fact:<SLOT>`, `complete_min_conf`, `role_review`, `status_min`, `mention_pick` | yes |
| `dic/*.json` | dictionary used for features and canonical names | yes |
| `pipeline_config.json` | full config of the run | yes |
| `MODEL2_CONTRACT.md` | output schema | no |
| `metrics/` | `METRICS.md`, `REPORT.md`, `test_metrics.json`, `manifest.json` (splits), `*_tuning.json`, `figures/`, `BENCHMARK.md` if the benchmark ran | no |
| `logs/` | training logs and per-epoch histories | no |
| `samples/` | outputs for a few test papers | no |
| `code/` | exact `pg_m2` code that trained this model | no (but it must match the code you run) |

`ner/`, `re/`, `dic/` and `pipeline_config.json` must stay in the same folder: `pg_m2.infer --model_dir` reads all
four. Run a model with the code version that trained it (see `code/pg_m2/__init__.py`).

## 6. Inputs

Model 2 accepts three input kinds (all through `python -m pg_m2.infer --inputs ...`):

1. **Word table CSV** (`*_ner.csv` or `*_words.csv`), one row per PDF word:

   | Column | Meaning |
   |---|---|
   | `page` | 1-based page number |
   | `order` (or `word_index`) | reading order of the word on its page |
   | `text` | word text |
   | `x0,y0,x1,y1` | box normalized to 0–1000 |
   | `pdf_x0,pdf_y0,pdf_x1,pdf_y1` | box in PDF points |
   | `source_block`, `source_line` | PyMuPDF block and line ids |
   | `layout_label` | Model-1 label (e.g. `body_text`, `table`, `caption`, `section_heading`, `abstract_block`, `references_block`) |
   | `region` | `body`, `references`, `header_footer`, `heading`, `author`, `equation_line`, `figure_body` |

2. **Model-1 output** `<paper_id>/predictions.json`: converted to a word table by `adapters.rows_from_predictions`.
3. **PDF**: words from PyMuPDF. With `--model1_dir`, layout labels come from Model 1; without it, from heuristics
   (tables via `find_tables` and numeric rows, captions, abstract, keywords, numbered headings, references).
   Accuracy is best with Model-1 labels because training used them.

Words in `references`, `header_footer` and similar regions are skipped.

## 7. Inference, step by step

### 7.1 NER (`predict.ner_score_paper`, `decode_entities`)
1. Split the word sequence into overlapping windows of up to 320 tokens.
2. Token type of each token = 8 dictionary/regex tags × 6 layout groups (48 values), added to LUKE's input.
3. A word-level BIO head proposes spans (up to 8 words, probability ≥ 0.04).
4. Each proposal becomes a LUKE entity; the span classifier scores `[h_start; h_end; h_entity; span features]`.
5. Score = 0.75 × span-classifier probability + 0.25 × BIO probability.
6. Greedy non-overlapping decoding keeps spans above the per-type threshold in `ner/head_config.json`.
   `needs_review = true` when the score is below threshold + 0.1.

### 7.2 RE and FACT scoring (`predict.re_score_paper`)
For each VALUE (one forward pass per VALUE):
1. Candidates per head type: up to 20 entities on the same page ± 1, plus the 2 most frequent names of the paper.
   For FACT slots MODEL/DATASET/METRIC, table row labels and column headers above the VALUE are added as
   **text candidates** (`TXT:` ids), because table labels are often not tagged by NER.
2. The input contains the section title, a window around the VALUE, the table row, the column header, the caption
   and a short snippet for each candidate. VALUE and candidates are LUKE entities.
3. Outputs:
   - 8 softmax distributions over `{NULL} ∪ candidates`: 4 slots for `re` (direct relation) and 4 for `fact`
     (final fact slot, which may be inherited from a table header, caption or section).
   - value role (6 classes).
   - fact status (complete / incomplete / rejected).

### 7.3 Slot decoding (`predict.slot_choices`, `apply_thresholds`)
1. Group the candidates of a slot by normalized canonical name. Sum the probabilities of all mentions of a name.
2. Take the name with the largest sum. If the sum is at least the slot threshold (`re:<SLOT>` / `fact:<SLOT>`),
   link it; otherwise the slot is NULL.
3. Output one mention of that name: entity mentions are preferred over text candidates; among them
   `mention_pick = "model"` takes the most probable mention, `"nearest"` the one closest to the VALUE.
   Validation chooses the mode.

### 7.4 Fact assembly (`predict.assemble`)
For each VALUE, in this order:

| Condition | Status | needs_review |
|---|---|---|
| role not in {absolute_result, relative_change} | rejected | false |
| VALUE is not a single number | rejected | false |
| MODEL, DATASET or METRIC slot empty | incomplete (reason `missing ...`) | true |
| `complete_prob < status_min` | incomplete (reason `status head`) | true |
| otherwise | complete, or complete_inherited if any slot is inherited or a text slot | see below |

`needs_review` is also true when the role confidence is below `role_review`, when any slot probability is below
its threshold + 0.15, or when a complete fact's confidence (minimum of slot, role and complete probabilities) is
below `complete_min_conf` (flag `low_confidence_complete`).

Then:
- **Relations**: one core relation per linked `re` slot, plus extended pairs derived from heads sharing a VALUE.
  The next-best candidates are written with `re = false` for review.
- **Groups**: facts with the same `key_strict` form a group. `values_agree = false` when their numbers differ
  beyond the rounding tolerance of the printed decimals.

## 8. Outputs

```
<out>/<paper_id>/ner/<paper_id>_ner.json   (+ .csv)
<out>/<paper_id>/re/<paper_id>_re.json     (+ .csv)
<out>/<paper_id>/fact/<paper_id>_fact.json (+ .csv)
<out>/summary.json
```

The full field list is in `MODEL2_CONTRACT.md`. Illustrative fact (values invented for the example):

```json
{
  "fact_id": "F0012", "value_id": "E0345", "value_text": "82.5%", "page": 7,
  "bbox": [512.1, 301.4, 548.0, 312.9], "bbox_pdf": [312.4, 254.0, 334.3, 263.7],
  "status": "complete_inherited", "needs_review": false, "reasons": [], "flags": [],
  "role": "absolute_result", "role_conf": 0.97, "complete_prob": 0.91, "value_kind": "absolute",
  "numeric": {"value": 82.5, "unit": "%", "decimals": 1, "normalized": 82.5, "tolerance": 0.05},
  "slots": {
    "MODEL":   {"entity_id": null, "text": "Ours", "source": "row_label_text", "conf": 0.88},
    "DATASET": {"entity_id": "E0101", "text": "ImageNet-1K", "source": "inherited", "conf": 0.93},
    "METRIC":  {"entity_id": "E0330", "text": "Top-1 Acc", "source": "inherited", "conf": 0.95},
    "SPLIT":   null
  },
  "key_loose": "ours|imagenet-1k|top-1 accuracy|absolute",
  "key_strict": "ours|imagenet-1k|top-1 accuracy|absolute||", "group_id": "G003", "group_size": 2
}
```

How Model 3 should use it:
- Compare only facts in the same group; never across `value_kind` or roles.
- Tier A: status complete or complete_inherited and `needs_review = false`. Everything else is Tier B or review.
- Text slots (`row_label_text`, `column_header_text`) have `entity_id = null`; use `text` / `canonical`.

## 9. Training

### 9.1 Data
- Label folders: `*_ner.csv` + `*_ner.json` (word table and entities), `*_re.json`, `*_fact.json` per paper, from the
  auto-labeling pipeline. `extra_dirs` adds papers (for example Model-1 `predictions.json` papers) for testing.
- Split: by paper id with a hash (`seed 42`, ratio 0.8 / 0.1 / 0.1), so a paper id always lands in the same split.
  `paths.holdout_dirs` / `holdout_ids` remove papers (e.g. benchmark papers) from train and val.

### 9.2 NER
- Loss: weighted cross-entropy on BIO + span classification (gold spans, proposals, random negatives).
- 5 epochs, batch 8 × accumulation 2, LR 1.5e-5 (encoder) / 1e-4 (heads), layer-wise decay 0.9, fp16.
- Checkpoint selection: mean of micro-F1 and macro-F1 over types after per-type threshold tuning on val.

### 9.3 RE + FACT
- Loss = slot loss + 0.3 × mention loss + 0.5 × role loss + 0.5 × status loss.
  - Slot loss: −log of the summed probability of all mentions with the reference name (name-level target).
  - Mention loss: −log probability of the exact mention the reference chose.
  - Role and status: cross-entropy against the reference role and fact status.
- Sampling: at most 48 VALUEs per paper per epoch, 75% of them with linked heads, redrawn each epoch.
- 4 epochs, batch 4 × accumulation 4, LR 1.2e-5 / 1.5e-4, fp16, gradient checkpointing.
- Tuning on val, in order: slot thresholds (name-level F1 per slot) → `mention_pick` (mention-level F1) →
  `status_min` (FACT F1 by name) → `complete_min_conf` (accepted facts reach precision 0.95 if possible).
  Results go to `re/head_config.json` and `metrics/re_tuning.json`.

## 10. Evaluation

Test split evaluated once after tuning. Reference labels are silver, so numbers measure agreement with the
auto-labeling pipeline, not human accuracy.

| Metric | What is compared |
|---|---|
| NER strict | exact span and type |
| RE, reference entities | links between reference entities (isolates RE from NER errors), by mention id |
| RE end-to-end | predicted entities and links matched to the reference by span |
| RE / FACT slots by name | (VALUE, slot, normalized head name); this is what Model 3 compares |
| FACT exact | VALUE with the same MODEL, DATASET and METRIC; facts with text-only slots are left out on both sides |
| Value role, fact status | accuracy and macro-F1 |

Bootstrap 95% confidence intervals over papers (1000 resamples).

Results so far (test, 72 papers):

| Metric | v2 run (code 2.2.0) | v3 run (code 2.4.0) | v4 run (code 4.0.0) |
|---|---|---|---|
| NER strict F1 | 0.854 | 0.859 | pending |
| RE reference F1 | 0.620 | 0.573 | pending |
| RE end-to-end F1 | 0.397 | 0.374 | pending |
| RE by name, reference | n/a | 0.691 | pending |
| FACT slots, reference | 0.634 | 0.553 | pending |
| FACT exact, reference | 0.277 | 0.147 | pending |
| FACT exact, end-to-end | 0.134 | 0.071 | pending |
| Value role accuracy | 0.904 | 0.908 | pending |

v3 lost precision because name-level training spread probability over mentions and the model predicted about four
times as many complete facts as the reference; v4 adds name-summed decoding, the mention loss, the status head
and the symmetric FACT exact rule.

## 11. Consistency benchmark

`pg_m2/benchmark.py` builds a benchmark from the 80 test-case PDFs (`Test_Dataset`):
- A number printed at two or three places is changed at one place only (same length and format, same font
  position), so it disagrees with the other places (anchors).
- 44 cases in 27 PDFs; 53 PDFs unchanged as controls. Kinds: text_vs_table, table_vs_text, text_vs_text,
  setting_text_vs_text (epochs, sample counts, ...).
- Tier A: edited place and anchor share a model/dataset name; tier B: value only. Manual review: 36 `ok`,
  8 `doubtful` (`review.json`).
- Scoring per case: modified value extracted → complete fact → same key as an anchor → group flagged
  (`values_agree = false`) → detected. Extra flags are counted against the unedited PDF run.
- If the 80 papers belong to the 800-paper training set, 67 fall in train, 5 in val, 8 in test; the report splits
  results by training split.

## 12. Commands

```bash
python run_all.py --config configs/kaggle.yaml
python run_all.py --config configs/kaggle.yaml --steps eval,report,package
python -m pg_m2.infer --model_dir <run folder> --inputs <pdfs | word tables | model1 outputs> --out <out> [--model1_dir <dir>]
python -m pg_m2.benchmark inject --pdf_dir <80 pdfs> --out_dir <bench> --review_file benchmarks/consistency_v1/review.json
python -m pg_m2.benchmark score --truth <bench>/groundtruth.json --pred_dir <out edited> --orig_pred_dir <out original> --model_dir <run folder> --out report.md
python -m pytest -q tests
```

## 13. Config keys most often changed

| Key | Default | Effect |
|---|---|---|
| `paths.ner_dirs`, `re_dirs`, `fact_dirs`, `dic_dir` | Kaggle paths | label data |
| `paths.extra_dirs` | `[]` | extra papers (Model-1 predictions) for the `test_model1_input` evaluation |
| `paths.holdout_dirs` | `[]` | papers kept out of train and val |
| `ner.epochs`, `re.epochs` | 5, 4 | epochs (the time budget can cut them) |
| `time_budget_hours` | 11 | stops training early to fit a Kaggle session |
| `re.max_values_per_paper` | 48 | VALUEs sampled per paper per epoch |
| `re.pseudo_candidates` | true | table row/column text candidates for FACT slots |
| `re.mention_loss_weight`, `status_loss_weight` | 0.3, 0.5 | loss weights |
| `fact.target_precision_complete` | 0.95 | precision target for accepted complete facts |
| `force_retrain` | false | retrain even if a model exists in `output_dir` |

## 14. Known limitations

- Silver labels: errors of the auto-labeling pipeline are learned and also counted as correct at test time.
- SPLIT has very few training examples; SPLIT scores have wide confidence intervals.
- DATASET_VALUE is the weakest core relation (precision about 0.45 in v2).
- The reference often picks one of several mentions of the same name; mention-level scores underrate the model,
  so by-name scores are the primary measure.
- PDF input without Model 1 uses heuristic layout labels and is less accurate than with Model-1 labels.
- A model must be run with the code version that trained it (v4 weights include a status head that older code
  ignores).

## 15. Notes for AI assistants changing this code

- Keep the output field names in `MODEL2_CONTRACT.md` stable; bump `SCHEMA` in `pg_m2/__init__.py` when fields
  change, and `__version__` when code changes. The notebook refuses code older than `REQUIRED_VERSION`.
- Thresholds are tuned on val only; never tune on test.
- Changing `PGReModel` outputs requires updating `train_re.re_loss`, `predict.re_score_paper` and `data.collate_re`.
- Changing candidates or targets (`features.build_re_example`, `make_targets`) changes what the model learns; check
  target reach (share of reference heads present among candidates) before training.
- Code style in this repo: English only, no comments, short docstrings where the logic is not obvious.
- Run `python -m pyflakes pg_m2 run_all.py tests` and `python -m pytest -q tests` before committing.

## 16. Glossary

| Term | Meaning |
|---|---|
| reference / teacher label | silver label from the auto-labeling pipeline |
| reference entities | evaluating RE with the reference entities as input instead of NER output |
| end-to-end | NER output feeds RE; both errors count |
| by name | a link counts as correct if the head has the right normalized name, whichever mention |
| inherited slot | slot filled from a table header, caption or section instead of a direct relation |
| text candidate / text slot | table row label or column header used as a slot without an NER entity |
| Tier A / Tier B | high-confidence vs review-level facts (Model 3) or benchmark cases with / without a shared name |
