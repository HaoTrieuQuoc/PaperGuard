"""Assemble the final model folder and zip it.

model/
  ner/  model.safetensors config.json head_config.json tokenizer files   (LUKE-large NER)
  re/   model.safetensors config.json head_config.json tokenizer files   (LUKE-large RE+FACT)
  dic/  DIC json files used for features + canonical names
  metrics/ test_metrics.json METRICS.md ner_tuning.json re_tuning.json manifest.json
  samples/ end-to-end outputs for a few test papers (ner/re/fact json + csv)
  code/ pg_m2 package (inference + training code, for reproducibility)
  logs/ training logs
  pipeline_config.json  MODEL2_CONTRACT.md  README.md
"""
import glob
import json
import os
import shutil
import zipfile

from . import SCHEMA, __version__
from .common import base_args, setup, write_json

CONTRACT = """# Model 2 -> Model 3 contract ({schema})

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
schema (core/extended), re (true/false), score, needs_review, head{{entity_id,text,type,page,bbox,
bbox_pdf,word_indices}}, tail{{...}}, sources. re=false rows are the next-best candidates (for review).
One head per slot per VALUE.

## fact.json
`facts[]` (one per predicted VALUE): fact_id, value_id, value_text, page, bbox, bbox_pdf,
status (complete | complete_inherited | incomplete | rejected), needs_review, reasons, flags,
role (absolute_result | relative_change | hyperparameter | definition | pagination | other), role_conf,
role_probs, value_kind (absolute | relative | null), numeric{{value, unit, std, decimals,
sign_explicit, normalized, scale, tolerance}}, slots{{MODEL, DATASET, METRIC, SPLIT: null |
{{entity_id, text, canonical, page, bbox, source (direct_re | inherited), conf, relation_id}}}},
split, location{{record_kind, layout, region, section, section_kind}}, evidence, relation_ids,
key_loose = model|dataset|metric|kind (normalized canonical names), key_strict = key_loose|split|,
group_id, group_size.

`groups[]`: facts sharing key_strict; values_agree=false means the same (model, dataset, metric,
split) is reported with different numbers beyond rounding tolerance -> candidate inconsistency
for Model 3. Model 3 should still apply its own context rules (conditions, experiment setting).

## Recommended use by Model 3
- Tier A comparisons: status complete/complete_inherited and needs_review = false.
- Tier B / needs_review: incomplete facts, or needs_review = true.
- Never compare across value_kind (absolute vs relative) or across roles.
"""

README = """# PaperGuard Model 2 – LUKE-large NER + RE + FACT ({version})

Two fine-tuned `studio-ousia/luke-large` encoders:

* **ner/** – (A) word BIO head = span proposer, (B) LUKE entity-span classifier on [MASK] entities
  ([h_start; h_end; h_entity; span features]); DIC/regex tags and Model-1 layout are injected as
  token types. Greedy non-overlapping decoding with per-type thresholds tuned on validation.
* **re/** – VALUE-centric: one forward per VALUE with the VALUE and up to 20 candidates per type
  (MODEL/DATASET/METRIC/SPLIT; same page +-1, plus paper-level names) as LUKE entities; input =
  section title + context window + table row + column header + caption + candidate snippets.
  Per slot a softmax over NULL + candidates, two head sets (direct relation = RE; final slot = FACT,
  incl. table/section inheritance) + value-role head. FACT assembled by rules on top.

Thresholds (`head_config.json`) were tuned on the validation split; the test split was evaluated once
(`metrics/METRICS.md`). IMPORTANT: unless a gold set was given, reference labels are the auto-labeling
pipeline (silver), so metrics measure agreement with that teacher.

## Inference
```
pip install -q transformers safetensors pymupdf
python -m pg_m2.infer --model_dir <this folder> --inputs <dir with *_ner.csv word tables or PDFs> \\
       --out outputs [--model1_dir <Model-1 outputs>]
```
(`code/` contains the `pg_m2` package: `export PYTHONPATH=<this folder>/code`).

Load a model in Python:
```
from pg_m2.modeling import load_model
ner, head = load_model("model/ner", "cuda")
```
"""


def main():
    args = base_args("package").parse_args()
    cfg, _ = setup(args)
    od = cfg["paths"]["output_dir"]
    wd = cfg["paths"]["work_dir"]
    os.makedirs(od, exist_ok=True)
    for sub in ("ner", "re"):
        if not os.path.exists(os.path.join(od, sub, "model.safetensors")):
            print(f"[package] WARNING: {sub}/model.safetensors missing")
    dic_src = cfg["paths"]["dic_dir"]
    if os.path.isdir(dic_src):
        shutil.copytree(dic_src, os.path.join(od, "dic"), dirs_exist_ok=True)
    code_src = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(code_src)
    shutil.copytree(code_src, os.path.join(od, "code", "pg_m2"), dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for extra in ("run_all.py", "requirements.txt", "configs", "README.md", "PG_Model2_LUKE_Kaggle.ipynb"):
        p = os.path.join(root, extra)
        if os.path.isdir(p):
            shutil.copytree(p, os.path.join(od, "code", extra), dirs_exist_ok=True)
        elif os.path.exists(p):
            shutil.copy(p, os.path.join(od, "code", extra))
    os.makedirs(os.path.join(od, "logs"), exist_ok=True)
    for lg in glob.glob(os.path.join(wd, "*.log")) + glob.glob(os.path.join(wd, "*_history.json")):
        shutil.copy(lg, os.path.join(od, "logs", os.path.basename(lg)))
    pc = json.loads(json.dumps(cfg))
    write_json(pc, os.path.join(od, "pipeline_config.json"))
    with open(os.path.join(od, "MODEL2_CONTRACT.md"), "w", encoding="utf-8") as f:
        f.write(CONTRACT.format(schema=SCHEMA))
    with open(os.path.join(od, "README.md"), "w", encoding="utf-8") as f:
        f.write(README.format(version=__version__))
    zp = cfg["paths"]["zip_path"]
    if os.path.exists(zp):
        os.remove(zp)
    with zipfile.ZipFile(zp, "w", compression=zipfile.ZIP_DEFLATED, allowZip64=True) as z:
        for dp, _, fns in os.walk(od):
            for fn in fns:
                full = os.path.join(dp, fn)
                arc = os.path.join(os.path.basename(od.rstrip("/")), os.path.relpath(full, od))
                comp = zipfile.ZIP_STORED if fn.endswith(".safetensors") else zipfile.ZIP_DEFLATED
                z.write(full, arc, compress_type=comp)
    print(f"[package] {zp} ({os.path.getsize(zp) / 1e9:.2f} GB)")


if __name__ == "__main__":
    main()
