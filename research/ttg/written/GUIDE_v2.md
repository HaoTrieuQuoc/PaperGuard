# Writing guide for batch40 onward (TTG_written, round 2)

Why: an audit on 2026-11-18 showed four problems.
- Written sentences were short: a median of 11 words, against 29 in natural sentences.
- Few hard negatives were in the data.
- Errors on the v2 papers break down as follows:
  - 19% wrong row in the right column;
  - 15% another table with the same model and metric;
  - 25% another table.

How:
- Source: `python dump_papers.py <n> <seed> dumps/pNN.txt`. It dumps whole train-split papers whose tables repeat a
  (model, metric) pair. Dumps live in `ttg/dumps/`, never in `written/`, because the converter reads `written/*.txt`.
- One batch per dump, `written/batchNN.txt`, in the compact format.
- Sentence rules:
  - Write 20–40 words, in the style of a results section. Use a previous sentence (`prev`) for context about a third of the time.
  - Prefer values that also appear in **another table** or in **another row of the same column**. The sentence must
    contain the cue that resolves the ambiguity: the setting, split, dataset, ablation name, or "Table N".
  - Never label a value that is truly ambiguous, such as an exact duplicate table produced by parsing, where no text cue can decide.
  - Avoid broken parses: empty row labels, shifted columns, or merged sub-tables, unless the meaning is certain.
  - Write 1–2 NONE numbers per paper (hyper-parameters, counts, numbers from other work). Put them **in the text**,
    never in `prev`. `prev` must not contain value marks.
- Styles: cross_table, same_col, same_row, long, vs, progression, respectively, table_ref, none_mix, single.
- Validation: `python convert_written.py`. It rejects:
  - a value not found in the text;
  - a missing cell;
  - a value that does not agree with its cell;
  - a NONE value that equals any cell of the paper;
  - a mark inside `prev`;
  - a paper outside the train split.

Progress (links added in round 2):
- batch40–47: 8 dumps (p01–p08), 51 papers. 466 links and 18 NONE; sentences have a median of 20 words (11 before).
- batch48–58: dumps p09–p19. All 133 multi-table papers are now used.
- batch59–65: single train-split tables (`dump_tables.py`, dumps/t01–t07), focused on long, same-column and NONE sentences.
- Round 2 total (batch40–65): 1,287 links. All mentions have reached the train split; 0 sentences rejected.
- Removed one batch61 sentence because tables 4 and 5 of 978-3-031-72640-8_3 are identical parses.

## Round 3: full coverage of big tables (batch_big_*.txt)
- Request: complex tables with many values, where every value is extracted.
- Tables come from `python dump_big.py <n> <seed> dumps/bNN.txt`: train split, >= 36 cells, >= 5 rows and >= 4 columns,
  >= 95% of cells parse as plain numbers, and row and column labels are present. Used tables are recorded in `written/.seen_big`.
- For each table a spec is written by hand (`written/big_specs/bNN.json`):
  - clean row and column meanings;
  - context and unit;
  - phrasing: `names_are` = metrics or systems.

  Tables with ambiguous headers or duplicate parses are skipped. Rows whose meaning is not clear are left out of the spec.
- `python gen_big.py written/big_specs/bNN.json` writes `written/batch_big_bNN.txt`:
  - every cell of the listed rows and columns appears in row-wise list sentences of at most 6 values, using several templates;
  - the columns in `col_lists` also get column-wise list sentences, so the same cell appears in a second context.
- `python dump_big.py --coverage` gives the share of cells linked, per table.
- The converter now takes the masked span from the mark position, not from `str.find`. A value that also appears in a row
  name, such as "epsilon 0.0313", is therefore never masked in the wrong place. Re-checking older batches found 0 affected mentions.
- Status on 2026-11-18:
  - specs b01–b05, 31 big tables dumped;
  - 18 tables fully covered, 10 partially (misparsed rows or descriptive columns left out), 3 skipped;
  - 1,903 of 2,204 cells covered;
  - 2,133 new links.
- Continued (specs b06–b10): 87 big tables dumped in total. 46 are fully covered, 33 partially, 8 skipped.
  5,312 of 6,853 cells are covered. The written set now has 9,966 links and 38 NONE.
- Balanced training set: `research/datasets/TTG_balanced_v1/` (see its README; builder `ttg/build_balanced.py`).
