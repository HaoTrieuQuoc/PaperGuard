<#
.SYNOPSIS
  One-command local toggle for PaperGuard AWS Cloud (like starting/stopping localhost).
.EXAMPLE
  .\infra\cloud.ps1 up
  .\infra\cloud.ps1 down
  .\infra\cloud.ps1 status
  .\infra\cloud.ps1 deploy-web
#>
param(
    [Parameter(Mandatory = $true, Position = 0)]
    [ValidateSet("up", "down", "status", "deploy-web", "sync-models")]
    [string]$Action,

    [string]$Profile = "paperguard",
    [string]$Region = "ap-southeast-1"
)

$ErrorActionPreference = "Stop"
$TfDir = Join-Path $PSScriptRoot "terraform"

function Get-TfOutput([string]$Name) {
    $val = & terraform -chdir="$TfDir" output -raw $Name 2>$null
    if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($val)) {
        throw "Could not read Terraform output '$Name'. Run 'terraform apply' in infra/terraform first."
    }
    return $val.Trim()
}

$InstanceId = Get-TfOutput "ec2_instance_id"
$WebUrl = Get-TfOutput "web_url"

# The public IP changes on every start (Terraform output goes stale or empty), so ask AWS.
function Get-PublicIp {
    & aws ec2 describe-instances --profile $Profile --region $Region --instance-ids $InstanceId --query "Reservations[0].Instances[0].PublicIpAddress" --output text
}

switch ($Action) {
    "status" {
        $state = & aws ec2 describe-instances --profile $Profile --region $Region --instance-ids $InstanceId --query "Reservations[0].Instances[0].State.Name" --output text
        Write-Host "EC2 Instance : $InstanceId ($state)"
        Write-Host "EC2 Public IP: $(Get-PublicIp)"
        Write-Host "Web URL      : $WebUrl"
    }

    "up" {
        Write-Host "Starting PaperGuard EC2 ($InstanceId)..." -ForegroundColor Cyan
        & aws ec2 start-instances --profile $Profile --region $Region --instance-ids $InstanceId | Out-Null
        Write-Host "Waiting for EC2 to reach running state..."
        & aws ec2 wait instance-running --profile $Profile --region $Region --instance-ids $InstanceId
        Write-Host "EC2 is running! Waiting for backend HTTP (port 80)..."
        $PublicIp = Get-PublicIp
        for ($i = 0; $i -lt 30; $i++) {
            try {
                $r = Invoke-WebRequest -Uri "http://$PublicIp/api/jobs" -TimeoutSec 3 -UseBasicParsing
                if ($r.StatusCode -eq 200) { break }
            } catch {
                Start-Sleep -Seconds 3
            }
        }
        Write-Host ""
        Write-Host "PaperGuard Cloud is LIVE:" -ForegroundColor Green
        Write-Host "  $WebUrl" -ForegroundColor Yellow
        Write-Host "Remember to run '.\infra\cloud.ps1 down' when done (auto-stop also runs at 22:00 VN)."
    }

    "down" {
        Write-Host "Stopping PaperGuard EC2 ($InstanceId)..." -ForegroundColor Yellow
        & aws ec2 stop-instances --profile $Profile --region $Region --instance-ids $InstanceId | Out-Null
        & aws ec2 wait instance-stopped --profile $Profile --region $Region --instance-ids $InstanceId
        Write-Host "PaperGuard EC2 is STOPPED (compute billing paused)." -ForegroundColor Green
    }

    "deploy-web" {
        $WebBucket = Get-TfOutput "s3_web_bucket"
        $DistId = Get-TfOutput "cloudfront_distribution_id"
        Write-Host "Building React frontend..." -ForegroundColor Cyan
        & npm --prefix (Join-Path $PSScriptRoot "..\platform\web") run build
        Write-Host "Syncing platform/web/dist -> s3://$WebBucket ..."
        & aws s3 sync (Join-Path $PSScriptRoot "..\platform\web\dist") "s3://$WebBucket" --delete --profile $Profile --region $Region
        Write-Host "Invalidating CloudFront cache ($DistId)..."
        & aws cloudfront create-invalidation --distribution-id $DistId --paths "/*" --profile $Profile | Out-Null
        Write-Host "Frontend deployed: $WebUrl" -ForegroundColor Green
    }

    "sync-models" {
        $ModelsBucket = Get-TfOutput "s3_models_bucket"
        Write-Host "Uploading Model 1 (PGLayoutNet P2) -> s3://$ModelsBucket/pglayoutnet ..." -ForegroundColor Cyan
        & aws s3 sync (Join-Path $PSScriptRoot "..\research\layoutnet\outputs\kaggle_runs\v1_pg-p2-pglayoutnet\p2_pglayoutnet\final") "s3://$ModelsBucket/pglayoutnet" --profile $Profile --region $Region
        Write-Host "Uploading Model 2 & 3 (platform/backend/models) -> s3://$ModelsBucket/models ..." -ForegroundColor Cyan
        & aws s3 sync (Join-Path $PSScriptRoot "..\platform\backend\models") "s3://$ModelsBucket/models" --profile $Profile --region $Region
        Write-Host "Uploading Paper Memory (platform/backend/data/memory) -> s3://$ModelsBucket/memory ..." -ForegroundColor Cyan
        & aws s3 sync (Join-Path $PSScriptRoot "..\platform\backend\data\memory") "s3://$ModelsBucket/memory" --profile $Profile --region $Region
        Write-Host "All 3 models & Paper Memory synced to S3!" -ForegroundColor Green
    }
}
