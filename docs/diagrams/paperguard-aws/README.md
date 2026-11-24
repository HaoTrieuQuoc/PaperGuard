# PaperGuard AWS Architecture (Best Practice - CloudFront, No Elastic IP)

![PaperGuard AWS Architecture](paperguard-aws.png)

> **Interactive Diagram**: Open [`paperguard-aws.html`](paperguard-aws.html) in a browser to highlight each of the 5 numbered flows, step through arrows one by one, and click any AWS icon to inspect its role in PaperGuard.
>
> **Records Mode Audit Trail**:
> - Source traceability & fingerprints: [`paperguard-aws.sources.md`](paperguard-aws.sources.md)
> - Architecture decisions & open questions: [`paperguard-aws.decisions.md`](paperguard-aws.decisions.md)
> - Diagram spec (JSON): [`paperguard-aws.json`](paperguard-aws.json)

---

## 1. Why Replace Elastic IP with CloudFront?

- **Elastic IP (`$3.65/mo` fixed 24/7)**: Since Feb 2024, AWS bills `$0.005/hour` for every public IPv4 address. An Elastic IP keeps charging **even while EC2 is stopped overnight** (22:00 ICT auto-stop).
- **Ephemeral Public IPv4 (`~$0.90/mo` at 6h/day)**: Costs `$0` whenever EC2 is stopped. An EventBridge + Lambda `origin_sync` hook automatically updates the CloudFront `/api/*` origin DNS when EC2 starts.
- **Amazon CloudFront (`$0/mo` Always Free Tier)**: Includes **1 TB Data Transfer Out + 10M HTTP/HTTPS requests/month free forever**, free TLS 1.3 HTTPS, Singapore edge caching for the React SPA (`S3 Web + OAC`), and AWS Shield Standard.
- **No NAT Gateway (`-$32/mo` saved)**: EC2 stays in the Public Subnet for direct outbound HTTPS to OpenRouter (`@preset/memory-paperguard`), Crossref, and OpenAlex, while inbound HTTP is locked strictly to the **CloudFront Managed Prefix List** + secret **`X-Origin-Verify`** Nginx header and **SSH port 22 is closed** via SSM Session Manager.

---

## 2. The 5 Architecture Flows

1. **HTTPS Web & API (Blue)**: Users connect to CloudFront over TLS 1.3. Static SPA routes (`/*`) serve from private `S3 Web` via OAC (SigV4); `/api/*` requests proxy to EC2 Nginx (verifying `X-Origin-Verify`) -> FastAPI (4 AI modules) -> EBS gp3 50 GB (`jobs/`, `memory_v2/`, `refcache/`).
2. **CI/CD Deploy via OIDC (Orange)**: GitHub Actions authenticates with short-lived IAM OIDC tokens (zero static keys), syncs `platform/web/dist` to `S3 Web`, invalidates CloudFront, and deploys backend updates to EC2 via **SSM RunCommand** (injecting `PAPERGUARD_*` secrets from **SSM Parameter Store**).
3. **S3 Models & Memory Sync (Teal)**: EC2 downloads LayoutNet/Consistency weights and backs up `data/memory_v2` (640 papers, 35,960 chunks) over the free **S3 VPC Gateway Endpoint (`$0`)**.
4. **External AI & Refs (Purple, Dashed)**: Paper Memory calls **OpenRouter** (`@preset/memory-paperguard`) on demand for grounded explanations; Reference Checker verifies citations against **Crossref** and **OpenAlex**.
5. **Auto-Stop & CloudFront Origin Sync (Slate)**: **EventBridge** + **Lambda** stops EC2 nightly at 22:00 ICT (15:00 UTC) and syncs the new EC2 public DNS to CloudFront on every start.

---

## 3. Monthly Cost Comparison (`ap-southeast-1`, ~6h/day EC2)

| Component | Previous (Elastic IP, HTTP) | New Best Practice (CloudFront, No EIP) |
|---|---:|---:|
| EC2 `t3.large` (~180h/mo) | $16.92 | $16.92 |
| EBS gp3 50 GB | $4.80 | $4.80 |
| Elastic IP / Public IPv4 | **$3.65** (24/7) | **$0.90** (only while running) |
| CloudFront (HTTPS + 1 TB CDN) | $0.00 (off) | **$0.00** (Always Free Tier) |
| S3 (`models` + `web` ~5 GB) | $0.12 | $0.12 |
| S3 Gateway Endpoint + SSM + Lambda + Budgets | $0.00 | **$0.00** |
| **Estimated Total / month** | **~$25.49** (HTTP, port 22/80 open) | **~$22.74** (**HTTPS, CDN, port 22/80 locked**) |
