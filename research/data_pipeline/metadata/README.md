# Metadata

Thư mục này chứa các file metadata và notebook EDA chuẩn của PaperGuard.

## Workbooks

- `Dataset_original.xlsx`: metadata gốc, giữ làm bản tham chiếu thô.
- `Dataset_metadata.xlsx`: metadata đã làm sạch, dùng trực tiếp trong notebook EDA.

Cột `Fields` được chuẩn hóa về năm nhóm: `Computer Vision`, `NLP`, `Machine Learning`, `AI General`, và `Reinforcement Learning`.

## EDA Notebooks

- `PaperGuard_EDA.ipynb`: notebook EDA bản tiếng Anh.
- `PaperGuard_EDA_VI.ipynb`: notebook EDA bản tiếng Việt.

Notebook được commit ở dạng sạch, không lưu output runtime. Khi chạy lại notebook, các bảng, biểu đồ và nhận xét sẽ được sinh từ code cell.

## Artifact không commit

Các file JSON summary và thư mục `eda_tables/` là output có thể sinh lại từ notebook/script, nên được bỏ khỏi git bằng `.gitignore`.
