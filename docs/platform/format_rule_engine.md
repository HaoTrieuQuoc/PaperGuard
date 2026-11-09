# Rule base Format: luồng kỹ thuật và cách cấu hình từng rule

Tài liệu cho người phát triển. Mô tả cách module Format (Module 1) chạy, từ file PDF tới báo cáo, và cách
cấu hình, sửa hoặc thêm một rule. Danh sách đầy đủ 73 rule xem ở [rubric_format.html](rubric_format.html).

Mọi đường dẫn dưới đây tính từ `platform/backend/`.

| File | Vai trò |
|---|---|
| `configs/templates/springer_lncs.yaml` | **cấu hình**: rule nào bắt buộc, gợi ý, tắt; ngưỡng của từng rule |
| `src/paperguard/format_engine/core.py` | **engine**: đăng ký rule, chạy rule, gom kết quả |
| `src/paperguard/format_engine/rules/*.py` | **code của rule**, chia theo nhóm (page, front, sections, captions, equations, typography, references) |
| `src/paperguard/format_engine/rules/_numbering.py` | hàm dùng chung `check_sequence` cho mọi rule đánh số liên tục |
| `src/paperguard/format_engine/guides.py`, `guides_plain.py` | tên lỗi hiển thị và hướng dẫn sửa (vì sao, cách sửa, LaTeX, Word) |
| `src/paperguard/ir/builder.py` | dựng **PaperIR**, dữ liệu duy nhất mà rule được đọc |
| `src/paperguard/api/app.py` (`_options`), `api/jobs.py` (`_template`) | tuỳ chọn riêng cho từng bài khi tải lên |
| `tests/test_format_rules.py` | test cho từng rule |

---

## 1. Luồng tổng thể

```
PDF
 │  parsing/          PyMuPDF: từ, bbox, font, cỡ chữ, vùng hình (raster/vector), font nhúng, khoá PDF, link
 ▼
 │  layout/           PGLayoutNet gán 1 trong 12 nhãn cho từng từ → block (title, author, abstract, heading,
 ▼                    paragraph, caption, table, figure, equation, reference, …)
 │  ir/builder.py     PaperIR: blocks, front, sections, captions, objects, equations, mentions, references,
 ▼                    body (cỡ chữ, font, vùng chữ chuẩn), pages, fonts, security, links
 │  format_engine/    run_rules(ir, template) → mỗi rule đọc PaperIR + tham số trong template
 ▼
báo cáo: rules[] (trạng thái từng rule) + findings[] (từng lỗi, kèm trang + bbox) + rejected
 │
 ▼  api/jobs.py lưu result.json → giao diện (tab Format, Tổng quan) và file Excel
```

**Nguyên tắc:** rule **chỉ đọc PaperIR**, không đọc PDF, không gọi model. Mọi con số (cỡ chữ, dung sai, số từ…)
lấy từ template qua `ctx.p("<mã rule>")`, không viết cứng trong code. Muốn đổi ngưỡng thì sửa YAML, không sửa code.

---

## 2. Template YAML

File `configs/templates/<tên>.yaml`. Mỗi file là một template; tên file (không có đuôi) là mã template mà API nhận
(`springer_lncs`). Các khoá:

```yaml
template_id: springer_lncs_v1
name: Springer LNCS
version: 1.0
description: ...

core:            # rule BẮT BUỘC: lỗi hiện ở "Cần sửa"
  - F-PAGE-01
  - F-SEC-03
  ...
reject_on:       # rule LOẠI BÀI: sai là cả bài bị tính sai mẫu, dừng kiểm tra
  - F-PAGE-03
elsewhere:       # rule đã do MODULE KHÁC kiểm tra: Format không chạy, không báo trùng
  F-REF-06: References
disabled:        # rule TẮT ở chế độ tiêu chuẩn (chế độ nghiêm ngặt vẫn chạy)
  - F-PAGE-04
  ...
# rule có trong code nhưng không nằm trong 4 danh sách trên = GỢI Ý (hiện ở "Gợi ý thêm")

rules:           # THAM SỐ của từng rule
  F-PAGE-07: {max_pages: null, exclude_references: true}
  F-CAP-12: {min_area_frac: 0.06}
  F-FRONT-03: {severity: warning}
  ...
```

### Tham số dùng chung cho mọi rule (trong `rules.<mã>`)

| Khoá | Tác dụng | Ví dụ |
|---|---|---|
| `severity` | đổi mức báo mặc định của rule (`error`, `warning`, `info`) | `F-CAP-11: {severity: warning}` |
| `enabled` | `false` = tắt rule (trạng thái "Đã tắt cho bài này") | `F-FRONT-04: {enabled: false}` |
| `force` | `true` = luôn chạy và luôn là rule bắt buộc, kể cả khi nằm trong `disabled` | dùng khi giảng viên nhập giới hạn trang |

Các khoá còn lại là tham số riêng của rule đó (ngưỡng, danh sách…). Code của rule đọc chúng bằng
`ctx.p("<mã>").get("<khoá>", <giá trị mặc định>)`, nên thiếu khoá thì rule dùng giá trị mặc định trong code.

---

## 3. Engine chạy một bài như thế nào (`core.run_rules`)

```
order = reject_on + các rule còn lại (theo thứ tự đăng ký)
for rule in order:
    nếu đã có rule loại bài thất bại      → not_applicable "Không kiểm tra: bài không đúng mẫu LNCS"
    cfg  = template.rules[rule]
    tier = core   nếu (chế độ nghiêm ngặt) hoặc rule ∈ core hoặc cfg.force
           advisory (gợi ý) nếu không
    severity = cfg.severity hoặc severity trong @rule   (rule gợi ý luôn là "info")
    nếu rule ∈ elsewhere                    → disabled "Đã kiểm tra ở module X"
    nếu cfg.enabled == false
       hoặc (rule ∈ disabled và không force) → disabled
    out = rule.fn(ctx)                      (lỗi Python trong rule → status "error", không làm hỏng báo cáo)
    out.na        → not_applicable (ví dụ: bài không có bảng)
    out.findings  → fail; mỗi finding có mã F-0001…, trang, bbox
                    rule bắt buộc mà mọi finding đều là "info" → hạ xuống gợi ý cho bài này
                    rule ∈ reject_on thất bại → ghi report.rejected, các rule sau bị bỏ qua
    còn lại       → pass (kèm out.measured: giá trị đo được, hiện cả khi đạt)
```

**Bốn trạng thái của một rule:** `pass`, `fail`, `not_applicable` (không có gì để kiểm tra), `disabled`.
Thêm `error` nếu code của rule bị lỗi.

**Chế độ nghiêm ngặt** (`mode: strict`): mọi rule đều bắt buộc, kể cả rule trong `disabled`.
Rule trong `elsewhere` vẫn không chạy, để một lỗi không bị báo hai lần.

**Về điểm:** `run_rules` vẫn tính một trường `score` nội bộ, chỉ để script đánh giá dùng. API, file JSON tải
về và giao diện đều xoá trường này: PaperGuard không chấm điểm.

---

## 4. Tuỳ chọn riêng cho từng bài

Khi giảng viên tải bài lên, `api/app.py::_options` tạo `overrides`, và `api/jobs.py::_template` gộp chúng vào
**bản sao** của template (template gốc không đổi):

```python
# api/app.py
overrides = {}
if max_pages:
    overrides["F-PAGE-07"] = {"max_pages": int(max_pages), "force": True}   # nhập giới hạn trang → bắt buộc
if anonymous:
    overrides["F-FRONT-04"] = {"enabled": False}                            # bài ẩn danh → bỏ kiểm tra tác giả
if strict:
    overrides["_mode"] = "strict"

# api/jobs.py
t = copy.deepcopy(self.templates[job["template"]])
for rid, params in overrides.items():
    if rid == "_mode":
        t["mode"] = params
        continue
    t.setdefault("rules", {}).setdefault(rid, {}).update(params)
```

Muốn thêm một tuỳ chọn mới trên form tải bài: thêm tham số `Form(...)` ở `create_job` / `create_jobs`, thêm một
dòng `overrides[...]` trong `_options`, và thêm ô nhập ở `platform/web/src/pages/Home.tsx`.
Kết quả được cache theo (file, template, overrides, lớp/đợt), nên đổi tuỳ chọn sẽ tạo kết quả mới.

---

## 5. Các việc cấu hình thường gặp

Tất cả đều chỉ sửa `configs/templates/springer_lncs.yaml`, rồi khởi động lại server.

| Muốn | Sửa |
|---|---|
| Biến một gợi ý thành bắt buộc | thêm mã rule vào `core` |
| Biến một rule bắt buộc thành gợi ý | xoá mã rule khỏi `core` |
| Tắt hẳn một rule | thêm vào `disabled` |
| Bật lại rule đang tắt | xoá khỏi `disabled` (thành gợi ý), hoặc chuyển sang `core` |
| Đổi ngưỡng | sửa tham số trong `rules`, ví dụ `N-FRONT-11: {max_words: 25}` |
| Đổi mức báo | `rules.<mã>.severity: error` |
| Cho lỗi sai mẫu dừng cả bài | thêm vào `reject_on` (nên đặt trong `core`) |
| Giao một kiểm tra cho module khác | `elsewhere: {<mã>: References}` |
| Template cho hội nghị khác | copy file YAML thành `<tên mới>.yaml`, đổi `template_id`, `name` và các tham số; template tự xuất hiện trong `GET /api/templates` |

Sau khi sửa, cập nhật trang rubric và chạy test:

```bash
python platform/backend/scripts/build_rubric_page.py
cd platform/backend && python -m pytest tests/test_format_rules.py
```

Muốn biết thay đổi có làm tăng báo nhầm không, chạy lại đánh giá trên 80 bài LNCS đã xuất bản (cần dữ liệu nghiên cứu):

```bash
python platform/backend/scripts/evaluate_format.py      # → docs/platform/format_eval.md
```

---

## 6. Thêm một rule mới

Ví dụ: rule gợi ý "Abstract không chứa trích dẫn" (Abstract phải đọc được độc lập, không nên có `[3]`).

### Bước 1. Viết hàm rule

Thêm vào file đúng nhóm, ở đây `src/paperguard/format_engine/rules/front.py`:

```python
import re
from ..core import Evidence, Finding, Outcome, ev, rule

CITE_RE = re.compile(r"\[\d+(?:\s*[,–-]\s*\d+)*\]")        # [3], [1, 4], [2–5]

@rule("N-FRONT-17", "front", "Abstract không chứa trích dẫn",           # mã, nhóm, tên ngắn
      "Abstract phải đọc được độc lập, không trích dẫn tài liệu [n].",   # kiểm tra gì (hiện trong rubric)
      "Springer LNCS author guidelines",                                # căn cứ
      "warning")                                                        # mức báo mặc định
def abstract_citations(ctx):
    a = ctx.ir["front"]["abstract"]
    if not a:
        return Outcome(na="Không tìm thấy Abstract.")                   # không có gì để kiểm tra
    allowed = ctx.p("N-FRONT-17").get("max_citations", 0)               # ngưỡng lấy từ template
    cites = CITE_RE.findall(a["text"])
    measured = f"{len(cites)} trích dẫn trong Abstract"
    if len(cites) <= allowed:
        return Outcome(measured=measured)                               # đạt
    return Outcome([Finding(f"Abstract có {len(cites)} trích dẫn ({', '.join(cites[:3])}).",
                            [ev(a, ", ".join(cites[:3]))],              # trang + bbox để khoanh trên PDF
                            expected=f"≤ {allowed}", actual=str(len(cites)))], measured)
```

Quy ước:
- **Mã rule:** `F-…` là rule theo chuẩn LNCS, `N-…` là rule bổ sung. Nhóm là một khoá của `CATEGORIES` trong `core.py`.
- **Kết quả trả về:**
  - `Outcome(na="lý do")`: không áp dụng được cho bài này;
  - `Outcome(measured=...)`: đạt;
  - `Outcome([Finding(...)], measured)`: có lỗi.
- **Mỗi `Finding`** cần có `evidence`, để giao diện khoanh đúng chỗ trên trang PDF. Dùng `ev(obj)` với bất kỳ phần tử
  PaperIR nào có `page`/`bbox`, hoặc `Evidence(page)` khi chỉ biết số trang. Có thể đặt `severity` hoặc `confidence`
  riêng cho từng finding.
- **Rule đánh số liên tục** (hình, bảng, mục, công thức…): dùng `check_sequence(items, "Tên", number=..., known=...)` trong
  `rules/_numbering.py`, đừng tự viết lại.
- **Giới hạn số finding:** nếu có thể báo rất nhiều lỗi, cắt bớt (ví dụ `out[:15]`).

Rule được đăng ký khi module được import (`rules/__init__.py`). Thứ tự import và thứ tự hàm trong file chính là thứ tự
hiện trong báo cáo. Thêm hàm vào một file đã có thì không cần sửa gì thêm.

### Bước 2. Cấu hình trong template

```yaml
core:                 # chỉ thêm vào đây nếu muốn rule là bắt buộc; không thêm thì là gợi ý
  - N-FRONT-17
rules:
  N-FRONT-17: {max_citations: 0}
```

### Bước 3. Tên lỗi và hướng dẫn sửa

```python
# guides.py → ISSUES: tiêu đề lỗi người dùng thấy
"N-FRONT-17": "Abstract có trích dẫn",

# guides_plain.py → PLAIN: hướng dẫn sửa bằng lời thường
"N-FRONT-17": {"why": "Abstract được đọc tách khỏi bài (cơ sở dữ liệu, kỷ yếu), nên số [3] không chỉ tới đâu.",
               "fix": ["Bỏ các trích dẫn [n] khỏi Abstract.", "Nếu cần, nêu tên phương pháp hoặc tác giả bằng lời."]},
```

### Bước 4. Test

`tests/test_format_rules.py` có sẵn một PaperIR "bài chuẩn" (`good_ir`), không cần PDF hay model. Thêm một dòng vào
danh sách `MUTATIONS`: hàm sửa bài chuẩn để tạo lỗi, test sẽ kiểm tra rule báo `fail`:

```python
MUTATIONS = [
    ...
    ("N-FRONT-17", lambda ir: ir["front"]["abstract"].update(text=ir["front"]["abstract"]["text"] + " as in [3].")),
]
```

Các test khác trong file tự kiểm tra thêm: bài chuẩn không có lỗi (`test_good_paper_has_no_errors`), mọi rule đều có
hướng dẫn sửa (`test_every_rule_has_a_fix_guide`), và rule chạy ở chế độ tiêu chuẩn có hướng dẫn dạng lời thường.

```bash
cd platform/backend && python -m pytest tests/test_format_rules.py
```

### Bước 5. Cập nhật rubric

```bash
python platform/backend/scripts/build_rubric_page.py
```

---

## 7. Rule cần dữ liệu PaperIR chưa có

Rule không được đọc PDF trực tiếp. Nếu cần thông tin mới (ví dụ cấu trúc ô của bảng), thêm nó vào PaperIR trong
`ir/builder.py::build_paper_ir`, theo đúng mẫu của các trường hiện có: mỗi phần tử có `page` và `bbox`. Sau đó thêm
trường đó vào PaperIR "bài chuẩn" trong `tests/test_format_rules.py`. Module Consistency sau này cũng đọc PaperIR,
nên một trường mới thêm vào sẽ dùng được cho cả hai module.

Các trường chính của PaperIR:

| Trường | Nội dung |
|---|---|
| `blocks` | mọi block: `label`, `page`, `bbox`, `text`, `lines`, `size`, `bold`, `order` |
| `front` | `title`, `authors` (kèm `names`), `abstract`, `keywords`, running heads |
| `sections` | `number`, `level`, `title`, `canonical` (introduction, conclusion, references…), `page`, `bbox`, `recovered` |
| `captions` | `kind` (figure, table), `number`, `text`, `page`, `bbox`, đối tượng được nối |
| `objects` | vùng hình/bảng trên trang (`kind`, `page`, `bbox`) |
| `equations`, `mentions` | công thức đánh số; các lần nhắc "Fig. 3", "Table 2", "Eq. (4)" trong bài |
| `references` | danh mục tài liệu, đã tách số thứ tự |
| `body` | cỡ chữ và font thân bài, vùng chữ chuẩn |
| `pages`, `fonts`, `security`, `links`, `n_pages` | thông tin trang, font nhúng, khoá PDF, link |
