# Hướng dẫn Deploy PaperGuard lên AWS & Vị trí lưu Key

Tài liệu ghi chú vị trí lưu trữ toàn bộ key/cấu hình bí mật (tuyệt đối không commit lên Git) và quy trình vận hành hạ tầng AWS cho PaperGuard bằng Terraform.

---

## 1. Vị trí lưu Key & File bí mật (Gitignored)

> **Lưu ý bảo mật:** File này chỉ ghi **đường dẫn lưu trữ**, không bao giờ dán nội dung secret/private key vào tài liệu hoặc Git.

| Loại Key / File | Vị trí lưu trên máy Local | Mục đích | Trạng thái Git |
|---|---|---|---|
| **AWS CLI Credentials (`paperguard`)** | `%USERPROFILE%\.aws\credentials` & `%USERPROFILE%\.aws\config` | IAM user `terraform-paperguard` (Account `350373483426`, Region `ap-southeast-1`) cho Terraform & AWS CLI | Ngoài repo |
| **EC2 SSH Private Key** | `infra/terraform/.keys/paperguard_ec2` | Đăng nhập SSH vào EC2 (`ubuntu@<EIP>`) và dùng cho GitHub Actions Secret `EC2_SSH_KEY` | Đã chặn trong `.gitignore` (`infra/terraform/.keys/`) |
| **EC2 SSH Public Key** | `infra/terraform/.keys/paperguard_ec2.pub` | Terraform tự gắn vào AWS Key Pair `paperguard-deployer` | Đã chặn trong `.gitignore` |
| **Terraform Local Config** | `infra/terraform/terraform.tfvars` | Cấu hình `instance_type`, `budget_alert_email`, `aws_region` | Đã chặn trong `.gitignore` |
| **Terraform State** | `infra/terraform/terraform.tfstate` | Trạng thái tài nguyên AWS đã tạo | Đã chặn trong `.gitignore` |
| **OpenAlex / Backend Secrets** | `platform/backend/configs/secrets.yaml` | API key/email cho OpenAlex polite pool (copy thủ công lên EC2 qua `scp`) | Đã chặn trong `.gitignore` |

### Backup key an toàn
- Nếu đổi máy tính, chỉ cần chép riêng 2 mục: `infra/terraform/.keys/` và `infra/terraform/terraform.tfstate` (lưu trong mật khẩu/Drive cá nhân riêng tư, không đẩy lên GitHub).

---

## 2. Kiến trúc AWS (`ap-southeast-1` — Singapore)

- **CloudFront HTTPS (`https://<domain>.cloudfront.net`):**
  - `/*` → S3 Bucket Web (React `platform/web/dist/`, OAC private, online 24/7, miễn phí trong Free Tier).
  - `/api/*` → EC2 Backend (Nginx port `80` → FastAPI `127.0.0.1:8000`).
- **EC2 Backend:** Mặc định `t3.large` (2 vCPU, 8 GB RAM CPU, ~\$0.094/giờ) + EBS `gp3` 50 GB + 4 GB swap + Elastic IP + IAM Role đọc S3 Models.
- **S3 Bucket Models:** Lưu trữ private 3 bộ trọng số AI (`PGLayoutNet`, `FieldTagger v2`, `FieldCompat`) và `data/memory/`.
- **Lịch bật/tắt (EventBridge + Lambda):** EC2 tự bật lúc **10:00** và **15:00**, tự tắt lúc **13:00** và **22:00** giờ VN mỗi ngày (biến `ec2_schedules` trong Terraform). Ngoài các khung này, bật tay bằng `aws ec2 start-instances`.

---

## 3. Lệnh dựng hạ tầng & vận hành hằng ngày

### Dựng lần đầu
```powershell
terraform -chdir=infra/terraform init
terraform -chdir=infra/terraform plan
terraform -chdir=infra/terraform apply
```

### Đẩy Model Weights & Frontend lên AWS
```powershell
.\infra\cloud.ps1 sync-models   # Đẩy models/ & data/memory/ lên S3 (chỉ cần chạy 1 lần)
.\infra\cloud.ps1 deploy-web    # Build React dist/ -> S3 + làm mới cache CloudFront
```

### Bật / Tắt 1 lệnh như localhost
```powershell
.\infra\cloud.ps1 up            # Bật EC2, chờ backend sẵn sàng, in ra link HTTPS CloudFront
.\infra\cloud.ps1 down          # Tắt EC2 ngay (dừng tính tiền giờ compute)
.\infra\cloud.ps1 status        # Xem trạng thái EC2 & link web
```

### Đăng nhập SSH vào EC2
```powershell
$ip = terraform -chdir=infra/terraform output -raw ec2_public_ip
ssh -i infra/terraform/.keys/paperguard_ec2 ubuntu@$ip
```

### Nâng cấp lên GPU (`g4dn.xlarge`) trước buổi bảo vệ (tùy chọn)
1. Xin tăng quota **Running On-Demand G and VT instances** lên `4` trong AWS Service Quotas (`ap-southeast-1`).
2. Sửa `instance_type = "g4dn.xlarge"` trong `infra/terraform/terraform.tfvars`.
3. Chạy `terraform -chdir=infra/terraform apply`.

### Dọn sạch toàn bộ tài nguyên AWS sau đồ án (chi phí về \$0)
```powershell
# Xóa object trong 2 S3 bucket trước, sau đó destroy:
terraform -chdir=infra/terraform destroy
```
