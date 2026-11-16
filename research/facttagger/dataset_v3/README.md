# FactTagger dataset v3

Bộ dữ liệu train lại FactTagger (Model 2), dựng từ dataset v2 trên Kaggle (`dataset-of-model2`) và 800 PDF LNCS.
Mục tiêu: model đọc **số trong câu văn** đúng hơn, vì đó là phần Consistency cần (bảng đã có bộ đọc riêng).

## Vì sao cần v3 (kiểm tra v2, 800 bài)

| Vấn đề của v2 | Số liệu |
|---|---|
| Nhãn do máy sinh (DIC + regex + GLiNER + Qwen2.5-7B), F1 trong REPORT đo so với chính máy đó | 100% |
| Layout cũ gán `ignore` cho thân bài | 56% số từ là `ignore`, chỉ 3,4% là `body_text` |
| Số trong câu văn được gắn VALUE | 5,3% (bảng: 80%) |
| Quan hệ RE nằm trong câu văn | 3,6% |
| Quan hệ RE bị chính v2 đánh dấu `needs_review` | 38–70% (DATASET/METRIC/SPLIT) |
| Quan hệ bị audit ghi "do not use as verified gold" nhưng vẫn train | 32.339 |
| So với nhãn tay (30 bài): MODEL gắn đúng khi câu có nêu | 18,2% |
| So với nhãn tay: DATASET gắn đúng khi câu có nêu | 29,6% |

## Những gì v3 thay đổi

1. **Layout từng từ lấy lại từ LayoutNet hiện tại** (PaperGuard), thay cho nhãn `ignore` sai của v2.
2. **NER sạch hơn:** không có MODEL/DATASET/METRIC trong công thức; bỏ các từ thường bị từ điển bắt nhầm
   (`concrete`, `fidelity`, `MAP` = maximum a posteriori…); các số trong câu văn được gắn VALUE, có luật loại
   số dòng thuật toán, số thứ tự danh sách, số mục/hình/định lý, số grant, năm, mảnh trích dẫn.
3. **RE sạch hơn:** bỏ các quan hệ v2 tự đánh dấu là không chắc (`needs_review`, AUDIT, `derived_from_core`).
   Khe nào không có nhãn đáng tin được ghi vào `unknown_slots` và **không được train** (trước đây code train coi
   thiếu quan hệ là NULL, tức dạy model rằng "không có model/metric").
4. **Nhãn câu văn từ chính bảng của bài (không LLM):** khi một câu nêu đúng một số có trong bảng
   (PaperGuard Consistency ghép câu ↔ ô), model = tên hàng, metric = tiêu đề cột, dataset = nhóm cột, nếu các
   chữ đó có trong câu. Chỉ giữ số thập phân/phần trăm.
5. **Nhãn tay:** 30 bài, 594 câu, 1.177 số, gán vai trò + MODEL/DATASET/METRIC/SPLIT theo đúng chữ trong câu
   (`labels_raw/`, quy ước ở đầu `labels_raw/b00.txt`). 15 bài làm **gold test** (`gold_papers.txt`), 15 bài vào train.
6. **Vai trò từ luật** chỉ khi chắc chắn (siêu tham số có từ khóa, mức thay đổi có "by/improvement", kết quả có
   động từ kết quả + số thập phân). Đo trên nhãn tay: đúng 18/19. Không chắc thì bỏ trống (không train).

## Cấu trúc

```
dataset_v3/
  build_distant.py          # bước 1: LayoutNet + PaperIR + Consistency trên 800 PDF -> IR + nhãn khớp bảng
  make_candidates.py        # câu văn có số để gán tay
  candidates_v3.jsonl       # các câu đã đưa ra gán tay (sid/k của nhãn tay trỏ vào file này)
  labels_raw/b*.txt         # nhãn tay dạng gọn
  convert_hand_labels.py    # -> labels/hand.jsonl
  build_v3.py               # bước 2: dựng dataset
  compare_with_hand.py      # đo v2 / v3 so với nhãn tay
  gold_papers.txt           # 15 bài gold test
```

Đầu ra của `build_v3.py`:

```
<out>/train/{ner,re,fact}/<paper_id>/<paper_id>_{ner.csv,ner.json,re.json,fact.json}
<out>/gold/ {ner,re,fact}/<paper_id>/...      # gold test, không đưa vào train
<out>/build_stats.json
```

`*_re.json` có thêm `unknown_slots: {value_entity_id: ["MODEL", ...]}`.

## Chạy lại

```bash
cd platform/backend
python ../../research/facttagger/dataset_v3/build_distant.py ../../research/datasets/LNCS_Springer <work>/distant
cd ../../research/facttagger/dataset_v3
python convert_hand_labels.py candidates_v3.jsonl labels_raw labels/hand.jsonl
python build_v3.py --v2 <kaggle_v2_root> --ir <work>/distant --labels labels --out <out>
```

## Train

Code train trong `research/facttagger/pg_m2` đã được vá để hiểu `unknown_slots`
(`io_data.parse_paper`, `features.value_targets`). Trên Kaggle:

```
--set 'paths.ner_dirs=["/kaggle/input/<v3>/train/ner"]' 'paths.re_dirs=["/kaggle/input/<v3>/train/re"]' \
      'paths.fact_dirs=["/kaggle/input/<v3>/train/fact"]' 'paths.gold_dirs=["/kaggle/input/<v3>/gold"]' \
      'paths.dic_dir=/kaggle/input/<dic>/DIC'
```

`gold_test` trong báo cáo sau train là con số đáng tin (so với nhãn người), khác `test` (so với nhãn tự sinh).

## Giới hạn còn lại

- Nhãn tay mới phủ 30/800 bài; phần câu văn của 770 bài còn lại có VALUE + vai trò từ luật, khe quan hệ phần lớn
  là "unknown" (không train), chỉ một phần có nhãn từ bảng.
- Bảng vẫn dùng nhãn v2 đã lọc (không gán tay lại).
- Gold test 15 bài là nhỏ; nên gán thêm nếu cần con số chắc hơn.
