---
diagram: "paperguard-aws"
document: "decisions"
prefix: "PG"
updated: "2026-11-26"
---

# PaperGuard on AWS - Live Architecture - Decisions

## Next

Harden security by restricting EC2 port 80 to the CloudFront Managed Prefix List with X-Origin-Verify and migrating SSH deploys to SSM Session Manager.

## Decisions

### PG-D1: Replace 24/7 Elastic IP with CloudFront and ephemeral EC2 public IPv4

Decision: Removed `aws_eip.backend`, enabled `aws_cloudfront_distribution.web` (`E18WFUNUUAGHU9`, HTTPS + 1 TB/mo Always Free Tier), and deployed EventBridge + Lambda `paperguard-origin-sync-cf` (`origin_sync.py`) to auto-update the CloudFront `/api/*` origin DNS whenever EC2 enters `running`. Closes PG-Q1.

Why: AWS charges $0.005/hour ($3.65/mo) for an Elastic IP 24/7 even while EC2 is stopped nightly at 22:00 ICT. An ephemeral public IPv4 costs $0 while stopped (~$0.90/mo at 6h/day), and CloudFront eliminates direct EC2 egress charges while providing HTTPS and Singapore edge caching.

Breaks if ignored: Keeping Elastic IP wastes idle IPv4 fees and leaves users on unencrypted HTTP.

Rejected: CloudFront VPC Origin with Private Subnet and NAT Gateway - rejected because NAT Gateway adds ~$32/mo solely for outbound OpenRouter and Crossref calls.

### PG-D2: Keep single EC2 c7i.xlarge without ALB for capstone cost control

Decision: Serve all 4 AI modules from one `c7i.xlarge` EC2 instance (4 vCPU AVX-512, 8 GB RAM) behind Nginx and CloudFront, without an Application Load Balancer.

Why: ALB adds ~$16-$20/mo fixed cost with no multi-instance fleet yet; CloudFront already provides TLS termination and path-based routing (`/*` to S3 Web, `/api/*` to EC2).

Breaks if ignored: Unnecessary fixed hourly billing on capstone credits.

Rejected: Application Load Balancer + Auto Scaling Group - rejected until multi-node concurrency is required.

### PG-D3: Stand-in icons for non-AWS external systems

Decision: Use `res-source-code` for GitHub Actions, `res-internet` for External AI and Citation APIs (OpenRouter, Crossref, OpenAlex), and `res-client` for the operator laptop that runs `infra/cloud.ps1`.

Why: Neither GitHub Actions nor OpenRouter/Crossref is an AWS service, so official generic AWS resource icons avoid implying a managed AWS service.

Breaks if ignored: Using an AWS service icon such as CodePipeline or Bedrock would misrepresent external dependencies.

Rejected: `aws-codepipeline` and `amazon-bedrock` - rejected because PaperGuard uses GitHub Actions and OpenRouter `@preset/memory-paperguard`.

### PG-D4: Planned security hardening backlog (not yet applied to Terraform)

Decision: Record clearly that CloudFront (`E18WFUNUUAGHU9`), S3 Web OAC, ephemeral EC2 IPv4, `auto_stop` Lambda, and `origin_sync` Lambda are live, while the following hardening upgrades remain planned: locking SG port 80 to the CloudFront Managed Prefix List + Nginx `X-Origin-Verify`, migrating SSH port 22 to SSM Session Manager + SSM Parameter Store, and attaching a $0 S3 VPC Gateway Endpoint.

Why: Keeps the diagram and records honest to live Terraform state while preserving the security roadmap.

Breaks if ignored: Operators could assume port 22 is already closed before those Terraform rules are applied.

Rejected: Drawing unapplied security controls as if they were already enforced in `main.tf`.

### PG-D5: Draw only what code shows, with the operator as a second external actor

Decision: Redrawn on 2026-11-26 from Terraform, deploy.yml and cloud.ps1. The deploy flow is GitHub Actions to EC2 over SSH plus the operator laptop running cloud.ps1 deploy-web (S3 Web sync and CloudFront invalidation) and sync-models (S3 Models). The SSM node and the S3 VPC endpoint node are removed, the schedule shows the four ec2_schedules rules (start 10:00 and 15:00, stop 13:00 and 22:00 ICT), and the open security group is listed in a Security today section. The operator sits in an external column on the right so its arrows into the S3 buckets need no lane across the drawing. instance_type c7i.xlarge comes from the gitignored terraform.tfvars, so it has no route.

Why: The previous page drew planned SSM and endpoint nodes and a GitHub-to-S3 sync that no code performs, and routed several flows across the VPC and through labels.

Breaks if ignored: Readers would assume SSM deploys, private S3 routing and a CI web deploy that do not exist, and would miss the manual deploy-web step.

Rejected: Keeping the operator in the left column - its arrows to the S3 buckets would have to cross every other flow. Drawing planned SSM and the S3 gateway endpoint as nodes - they are not in Terraform yet (PG-D4).

## Open

### PG-Q2: Use default CloudFront domain or attach a custom domain with ACM?

Options: (A) Free `https://d3iqei3ta2gxzk.cloudfront.net` default certificate ($0/mo); (B) Custom domain via Route 53 ($0.50/mo hosted zone) + free ACM TLS certificate in `us-east-1`.

Recommended: Option A for capstone demo ($0); upgrade to Option B only if a branded domain is needed.

Blocks: `viewer_certificate` and `aliases` block in `aws_cloudfront_distribution.web`.
