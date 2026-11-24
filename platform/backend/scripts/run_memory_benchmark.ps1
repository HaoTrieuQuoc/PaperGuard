[CmdletBinding()]
param(
    [ValidateRange(0, 1)][double]$Threshold = 0.5,
    [ValidateRange(1, 64)][int]$Threads = 4,
    [string]$Dataset = '',
    [string]$ManualReviewed = '',
    [switch]$AllowModelDownload,
    [string]$ResumeRun = '',
    [switch]$CheckOnly
)
$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path
$python = Join-Path $repoRoot '.venv\Scripts\python.exe'
$benchmark = Join-Path $PSScriptRoot 'benchmark_memory_retrieval_real.py'
if (-not (Test-Path -LiteralPath $python)) { throw "Missing venv: $python" }
if (-not $Dataset) { $Dataset = Join-Path $repoRoot 'platform\backend\data\benchmarks\memory_retrieval_real_v2' }
$datasetPath = (Resolve-Path -LiteralPath $Dataset).Path
$started = (Get-Date).ToUniversalTime().ToString('o')
$required = @('corpus.jsonl', 'queries.jsonl', 'qrels.tsv', 'manifest.jsonl', 'dataset_config.json')
foreach ($name in $required) {
    if (-not (Test-Path -LiteralPath (Join-Path $datasetPath $name))) { throw "Missing dataset file: $name" }
}
if ($CheckOnly) {
    Write-Host "Python: $python"
    Write-Host "Dataset: $datasetPath"
    foreach ($name in $required) {
        Write-Host "$name SHA256=$((Get-FileHash -LiteralPath (Join-Path $datasetPath $name) -Algorithm SHA256).Hash)"
    }
    Write-Host 'Preflight passed. No model inference or API calls performed.'
    return
}
if ($ResumeRun) {
    $runPath = (Resolve-Path -LiteralPath $ResumeRun).Path
    if (-not (Test-Path -LiteralPath (Join-Path $runPath 'run_config.json'))) { throw 'Resume run_config.json is missing.' }
} else {
    $runId = (Get-Date -Format 'yyyyMMdd_HHmmss') + '_' + [guid]::NewGuid().ToString('N').Substring(0, 6)
    $runPath = Join-Path $repoRoot "platform\backend\data\benchmark_runs\memory\$runId"
    New-Item -ItemType Directory -Path $runPath -Force | Out-Null
    foreach ($name in $required) {
        Copy-Item -LiteralPath (Join-Path $datasetPath $name) -Destination (Join-Path $runPath $name)
    }
    $reviewTemplate = Join-Path $datasetPath 'manual_paraphrase_review.csv'
    if (Test-Path -LiteralPath $reviewTemplate) { Copy-Item -LiteralPath $reviewTemplate -Destination $runPath }
}
$pythonArgs = @('-u', $benchmark, '--output', $runPath, '--threshold', $Threshold.ToString([cultureinfo]::InvariantCulture), '--threads', "$Threads")
if ($ResumeRun) { $pythonArgs += '--resume' }
if ($ManualReviewed) {
    $manualPath = Join-Path $runPath 'approved_paraphrases.csv'
    $sourceReview = (Resolve-Path -LiteralPath $ManualReviewed).Path
    if ($sourceReview -ne $manualPath) { Copy-Item -LiteralPath $sourceReview -Destination $manualPath }
    $pythonArgs += @('--manual-reviewed', $manualPath)
}
$env:HF_HUB_OFFLINE = if ($AllowModelDownload) { '0' } else { '1' }
$env:PYTHONUNBUFFERED = '1'
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$logPath = Join-Path $runPath "console_$stamp.log"
$metaPath = Join-Path $runPath "execution_$stamp.json"
$hashes = @{}
foreach ($name in $required + @('approved_paraphrases.csv')) {
    $file = Join-Path $runPath $name
    if (Test-Path -LiteralPath $file) { $hashes[$name] = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash }
}
$versionsCode = 'import json,sys,importlib.metadata as m; print(json.dumps({"python":sys.version,"packages":{p:m.version(p) for p in ["torch","transformers","numpy","tokenizers"]}}))'
$versionsJson = $versionsCode | & $python -
if ($LASTEXITCODE -ne 0 -or -not $versionsJson) { throw 'Cannot capture Python/package versions.' }
$versions = ($versionsJson -join "`n") | ConvertFrom-Json
if (-not $versions.python -or -not $versions.packages.torch) { throw 'Incomplete runtime metadata.' }
$meta = [ordered]@{
    activity = 'evaluation_of_pretrained_models_not_training'
    started_utc = $started
    status = 'running'
    threshold = $Threshold
    threads = $Threads
    offline = (-not $AllowModelDownload)
    resumed = [bool]$ResumeRun
    processor = $env:PROCESSOR_IDENTIFIER
    logical_processors = $env:NUMBER_OF_PROCESSORS
    versions = $versions
    script_sha256 = (Get-FileHash -LiteralPath $benchmark -Algorithm SHA256).Hash
    dataset_sha256 = $hashes
    command = "$python $($pythonArgs -join ' ')"
    log = $logPath
}
$meta | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $metaPath -Encoding UTF8
@("Activity: evaluation of pretrained models (not training)", "Started UTC: $started",
  "Command: $($meta['command'])", "Run folder: $runPath", "") | Set-Content -LiteralPath $logPath -Encoding UTF8
Write-Host "Evaluation of pretrained models. This is NOT model training."
Write-Host "Run folder: $runPath"
Write-Host "Log: $logPath"
Write-Host "Metadata: $metaPath"
Write-Host "Threshold=$Threshold Threads=$Threads Offline=$(-not $AllowModelDownload)"
$exitCode = 1
try {
    # Native Python warnings must be logged without aborting a PowerShell 5 pipeline.
    $ErrorActionPreference = 'Continue'
    $PSNativeCommandUseErrorActionPreference = $false
    & $python @pythonArgs 2>&1 | ForEach-Object {
        $line = $_.ToString()
        Add-Content -LiteralPath $logPath -Value $line -Encoding UTF8
        Write-Output $line
    }
    $exitCode = $LASTEXITCODE
} finally {
    $ErrorActionPreference = 'Stop'
    $meta['finished_utc'] = (Get-Date).ToUniversalTime().ToString('o')
    $meta['exit_code'] = $exitCode
    $meta['status'] = if ($exitCode -eq 0) { 'completed' } else { 'interrupted_or_failed' }
    $meta | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $metaPath -Encoding UTF8
    "Finished UTC: $($meta['finished_utc']); Status: $($meta['status']); Exit code: $exitCode" | Add-Content -LiteralPath $logPath -Encoding UTF8
}
if ($exitCode -ne 0) { throw "Benchmark stopped (exit $exitCode). See $logPath. You can resume this run." }
Write-Host "Completed. Results: $(Join-Path $runPath 'RESULTS.md')"
