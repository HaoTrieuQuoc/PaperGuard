# PaperGuard – Model 3: Kiểm tra nhất quán số liệu (Consistency)

Model 3 kiểm tra xem **số liệu trong bài có khớp nhau không**: giữa Abstract, thân bài, Conclusion và bảng. Nó còn tự **tính lại** các số suy ra được từ bảng (tỉ lệ trên từng hàng, số tổng hợp có trọng số).
Model 3 không phải mạng nơ-ron. Đây là lớp so sánh có kiểm soát (deterministic), chạy trên fact lấy từ:
- **bộ trích xuất theo luật** (luôn chạy), và
- **FactTagger (LUKE NER + RE)**, nếu có.

Kết quả là mỗi cặp số không khớp có **bằng chứng** (trang, mục, vùng khoanh trên PDF). Model 3 **không kết luận "sai"**: giảng viên là người quyết định.

---

## 1. File cần có (upload lên Drive / repo)

### Bắt buộc – code Model 3
```
platform/backend/src/paperguard/consistency/
├── __init__.py        # check_paper(): chạy toàn bộ module cho 1 bài
├── document.py        # gắn nhãn LayoutNet cho từng từ, cắt câu, xác định mục (Abstract/Intro/…)
├── tables.py          # dựng lại bảng đơn giản: header, nhãn hàng, nhãn nhóm, đường kẻ booktabs
├── vocab.py           # từ điển metric, dataset, split, tham số huấn luyện, "our method"
├── numbers.py         # đọc số: %, K/M/B, ±std, 3e-4, khoảng làm tròn, lỗi gõ nhầm
├── extract.py         # trích fact theo luật từ câu và ô bảng
├── checker.py         # so sánh, gom cụm, phân Tier A/B, xuất finding
├── arith.py           # tính lại số học: C-ARITH-01 (tỉ lệ hàng), C-ARITH-02 (tổng hợp có trọng số)
├── facttagger.py          # cầu nối FactTagger: xuất word table, đọc fact.json/ner.json
└── facttagger_engine.py   # nạp FactTagger một lần trong server, chạy cho từng bài
```

### Bắt buộc – các file tích hợp đã sửa (nếu team dùng app PaperGuard)
| File | Thay đổi |
|---|---|
| `platform/backend/src/paperguard/pipeline.py` | thêm bước `consistency`, hàm `run_consistency()` |
| `platform/backend/src/paperguard/api/jobs.py` | lưu `consistency.json`, tính lại khi mở job cũ, bỏ qua `job.json` hỏng |
| `platform/backend/src/paperguard/api/app.py` | 4 API mới (mục 5) |
| `platform/backend/src/paperguard/ir/builder.py` | thêm `pdf_block` vào block của PaperIR |
| `platform/backend/src/paperguard/memory/__init__.py`, `memory/fingerprint.py` | Memory nhận phát hiện của Consistency |
| `platform/backend/configs/platform.yaml` | khối `consistency:` |
| `platform/backend/tests/test_consistency.py` | test |
| `platform/web/src/components/ConsistencyTab.tsx` | tab giao diện mới |
| `platform/web/src/{types.ts, api.ts, labels.ts, review.css}`, `components/Overview.tsx`, `pages/JobView.tsx`, `pages/Home.tsx` | nối tab vào web |
| `platform/web/dist/` | bản web đã build (hoặc tự `npm run build`) |
| `docs/platform/consistency.md` | mô tả thiết kế |

### Tùy chọn – FactTagger (chỉ khi muốn chạy kèm FactTagger)
```
research/facttagger/outputs/kaggle_runs/v2.2_luke-large/   (~1,7 GB, KHÔNG đưa vào git)
├── ner/  (model.safetensors, config, tokenizer, head_config.json)
│   └── tok_hf4/   # tokenizer đã chuyển cho transformers 4.x – BẮT BUỘC nếu dùng .venv chung với LayoutNet
├── re/   (model.safetensors, config, tokenizer, head_config.json)
├── dic/  code/pg_m2/  pipeline_config.json  MODEL2_CONTRACT.md
```
Không cần upload: `data/jobs/` (bài đã chạy), `node_modules/`, `.venv/`.

---

## 2. Cài đặt

Yêu cầu giống PaperGuard: Python 3.11–3.12, `pip install -r platform/backend/requirements.txt` (PyMuPDF, numpy, scipy, PyYAML…).
Model 3 không cần thêm thư viện. FactTagger cần thêm `torch` và `transformers>=4.40`; bản 4.51 trong `.venv` của LayoutNet dùng được, kèm `ner/tok_hf4`.

Cấu hình trong `platform/backend/configs/platform.yaml`:
```yaml
consistency:
  enabled: true
  source: auto                 # auto (luật + FactTagger nếu có) | rules (chỉ luật) | facttagger
  export_facttagger_input: true    # ghi word table cho FactTagger: data/jobs/<id>/facttagger/input/
  facttagger:
    enabled: true              # false nếu không có FactTagger hoặc máy yếu
    model_dir: ../../research/facttagger/outputs/kaggle_runs/v2.2_luke-large   # tính từ platform/backend/
    device: auto               # auto | cuda | cpu  (GPU 4 GB thiếu bộ nhớ thì đặt cpu)
  facttagger_command: null         # cách khác: gọi FactTagger bằng lệnh ngoài
  facttagger_timeout_s: 600
```

---

## 3. Cách dùng

### 3.1 Trên app PaperGuard
```powershell
.venv\Scripts\Activate.ps1
python platform/backend/run.py        # http://127.0.0.1:8000
```
1. Tải PDF (LNCS) lên. Pipeline chạy: Đọc PDF → Bố cục → Cấu trúc → Format → **Đối chiếu số liệu**.
2. Mở tab **Consistency**:
   - **Không khớp:** mỗi thẻ là một nhóm số mâu thuẫn. Bấm vào thẻ để xem từng vị trí, câu chứa số (được tô vàng) và vùng khoanh trên trang (xanh = nhóm chính, cam = giá trị lệch).
   - **Đã khớp:** các số trong câu đã đối chiếu được với ô bảng.
   - Nút **Đúng là lỗi / Báo nhầm / Chưa chắc**: lưu vào Memory, dùng để đo precision.
   - **Chi tiết kỹ thuật & FactTagger:** bảng đọc được, lý do bỏ qua, tải word table, nạp `*_fact.json` chạy ở nơi khác (Kaggle), **Chạy lại đối chiếu**.
3. Job cũ (chạy trước khi có module) được tính khi mở tab, không cần chạy lại LayoutNet.

### 3.2 Gọi trực tiếp bằng Python (không cần server)
```python
import json
from paperguard.consistency import check_paper      # PYTHONPATH=platform/backend/src

res = json.load(open("data/jobs/<id>/result.json", encoding="utf-8"))
rep = check_paper(res["paper"], pdf_path="data/jobs/<id>/input.pdf",
                  facttagger_dir="data/jobs/<id>/facttagger/output",   # bỏ nếu không có FactTagger
                  source="auto")
for f in rep["findings"]:
    print(f["verdict"], f["severity"], f["title"])
```
`res["paper"]` là PaperIR do LayoutNet dựng (`result.json` của job). Không có LayoutNet thì phải tự dựng PaperIR theo mẫu trong `tests/test_consistency.py`.

### 3.3 API
| Method | Đường dẫn | Việc |
|---|---|---|
| GET | `/api/jobs/{id}/consistency` | báo cáo `consistency.json` (tự tính nếu chưa có) |
| POST | `/api/jobs/{id}/consistency/rerun` | chạy lại (dùng FactTagger output mới nếu có) |
| POST | `/api/jobs/{id}/consistency/facttagger` | upload `fact` (+ `ner`) JSON của FactTagger, rồi chạy lại |
| GET | `/api/jobs/{id}/facttagger/input.csv` | word table làm đầu vào FactTagger |

---

## 4. Model 3 kiểm tra gì

| Mã | Kiểm tra | Kết luận |
|---|---|---|
| C-NUM-01 | Số trong câu ≠ ô bảng tương ứng duy nhất, hoặc 2 câu cùng (mô hình, metric, dataset, split) ghi khác nhau; cả hai bên tường minh, tin cậy ≥ 0.6 | **Mâu thuẫn**: mức cao nếu một bên ở Abstract/Intro/Conclusion và bên kia ở kết quả/bảng, còn lại mức trung bình |
| C-NUM-02 | Như trên nhưng thiếu thông tin (dataset suy ra, mô hình lấy từ câu trước, số xấp xỉ, mean±std, fact FactTagger chưa đủ slot), hoặc số gần giống một ô (lệch ≤3 đơn vị chữ số cuối, đảo 2 chữ số) | **Cần xem lại** (thấp) |
| C-SET-01 | Tham số huấn luyện (epochs, learning rate, batch size…) ghi 2 giá trị khác nhau | Cần xem lại |
| C-ARITH-01 | Cột % trong bảng không bằng cột đếm/cột đếm ở một hàng (vd. Accuracy ≠ Correct/Total) | Mâu thuẫn |
| C-ARITH-02 | Số tổng hợp ghi trong bài ≠ giá trị tính lại từ bảng đếm + bảng trọng số (Σw·num/N ÷ Σw·den/N); báo thêm nếu bài lỡ dùng Σw·tỉ lệ | Mâu thuẫn |

**Quy tắc chung**
- So theo **khoảng làm tròn**: 92 ≠ 92.9, nhưng 0.887 = 88.7%.
- Tự quy đổi tỉ lệ ↔ %.
- **Không so:**
  - số tương đối ("improves by 2%");
  - số của baseline ("compared with 88.7% for the strongest baseline");
  - số của bài được trích dẫn [n], mục Related work;
  - số khác split (train ≠ test);
  - các hàng ablation khác thiết lập.
- Ưu tiên bảng mà đoạn văn đang nhắc tới ("Table 2 shows…").

---

## 5. Output `consistency.json` (schema `pg-model3-consistency-1.0`)
```
{paper_id, schema, producer, source: rules | facttagger | facttagger+rules, warnings[],
 summary{n_claims_checked, n_table_cells, n_supported, n_contradiction, n_needs_review,
         by_severity{high,medium,low}, unresolved{…}, skipped{…}},
 findings[{finding_id, rule_id, verdict: contradiction|needs_review, severity, confidence, tier A|B,
           fingerprint, title, message, values[], difference{}, reasons[], page,
           claims[{value_text, display, cluster, is_outlier, page, location_label, section_kind,
                   record_kind: text|table|computed, evidence, caveats[], highlights[{page, bbox_pdf, role}]}]}],
 supported[…], tables[…], blocks[…], vocab{…}}
```
`fingerprint` dùng chung với Memory, nên đánh giá của giảng viên được giữ khi so các phiên bản của cùng một bài.

---

## 6. FactTagger trong Model 3 (hiện trạng – đọc trước khi demo)
- Chế độ `auto` là **kết hợp**: luật làm nền, FactTagger bổ sung số mà luật bỏ sót.
- Fact `incomplete` của FactTagger vẫn được dùng nếu có giá trị + metric. Mô hình được tìm trong câu, nhưng chỉ ở mức "cần xem lại".
- Trên các bài thử, FactTagger gần như **không gắn được MODEL/DATASET** (FACT end-to-end F1 ≈ 0,13 theo `METRICS.md`). Vì vậy mọi phát hiện hiện tại đều đến từ luật. Báo cáo cần nói rõ điều này. Nên so ablation "chỉ luật" (`source: rules`) với "luật + FactTagger".
- FactTagger được lưu bằng transformers 5. App dùng transformers 4.51 (do LayoutNet), nên đọc tokenizer từ `ner/tok_hf4`.

## 7. Kiểm tra
```bash
cd platform/backend && python -m pytest tests/test_consistency.py
```
Test gồm: khoảng làm tròn, phân số ↔ %, lỗi gõ nhầm, bài giả lập sạch (0 phát hiện), bài chèn lỗi Abstract 94.1% vs bảng 92.30 (mâu thuẫn mức cao).
Kết quả đã thấy:
- 17 bài LNCS thật: 0 mâu thuẫn báo nhầm.
- Bài SectionRoute (dễ): bắt được 91.8% vs 86.2%.
- Bài RouteCal (khó): bắt được 91.9% vs tính lại 92.4%.

## 8. Hạn chế
- Bảng phức tạp (header nhiều tầng lẫn lộn, ô gộp, bảng là ảnh) bị bỏ qua, không đoán.
- Câu không nêu dataset trong bài có nhiều dataset thì không so (đếm trong `unresolved`).
- Ngưỡng Tier A = 0,6 và các ngưỡng lỗi gõ đang là mặc định, chưa chỉnh trên tập dev.
- Quy tắc tính lại chỉ hỗ trợ tỉ lệ hàng và tổng hợp có trọng số. Chưa có F1 từ P/R, tổng các phần, v.v.
