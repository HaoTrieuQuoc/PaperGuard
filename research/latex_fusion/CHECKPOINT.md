# Checkpoint — PDF + LaTeX fusion, steps 3–5

**Status 2026-11-20: DONE.**
- All 40 test papers ran, and step 5 is scored on val and test.
- The results and caveats are in `README.md` (section "Results on the 40 test pairs").
- What is still open: a human review of the labels and the false-alarm judgements.
- The notes below are the history of the pause.

(paused 2026-11-20 07:20)

Everything is paused; no process is running. Nothing is committed.

## Done (on disk)

| What | Where | State |
|---|---|---|
| Step 3: E1/E2/E3 error-injection run on the 40 test pairs | `results/test_v1/runs/*.json` | 39/40 papers done (cached per paper) |
| Step 5: mention candidates | `../datasets/LatexPDF_v1/gold/{val,test}/candidates.jsonl` | val 187 mentions, test 274 |
| Step 5: labels (`checked_by = claude`, NOT human-verified) | `labels/{val,test}_labels.txt` → `gold/<split>/labels.jsonl` (`make_labels.py`) | val 187 (160 R, 85 linked), test 274 (146 R, 48 linked) |
| Claude-check of the clean-paper findings (39 test papers) | this file (below) | 43/43 judged false alarms |
| Scripts | `build_gold.py`, `score_gold.py`, `make_labels.py` | new, uncommitted |

Clean-paper findings on 39 papers: pdf 12, latex 16, fused 15. All 43 were judged false alarms by Claude (not by a human). Examples:
- the ratio "×31.7" compared with a storage size;
- fps compared with a frame count;
- "pp" gains compared with a cell from a different experiment.

## Update 2026-11-20 (resumed)

- **72989-8_10 does not hang.** The TTG cross-encoder in `ttg_linker.scores` runs on CPU, and its cost is mentions × cells. One `check_paper` call in latex mode takes about 210 s; pdf mode takes longer still. Each paper needs 18 calls. The paper is now running alone (`results/test_v1_last.log`).
- **The 0-claim pdf case is not a harness bug.** The PDF table parser found 0 cells (`n_table_cells: 0`, 0 aligned cells), so everything ends as `no_metric`. Fused mode adds nothing either, because it only fixes PDF tables that already exist.
  - Affected: **0/40 test papers**; 3/20 val papers (72624-8_19, 72920-1_26, 73242-3_6).
  - E1/E3 test results are therefore not affected.
  - Design limit to note in the report: fusion does not add a LaTeX table when the PDF has none.
- The old predict hang was RAM exhaustion: two copies of the test job were running alongside the eval run. Predictions are now rerun with 1 worker: test first, then val.

## Not done

1. **Test run, last paper `978-3-031-72989-8_10`.**
   - It ran for over 7 h (about 26 000 s CPU) without finishing, so something in that paper is pathological. Find out why before rerunning.
   - Resume command (cached papers are skipped): `python eval_consistency.py run --split test --workers 1 --out results/test_v1`
   - `summary.json` is written at the end of `run`.
2. **Step 5 predictions (`score_gold.py predict`) — open bug.**
   - The background jobs hung for 4.5 h. Two copies of the test job were running and RAM was full (0.1 GB free) — that was the hang.
   - A single paper run alone takes about 20–90 s.
   - **Bug found:** on val `978-3-031-72624-8_19`, `pdf` and `fused` mode build **0 claims**, while `latex` builds 96 (9 text). The same thing happened on `72630-9_4`, whose empty prediction file was deleted.
   - The cause is still unknown. Debugging was in progress: print `inputs` / `warnings` / `summary` of `U.run_mode(pid, "pdf")`, and check whether the PDF blocks or sections are empty.
   - **This could also affect E1/E3 in the step 3 test run.** Check how many test papers have 0 pdf claims before trusting E1/E3.
   - Debug scripts are in the session scratchpad: `dbg_pred.py`, `dbg3.py`, `dbg4.py`.
3. After the fix, run:
   - `python score_gold.py predict --split val --workers 2`, then `score --split val` (sanity check);
   - the same for `--split test`.
   Run only one predict job at a time.
4. Consistency Detection P/R/F1 per mode:
   - TP = caught; FN = missed (`value_only` reported apart);
   - FP = clean findings judged false alarms (silver).
5. Add steps 3–5 to `README.md`, with these caveats:
   - injected errors are synthetic (ground truth by construction);
   - labels are Claude-checked, not human-verified;
   - test is run once, with nothing tuned on it;
   - PGLayoutNet and FactTagger have seen all papers;
   - mentions are decimals only and must be present in both sources.
6. Final report (in Vietnamese):
   - E1/E2/E3 on Fact F1, Claim-to-Cell F1 and Consistency F1;
   - recommendation: a human reviews `labels/test_labels.txt`.

## Final test run (frozen 2026-11-20, before running test)

- **Config**
  - `ttg_linker.VALUE_FIRST = True` (`value_first.PARAMS`: lam 0.5, gap 2, short 3, theta 2, r_c 10, typo_unique_r 0, uniq_slot 1).
  - `USE_NUMFRAME = True` with `models/numframe`: Kaggle kernel `quchotriu/numframe-tagger-v1`, epoch 13, select overlap F1 0.335. NumFrame evidence is additive.
  - Ranker: the original `models/ttg_ranker`. v3 was not better, so it is not used.
  - Fixes in place: `[CITE]` regexes, and the `table_like` mention filter.
- **Modes:** latex (LaTeX-first) and fused.
- **Commands**
  - `score_gold.py predict --split test --vf --tag _final --modes latex fused`
  - `eval_consistency.py run --split test --modes latex fused --vf --out results/test_final`
- **Baseline to compare:** the step 3 test run, `gold/test/scores.json` and `results/test_v1`.

**Run DONE 2026-11-21.** The results are in `README.md` → "Final test run". Fused: C2C F1 0.541 → 0.627, Fact F1 0.500 → 0.584, Consistency F1 0.214 → 0.241.
