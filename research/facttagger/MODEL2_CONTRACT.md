# Model 2 -> Model 3 contract (pg-model2-luke-2.1)

Model 2 writes, for every paper, three files (plus flat CSVs with the same rows):

    <out>/<paper_id>/ner/<paper_id>_ner.json
    <out>/<paper_id>/re/<paper_id>_re.json
    <out>/<paper_id>/fact/<paper_id>_fact.json

Field names follow the PaperGuard auto-labeling pipeline, so Model 3 can read teacher files and
Model 2 files with the same loader.

## ner.json
`entities[]`: entity_id, text, entity_type (MODEL/DATASET/METRIC/VALUE/SPLIT/CITATION), page,
word_orders (per-page word order of the word table), words_text, n_words, bbox (0-1000), bbox_pdf
(PDF points), line_bboxes, score, needs_review, canonical (MODEL/DATASET/METRIC/SPLIT, from DIC),
region, layout_label, context.

## re.json
`relations[]`: relation_id, relation_type (core: MODEL_VALUE, DATASET_VALUE, METRIC_VALUE,
SPLIT_VALUE; extended: MODEL_DATASET, ... derived when both heads link to the same VALUE),
schema (core/extended), re (true/false), score, needs_review, head{entity_id,text,type,page,bbox,
bbox_pdf,word_indices}, tail{...}, sources. re=false rows are the next-best candidates (for review).
One head per slot per VALUE.

## fact.json
`facts[]` (one per predicted VALUE): fact_id, value_id, value_text, page, bbox, bbox_pdf,
status (complete | complete_inherited | incomplete | rejected), needs_review, reasons, flags,
role (absolute_result | relative_change | hyperparameter | definition | pagination | other), role_conf,
role_probs, value_kind (absolute | relative | null), numeric{value, unit, std, decimals,
sign_explicit, normalized, scale, tolerance}, slots{MODEL, DATASET, METRIC, SPLIT: null |
{entity_id, text, canonical, page, bbox, source (direct_re | inherited), conf, relation_id}},
split, location{record_kind, layout, region, section, section_kind}, evidence, relation_ids,
key_loose = model|dataset|metric|kind (normalized canonical names), key_strict = key_loose|split|,
group_id, group_size.

`groups[]`: facts sharing key_strict; values_agree=false means the same (model, dataset, metric,
split) is reported with different numbers beyond rounding tolerance -> candidate inconsistency
for Model 3. Model 3 should still apply its own context rules (conditions, experiment setting).

## Recommended use by Model 3
- Tier A comparisons: status complete/complete_inherited and needs_review = false.
- Tier B / needs_review: incomplete facts, or needs_review = true.
- Never compare across value_kind (absolute vs relative) or across roles.
