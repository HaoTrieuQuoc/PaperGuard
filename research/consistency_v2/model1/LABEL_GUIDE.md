# Model 1 – AI Field Tagger: quy ước gán nhãn

Model 1 gán nhãn từng token (BIO) trong câu văn và tiêu đề bảng của bài nghiên cứu AI. Có 8 nhãn (SPLIT đã bỏ theo yêu cầu 2026-11-21; chữ chỉ phần dữ liệu như "test set" để trống). Mỗi bài có một
phiếu field: loại nào không có span nào thì ghi `NOT_MENTIONED`.

Cú pháp gán tay trong file review: `[đoạn chữ|NHÃN]`, ví dụ `We use the [AdamW|OPTIMIZER] optimizer`.
Đoạn chữ phải giữ nguyên ký tự gốc của câu (công cụ chuyển về offset ký tự).

## Quy tắc chung

1. Gán nhãn **theo đúng chữ có trong câu**, không suy từ câu khác. "our method" không phải MODEL.
2. Span **ngắn nhất mà vẫn đủ nghĩa**: bỏ "the", bỏ "dataset"/"benchmark" đứng sau tên ("the [COCO|DATASET] dataset"),
   giữ phần phiên bản/biến thể thuộc tên ("[ResNet-50|MODEL]", "[ViT-L/14|MODEL]", "[COCO-20i|DATASET]").
3. Không gán nhãn trong trích dẫn `[CITE]`, công thức, số hiệu mục/bảng/hình ("Table 3", "Sec. 4.2").
4. Mỗi ký tự chỉ thuộc một nhãn. Khi một chữ vừa là tên model vừa là tên dataset, chọn theo vai trò trong câu
   ("pretrained on [ImageNet-21k|DATASET]", nhưng "[CLIP|MODEL] features").

## Các nhãn

### DATASET – tên tập dữ liệu / benchmark
- Đúng: "on the [Hypersim|DATASET] dataset", "[MS COCO|DATASET]", "[SemanticKITTI|DATASET] and [nuScenes|DATASET]",
  "[Ref-YouTube-VOS|DATASET]", "[TAP-Vid-DAVIS|DATASET]".
- Không gán: tên chung chung ("synthetic data", "our dataset"), tên task ("image classification").

### MODEL – tên phương pháp, mô hình, backbone, baseline
- Đúng: "Compared with [ScaleDet|MODEL], [Plain-Det|MODEL] achieves...", "[Stable Diffusion v1.5|MODEL]",
  "[DINOv2-L/14|MODEL] as the image encoder", "[GPT-4V|MODEL]".
- Không gán: "our method", "the baseline", "Ours" trong câu văn (trong tiêu đề bảng thì "Ours" là MODEL),
  tên module bên trong phương pháp nếu không đứng như một mô hình riêng ("the attention block").

### METRIC – thước đo đánh giá
- Đúng: "[mAP@0.5|METRIC]", "[PSNR|METRIC], [SSIM|METRIC], and [LPIPS|METRIC]", "[top-1 accuracy|METRIC]",
  "[success rate|METRIC]", "[Chamfer distance|METRIC]", "[FID|METRIC]".
- Không gán: "performance", "results", "improvement" (không phải thước đo cụ thể).

### STAGE – giai đoạn huấn luyện / sử dụng
- Đúng: "We [pre-train|STAGE] SEA-RAFT on TartanAir", "during [fine-tuning|STAGE]", "at [inference|STAGE]",
  "the [first stage|STAGE]", "[linear probing|STAGE]", "The model was [trained|STAGE] for 100 epochs".
- Không gán: "training set", "training data" – chữ "training" ở đây chỉ phần dữ liệu, để trống.

### OPTIMIZER – thuật toán tối ưu
- Đúng: "[AdamW|OPTIMIZER]", "[SGD|OPTIMIZER]", "[stochastic gradient descent|OPTIMIZER]", "[Adam|OPTIMIZER]",
  "[LAMB|OPTIMIZER]".
- Không gán: lịch learning rate ("cosine schedule") – đó là HPARAM_VALUE của tên "learning rate schedule"/"scheduler".

### HPARAM_NAME – tên siêu tham số
- Đúng: "[learning rate|HPARAM_NAME]", "[batch size|HPARAM_NAME]", "[weight decay|HPARAM_NAME]",
  "[momentum|HPARAM_NAME]", "[epochs|HPARAM_NAME]", "[warmup|HPARAM_NAME]", "[dropout|HPARAM_NAME]",
  "[guidance scale|HPARAM_NAME]", ký hiệu có gán giá trị "[λ|HPARAM_NAME]=0.5".
- Gán cả khi câu không nêu giá trị ("we tune the [learning rate|HPARAM_NAME] on val").
- Không gán: tên thành phần kiến trúc không phải tham số ("the encoder", "the decoder").

### HPARAM_VALUE – giá trị của siêu tham số
- Đúng: "learning rate of [0.001|HPARAM_VALUE]", "batch size of [64|HPARAM_VALUE]", "trained for [100|HPARAM_VALUE]
  epochs", "[1e-4|HPARAM_VALUE]", "λ=[0.5|HPARAM_VALUE]", "a [cosine|HPARAM_VALUE] learning rate schedule".
- Không gán: kích thước dữ liệu ("10,000 images") – không gán nhãn nào.

### VALUE – con số kết quả (thước đo đã đo được)
- Đúng: "achieves [52.5|VALUE] AP on COCO", "improves RMSE by [25.0%|VALUE]", "(from [0.397|VALUE] to [0.261|VALUE])".
- Không gán: siêu tham số (HPARAM_VALUE), số năm, số trang, số lượng mẫu, số hiệu bảng.

## Trường hợp dễ nhầm

| Câu | Đúng | Sai thường gặp |
|---|---|---|
| "trained on the COCO training set" | trained=STAGE, COCO=DATASET, "training set" để trống | "training"=STAGE |
| "ImageNet pre-trained ResNet-50" | ImageNet=DATASET, pre-trained=STAGE, ResNet-50=MODEL | ImageNet=MODEL |
| "results on CIFAR-10 test set" | CIFAR-10=DATASET, "test set" để trống | "CIFAR-10 test set" gộp một span |
| "We set λ=0.1" | λ=HPARAM_NAME, 0.1=HPARAM_VALUE | 0.1=VALUE |
| "reaches 46.1% on COCO" (không nêu thước đo) | 46.1%=VALUE, COCO=DATASET | bịa METRIC |
