---
diagram: "paperguard-aws"
document: "decisions"
prefix: "PG"
updated: "2026-11-24"
---

# PaperGuard on AWS - Best Practice Architecture (CloudFront, No Elastic IP) - Decisions

## Next

Review PG-Q1 and PG-Q2 with the project owner, then apply the target Terraform changes in infra/terraform/main.tf and deploy.yml.

## Decisions

### PG-D1: Replace 24/7 Elastic IP with CloudFront and ephemeral EC2 public IPv4

Decision: Remove `aws_eip.backend`, enable `aws_cloudfront_distribution.web` (HTTPS TLS 1.3 + 1 TB/mo Always Free Tier), and run a lightweight EventBridge + Lambda hook on EC2 `running` state-change to sync the EC2 public DNS into the CloudFront `/api/*` origin.

Why: AWS charges $0.005/hour ($3.65/mo) for an Elastic IP 24/7 even while EC2 is stopped nightly at 22:00 ICT. An ephemeral public IPv4 costs $0 while stopped (~$0.90/mo at 6h/day), and CloudFront eliminates direct EC2 egress charges while adding HTTPS and edge caching in Singapore.

Breaks if ignored: Keeping Elastic IP wastes $2.75+/mo in idle IPv4 fees and leaves the app on unencrypted HTTP without CDN caching.

Rejected: CloudFront VPC Origin with Private Subnet and NAT Gateway - rejected because NAT Gateway adds ~$32/mo solely for outbound OpenRouter and Crossref calls.

### PG-D2: Lock EC2 HTTP ingress to CloudFront Prefix List and X-Origin-Verify header

Decision: Replace `0.0.0.0/0` on port 80 in `aws_security_group.backend` with the AWS-managed CloudFront origin-facing prefix list, and validate a secret `X-Origin-Verify` custom header in Nginx on EC2.

Why: Without prefix-list restriction and header verification, anyone can bypass CloudFront and hit the EC2 IP directly over plain HTTP.

Breaks if ignored: Direct IP access bypasses CloudFront TLS, caching, and Shield Standard protection.

Rejected: Putting an Application Load Balancer in front of a single EC2 instance - rejected because ALB adds ~$16-$20/mo fixed cost with no multi-instance fleet yet.

### PG-D3: Replace SSH port 22 and manual scp .env with Systems Manager (SSM)

Decision: Close port 22 (`0.0.0.0/0`) in `aws_security_group.backend`, use SSM Session Manager for interactive shell access, SSM RunCommand via GitHub Actions OIDC for deploys, and SSM Parameter Store (Standard SecureString, $0) for `PAPERGUARD_*` secrets.

Why: Eliminates exposed SSH brute-force surface, long-lived SSH private keys in GitHub Secrets, and manual `scp` of `.env` after instance rebuilds.

Breaks if ignored: SSH key compromise or instance replacement breaks deployments and loses `.env` secrets.

Rejected: AWS Secrets Manager - rejected because Secrets Manager costs $0.40/secret/month whereas SSM Parameter Store Standard tier is free and sufficient for PaperGuard.

### PG-D4: Add free S3 VPC Gateway Endpoint for model weights and memory_v2 backups

Decision: Attach a VPC Gateway Endpoint for S3 ($0) to the VPC route table so EC2 pulls LayoutNet/Consistency weights and syncs `data/memory_v2` backups over the private AWS backbone.

Why: Faster, private transfers with zero hourly or per-GB cost.

Breaks if ignored: Large model and 173 MB `memory_v2` transfers route over public internet paths unnecessarily.

Rejected: S3 Interface Endpoint (PrivateLink) - rejected because Interface Endpoints cost ~$7.30/mo per AZ while Gateway Endpoints are free.

### PG-D5: Stand-in icons for non-AWS external systems

Decision: Use `res-source-code` for GitHub Actions and `res-internet` for External AI and Citation APIs (OpenRouter, Crossref, OpenAlex).

Why: Neither GitHub Actions nor OpenRouter/Crossref is an AWS service, so official generic AWS resource icons avoid implying a managed AWS service.

Breaks if ignored: Using an AWS service icon such as CodePipeline or Bedrock would misrepresent external dependencies.

Rejected: `aws-codepipeline` and `amazon-bedrock` - rejected because PaperGuard uses GitHub Actions and OpenRouter `@preset/memory-paperguard`.

### PG-D6: Target-state components not yet live in Terraform

Decision: Draw the target best-practice architecture as solid flows while recording here that the following components are planned (not yet applied to `infra/terraform/main.tf` or `deploy.yml`): removing `aws_eip.backend`, setting `enable_cloudfront = true`, CloudFront Prefix List SG rule, `X-Origin-Verify` Nginx check, S3 Gateway Endpoint, SSM Parameter Store + OIDC deploy, and Lambda `origin_sync`.

Why: Follows awsketch target-architecture rules so drift is tracked cleanly until Terraform is applied.

Breaks if ignored: Operators could assume port 22 is already closed or `memory_v2` backups are already automated before `terraform apply`.

Rejected: Drawing planned services with dashed grey boxes - rejected by awsketch layout rules (dashed lines mean trust boundaries or optional paths).

## Open

### PG-Q1: Has AWS verified the account for CloudFront distributions?

Options: (A) Verified - set `enable_cloudfront = true` and apply immediately; (B) Still pending verification - open AWS Support ticket first before removing Elastic IP.

Recommended: Option A once verified; verify with a quick `terraform plan` / AWS Console check before destroying `aws_eip.backend`.

Blocks: Removing Elastic IP and switching users to the CloudFront HTTPS URL.

### PG-Q2: Use default CloudFront domain or attach a custom domain with ACM?

Options: (A) Free `https://<dist>.cloudfront.net` default certificate ($0/mo); (B) Custom domain via Route 53 ($0.50/mo hosted zone) + free ACM TLS certificate in `us-east-1`.

Recommended: Option A for capstone demo ($0); upgrade to Option B only if a branded domain is needed.

Blocks: `viewer_certificate` and `aliases` block in `aws_cloudfront_distribution.web`.
