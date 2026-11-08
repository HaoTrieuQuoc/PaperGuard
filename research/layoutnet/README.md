# LayoutNet

PGLayoutNet: layout element recognition for LNCS papers (model 1 of PaperGuard).

## Cấu trúc

- `pglayoutnet/pdf_parser.py`: PyMuPDF native text (no OCR) → words with bbox, block/line id, font size, bold, italic, font name; plus visual regions (images + vector paths merged on an occupancy grid).
- `pglayoutnet/align.py`: YOLO boxes → PDF points; each word takes the label of the GT box covering ≥50% of it (smallest box wins ties); blocks take the majority word label.
- `scripts/audit_dataset.py`: class counts, bad boxes, paper leakage between splits, image ↔ PDF matching.
- `scripts/prepare_data.py`: builds the word/block-level dataset from images + PDFs.
- `scripts/visualize_alignment.py`: draws aligned labels on page images for manual checking.
- `outputs/`: generated data, metrics and checkpoints (ignored by git).

## Cài đặt

```powershell
cd C:\Capstone_PaperGuard\PaperGuard
pip install -r research\layoutnet\requirements.txt
```

## Data v1 (800 papers)

`research/datasets/Dataset_800/` (Kaggle `mainhatthong/paper-guard-dataset`, YOLO format, split 640/80/80 papers) is aligned with the source PDFs in `research/datasets/LNCS_Springer/`:

```powershell
python research\layoutnet\scripts\audit_dataset.py --dataset research/datasets/Dataset_800 --pdf_dir research\datasets\LNCS_Springer
python research\layoutnet\scripts\prepare_data.py --dataset research/datasets/Dataset_800 --pdf_dir research\datasets\LNCS_Springer --out_dir research\layoutnet\outputs\data_v1
python research\layoutnet\scripts\visualize_alignment.py --data research\layoutnet\outputs\data_v1\val.jsonl.gz --n 20
```

Output `outputs/data_v1/{train,val,test}.jsonl.gz`: one record per page (`words`, `bboxes`, `font_size`, `bold`, `italic`, `font_id`, `word_labels`, `blocks`, `regions`, `gt`). Class ids 0–11 follow `labels.json` (the empty Roboflow supercategory at YOLO id 0 is dropped).

## Evaluation (shared by every model)

`pglayoutnet/evaluation.py` scores all models on the same units: PDF text blocks (GT = majority word label) + GT boxes without any PDF word (raster figures, must be hit with IoU ≥ 0.5). Unpredicted units count as misses. Main metric: block-level macro-F1 over the 11 classes except `ignore`; also word-level macro-F1, text vs visual units, Letter vs LNCS pages, confusion matrix.

```powershell
python research\layoutnet\scripts\evaluate.py --format gt --name sanity_gt              # must be 1.000
python research\layoutnet\scripts\evaluate.py --format words --pred <b2_test_predictions.jsonl.gz> --name B2_layoutlmv3
python research\layoutnet\scripts\evaluate.py --compare                                   # writes outputs/eval/comparison.md
```

Training protocol shared by all experiments: `configs/train_protocol.json`.
