# Crawl CV Dataset

Pipeline crawl PDF va metadata cac bai ECCV 2024 Computer Vision.

## Cau truc

- `crawl_eccv2024_metadata.py`: lay danh sach paper tu ECCV, tai PDF, dem so trang, tra DOI/nam/page range qua Crossref va DBLP.
- `build_eccv2024_sheet.mjs`: tao file Excel theo `templete.xlsx`.
- `run_eccv2024_pipeline.ps1`: chay tron pipeline.
- `output/pdfs/`: noi luu PDF da tai.
- `output/eccv2024_metadata.json`: metadata trung gian.
- `output/eccv2024_papers_metadata.xlsx`: file sheet ket qua.

## Chay thu

```powershell
powershell.exe -ExecutionPolicy Bypass -File .\run_eccv2024_pipeline.ps1 -Limit 3
```

## Chay 400 bai

```powershell
powershell.exe -ExecutionPolicy Bypass -File .\run_eccv2024_pipeline.ps1 -Limit 400
```
