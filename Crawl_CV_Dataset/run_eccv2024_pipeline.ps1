param(
    [int]$Limit = 3,
    [string]$DownloadDir = "output\pdfs",
    [string]$MetadataJson = "output\eccv2024_metadata.json",
    [string]$OutputXlsx = "output\eccv2024_papers_metadata.xlsx",
    [double]$DelaySeconds = 1.0
)

$ErrorActionPreference = "Stop"

$PythonExe = "C:\Users\S.Regit\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"

Set-Location $PSScriptRoot

& $PythonExe `
    "crawl_eccv2024_metadata.py" `
    --limit $Limit `
    --download-dir $DownloadDir `
    --output-json $MetadataJson `
    --delay $DelaySeconds

node "build_eccv2024_sheet.mjs" $MetadataJson $OutputXlsx

Write-Host "Done."
Write-Host "Metadata: $MetadataJson"
Write-Host "Workbook: $OutputXlsx"
Write-Host "PDFs: $DownloadDir"
