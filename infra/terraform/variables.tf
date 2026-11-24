variable "aws_profile" {
  description = "AWS CLI profile configured via `aws configure --profile ...`"
  type        = string
  default     = "paperguard"
}

variable "aws_region" {
  description = "AWS region (ap-southeast-1 = Singapore)"
  type        = string
  default     = "ap-southeast-1"
}

variable "project_name" {
  description = "Prefix for all AWS resources"
  type        = string
  default     = "paperguard"
}

variable "instance_type" {
  description = "EC2 instance type. Default t3.large (2 vCPU, 8 GB RAM CPU, ~$0.094/h). Switch to g4dn.xlarge for NVIDIA T4 GPU after quota approval."
  type        = string
  default     = "t3.large"
}

variable "ebs_volume_size" {
  description = "Root EBS gp3 volume size in GB"
  type        = number
  default     = 50
}

variable "ssh_public_key_path" {
  description = "Path to local SSH public key (.pub) to authorize on EC2"
  type        = string
  default     = "./.keys/paperguard_ec2.pub"
}

variable "git_repo_url" {
  description = "GitHub repository URL to clone on EC2 during bootstrap"
  type        = string
  default     = "https://github.com/HaoTrieuQuoc/PaperGuard.git"
}

variable "git_branch" {
  description = "Git branch to deploy on EC2"
  type        = string
  default     = "main"
}

variable "auto_stop_enabled" {
  description = "Automatically stop EC2 every night at 22:00 Vietnam time (15:00 UTC) to protect AWS credits"
  type        = bool
  default     = true
}

variable "enable_cloudfront" {
  description = "Create CloudFront HTTPS distribution (set true after AWS verifies the new account for CloudFront)"
  type        = bool
  default     = false
}

variable "auto_stop_schedule" {
  description = "EventBridge cron expression in UTC (15:00 UTC = 22:00 ICT)"
  type        = string
  default     = "cron(0 15 * * ? *)"
}

variable "monthly_budget_limit_usd" {
  description = "Monthly AWS Budget limit in USD"
  type        = string
  default     = "80"
}

variable "budget_alert_email" {
  description = "Email address for 50% and 80% monthly budget alerts (leave empty to skip creating budget)"
  type        = string
  default     = ""
}
