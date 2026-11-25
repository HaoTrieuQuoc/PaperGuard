---
diagram: "paperguard-aws"
document: "sources"
updated: "2026-11-25"
stamped: "2026-11-25"
---

# PaperGuard on AWS - Live Production Architecture (CloudFront, No Elastic IP) - Sources

Where each drawn fact comes from. Edit Route, Nodes, Source and Anchor by hand; `records.py stamp` writes the Fingerprint, Updated, Watermark, Files and render columns.

## Repositories

| Alias | Path |
|---|---|
| repo | c:/Capstone_PaperGuard/PaperGuard |

## Source map

| Area | Owning source | Entry point | Diagram nodes |
|---|---|---|---|
| AWS compute, S3, CloudFront, EventBridge, Lambda, Budgets | repo:infra/terraform/main.tf | Terraform root module | cloudfront, ec2, ebs, s3-endpoint, s3-web, s3-models, eventbridge, lambda, budgets, iam |
| Dynamic CloudFront origin sync Lambda | repo:infra/terraform/templates/origin_sync.py | Lambda handler | lambda, cloudfront |
| Instance sizing, region, CloudFront toggle, auto-stop schedule | repo:infra/terraform/variables.tf | Terraform variables | ec2, cloudfront, eventbridge, budgets |
| CI/CD deploy workflow | repo:.github/workflows/deploy.yml | GitHub Actions workflow | github, ssm, s3-web, ec2 |
| AI modules, Memory v2 device, OpenRouter and Reference APIs | repo:platform/backend/configs/platform.yaml | Backend config | ai-modules, ext-apis, users |
| FastAPI server and module routes | repo:platform/backend/src/paperguard/api/app.py | FastAPI entrypoint | users, ai-modules |

## Routes

| Route | Nodes | Source | Anchor | Fingerprint |
|---|---|---|---|---|
| R1 | users | repo:platform/backend/src/paperguard/api/app.py | code:PaperGuard HTTP API | 50a38e8b6dea |
| R2 | github | repo:.github/workflows/deploy.yml | code:Deploy PaperGuard to EC2 | c6272c607369 |
| R3 | ext-apis | repo:platform/backend/configs/platform.yaml | code:openrouter_api_key\|online: true | 3e9c2981f4fe |
| R4 | cloudfront | repo:infra/terraform/main.tf | code:resource "aws_cloudfront_distribution" "web" | 2599978904e8 |
| R5 | ec2 | repo:infra/terraform/main.tf | code:resource "aws_instance" "backend" | 359c6901f349 |
| R6 | ebs | repo:infra/terraform/main.tf | code:volume_type\s+=\s+"gp3" | 665e088656fd |
| R7 | s3-endpoint | repo:infra/terraform/main.tf | code:resource "aws_iam_role_policy" "ec2_s3_models" | 80ed1d5a5211 |
| R8 | ssm | repo:.github/workflows/deploy.yml | code:sudo systemctl restart paperguard | 084d64d659ce |
| R9 | s3-web | repo:infra/terraform/main.tf | code:resource "aws_s3_bucket" "web" | e5db50fbcd15 |
| R10 | eventbridge | repo:infra/terraform/main.tf | code:resource "aws_cloudwatch_event_rule" "ec2_running_sync" | 6c52282b49e9 |
| R11 | lambda | repo:infra/terraform/templates/origin_sync.py | code:def handler\(event, context\): | a43454f783b3 |
| R12 | s3-models | repo:infra/terraform/main.tf | code:resource "aws_s3_bucket" "models" | faf212a53947 |
| R13 | budgets | repo:infra/terraform/main.tf | code:resource "aws_budgets_budget" "monthly" | 6a8d783e26fa |
| R14 | iam | repo:infra/terraform/main.tf | code:resource "aws_iam_role" "ec2_role" | 42558175fba4 |
| R15 | ai-modules | repo:platform/backend/configs/platform.yaml | code:default_template:\|consistency:\|memory: | 463f4be7015c |

## Source files

| Source | Owner | Updated | Watermark |
|---|---|---|---|
| repo:infra/terraform/main.tf | Infra | - | - |
| repo:infra/terraform/templates/origin_sync.py | Infra | - | - |
| repo:infra/terraform/variables.tf | Infra | - | - |
| repo:.github/workflows/deploy.yml | CI/CD | - | - |
| repo:platform/backend/configs/platform.yaml | Backend | - | - |
| repo:platform/backend/src/paperguard/api/app.py | Backend | - | - |

## Watched folders

| Folder | Skip | Files |
|---|---|---|

## Verified

| Check | Result | Date |
|---|---|---|
| render --check | 0 errors, 0 warnings | 2026-11-25 |
| screenshot at 1280 | pass - 1360x1150 Edge headless screenshot verified; 0 warnings, zero overlaps, zero icon crossings | 2026-11-25 |
| chips, walk and card | pass - 5 flows ordered matching first ordered section; all 15 clickable nodes/pools carry 3-part details | 2026-11-25 |
