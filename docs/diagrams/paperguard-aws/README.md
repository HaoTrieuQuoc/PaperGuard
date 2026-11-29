# PaperGuard AWS Architecture (CloudFront, No Elastic IP)

![PaperGuard AWS Architecture](paperguard-aws.png)

> **Interactive diagram**: open [`paperguard-aws.html`](paperguard-aws.html) in a browser to highlight each of the 5 numbered flows, step through them arrow by arrow, and click any component to see its role in PaperGuard.
>
> **Records mode**:
> - Where each drawn fact comes from, with fingerprints: [`paperguard-aws.sources.md`](paperguard-aws.sources.md)
> - Why it is drawn this way, and open questions: [`paperguard-aws.decisions.md`](paperguard-aws.decisions.md)
> - Diagram spec (JSON): [`paperguard-aws.json`](paperguard-aws.json)

---

## 1. The 5 flows

1. **HTTPS web and API (blue)**: Lecturers reach CloudFront over HTTPS. `/*` comes from the private `S3 Web` bucket through Origin Access Control; `/api/*` goes to Nginx on EC2 (port 80) and on to FastAPI, whose 4 AI modules keep their data on EBS gp3 50 GB (`jobs/`, `memory_v2/`, `refcache/`). Rendered page images and evidence crops are cached at the CloudFront edge.
2. **Deploy (orange)**: a push to `main` runs GitHub Actions, which deploys the backend over SSH (`git reset`, `pip install`, web build, `systemctl restart paperguard`). The operator publishes the web app with `infra/cloud.ps1 deploy-web` (S3 sync + CloudFront invalidation) and uploads model files with `infra/cloud.ps1 sync-models`.
3. **Model weights (teal)**: EC2 reads model files from and writes backups to `S3 Models` through its IAM instance role, with no stored AWS keys.
4. **External AI and refs (purple, dashed)**: Paper Memory calls **OpenRouter** (`@preset/memory-paperguard`) on demand; the Reference Checker verifies citations against **Crossref** and **OpenAlex**.
5. **Schedule and origin sync (slate)**: EventBridge invokes Lambda `auto_stop` to start EC2 at 10:00 and 15:00 and stop it at 13:00 and 22:00 ICT. When EC2 reaches `running`, Lambda `origin_sync` writes the new public DNS into the CloudFront `/api/*` origin.

## 2. Security today

- The EC2 security group allows SSH (`22`) and HTTP (`80`) from `0.0.0.0/0`; CloudFront reaches EC2 over HTTP on port 80.
- Backend secrets sit in `.env` on EC2; the deploy key is a GitHub repository secret.
- **Planned, not yet in Terraform**: limit port 80 to the CloudFront origin-facing prefix list with an `X-Origin-Verify` header check, move SSH to SSM Session Manager and secrets to SSM Parameter Store, and add a free S3 gateway endpoint.

## 3. Why CloudFront instead of an Elastic IP

- **Elastic IP**: billed `$0.005/hour` 24/7, even while EC2 is stopped.
- **Ephemeral public IPv4**: billed only while EC2 runs (about 10 h/day on the current schedule); `origin_sync` keeps CloudFront pointed at the new DNS name.
- **CloudFront free tier**: 1 TB transfer and 10M requests/month, HTTPS on the default `cloudfront.net` certificate, edge caching for the React app.
- **No NAT gateway**: EC2 stays in the public subnet, so outbound calls to OpenRouter, Crossref and OpenAlex need no NAT gateway (about `$32/month` avoided).
