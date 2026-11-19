# Consistency redesign: implementation log (pg-consistency-2.0)

Living document. One section per phase. Baseline = commit `7302f59`. All numbers below were produced by the scripts
named next to them; nothing is estimated.

---

## Phase 0: audit (done, no code)

Main findings (details in the Phase 0 report of the session):

| Fact | Number | Source |
|---|---|---|
| Test_Matcher v2, inconsistent cases caught | 3/29 | `eval_testset.py` |
| Test_Matcher v2, false alarms on consistent cases | 2/20 | idem |
| Synthetic benchmark, caught / findings on 145 clean papers | 9/145 / 49 | `eval_synth.py rerun` + `score` |
| FactTagger v3, VALUE tagged / RE MODEL given NER / FACT right | 77.5% / 9.4% / 26.7% | `facttagger/dataset_v3/eval_components.py` |
| v2 non-success cases (41): `no_column_named` | 15 | `baselines/7302f59/trace_v2.py` |
| Cases lost because a table cell was not read | 0 | idem |

Root cause: the matcher does not know what a column or row stands for (dataset? metric? aggregate? training
configuration?), not the number reading or the numerical comparison.

---

## Phase 1: canonical schema

**Objective.** Typed records with explicit provenance, next to the 1.0 dict claims (1.0 unchanged).

**Implementation.** `platform/backend/src/paperguard/consistency/schema.py` (new), dataclasses only (the backend uses
dataclasses, no pydantic).

- `Field(value, status, source, method, confidence, explanation, candidates)`, status in
  `extracted | inherited | not_reported | not_applicable | unresolved`. Rule: extracted/inherited need a value
  **and** a `Source`; the other statuses must not carry a value (competing values go to `candidates`).
- `Source(kind, ref, text, page, bbox)`, kinds: header, parent_header, group_header, row_label, caption, legend,
  sibling_columns, table_structure, vocabulary, sentence, previous_sentence, section, table_cell, manual.
- `ColumnInfo`, `RowInfo`, `CellRecord`, `TableRecord` (+ `observations()`), `Observation`, `ClaimFrame`,
  `Alignment`, `Verdict` (`SUPPORTED | CONTRADICTED | NOT_COMPARABLE | UNRESOLVED`).
- No separate ExperimentRecord: `TableRecord.observations()` gives one `Observation` per cell with its context
  resolved from its row and column.
- Validation (`validate()` lists errors, `check()` raises `SchemaError`), e.g. a configuration row cannot take its
  model from its own label; `CONTRADICTED` needs `context_compatibility = compatible…`; every cell must reference an
  existing row and column.
- `to_dict / from_dict / dumps / loads` with a `_type` tag; round trip is exact.
- `SUPPORTED` means "the evidence is consistent with the claim", not "the result is proven true" (module docstring).

**Tests.** `tests/test_schema.py`: 12 tests (round trip, field rules, references, verdict rule). Pass.

---

## Phase 2: table semantic understanding

**Objective.** Give each column and row of a parsed table a role, with the evidence for it.

**Codebase findings.** `tables.build_table` already gives the structure. Verified on the Plain-D^Net table: all 30
cells with the right row, column and header. `TableCell.col_header` is the column header path (top → bottom);
`TableCell.groups` are **row-group** labels (row sections such as "SVHN", "Closed", "1-shot"), not column headers.

**Implementation.** `consistency/table_semantics.py` (new), `annotate(table, vocab=None, document_id="") -> TableRecord`.

Column roles, strongest evidence first:

1. A caption definition: "mAP is the mean AP across datasets" → `aggregate_metric`, metric AP, aggregation
   "mean over datasets", source caption.
2. An aggregate header ("mAP", "Avg", "Mean"…) next to ≥ 2 dataset columns (or ≥ 3 per-category columns). Alone,
   "mAP" is the metric itself.
3. A header naming a dataset (generic dataset list) → `evaluation_dataset`. Its metric comes from the parent header,
   then the aggregate column's metric, then a single caption metric; otherwise `unresolved` (never guessed).
4. A metric header (generic metric list, "AP ped." style metric + qualifier, cost measures Params/FLOPs/time, an
   abbreviation the caption defines as a metric, a sub-header repeated under several parent headers, an ↑/↓ arrow).
5. A cited header among dataset columns ("O365 [29]" next to COCO, LVIS) → `evaluation_dataset`, low confidence.
6. ≥ 3 lower-case class-name columns → `condition` (per-category results).
7. Otherwise `unknown`, with a review flag.

Header hierarchy: a top header printed once over a block of columns ("MOT15" over FairMOT/ByteTrack × TASR/SATSR) is
given to its whole block only when the columns split into equal blocks with identical sub-headers and one top header
each; otherwise nothing is changed.

Row roles:

- `training_configuration`: a caption legend that defines the label as a training setting ("Single: single-dataset
  training"); a combination of short parts ("L+C+O+D", "C,L,O365"); the first part of such a series ("L" above
  "L+C"); a removal ablation ("w/o X", "- X").
- The **model of a configuration row is never its label**. It comes from a legend marker ("• : method w/ our
  Plain-DNet" → model Plain-DNet, variant "w/ Plain-DNet"; "◦ : method w/o our …" → model `not_reported`, variant
  "w/o …"), or from the caption's own method when all rows are configurations, or stays `unresolved`.
- What the parts of a combination stand for (L = LVIS?) is **not** guessed: `training_datasets` is `unresolved`,
  with the dataset columns starting with that letter as candidates.
- "Detic [41] L,C" → model Detic + configuration "L,C".
- `model` (method-shaped label or "Ours"), `baseline`, `experiment_condition` ("K=4", "1-shot"), `unknown`.
- Row-group labels give the row an `evaluation_dataset` (if a dataset) or a `condition`.

**Technical decisions.**
- Rules, no model: the error source is missing roles, and the evidence (caption, header vocabulary, neighbours) is
  explicit. A learned header classifier is only worth it if the reviewed pilot shows the rules below 85%.
- Generic vocabularies only. The paper's learned vocabulary (`PaperVocab` after `learn_from_tables`) is learned from
  these same headers, so it made "CCM" (a method column) a "metric" and lost a caught case (TM2-024). Removed:
  circular evidence.

**Tests.** `tests/test_table_semantics.py`: 16 tests, all pass.
- The Plain-D^Net fixture, built by hand with the structure of Table 1 of `978-3-031-72652-1_13`.
- The same rules checked on a table with other names (Cityscapes/KITTI/Avg, legend "†").
- Metric not invented without evidence; "mAP" alone is a metric; block spanning of a top header; caption
  abbreviation.
- Optional real-paper test (skips when the corpus/IR is missing): the 4 COCO observations, AP, mAP aggregate, no
  45.6/51.9 finding.

**Plain-D^Net acceptance (real paper, `annotate`):**

| Row | Cell | Training config | Model | Eval dataset | Metric (source) |
|---|---|---|---|---|---|
| r3 | 37.2 (`table-1:r3c0`) | L | Plain-DNet (legend •) | COCO | AP (caption: "mAP is the mean AP across datasets") |
| r4 | 46.0 (`table-1:r4c0`) | L+C | Plain-DNet | COCO | AP |
| r5 | 51.8 (`table-1:r5c0`) | L+C+O | Plain-DNet | COCO | AP |
| r6 | 51.9 (`table-1:r6c0`) | L+C+O+D | Plain-DNet | COCO | AP |

The mAP column is `aggregate_metric` (aggregation "mean over datasets", evaluation dataset `not_applicable`).
The model name reads "Plain-DNet": the PDF text layer loses the superscript of D^Net.

---

## Phase 2b: semantics in anchor.py

**Changes** (`consistency/anchor.py`; old behaviour stays behind `anchor.SEMANTICS = False`):

1. `anchor_claims(..., vocab=None)` builds `table_records()` and passes them to `build_rows(..., sem=)`.
   `__init__.check_paper` passes its vocab. Signatures stay backward compatible.
2. A training-configuration row is looked for only as printed (`_config_regex`: exact parts, case-sensitive). A plain
   word ("Single") or a single letter ("L") is not looked for. It is never treated as a model name. Ablation rows keep
   their "without X" regex.
3. A column whose role is metric / aggregate / dataset / category is never taken as a method column. This was the
   real cause of the Plain-D^Net false positive: "COCO" was read as a **method** column, and the sentence's "COCO"
   pinned 51.9 to the "Single" row's COCO cell (45.6).
4. Legend markers ("•", "◦") are removed from row names: all "•" rows used to share one name, "•".
5. Column scoring (`_semantic_column`):
   - +1 when the sentence names the column through a caption alias ("certified average UAP accuracy" = UCert), a
     one/two-letter metric printed as is ("best B of"), or the dataset of a dataset column.
   - +1 for an aggregate column when the sentence says mean/average and its metric.
   - The aggregate column is **excluded** when the sentence names one of the table's datasets and no aggregate cue.
6. Variant cue before a name ("By integrating Plain-Det into Sparse RCNN … 46.1%") → the value is not the plain row's.
   Removing the bogus COCO column exposed a new false positive (Sparse RCNN 43.0 vs 46.1%); this guard removes it.
7. Every pinned claim records `_pin_method`: `token`, `config_row` or `semantic:<reason>`.

**Candidate-generation fixes** ("Tab. 4a" names Table 4; names broken at a line end "MNv4- Conv-M"): implemented
behind `anchor.CANDIDATE_FIXES`, **off by default**. They add 1 caught case on Test_Matcher v2 (TM2-042) but 3 false
findings on clean synthetic papers (49 → 52: "BoPE-GAT 73.63 vs 0.07", "GAT 45.37 vs 73.64%", "GLIP 0-shot 35.4 vs
25.8%"), which breaks the acceptance rule. Open item.

Also: `research/consistency_bench/make_synth.py` spy wrapper forwards extra arguments (the new `vocab` argument
broke it).

---

## Benchmark (actual output)

Natural and synthetic kept apart. `results/<config>/` holds each run, `baselines/7302f59/` the untouched baseline.
Runner: `research/consistency_bench/run_ablation.py <SEMANTICS> <CANDIDATE_FIXES> <script> …`.

**Test_Matcher v2** (natural, 49 cases; `gt.jsonl` unchanged):

| Config | Caught (of 29) | False alarms (of 20) | Verified (of 20) | `no_column_named` |
|---|---|---|---|---|
| baseline `7302f59` | 3 | 2 | 5 | 15 |
| all switches off (check) | 3 | 2 | 5 | — (results identical to baseline) |
| **SEMANTICS (default)** | **3** | **2** | **6** | **12** |
| CANDIDATE_FIXES only | 4 | 2 | 5 | — |
| both | 4 | 2 | 6 | 10 |

With SEMANTICS, the case that changes is TM2-046 (silent → verified: the one-letter metric "B"). The false alarms are
TM2-030 and TM2-049, the same two as the baseline.

**Synthetic** (145 injected errors, 145 clean papers):

| Config | Caught | Value only | Findings on clean papers |
|---|---|---|---|
| baseline / off | 9 | 5 | 49 |
| **SEMANTICS (default)** | **9** | **5** | **49** |
| CANDIDATE_FIXES (± SEMANTICS) | 9 | 6 | 52 |

**Plain-D^Net paper** (`978-3-031-72652-1_13`):
- Baseline: 1 contradiction (45.6 vs 51.9%, model "COCO"), 2 supported.
- SEMANTICS: 0 findings, 0 supported.

The 2 lost supports: one was wrong (46.1% pinned to 46.0, a cell of another experiment). The other was right by
chance: "single-dataset … 33.6% on LVIS" was pinned through "LVIS" read as a method. The "Single" row is no longer
found from the word "single".

**Tests**: 127 passed (99 existing + 12 schema + 16 table semantics, including the real-paper test).

**Header-role accuracy**: **not measured yet.** `pilot/header_roles.jsonl` holds predictions only; accuracy needs the
human review of `pilot/header_review.csv` (`pilot/eval_header_roles.py --split heldout`).

### Acceptance criteria

| Criterion | Result |
|---|---|
| 99 existing tests pass | yes (127/127 with the new ones) |
| Plain-D^Net: 4 COCO observations map correctly | yes (table above, unit + real-paper test) |
| mAP separate from COCO AP | yes |
| 51.9 vs 45.6 false positive eliminated | yes |
| `no_column_named` decreases on v2 | yes, 15 → 12 |
| False alarms ≤ 2/20 | yes, 2/20 (unchanged) |
| Clean synthetic findings ≤ 49 | yes with the default config (49); **no** with CANDIDATE_FIXES (52), hence off |
| Header-role accuracy vs human review | **pending human review** |

Detection on v2 did not improve (3/29). The semantic layer removes wrong pairings (the Plain-D^Net false positive) and
adds one verification, but the large remaining groups are multi-value sentences, context in another sentence, and
text↔text without a table. Those belong to Phase 3.

---

## Pilot annotation (Decision A)

`research/consistency_bench/pilot/`:

- 46 papers with tables (of 49 cases), 255 tables, 1466 columns, 1929 rows.
- Document-level split (sha1, seed 7): dev 21 papers, held-out 25.
- Review sample: 60 tables (326 columns), half dev, half held-out.

Predicted column roles: metric 594, unknown 760 (267 with an empty header from table reading), condition 96,
evaluation_dataset 13, training_configuration 2, aggregate_metric 1.

Review groups in `header_review.md`:

| Group | Columns |
|---|---|
| Low confidence | 860 |
| Multi-level headers | 471 |
| Aggregate | 1 |
| Ambiguous dataset/metric | 17 |
| Training configuration | 2 |
| Unknown | 760 |

`context_annotations.jsonl` is created empty (Phase 3), with one validated example line
(`context_annotations.example.json`). `Test_Matcher_v2/gt.jsonl` is untouched.

---

## Remaining limitations

- 760 / 1466 columns stay `unknown`. 267 of them have an empty header (table reading, Phase B); many others are
  abbreviations not in the generic lists ("C100", "IN100", "B-4", "SPL").
- Few dataset/aggregate columns in the v2 corpus (13 / 1), so the strongest rules rarely fire there.
- The paragraph ↔ table alignment of the Plain-D^Net progression sentence ("from 37.2% to 46.0%, 51.8%, and 51.9%")
  is **not** done. It needs a claim frame with ordered observations (Phase 3). Today the sentence produces no claim
  (no false finding, no support).
- CANDIDATE_FIXES regress clean synthetic findings; the separator change (`{0,2}`) is the likely cause and must be
  narrowed before it can be enabled.
- Header-role accuracy is unmeasured until the human review.

## Recommendation for Phase 3

Claim frames for multi-value sentences, with ordered observations ("from A to B, C, D", "X and Y on D1 and D2
respectively"):
- 10 of the 41 v2 non-successes are `list_ambiguous` / `ambiguous_cell` / `from_to`.
- A further 12 have no candidate (context in another sentence).

Align a frame to a table **column** read by `table_semantics`: an ordered list of values equal, in order, to the
configuration rows of one dataset column. Only an exact ordered match counts; anything else stays unresolved.
Prerequisite: the human-reviewed header roles (≥ 85% on held-out) and a first batch of `context_annotations.jsonl`.


---

## Phase 3: multi-observation claim frames and table evidence alignment

### Verified starting point (re-run at the start of Phase 3)

- 127/127 tests.
- `anchor.SEMANTICS = True`, `anchor.CANDIDATE_FIXES = False`.
- Test_Matcher v2 with semantics: 3/29 caught, 2/20 false alarms, 6 verified.
- Synthetic: 9 caught, 49 findings on clean papers.
- With all switches off (`p3_base`), the per-case v2 results are identical to `baselines/7302f59`.

### 3A: error analysis (`research/consistency_bench/phase3/`)

Scripts:
- `collect_cases.py` dumps, per case: the sentence(s), the other side, the results, every anchor trace reason, and the
  tables holding the other value with their semantic roles. Output: `cases_raw.jsonl`.
- `error_analysis.py` combines these facts with a hand diagnosis per case (written after reading each sentence, table
  and trace) and writes `error_analysis.csv`. Columns: case_id, paper_id, sentences, relevant_table,
  expected_behavior, actual_behavior (baseline / 2b / Phase 3), root_cause, failing_pipeline_stage,
  required_capability, confidence_in_diagnosis, note.

What the "41 failures" are:
- 26 missed inconsistent cases, 13 consistent cases left silent, and 2 false alarms (baseline).
- They are not 41 errors of one kind.
- The causes **overlap**: 33 of the 41 cases have several causes, 8 have one.

| Root cause (overlapping) | Cases |
|---|---|
| multi_value (several related numbers) | **29** |
| missing_context (method/dataset/metric not in the sentence) | 11 |
| table_alignment (variants, twins, cross-table) | 10 |
| text_text (needs a direct sentence-sentence comparison) | 8 |
| semantic_role (wrong Phase 2 role) | 5 |
| value_context | 5 |
| table_structure (headers / row labels lost) | 4 |
| parsing (sentence fragment) | 4 |
| candidate_gen | 3 |
| annotation (doubtful case: TM2-014, TM2-021, TM2-005 terminology) | 3 |
| numeric (bound claim, TM2-040) | 1 |

**Correction of the Phase 0 figure.** "10 multi-number failures" counted only the anchor trace reasons
`list_ambiguous` / `ambiguous_cell` / `from_to`; that count is confirmed (10). Reading the sentences shows that 29 of
the 41 cases involve a multi-value sentence. 10 was an undercount.

**New Phase 2 defects found.** These rows are wrongly read as training configurations: "SCCAN (ICCV’23) [45]",
"DB + CNN" (CONFIG_RE accepts it), and "OpenKD +T". Not fixed here (Phase 2 scope), recorded in the CSV.

### 3B–3D: implementation

`consistency/claim_frames.py` (new). It reuses `schema.ClaimFrame / Observation / Field / Alignment`; the only schema
change was made in Phase 2.

- **Frame building** (`build_frame`). The pattern decides the mapping, never the position alone:
  - `numerical_range`: never aligned.
  - `from_to_comparison` / `performance_progression`: the order of the values is recorded.
  - `explicit_model_comparison`: "A achieves x, while B achieves y" (method before each value), or "x vs y" with two
    methods named in that order.
  - `multi_dataset_result`: a name bound to each value ("x on JD", "x for box AP", "83.0 mIoU and 67.2 PQ"), or
    "x, y on A, B, respectively" (names list of the same length).
  - `aggregate_result`: an "average / mean" cue.
  - `ordered_list`: values without names, stays unmapped.
  - `single_result`, `unknown`.
- Each observation keeps its span, its own context, and its mapping source.
- **Shared context**, from the sentence:
  - Evaluation vs **training** dataset by the cue "training on …".
  - Metric, excluding metric words inside method names (the "MAE" in "ViC-MAE").
  - Method = the only one named before the values, or "our method" → the Ours row.
- **Context boundary** (3D): the previous sentence of the **same paragraph** may give a metric or an evaluation
  dataset only (`inherited`, source `previous_sentence`, confidence ≤ 0.6). It never gives a method, a split or a
  training configuration. A split is never inferred.
- **Alignment** (`align_frame`), in stages:
  - Candidate tables: a named "Table N" restricts them.
  - Context compatibility (`_cell_ok`): a stated dataset / metric / condition must be found in the column; a known
    different one rejects the column.
  - Row + column.
  - Numerical check.
  - An `Alignment` record.
- **Ordered series** (progression / unmapped list, ≥ 3 values) are aligned to consecutive rows of ONE column, and only
  when all of these hold:
  - the sentence names a compatible dataset or metric;
  - the rows are consecutive and in one row group (same model variant);
  - all values are equal, or all but one, and that one is a typo-like near miss;
  - exactly one column/window fits.
- **Single observations**: exactly one best-supported cell that satisfies everything the observation states. A far
  value is not claimed (anchor decides).
- **A value with no context of its own** in a multi-value sentence can only be SUPPORTED, never paired as a
  contradiction. This was added after a real wrong pairing: TM2-038, "AM and AMT … 82.5 and 82.8, respectively".
- **Context from the aligned cells**: model, metric and dataset are added to the frame only when all aligned cells
  agree; training configuration and variant are added per observation. They are `inherited`, source `table_cell`.
- **Integration** (`__init__.check_paper`): aligned observations become text claims pinned to their cell, in the same
  shape as anchor.py claims. They are added only where anchor did not pin the value. The numerical verdict is the
  existing `checker.check` (no new numerical logic).
- Switches: `claim_frames.ENABLED / ORDERED / PREV_CONTEXT` (all on by default).
- `run_ablation.py` takes `frames=E,O,P`.

Plain-D^Net acceptance (real paper `978-3-031-72652-1_13`, `check_paper`):
- One `performance_progression` frame with 4 observations.
- 37.2 → `table-1:r3c0` (L), 46.0 → `r4c0` (L+C), 51.8 → `r5c0` (L+C+O), 51.9 → `r6c0` (L+C+O+D), method
  `ordered_series_to_column`, all 4 SUPPORTED.
- Shared context: model FooNet/Plain-DNet (inherited from the legend via the cells), evaluation dataset COCO
  (sentence), training dataset LVIS (sentence, "training on"), metric AP (caption, via the cells).
- No cell of the mAP column is used, and the 45.6 / 51.9 false positive does not return.

### Tests

`tests/test_claim_frames.py`: 22 tests.
- Each claim type.
- The progression frame and its round trip.
- The Plain-D^Net mapping and shared context.
- A typo inside a series; a series with two errors stays unaligned; a series without dataset/metric stays unaligned.
- A range is never aligned; the same value in another context is not aligned.
- respectively; method-per-value with a typo; the aggregate column only for an aggregate statement; an unknown method
  is not aligned.
- Previous-sentence context: same paragraph only; split and configuration never inferred.
- The ENABLED switch; the real-paper paragraph (skips without the corpus).

**Full suite: 149 passed** (127 + 22).

### Benchmarks (actual output, `research/consistency_bench/results/p3_*`)

Natural and synthetic are kept apart.

**Targeted multi-observation benchmark** (`phase3/eval_targeted.py`; 17 hand-written DEVELOPMENT fixtures; labels by
construction, results in `phase3/targeted_results.json`):

| Measure | Value |
|---|---|
| Claim-type accuracy | 17/17 |
| Observation P / R / F1 | 1.0 / 1.0 / 1.0 |
| Exact observation-count accuracy | 17/17 |
| Alignment precision / recall (26 expected value→cell pairs) | 1.0 / 1.0 |
| Exact cell accuracy | 26/26 |
| Verdict accuracy | 1.0 |
| Cases with a wrong alignment | 0 |

These fixtures were used while writing the rules (dev). They show that the rules do what they claim on these
structures; they are **not** evidence of generalisation. Two fixtures had to use "DeiT-S" instead of "Swin-T": anchor's
method-name rule does not accept "Swin-T" (a pre-existing limit, recorded below).

**Ablation**:

| Config | v2 caught /29 | v2 false alarms /20 | v2 verified | Synth caught /145 | Clean-paper findings /145 |
|---|---|---|---|---|---|
| 1. baseline (`p3_base`) | 3 | 2 | 5 | 9 | 49 |
| 2. + table semantics (`p3_sem`) | 3 | 2 | 6 | 9 | 49 |
| 3. + ClaimFrame builder only (frames built, nothing aligned) | = 2 by construction: frames alone change no claim | | | | |
| 4. + frames + single-observation alignment (`frames=1,0,0`) | 3 | 2 | 6 | 10 | 48 |
| 5. full Phase 3 (`frames=1,1,1`, default) | 3 | 2 | 6 | **11** | **48** |

Synthetic changes from 2 → 5, checked one by one:
- `978-3-031-72652-1_13`: the error injected inside the progression sentence (37.2 → 37.5) is caught. Finding:
  "L · COCO [19]: 37.2 vs 37.5%", via the ordered series.
- `978-3-031-73223-2_25`: one clean-paper false finding removed ("GOEmbed · OmniObject3D · FID: 22.12 vs 9"). On the
  injected copy, the error is now paired with its real cell ("22.12 vs 22.21").

Test_Matcher v2 did not change. An earlier run of the full config had TM2-038 as `value_only`, a wrong pairing (82.5
pinned to the AMT row); the "shared-only" rule above removed it.

### Acceptance

| Criterion | Result |
|---|---|
| 127 previous tests still pass | yes (149/149 with the new ones) |
| Plain-Det: one frame, 4 observations, mapping L / L+C / L+C+O / L+C+O+D, shared Plain-DNet / COCO / AP | yes (unit + real-paper test) |
| mAP and AP stay distinct | yes |
| 45.6 / 51.9 false positive does not return | yes |
| Table semantics on, candidate fixes off | yes |
| Clean synthetic findings ≤ 49 | yes, 48 |
| Natural false alarms ≤ 2/20 | yes, 2/20 |
| No regression of the numerical verification | yes: the checker is unchanged; v2 per-case results with frames are identical to Phase 2b |

**Not achieved:** detection on Test_Matcher v2 did not improve (3/29). Per the 3A analysis, the multi-value cases of
v2 fail for reasons the frame cannot remove alone:
- the table really is ambiguous: "3D-LLM" has 3 variant rows; MNIST(MLP)/(CNN) columns; several "Ours" rows;
- context lies in another sentence or table;
- the sentence is a fragment;
- the pair is text-text.

The frames parse most of them correctly (e.g. TM2-045 respectively MNIST / CIFAR-10 / Shakespeare) and then correctly
refuse to guess.

### Blocked / not measured

- Header-role accuracy and context-annotation accuracy: no human-reviewed labels yet (`pilot/header_review.csv` all
  `pending`, `pilot/context_annotations.jsonl` empty). Guideline: `pilot/CLAIMFRAME_GUIDELINE.md`.
- Natural claim-extraction metrics (claim-type accuracy, observation F1 on real sentences): need those annotations.
  Only the dev fixtures are measured.
- Evidence-localisation accuracy: not measured. The aligned claims carry the sentence span boxes and the cell bbox,
  but there is no ground-truth box set yet.

### Remaining limitations

- Variant disambiguation (rows that differ by backbone, pre-training data, α, "+ X"): the largest group after
  multi-value.
- Text ↔ text comparison of two sentences without a table cell.
- Method context from another sentence is deliberately not inherited.
- Wrong Phase 2 roles found by 3A: "DB + CNN", "SCCAN (ICCV’23)", "OpenKD +T" read as configurations.
- anchor's method-name shape rule rejects names like "Swin-T", so such rows are never candidates.
- Sentence fragments from the document layer (4 cases).

### Recommendation for Phase 4

1. Human review of the header-role sample and a first batch of context annotations (dev/held-out by paper). Every
   later number depends on it.
2. Row-variant resolution: match the qualifiers a sentence states ("with Swin-T", "pre-trained on IN1K+K710", "when
   α = 0.1", "+ B-TTDM") to the row's label parts / configuration. This is where the most remaining cases lie (10
   table_alignment + 5 value_context).
3. Text ↔ text frames: compare two frames whose observations share all known context, to target the 8 text_text
   cases.
4. Narrow the Phase 2 CONFIG_RE (e.g. require ≥ 2 rows of the same combination pattern) to fix the 3 wrong roles.


---

## Phase 4: variant-aware experiment identity and cross-text consistency

### Audit (re-verified at the start)

- 149/149 tests.
- Phase 3 results in `results/p3_full`: v2 3/29 caught, 2/20 false alarms; synthetic 11 caught, 48 findings on clean
  papers.
- `gt.jsonl` sha1 `589c50fb…`, unchanged at the end of Phase 4.
- The 3A taxonomy was re-checked (29 / 11 / 10 / 8 / 5 / 4 / 3, overlapping).

Cases solvable with the evidence that exists (`phase4/dump_variants.py`):

| Case | What decides it | Outcome expected |
|---|---|---|
| TM2-010 | the sentence names the row's pre-training data "IN1K+K710+MiT" | resolvable |
| TM2-049 | "B-TTDM with DDPM-IP" = the "+ B-TTDM" row under DDPM-IP | resolvable (also a false alarm source) |
| TM2-035 | "(451.9 versus 606.9) on 16-Lines": condition after the pair | resolvable |
| TM2-045 | dataset blocks "MNIST FedFa…", "CIFAR-10 FedFa…" in the row labels | partly (table has more columns) |
| TM2-002 | "same tuning dataset" refers to the other method's variant | must stay ambiguous |
| TM2-032 | "our network" = GLNet-W32 or -W48 | must stay ambiguous |
| TM2-017 | "one-stage" vs the label "without Two-Stage" | must stay ambiguous (needs a synonym) |
| TM2-004 | "GLIP [37]" vs row "GLIP-T [18]" (another citation) | not the same method |
| TM2-043 | α values lost by the table reading ("α = with ATM") | not solvable here |

### 4B: experiment identity (no new schema class)

Identity lives in the existing `RowInfo` fields (`model`, `model_variant`, `training_configuration`,
`evaluation_dataset`, `condition`, each a `Field` with status + source). It is filled by
`table_semantics._row_identity` (switch `IDENTITY`) from the row label:

| Pattern | Identity |
|---|---|
| Label parts beyond the method ("Deformable DETR \| Swin-T \| without Two-Stage") | `model_variant` |
| A parenthesised part ("3D-LLM(full+sr)") | `model_variant` |
| Hyper-parameters after "\|" ("FCFL\| α =0.3, r =0.4") | `model_variant` |
| First label part as the method ("MAE [34] \| IN1K") | `model` = MAE |
| Additive row ("+ B-TTDM" under "DDPM-IP") | `model` inherited from the row above (source = that row), variant "+ B-TTDM" |
| Dataset blocks: "<X> <method>\| …" heads that repeat the same method with different X, ≥ 1 X a known dataset | `evaluation_dataset` of the block's rows (inherited, source = head row); "Shakespeare" is accepted as a block name because the other heads are known datasets |

`table_semantics.identity_tokens(row)` gives (method key, descriptor words).

Variant-aware alignment (`claim_frames`, switch `VARIANTS`):
- Observations are matched against **every** table row (`table_entries`), not only the rows the anchor's name rules
  build.
- Method check: the anchor's name regex of that row, OR the identity (method key, a variant part named — "B-TTDM",
  the configuration, or "our method" / the paper's own name for an Ours row).
- Ranking: the descriptor words of a row said in the sentence add to its score. A tie between rows leaves the value
  unaligned and records `comparison["ambiguous"]`. The first row is never chosen, and nothing is reported from an
  ambiguous match.
- Sentence side:
  - Two method names that are one experiment ("B-TTDM with DDPM-IP") → `model` + `model_variant`.
  - Words naming exactly one variant row of the named method → `model_variant` (method `variant_words_in_sentence`).
  - A dataset split off a row label ("CIFAR-10" of "CIFAR-10 FedFa") is not a method mention.
  - Row base names are used only as a fallback when the anchor names nothing. The fallback was added because a base
    name "DFM" made a resolved "GOEmbedFusion" ambiguous and brought back a false finding.
  - Header-style metric next to a number ("47.3 AP", "an AP of").
  - A name after a vs-pair applies to both values ("… on 16-Lines").

### 4D: row-role refinement (`table_semantics`, switch `REFINE`)

| Label | Before | After | Rule |
|---|---|---|---|
| SCCAN (ICCV’23) [45] | training_configuration | model | a citation / venue marks a published method |
| SCCAN + AENet | training_configuration | model SCCAN, variant "+ AENet" | first part is the method of another row |
| OpenKD +T | training_configuration | model OpenKD, variant "+T" | method-shaped head + parts ≤ 3 chars |
| OpenKD | training_configuration | model | the "first part of a series" rule now needs a short part (≤ 3 capitals) |
| DB + CNN | training_configuration | unchanged | combinations of a shared part with surrogates; no row is "DB" (negative test) |
| L, L+C, … (Plain-D^Net) | training_configuration | unchanged | negative test |

The CNN case (TM2-003, "with the CNN surrogate") is not aligned: the sentence names the distinguishing part only, and
no rule maps "CNN" to "DB + CNN" without the shared part. Recorded as a limitation.

### Sentence segmentation (`document.split_sentences`)

Root causes of the 4 fragments:
- TM2-023 / TM2-028: a space before the abbreviation's period in the PDF text ("vs .").
- TM2-030: a split inside an open parenthesis after "Aug.".
- TM2-039: a layout block boundary, not the splitter (not fixable there).

Fixes: `SEG_FIX` (abbreviation with a spaced period) and `SEG_PAREN` (no split inside an open parenthesis). Offsets
are unchanged, only split decisions.

Both are **off by default**, measured:
- `SEG_FIX` joins TM2-023/028 correctly, but on Test_Matcher v2 it adds a false alarm (TM2-011: 1/20 → 2/20) and one
  clean synthetic finding (48 → 49).
- `SEG_PAREN` adds two clean findings ("1p-frac w/ Aug. 88.9 vs 88.2", "T-MAE 46.78 vs 55.28").

The joined sentences are right; they expose wrong anchor pins downstream. Fix those first (Phase 5).

### 4C: cross-text comparison (`consistency/crosstext.py`, switch `ENABLED`)

Pairs of observations from different sentences, compared only through experiment identity:

| Dimension | Rule |
|---|---|
| Method, metric, evaluation dataset | required on both sides, equal |
| Variant (model_variant / configuration / condition) | equal sets |
| Aggregation | equal or absent on both |
| Split | equal when stated; "not reported on either side" is allowed but written in the outcome |

A field known on both sides and different → `not_comparable`. A required field missing on one or both sides →
`unresolved`, never treated as equal.

Values: equal within rounding (`anchor.num_agree`) → `consistent`; typo-like (`near_miss` / one digit off) →
`inconsistent` → finding `C-TXT-01` (needs_review). Same identity with a different value stays `unresolved` (no
finding).

Alignment and verdict stay separate (frames → identity → outcome), and checker.py is unchanged. All outcomes are in
`consistency.json` under `cross_text` (additive key; 1.0 fields unchanged).

### 4A: annotation workflow (`research/consistency_bench/pilot/`)

| File | Role |
|---|---|
| `make_claim_review.py` | 495 machine-proposed frames (sentences with ≥ 2 values) of the v2 papers → `claim_review.jsonl`, with `split`, `review_status = pending` |
| `validate_annotations.py` | Checks header_review.csv and context_annotations.jsonl (statuses, roles, split = paper split, schema validation, spans, evidence format, verdict labels); prints blocked evaluations; exit 1 on invalid data |
| `eval_claims.py` | Benchmark F (claim type, observation P/R/F1, exact identity, evidence cell, unresolved / ambiguity) on reviewed held-out lines; prints BLOCKED otherwise |
| `README.md` | The review steps |

Current state (validate_annotations.py):
- header roles: dev 707 / held-out 759, all `pending`;
- claim frames: 0 reviewed.

**Benchmark F and every accuracy on human labels are BLOCKED.** No number is reported.

### Tests

`tests/test_phase4.py`: 25 tests.
- Roles: 2 positive, 2 negative.
- Identity: variant tokens, additive row, dataset blocks.
- Variant alignment:
  - three 3D-LLM variants with no descriptor → ambiguous;
  - the descriptor picks the row (typo case);
  - pre-training data;
  - base + variant mentions;
  - dataset blocks;
  - switch off.
- Cross-text: typo → inconsistent with finding; equal → consistent; other dataset / other method → not_comparable;
  missing dataset → unresolved.
- Segmentation, with the switches on.

**Full suite: 172 passed.**

### Benchmarks (actual output; natural and synthetic apart)

**A–C. Ablation**, `results/p4_*`, runner `run_ablation.py … set=mod.FLAG=…`:

| Config | v2 caught /29 | v2 false alarms /20 | v2 verified | Synth caught /145 | Clean findings /145 |
|---|---|---|---|---|---|
| 1. Phase 3 (all Phase 4 switches off) | 3 | 2 | 6 | 11 | 48 |
| 2. + variant identity | 5 | 1 | 7 | 13 | 48 |
| 3. + cross-text | 6 | 1 | 7 | 13 | 48 |
| 4. + row-role refinement (= **default**) | **6** | **1** | **7** | **13** | **48** |
| 5. + SEG_FIX (not default) | 6 | 2 | 7 | 13 | 49 |

Config 1 reproduces `p3_full` case by case.

v2 changes (2 → 4):
- TM2-010 missed → caught (variant).
- TM2-035 missed → caught (condition after the pair).
- TM2-049 false alarm → verified (the "+ B-TTDM" row).
- TM2-005 missed → caught (cross-text: "Def-DETR · COCO · mAP: 51.9 vs 51.0").

Synthetic changes:
- New catches: "+ B-TTDM · FID 6.69 vs 6.89" and "IN1K+K710+MiT · AP Mask 46.9 vs 46.2".
- Clean set: one existing false finding changes label, another loses a wrong value; the total stays 48.

**D. Variant resolution** (`phase4/eval_targeted4.py`, 13 dev fixtures, 18 values; `phase4/targeted4_results.json`):

| Measure | Value |
|---|---|
| Exact cell accuracy on resolvable values | 11/13 = 84.6% |
| Ambiguous values kept unaligned | 5/5 |
| Wrong alignments | 0 |
| Unresolved rate on resolvable values | 15.4% |

The 2 misses are conservative: "Pre-trained on IN1K+K400" and "GLNet-W48 … PA-MPJPE" (metric not in the vocabulary,
single column).

**E. Cross-text** (9 dev pairs):

| Measure | Value |
|---|---|
| Outcome accuracy | 8/9 |
| False "inconsistent" | 0 |
| Error | "AR" not a known metric → unresolved instead of not_comparable |

**F. Human-reviewed held-out**: BLOCKED (no reviewed data).

The Phase 3 targeted benchmark still passes 17/17 (`phase4/targeted3_regression.json`).

Not measured: evidence-localisation accuracy (no ground-truth boxes) and exact experiment-identity accuracy on natural
data (needs F).

### Acceptance

| Criterion | Result |
|---|---|
| All tests pass | 172/172 (the one changed expectation is the segmentation test, now run with the switch on) |
| Plain-Det | unchanged (unit + real-paper tests pass) |
| Numerical verification | checker.py unchanged; the Phase-4-off config reproduces Phase 3 case by case |
| Clean synthetic findings ≤ 48 | 48 (default) |
| Natural false alarms ≤ 2/20 | 1/20 (default) |
| Ambiguous rows rejected, not guessed | yes (fixtures: 5/5 kept, 0 wrong; TM2-002/032/017 stay unaligned) |
| Cross-text distinguishes comparable / not comparable | yes (fixtures; 0 false inconsistent) |
| Accuracy only on human labels | yes: no human-label accuracy reported (blocked) |
| gt.jsonl and baselines unchanged | yes (sha1 checked; `baselines/7302f59` untouched) |

### Error analysis

`phase4/error_analysis_p4.csv` adds a `phase4_result` column to the 41 cases. Successes now:
- TM2-005, TM2-010, TM2-035 (caught);
- TM2-046, TM2-049 (verified).

### Remaining limitations

- Sentence joining exposes wrong anchor pins (SEG_FIX / SEG_PAREN stay off until anchor's pins on such sentences are
  fixed).
- Variant words that only name the distinguishing part ("the CNN surrogate" → "DB + CNN").
- Synonyms between sentence and label ("one-stage" ↔ "without Two-Stage").
- Implicit references ("the same tuning dataset").
- Cross-text needs method + metric + dataset on both sides; most v2 text-text pairs lack one of them (TM2-012, 016,
  027, 034, 044).
- Header-role and claim-frame accuracy remain unmeasured until the human review.

### Recommendation for Phase 5

1. **Human review first**: the 60-table header sample and ~100 claim frames from `claim_review.jsonl` (half held-out).
   Then run benchmark F.
2. Make the anchor's pins variant-aware (the frame identity is already there): the remaining clean-paper findings and
   the SEG_FIX regressions come from anchor pins to the plain row of a variant family.
3. Then re-enable SEG_FIX / SEG_PAREN and measure again.
4. Synonym table for condition descriptors (one-stage / two-stage, w/ / w/o, from scratch / pre-trained), derived from
   the dev split only.


---

## Phase 5: variant-aware anchor pins, condition synonyms, sentence fixes re-measured

### 1. Human review: BLOCKED

`validate_annotations.py`:
- header roles: dev 707 / held-out 759, all `pending`;
- claim frames: 0 reviewed.

`eval_header_roles.py` and `eval_claims.py` print BLOCKED.

No accuracy against human labels is reported, and no label was created by the system. This step needs the reviewer
(workflow: `pilot/README.md`).

### 2. Variant-aware anchor pins (`anchor.py`, switch `VARIANT_PINS`, on)

`_variant_doubt` runs before anchor pins a **mismatch** (never a match) to a row. Rows with the same method and
other descriptors (`table_semantics.identity_tokens`) are that row's variant family. The pin is dropped when:
- `variant_sibling_named`: the sentence states a sibling's descriptor and not this row's; or
- `variant_not_named`: this row has descriptors, the sentence states none of them, and siblings exist.

A plain row of a family (no descriptor: the method itself) stays usable. Example test: with three Deformable DETR
variants and no variant named, Phase 4 pinned "41.8" as a typo of the Swin-T row's 41.9; Phase 5 does not.

### 3. Condition synonyms (`table_semantics.CONDITION_SYNONYMS`, switch `SYNONYMS`, on)

A short generic list, not derived from any test case:
- one-stage / single-stage → without two-stage;
- two-stage → with two-stage;
- from scratch ↔ without pre-training;
- w/o ↔ without, w/ → with.

`expand_conditions()` adds the canonical wording to the sentence words used for descriptor matching, in claim frames
and in the anchor guard. Measured effect on both benchmarks: none (kept, documented).

### 4. Sentence fixes re-measured with the anchor guard

| Config | v2 caught /29 | v2 false alarms /20 | Synth caught | Clean findings |
|---|---|---|---|---|
| Phase 4 default (`p5_off` = `p4_refine`, identical case by case) | 6 | 1 | 13 | 48 |
| + VARIANT_PINS (`p5_pins`) | 6 | 1 | 13 | **46** |
| + SYNONYMS (`p5_syn`, **default**) | **6** | **1** | **13** | **46** |
| + SEG_FIX (`p5_seg`) | 6 | 2 | 13 | 47 |
| + SEG_FIX + SEG_PAREN (`p5_seg_paren`) | 6 | 2 | 13 | 48 |

- **Removed** clean-paper false findings, both anchor pins to an unnamed variant: "CyCTR · VGG16 · 1-shot: 58.0 vs
  4.8%" and "DINO · 2017val/test-dev: 62.5 vs 46.7". No caught error was lost.
- **SEG_FIX / SEG_PAREN stay off.** The guard removes part of their clean-paper cost, but on v2 they still turn
  TM2-011 (consistent) into a false alarm (1/20 → 2/20) and add no detection. Next step: the TM2-011 pin on the joined
  ViC-MAE sentence (a list of pre-training datasets).

### Tests

`tests/test_phase5.py`: 7 tests.
- An unnamed variant blocks a mismatch.
- A match is still supported.
- A sibling named blocks the plain row.
- The plain row stays usable.
- The switch off reproduces the Phase 4 guess.
- Synonyms; a synonym never selects the two-stage row.

**Full suite: 179 passed.**

Targeted dev fixtures are unchanged: Phase 3 17/17; Phase 4 variants 11/13 exact, 0 wrong, 5/5 ambiguity kept;
cross-text 8/9, 0 false inconsistent.

### Acceptance (default config)

| Criterion | Result |
|---|---|
| Tests pass | 179/179 |
| v2 false alarms ≤ 2/20 | 1/20 |
| Clean synthetic findings ≤ 48 | 46 |
| No detection lost | v2 6/29, synth 13 (= Phase 4) |
| gt.jsonl and baselines unchanged | yes |
| Human-label accuracy | BLOCKED (not reported) |

### Summary since the baseline (`7302f59` → Phase 5 default)

| Measure | 7302f59 | Phase 5 |
|---|---|---|
| Test_Matcher v2 caught | 3/29 | 6/29 |
| Test_Matcher v2 false alarms | 2/20 | 1/20 |
| Test_Matcher v2 verified | 5/20 | 7/20 |
| Synthetic caught | 9/145 | 13/145 |
| Findings on 145 clean papers | 49 | 46 |

Caution:
- Test_Matcher v2 (49 cases) has been looked at throughout development. It is a **development** benchmark, not
  held-out.
- The held-out pilot split is untouched, and unlabelled.

### Remaining limitations

- Human review not done: no held-out accuracy of header roles, frames, identity or evidence.
- Sentence joining still exposes one natural false alarm (TM2-011).
- Implicit references ("the same tuning dataset") and variants named only by their distinguishing part ("the CNN
  surrogate") are left unresolved.
- Text-text pairs lacking metric or dataset on one side stay unresolved.

### Recommendation for Phase 6

1. Human review of the 60-table sample and ~100 frames, half held-out. Then the first held-out numbers (F).
2. Fix the TM2-011 pin, then re-enable SEG_FIX.
3. Build a held-out natural benchmark (new LNCS papers not in Test_Matcher v2) before further rule work, so that the
   next gains are measured on data not used to write the rules.

---

## Phase 6: cell facts (`cell_facts.py`, switch `GATE`, on)

Each numeric cell is now one `CellFact`. It carries the row path, the column path, model, variant, dataset, metric
and condition (from table semantics; the group headers stand in when there is no semantic dataset).

An anchor **mismatch** is kept only when its cell is the single compatible fact of its method (`gate`). It is dropped
when:
- `fact_conflict:<field>`: the sentence names a sibling's dataset, condition or variant;
- `fact_value_elsewhere`: an equally compatible cell holds the stated value;
- `fact_not_unique`: several cells are equally compatible.

Misprints (typo rescue) are checked for conflicts only. Matches are never gated.

Explanations: every pinned claim ends with "Ô so sánh: Table N · hàng Rr (…) · cột Cc (… › …) = v". Locations show
`Rr·Cc`. The report has `grid` per table and `cell_fact` per table claim; the web "Bảng" view highlights the cell.

| Config | v2 caught /29 | v2 false alarms /20 | v2 verified | Synth caught | Clean findings |
|---|---|---|---|---|---|
| Phase 5 default (`p6_off` = `p5_syn`) | 6 | 1 | 7 | 13 | 46 |
| + GATE (`p6_gate`, **default**) | **6** | **0** | **7** | **13** | **39** |

Detection is unchanged; the remaining v2 false alarm (E group) and 7 clean-paper findings are removed.

Tests: `tests/test_cell_facts.py` (6). gt.jsonl sha1 is unchanged. As before, v2 is a development benchmark; human
review is still blocked.
