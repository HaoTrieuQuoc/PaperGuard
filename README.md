# PaperGuard Workspace

Workspace này giữ các tài liệu dữ liệu và notebook EDA chuẩn cho PaperGuard.

## Cấu trúc

- `Metadata/`: workbook metadata đã chuẩn hóa và notebook EDA.
- `Crawl_CV_Dataset/`: source crawler ECCV 2024 Computer Vision. Thư mục `output/` là dữ liệu sinh ra và không đưa lên git.
- `docs/`: proposal và tài liệu ngữ cảnh dự án.

## File chính

- `Metadata/Dataset_original.xlsx`: workbook metadata gốc, dùng làm bản tham chiếu thô.
- `Metadata/Dataset_metadata.xlsx`: workbook metadata đã làm sạch dùng cho EDA.
- `Metadata/PaperGuard_EDA.ipynb`: notebook EDA bản tiếng Anh.
- `Metadata/PaperGuard_EDA_VI.ipynb`: notebook EDA bản tiếng Việt.

## Ghi chú git

Các output sinh ra như PDF crawl, workbook trung gian, bảng CSV/JSON EDA và cache local đã được đưa vào `.gitignore`. Notebook được giữ ở dạng source sạch; chạy lại notebook để sinh bảng, biểu đồ và nhận xét hiển thị.
