---
diagram: "paperguard-aws"
document: "sources"
updated: "2026-11-26"
stamped: "2026-11-26"
---

# PaperGuard on AWS - Live Architecture - Sources

Where each drawn fact comes from. Edit Route, Nodes, Source and Anchor by hand; `records.py stamp` writes the Fingerprint, Updated, Watermark, Files and render columns.

## Repositories

| Alias | Path |
|---|---|
| repo | c:/Capstone_PaperGuard/PaperGuard |

## Source map

| Area | Owning source | Entry point | Diagram nodes |
|---|---|---|---|
| AWS compute, network, S3, CloudFront, EventBridge, Lambda, Budgets, IAM | repo:infra/terraform/main.tf | Terraform root module | cloudfront, ec2, ebs, s3-web, s3-models, eventbridge, lambda, budgets, iam |
| EC2 start and stop schedule | repo:infra/terraform/variables.tf | ec2_schedules variable | eventbridge |
| Scheduled start and stop Lambda | repo:infra/terraform/templates/auto_stop.py | Lambda handler | lambda |
| CloudFront origin sync Lambda | repo:infra/terraform/templates/origin_sync.py | Lambda handler | lambda, cloudfront |
| EC2 bootstrap, Nginx and systemd service | repo:infra/terraform/templates/user_data.sh | EC2 user data | ec2, ai-modules |
| Backend deploy | repo:.github/workflows/deploy.yml | GitHub Actions workflow | github, ec2 |
| Web deploy and model upload | repo:infra/cloud.ps1 | Operator script | operator, s3-web, s3-models |
| AI modules and external APIs | repo:platform/backend/configs/platform.yaml | Backend config | ai-modules, ext-apis |
| FastAPI server | repo:platform/backend/src/paperguard/api/app.py | FastAPI entrypoint | users, ai-modules |

Excluded: infra/terraform/terraform.tfvars sets instance_type c7i.xlarge and enable_cloudfront, but it is gitignored and holds account settings, so it cannot be a route; the decisions record notes the values drawn from it.

## Routes

| Route | Nodes | Source | Anchor | Fingerprint |
|---|---|---|---|---|
| R1 | users | repo:platform/backend/src/paperguard/api/app.py | code:PaperGuard HTTP API | 50a38e8b6dea |
| R2 | github | repo:.github/workflows/deploy.yml | code:git reset --hard origin/main\|systemctl restart paperguard | 9522c96fc8f2 |
| R3 | ext-apis | repo:platform/backend/configs/platform.yaml | code:openrouter_api_key\|online: true | 3e9c2981f4fe |
| R4 | cloudfront | repo:infra/terraform/main.tf | code:resource "aws_cloudfront_distribution" "web" | 2599978904e8 |
| R5 | ec2 | repo:infra/terraform/main.tf | code:resource "aws_instance" "backend" | 359c6901f349 |
| R6 | ebs | repo:infra/terraform/main.tf | code:volume_type\s+=\s+"gp3" | 665e088656fd |
| R7 | s3-models | repo:infra/terraform/main.tf | code:resource "aws_iam_role_policy" "ec2_s3_models" | 80ed1d5a5211 |
| R9 | s3-web | repo:infra/terraform/main.tf | code:resource "aws_s3_bucket" "web" | e5db50fbcd15 |
| R10 | eventbridge | repo:infra/terraform/main.tf | code:resource "aws_cloudwatch_event_rule" "ec2_running_sync" | 6c52282b49e9 |
| R11 | lambda | repo:infra/terraform/templates/origin_sync.py | code:def handler\(event, context\): | a43454f783b3 |
| R12 | s3-models | repo:infra/terraform/main.tf | code:resource "aws_s3_bucket" "models" | faf212a53947 |
| R13 | budgets | repo:infra/terraform/main.tf | code:resource "aws_budgets_budget" "monthly" | 6a8d783e26fa |
| R14 | iam | repo:infra/terraform/main.tf | code:resource "aws_iam_role" "ec2_role" | 42558175fba4 |
| R15 | ai-modules | repo:platform/backend/configs/platform.yaml | code:default_template:\|consistency:\|memory: | 463f4be7015c |
| R16 | cloudfront | repo:infra/terraform/main.tf | code:path_pattern | deaf5f464dfa |
| R17 | ec2 | repo:infra/terraform/main.tf | code:from_port\s+=\s+(22\|80)$ | 034408060006 |
| R18 | eventbridge | repo:infra/terraform/variables.tf | code:cron\( | a2e6d2c58a97 |
| R19 | eventbridge | repo:infra/terraform/main.tf | code:resource "aws_cloudwatch_event_rule" "ec2_schedule" | fe61b5d9da56 |
| R20 | lambda | repo:infra/terraform/templates/auto_stop.py | code:def handler\(event, context\):\|action =\|start_instances\|stop_instances | d0664744a17b |
| R21 | operator, s3-web | repo:infra/cloud.ps1 | code:aws s3 sync .*WebBucket\|create-invalidation | f36be3f278e4 |
| R22 | operator, s3-models | repo:infra/cloud.ps1 | code:s3://\$ModelsBucket | 594a0e027311 |
| R23 | ec2, ai-modules | repo:infra/terraform/templates/user_data.sh | code:proxy_pass\|ExecStart\|fallocate | 14029d41a909 |
| R24 | section:Security today | repo:infra/terraform/main.tf | code:cidr_blocks = \["0.0.0.0/0"\] | c067a27bc032 |

## Source files

| Source | Owner | Updated | Watermark |
|---|---|---|---|
| repo:infra/terraform/main.tf | Infra | - | - |
| repo:infra/terraform/variables.tf | Infra | - | - |
| repo:infra/terraform/templates/auto_stop.py | Infra | - | - |
| repo:infra/terraform/templates/origin_sync.py | Infra | - | - |
| repo:infra/terraform/templates/user_data.sh | Infra | - | - |
| repo:infra/cloud.ps1 | Infra | - | - |
| repo:.github/workflows/deploy.yml | CI/CD | - | - |
| repo:platform/backend/configs/platform.yaml | Backend | - | - |
| repo:platform/backend/src/paperguard/api/app.py | Backend | - | - |

## Watched folders

| Folder | Skip | Files |
|---|---|---|

## Verified

| Check | Result | Date |
|---|---|---|
| render --check | 0 errors, 0 warnings | 2026-11-26 |
| screenshot at 1280 | pass - full page and 2x sheet checked: no box collisions, no label over an icon or line, every flow in its own gutter or lane | 2026-11-26 |
| chips, walk and card | pass - all 5 chips highlight only their arrows, every edge sets from and to, all 14 clickable nodes and the pool carry a 3-part detail | 2026-11-26 |
