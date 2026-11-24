output "web_url" {
  description = "Active PaperGuard web URL (CloudFront HTTPS when enabled, otherwise EC2 Nginx HTTP)"
  value       = var.enable_cloudfront ? "https://${aws_cloudfront_distribution.web[0].domain_name}" : "http://${aws_instance.backend.public_ip}"
}

output "cloudfront_url" {
  description = "Public HTTPS URL for PaperGuard web app (/* -> S3, /api/* -> EC2)"
  value       = var.enable_cloudfront ? "https://${aws_cloudfront_distribution.web[0].domain_name}" : ""
}

output "cloudfront_distribution_id" {
  description = "CloudFront Distribution ID (used for cache invalidation after frontend deploy)"
  value       = var.enable_cloudfront ? aws_cloudfront_distribution.web[0].id : ""
}

output "ec2_instance_id" {
  description = "EC2 Instance ID (used by cloud.ps1 up/down)"
  value       = aws_instance.backend.id
}

output "ec2_public_ip" {
  description = "Current ephemeral Public IP of EC2 backend (no Elastic IP)"
  value       = aws_instance.backend.public_ip
}

output "ec2_public_dns" {
  description = "Current ephemeral Public DNS of EC2 backend"
  value       = aws_instance.backend.public_dns
}

output "s3_models_bucket" {
  description = "Private S3 bucket for AI model weights and Paper Memory DB"
  value       = aws_s3_bucket.models.bucket
}

output "s3_web_bucket" {
  description = "Private S3 bucket hosting React frontend dist/ for CloudFront"
  value       = aws_s3_bucket.web.bucket
}

output "ssh_command" {
  description = "SSH command to connect to EC2"
  value       = "ssh -i infra/terraform/.keys/paperguard_ec2 ubuntu@${aws_instance.backend.public_ip}"
}
