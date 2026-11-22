# PaperGuard – Model 3: Kiểm tra nhất quán số liệu (Consistency)

Model 3 kiểm tra xem **số liệu trong bài có khớp nhau không**: giữa Abstract, thân bài, Conclusion và bảng. Nó còn tự **tính lại** các số suy ra được từ bảng (tỉ lệ trên từng hàng, số tổng hợp có trọng số).
Model 3 không phải mạng nơ-ron. Đây là lớp so sánh có kiểm soát (deterministic), chạy trên fact lấy từ:
- **bộ trích xuất theo luật** (`extract.py`) và các bảng đọc từ PDF (`tables.py`).
Ngoài ra, phần **Consistency v2** (`fields/`, cuối file) chạy Model 1 + Model 2 trên cùng các câu.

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

## 2. Cài đặt

Yêu cầu giống PaperGuard: Python 3.11–3.12, `pip install -r platform/backend/requirements.txt` (PyMuPDF, numpy, scipy, PyYAML…).
Phần theo luật không cần thêm thư viện. Consistency v2 cần `torch` và `transformers>=4.51` (đã có trong requirements).

Cấu hình trong `platform/backend/configs/platform.yaml`:
```yaml
consistency:
  enabled: true
  fields:
    enabled: true              # Consistency v2 (Model 1 + Model 2); false để tắt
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
   - **Chi tiết kỹ thuật:** bảng đọc được, lý do bỏ qua, **Chạy lại đối chiếu**.
3. Job cũ (chạy trước khi có module) được tính khi mở tab, không cần chạy lại LayoutNet.

### 3.2 Gọi trực tiếp bằng Python (không cần server)
```python
import json
from paperguard.consistency import check_paper      # PYTHONPATH=platform/backend/src

res = json.load(open("data/jobs/<id>/result.json", encoding="utf-8"))
rep = check_paper(res["paper"], pdf_path="data/jobs/<id>/input.pdf")   # rep["fields"]: Consistency v2
for f in rep["findings"]:
    print(f["verdict"], f["severity"], f["title"])
```
`res["paper"]` là PaperIR do LayoutNet dựng (`result.json` của job). Không có LayoutNet thì phải tự dựng PaperIR theo mẫu trong `tests/test_consistency.py`.

### 3.3 API
| Method | Đường dẫn | Việc |
|---|---|---|
| GET | `/api/jobs/{id}/consistency` | báo cáo `consistency.json` (tự tính nếu chưa có) |
| POST | `/api/jobs/{id}/consistency/rerun` | chạy lại |
| GET | `/api/jobs/{id}/fields` | Consistency v2: field card + phát hiện của Model 1/Model 2 |

---

## 4. Model 3 kiểm tra gì

| Mã | Kiểm tra | Kết luận |
|---|---|---|
| C-NUM-01 | Số trong câu ≠ ô bảng tương ứng duy nhất, hoặc 2 câu cùng (mô hình, metric, dataset, split) ghi khác nhau; cả hai bên tường minh, tin cậy ≥ 0.6 | **Mâu thuẫn**: mức cao nếu một bên ở Abstract/Intro/Conclusion và bên kia ở kết quả/bảng, còn lại mức trung bình |
| C-NUM-02 | Như trên nhưng thiếu thông tin (dataset suy ra, mô hình lấy từ câu trước, số xấp xỉ, mean±std), hoặc số gần giống một ô (lệch ≤3 đơn vị chữ số cuối, đảo 2 chữ số) | **Cần xem lại** (thấp) |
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
{paper_id, schema, producer, source: rules, warnings[],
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

---

## Consistency v2: Field Tagger + Field Compatibility Checker (`fields/`)

Chạy cùng Model 3, kết quả nằm trong `consistency.json["fields"]` và API `GET /api/jobs/{jid}/fields`.

1. **Model 1 – AI Field Tagger** (SciBERT, gán nhãn từng token): DATASET, MODEL, METRIC, STAGE, OPTIMIZER,
   HPARAM_NAME, HPARAM_VALUE, VALUE. STAGE và HPARAM_VALUE lấy từ regex (`fields/rules.py`, cấu hình `hybrid_config.json`).
2. **Ghép cặp** trong cùng câu: METRIC–VALUE, HPARAM (tên–giá trị), OPTIMIZER–HPARAM, DATASET–METRIC.
3. **Model 2 – Field Compatibility Checker**: COMPATIBLE / UNUSUAL / INCOMPATIBLE / UNKNOWN.
   Luật (`fields/knowledge.py`) cho HPARAM và OPTIMIZER; SciBERT phân loại cặp cho METRIC–VALUE; DATASET–METRIC dựa
   vào loại bài toán của dataset (dataset đã gặp + các metric mà chính bài báo dùng với dataset đó ở câu khác;
   dataset lạ không có bằng chứng → UNKNOWN, không đoán).

Đầu ra: `card` (mỗi trường: danh sách tên hoặc `NOT_MENTIONED`) và `findings` (UNUSUAL/INCOMPATIBLE, kèm câu, trang,
vùng khoanh `boxes`). Kết quả được cache trong `<job>/fields.json`.

Model (không đưa vào git, copy từ `research/consistency_v2`):
```
platform/backend/models/field_tagger/   model1/runs/v1/fieldtagger/model/* + model1/runs/v1/hybrid_config.json
platform/backend/models/field_compat/   model2/runs/v2/fieldcompat/model/{config.json, model.safetensors, fieldcompat_config.json}
                                        + tokenizer lưu lại bằng transformers 4.51 + seen_datasets.json (từ pairs_dev)
```
Hoặc đặt `PAPERGUARD_FIELD_TAGGER_DIR` / `PAPERGUARD_FIELD_COMPAT_DIR`. Thiếu model → `fields.available = false`,
phần còn lại vẫn chạy. Tắt bằng `consistency.fields.enabled: false` trong `configs/platform.yaml`.

Kết quả test một lần (40 bài): Model 1 exact F1 0.751; Model 2 macro F1 0.945 (cặp); pipeline 0.28 cảnh báo nhầm/bài,
bắt lỗi chèn vào: HPARAM 0.83, METRIC–VALUE 0.63, DATASET–METRIC 0.45. Test: `tests/test_fields.py`.
