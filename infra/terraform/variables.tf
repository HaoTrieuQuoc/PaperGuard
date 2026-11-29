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
  description = "Start/stop EC2 automatically on var.ec2_schedules to protect AWS credits"
  type        = bool
  default     = true
}

variable "enable_cloudfront" {
  description = "Create CloudFront HTTPS distribution (set true after AWS verifies the new account for CloudFront)"
  type        = bool
  default     = false
}

variable "ec2_schedules" {
  description = "EC2 start/stop times. Keys name the Vietnam time (ICT = UTC+7); cron is EventBridge UTC."
  type = map(object({
    action = string # "start" or "stop"
    cron   = string
  }))
  default = {
    "start-1000" = { action = "start", cron = "cron(0 3 * * ? *)" } # 10:00 ICT
    "stop-1300"  = { action = "stop", cron = "cron(0 6 * * ? *)" }  # 13:00 ICT
    "start-1500" = { action = "start", cron = "cron(0 8 * * ? *)" } # 15:00 ICT
    "stop-2200"  = { action = "stop", cron = "cron(0 15 * * ? *)" } # 22:00 ICT
  }
  validation {
    condition     = alltrue([for s in values(var.ec2_schedules) : contains(["start", "stop"], s.action)])
    error_message = "Each ec2_schedules action must be \"start\" or \"stop\"."
  }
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
