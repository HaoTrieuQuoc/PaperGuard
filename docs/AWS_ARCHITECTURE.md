# PaperGuard - AWS Cloud Architecture

Tài liệu mô tả kiến trúc triển khai **PaperGuard trên AWS (`ap-southeast-1`, Singapore)** đang vận hành thực tế, kèm sơ đồ **AWSketch** được kiểm chứng bằng **Records mode** và phân tích tối ưu chi phí sau khi thay thế Elastic IP bằng CloudFront.

![PaperGuard AWS Architecture](diagrams/paperguard-aws/paperguard-aws.png)

> **Sơ đồ tương tác & Audit Trail (AWSketch Records mode)**:
> - Mở sơ đồ tương tác (bấm từng luồng 1–5 và từng icon AWS): [`diagrams/paperguard-aws/paperguard-aws.html`](diagrams/paperguard-aws/paperguard-aws.html)
> - Nguồn đối chiếu & fingerprint: [`diagrams/paperguard-aws/paperguard-aws.sources.md`](diagrams/paperguard-aws/paperguard-aws.sources.md)
> - Quyết định kiến trúc & backlog bảo mật: [`diagrams/paperguard-aws/paperguard-aws.decisions.md`](diagrams/paperguard-aws/paperguard-aws.decisions.md)
> - Đặc tả JSON: [`diagrams/paperguard-aws/paperguard-aws.json`](diagrams/paperguard-aws/paperguard-aws.json)

---

## 1. Tài nguyên AWS đang chạy thực tế (`infra/terraform/main.tf`)

| Thành phần | Dịch vụ AWS | Cấu hình thực tế | Vai trò |
|---|---|---|---|
| **Edge & HTTPS** | Amazon CloudFront (`E18WFUNUUAGHU9`) | `https://d3iqei3ta2gxzk.cloudfront.net` · `PriceClass_200` · Always Free 1 TB/tháng | Chấm dứt TLS (HTTPS), phục vụ `/*` từ S3 Web qua OAC và proxy `/api/*` tới EC2 (`CachingDisabled`, `AllViewer`, timeout 60s) |
| **Frontend Static** | Amazon S3 (`paperguard-web-80239807`) | Private 100%, chỉ mở cho CloudFront qua OAC (SigV4) | Chứa bundle React + Vite (`platform/web/dist`), hỗ trợ SPA fallback `403/404 -> /index.html` |
| **Backend & AI Host** | Amazon EC2 (`i-07b7676302a955c5e`) | `c7i.xlarge` (4 vCPU AVX-512, 8 GB RAM), Ubuntu 22.04, **IPv4 động (không Elastic IP)** | Chạy Nginx (`:80`) → FastAPI (`127.0.0.1:8000`, `systemd`) xử lý cả 4 module AI |
| **Persistent Disk** | Amazon EBS (`gp3`) | 50 GB | Lưu `data/jobs/`, `data/refcache/`, và kho `data/memory_v2/` (640 bài, 35.960 đoạn) qua các lần tắt/bật EC2 |
| **Model Storage** | Amazon S3 (`paperguard-models-80239807`) | Private 100%, truy cập qua EC2 IAM Instance Profile | Lưu trọng số `PGLayoutNet`, `field_tagger`, `field_compat` và backup `memory_v2` |
| **Lịch bật/tắt EC2** | EventBridge + Lambda (`paperguard-auto-stop-ec2`) | Bật 10:00 & 15:00, tắt 13:00 & 22:00 giờ VN mỗi ngày (`cron(0 3/8/6/15 * * ? *)` UTC, biến `ec2_schedules`) | Chỉ chạy EC2 trong giờ làm việc để tiết kiệm credit |
| **Dynamic Origin Sync** | EventBridge + Lambda (`paperguard-origin-sync-cf`) | Trigger theo `EC2 Instance State-change -> running` | Tự động cập nhật `/api/*` origin DNS của CloudFront khi EC2 bật lại với IP động mới |
| **Identity & Cost** | IAM Roles + AWS Budgets | `paperguard-ec2-role`, Lambda roles riêng biệt, cảnh báo 50% / 80% | Không dùng AWS key tĩnh trên EC2; kiểm soát hạn mức chi tiêu hàng tháng |

---

## 2. Năm luồng dữ liệu chính trên sơ đồ

1. **HTTPS Web & API (Xanh dương)**: Người dùng truy cập `https://d3iqei3ta2gxzk.cloudfront.net`. CloudFront phục vụ giao diện tĩnh từ `S3 Web` qua OAC và chuyển tiếp `/api/*` tới Nginx → FastAPI → EBS gp3.
2. **CI/CD Deploy (Cam)**: Push lên `main` kích hoạt `.github/workflows/deploy.yml` để cập nhật code backend trên EC2 và restart `systemd`; frontend build `platform/web/dist` được sync lên `S3 Web` và xóa cache CloudFront (`/*`).
3. **S3 Models & Memory (Xanh ngọc)**: EC2 tải trọng số model AI từ `S3 Models` bằng quyền tạm của IAM Instance Profile.
4. **External AI & Refs (Tím, nét đứt)**: Paper Memory gọi **OpenRouter** (`@preset/memory-paperguard`) theo yêu cầu; Reference Checker gọi **Crossref** và **OpenAlex** qua outbound HTTPS.
5. **Auto-Stop & CF Sync (Xám)**: EventBridge + Lambda bật EC2 lúc 10:00 & 15:00, tắt lúc 13:00 & 22:00 ICT, và tự đồng bộ lại CloudFront origin mỗi khi EC2 khởi động lại.

---

## 3. Tối ưu chi phí: Thay Elastic IP bằng CloudFront

| Hạng mục (`ap-southeast-1`, ~6 giờ/ngày) | Trước đây (Elastic IP, HTTP) | Hiện tại (CloudFront, bỏ EIP) |
|---|---:|---:|
| **EC2 `c7i.xlarge`** (~180 giờ/tháng) | ~\$37.80 | ~\$37.80 |
| **EBS gp3 50 GB** | \$4.80 | \$4.80 |
| **Elastic IP / Public IPv4** | **\$3.65** (tính 24/7 kể cả khi EC2 tắt) | **~\$0.90** (chỉ tính lúc EC2 bật, tắt = \$0) |
| **CloudFront (HTTPS + CDN)** | \$0.00 (chưa bật) | **\$0.00** (Always Free 1 TB + 10M req/tháng) |
| **Lambda + EventBridge + S3 + Budgets** | ~\$0.12 | ~\$0.12 |
| **Lợi ích đạt được** | HTTP trần, tốn phí EIP 24/7 | **Rẻ hơn ~\$2.75/tháng**, có **HTTPS + Edge CDN + Shield Standard**, không tốn \$32/tháng NAT Gateway |

---

## 4. Vận hành nhanh

```powershell
# Bật EC2 (EventBridge + Lambda tự cập nhật CloudFront origin sau vài giây)
aws ec2 start-instances --instance-ids i-07b7676302a955c5e --profile paperguard --region ap-southeast-1

# Cập nhật giao diện lên S3 Web + xóa cache CloudFront
cd platform/web; npm run build; cd ../..
aws s3 sync platform/web/dist s3://paperguard-web-80239807 --delete --profile paperguard
aws cloudfront create-invalidation --distribution-id E18WFUNUUAGHU9 --paths "/*" --profile paperguard

# Kiểm tra kiểm chứng Records mode của sơ đồ kiến trúc
python .agents/skills/awsketch/scripts/records.py check docs/diagrams/paperguard-aws
```

---

## 5. Lộ trình tăng cường bảo mật tiếp theo (Backlog trong `decisions.md`)

- Khóa Security Group port `80` của EC2 chỉ cho phép **CloudFront Managed Prefix List** (`com.amazonaws.global.cloudfront.origin-facing`) + kiểm tra header `X-Origin-Verify` tại Nginx để chặn truy cập trực tiếp vào IP EC2.
- Chuyển SSH port `22` sang **AWS Systems Manager Session Manager** và chuyển file `.env` sang **SSM Parameter Store (`SecureString`, miễn phí)** + **GitHub Actions OIDC**.
- Gắn thêm **S3 VPC Gateway Endpoint (\$0)** để lưu lượng giữa EC2 và S3 đi hoàn toàn trong mạng nội bộ AWS.
