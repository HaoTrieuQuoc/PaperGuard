data "aws_caller_identity" "current" {}

data "aws_vpc" "default" {
  default = true
}

data "aws_subnets" "default" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default.id]
  }
}

data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"] # Canonical

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*"]
  }

  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}

resource "random_id" "suffix" {
  byte_length = 4
}

# ---------------------------------------------------------------------------
# S3 Bucket 1: Private storage for AI model weights & Paper Memory backups
# ---------------------------------------------------------------------------
resource "aws_s3_bucket" "models" {
  bucket = "${var.project_name}-models-${random_id.suffix.hex}"
}

resource "aws_s3_bucket_public_access_block" "models" {
  bucket                  = aws_s3_bucket.models.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# ---------------------------------------------------------------------------
# S3 Bucket 2: Private static hosting for React frontend (served via CloudFront OAC)
# ---------------------------------------------------------------------------
resource "aws_s3_bucket" "web" {
  bucket = "${var.project_name}-web-${random_id.suffix.hex}"
}

resource "aws_s3_bucket_public_access_block" "web" {
  bucket                  = aws_s3_bucket.web.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# ---------------------------------------------------------------------------
# IAM Role & Instance Profile for EC2 (read models from S3 without static keys)
# ---------------------------------------------------------------------------
resource "aws_iam_role" "ec2_role" {
  name = "${var.project_name}-ec2-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action    = "sts:AssumeRole"
      Effect    = "Allow"
      Principal = { Service = "ec2.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy" "ec2_s3_models" {
  name = "${var.project_name}-ec2-s3-models"
  role = aws_iam_role.ec2_role.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["s3:ListBucket"]
        Resource = [aws_s3_bucket.models.arn]
      },
      {
        Effect   = "Allow"
        Action   = ["s3:GetObject", "s3:PutObject"]
        Resource = ["${aws_s3_bucket.models.arn}/*"]
      }
    ]
  })
}

resource "aws_iam_instance_profile" "ec2_profile" {
  name = "${var.project_name}-ec2-profile"
  role = aws_iam_role.ec2_role.name
}

# ---------------------------------------------------------------------------
# EC2 Key Pair, Security Group, Instance, and Elastic IP
# ---------------------------------------------------------------------------
resource "aws_key_pair" "deployer" {
  key_name   = "${var.project_name}-deployer"
  public_key = file(pathexpand(var.ssh_public_key_path))
}

resource "aws_security_group" "backend" {
  name        = "${var.project_name}-backend-sg"
  description = "Allow SSH and HTTP (Nginx to FastAPI) for PaperGuard backend"
  vpc_id      = data.aws_vpc.default.id

  ingress {
    description = "SSH"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    description = "HTTP via Nginx (CloudFront /api/* origin)"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_instance" "backend" {
  ami                         = data.aws_ami.ubuntu.id
  instance_type               = var.instance_type
  subnet_id                   = data.aws_subnets.default.ids[0]
  vpc_security_group_ids      = [aws_security_group.backend.id]
  key_name                    = aws_key_pair.deployer.key_name
  iam_instance_profile        = aws_iam_instance_profile.ec2_profile.name
  associate_public_ip_address = true

  root_block_device {
    volume_type           = "gp3"
    volume_size           = var.ebs_volume_size
    delete_on_termination = true
  }

  user_data = templatefile("${path.module}/templates/user_data.sh", {
    git_repo_url  = var.git_repo_url
    git_branch    = var.git_branch
    models_bucket = aws_s3_bucket.models.bucket
  })

  tags = {
    Name = "${var.project_name}-backend"
  }

  # A stopped instance reports associate_public_ip_address = false (no IPv4 until it starts again);
  # without this, the scheduled stop makes Terraform plan to destroy and recreate the instance.
  lifecycle {
    ignore_changes = [associate_public_ip_address]
  }
}

# ---------------------------------------------------------------------------
# CloudFront Distribution (HTTPS): /* -> S3 React SPA, /api/* -> EC2 Backend
# (No Elastic IP: EC2 uses ephemeral public IPv4; Lambda origin_sync updates
#  the CloudFront origin DNS automatically whenever EC2 restarts.)
# ---------------------------------------------------------------------------
resource "aws_cloudfront_origin_access_control" "web_oac" {
  name                              = "${var.project_name}-web-oac"
  description                       = "OAC for PaperGuard React static frontend bucket"
  origin_access_control_origin_type = "s3"
  signing_behavior                  = "always"
  signing_protocol                  = "sigv4"
}

data "aws_cloudfront_cache_policy" "caching_optimized" {
  name = "Managed-CachingOptimized"
}

data "aws_cloudfront_cache_policy" "caching_disabled" {
  name = "Managed-CachingDisabled"
}

data "aws_cloudfront_origin_request_policy" "all_viewer" {
  name = "Managed-AllViewer"
}

resource "aws_cloudfront_cache_policy" "media_images" {
  count       = var.enable_cloudfront ? 1 : 0
  name        = "${var.project_name}-media-images-cache"
  comment     = "Cache immutable PDF page PNGs and crop PNGs keyed by all query strings (scale, bbox)"
  default_ttl = 86400
  max_ttl     = 604800
  min_ttl     = 3600

  parameters_in_cache_key_and_forwarded_to_origin {
    cookies_config {
      cookie_behavior = "none"
    }
    headers_config {
      header_behavior = "none"
    }
    query_strings_config {
      query_string_behavior = "all"
    }
    enable_accept_encoding_brotli = false
    enable_accept_encoding_gzip   = false
  }
}

resource "aws_cloudfront_distribution" "web" {
  count               = var.enable_cloudfront ? 1 : 0
  enabled             = true
  is_ipv6_enabled     = true
  default_root_object = "index.html"
  comment             = "PaperGuard HTTPS Frontend (S3) + Backend (/api/* -> EC2)"
  price_class         = "PriceClass_200" # Includes Asia (Singapore) edge locations

  origin {
    domain_name              = aws_s3_bucket.web.bucket_regional_domain_name
    origin_id                = "s3-web"
    origin_access_control_id = aws_cloudfront_origin_access_control.web_oac.id
  }

  origin {
    # public_dns is empty while EC2 is stopped; origins are ignored below, so the fallback is never written
    domain_name = coalesce(aws_instance.backend.public_dns, "ec2-stopped.invalid")
    origin_id   = "ec2-backend"

    custom_origin_config {
      http_port                = 80
      https_port               = 443
      origin_protocol_policy   = "http-only"
      origin_ssl_protocols     = ["TLSv1.2"]
      origin_read_timeout      = 60
      origin_keepalive_timeout = 60
    }
  }

  default_cache_behavior {
    target_origin_id       = "s3-web"
    viewer_protocol_policy = "redirect-to-https"
    allowed_methods        = ["GET", "HEAD", "OPTIONS"]
    cached_methods         = ["GET", "HEAD"]
    cache_policy_id        = data.aws_cloudfront_cache_policy.caching_optimized.id
    compress               = true
  }

  # Cache immutable rendered PDF pages and evidence crops at CloudFront edge (keyed by query strings)
  ordered_cache_behavior {
    path_pattern           = "/api/jobs/*/pages/*"
    target_origin_id       = "ec2-backend"
    viewer_protocol_policy = "redirect-to-https"
    allowed_methods        = ["GET", "HEAD", "OPTIONS"]
    cached_methods         = ["GET", "HEAD"]
    cache_policy_id        = aws_cloudfront_cache_policy.media_images[0].id
    compress               = false
  }

  ordered_cache_behavior {
    path_pattern           = "/api/jobs/*/crop.png"
    target_origin_id       = "ec2-backend"
    viewer_protocol_policy = "redirect-to-https"
    allowed_methods        = ["GET", "HEAD", "OPTIONS"]
    cached_methods         = ["GET", "HEAD"]
    cache_policy_id        = aws_cloudfront_cache_policy.media_images[0].id
    compress               = false
  }

  ordered_cache_behavior {
    path_pattern             = "/api/*"
    target_origin_id         = "ec2-backend"
    viewer_protocol_policy   = "redirect-to-https"
    allowed_methods          = ["DELETE", "GET", "HEAD", "OPTIONS", "PATCH", "POST", "PUT"]
    cached_methods           = ["GET", "HEAD"]
    cache_policy_id          = data.aws_cloudfront_cache_policy.caching_disabled.id
    origin_request_policy_id = data.aws_cloudfront_origin_request_policy.all_viewer.id
  }

  # SPA routing fallback so React Router paths like /job/<id> return index.html
  custom_error_response {
    error_code            = 403
    response_code         = 200
    response_page_path    = "/index.html"
    error_caching_min_ttl = 10
  }

  custom_error_response {
    error_code            = 404
    response_code         = 200
    response_page_path    = "/index.html"
    error_caching_min_ttl = 10
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    cloudfront_default_certificate = true
  }

  # The EC2 public DNS changes on every start and is empty while stopped; Lambda origin_sync keeps the
  # ec2-backend origin current, so Terraform must not write a stale or empty DNS back.
  lifecycle {
    ignore_changes = [origin]
  }
}

resource "aws_s3_bucket_policy" "web_cloudfront" {
  count  = var.enable_cloudfront ? 1 : 0
  bucket = aws_s3_bucket.web.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid       = "AllowCloudFrontOACRead"
      Effect    = "Allow"
      Principal = { Service = "cloudfront.amazonaws.com" }
      Action    = "s3:GetObject"
      Resource  = "${aws_s3_bucket.web.arn}/*"
      Condition = {
        StringEquals = {
          "AWS:SourceArn" = aws_cloudfront_distribution.web[0].arn
        }
      }
    }]
  })
}

# ---------------------------------------------------------------------------
# Working-hours schedule: Lambda + EventBridge start/stop EC2 (var.ec2_schedules, UTC cron)
# Default: on 10:00-13:00 and 15:00-22:00 Vietnam time (UTC+7), every day
# ---------------------------------------------------------------------------
data "archive_file" "auto_stop_zip" {
  count       = var.auto_stop_enabled ? 1 : 0
  type        = "zip"
  source_file = "${path.module}/templates/auto_stop.py"
  output_path = "${path.module}/.build/auto_stop.zip"
}

resource "aws_iam_role" "auto_stop_lambda" {
  count = var.auto_stop_enabled ? 1 : 0
  name  = "${var.project_name}-auto-stop-lambda-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action    = "sts:AssumeRole"
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy" "auto_stop_ec2" {
  count = var.auto_stop_enabled ? 1 : 0
  name  = "${var.project_name}-auto-stop-ec2-policy"
  role  = aws_iam_role.auto_stop_lambda[0].id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["ec2:DescribeInstances", "ec2:StartInstances", "ec2:StopInstances"]
        Resource = "*"
      },
      {
        Effect   = "Allow"
        Action   = ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "arn:aws:logs:*:*:*"
      }
    ]
  })
}

resource "aws_lambda_function" "auto_stop" {
  count            = var.auto_stop_enabled ? 1 : 0
  filename         = data.archive_file.auto_stop_zip[0].output_path
  source_code_hash = data.archive_file.auto_stop_zip[0].output_base64sha256
  function_name    = "${var.project_name}-auto-stop-ec2"
  role             = aws_iam_role.auto_stop_lambda[0].arn
  handler          = "auto_stop.handler"
  runtime          = "python3.12"
  timeout          = 30

  environment {
    variables = {
      INSTANCE_ID = aws_instance.backend.id
    }
  }
}

resource "aws_cloudwatch_event_rule" "ec2_schedule" {
  for_each            = var.auto_stop_enabled ? var.ec2_schedules : {}
  name                = "${var.project_name}-ec2-${each.key}"
  description         = "${title(each.value.action)} PaperGuard EC2 (${each.key} ICT)"
  schedule_expression = each.value.cron
}

resource "aws_cloudwatch_event_target" "ec2_schedule" {
  for_each  = aws_cloudwatch_event_rule.ec2_schedule
  rule      = each.value.name
  target_id = "PaperGuardEC2-${each.key}"
  arn       = aws_lambda_function.auto_stop[0].arn
  input     = jsonencode({ action = var.ec2_schedules[each.key].action })
}

resource "aws_lambda_permission" "ec2_schedule" {
  for_each      = aws_cloudwatch_event_rule.ec2_schedule
  statement_id  = "AllowEventBridge-${each.key}"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.auto_stop[0].function_name
  principal     = "events.amazonaws.com"
  source_arn    = each.value.arn
}

# ---------------------------------------------------------------------------
# Dynamic Origin Sync: updates CloudFront /api/* origin when EC2 restarts
# ---------------------------------------------------------------------------
data "archive_file" "origin_sync_zip" {
  count       = var.enable_cloudfront ? 1 : 0
  type        = "zip"
  source_file = "${path.module}/templates/origin_sync.py"
  output_path = "${path.module}/.build/origin_sync.zip"
}

resource "aws_iam_role" "origin_sync_lambda" {
  count = var.enable_cloudfront ? 1 : 0
  name  = "${var.project_name}-origin-sync-lambda-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action    = "sts:AssumeRole"
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy" "origin_sync_policy" {
  count = var.enable_cloudfront ? 1 : 0
  name  = "${var.project_name}-origin-sync-policy"
  role  = aws_iam_role.origin_sync_lambda[0].id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["ec2:DescribeInstances"]
        Resource = "*"
      },
      {
        Effect   = "Allow"
        Action   = ["cloudfront:GetDistributionConfig", "cloudfront:UpdateDistribution"]
        Resource = aws_cloudfront_distribution.web[0].arn
      },
      {
        Effect   = "Allow"
        Action   = ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "arn:aws:logs:*:*:*"
      }
    ]
  })
}

resource "aws_lambda_function" "origin_sync" {
  count            = var.enable_cloudfront ? 1 : 0
  filename         = data.archive_file.origin_sync_zip[0].output_path
  source_code_hash = data.archive_file.origin_sync_zip[0].output_base64sha256
  function_name    = "${var.project_name}-origin-sync-cf"
  role             = aws_iam_role.origin_sync_lambda[0].arn
  handler          = "origin_sync.handler"
  runtime          = "python3.12"
  timeout          = 30

  environment {
    variables = {
      INSTANCE_ID     = aws_instance.backend.id
      DISTRIBUTION_ID = aws_cloudfront_distribution.web[0].id
      ORIGIN_ID       = "ec2-backend"
    }
  }
}

resource "aws_cloudwatch_event_rule" "ec2_running_sync" {
  count       = var.enable_cloudfront ? 1 : 0
  name        = "${var.project_name}-ec2-running-sync"
  description = "Sync EC2 ephemeral public DNS to CloudFront origin on start"

  event_pattern = jsonencode({
    source      = ["aws.ec2"]
    detail-type = ["EC2 Instance State-change Notification"]
    detail = {
      instance-id = [aws_instance.backend.id]
      state       = ["running"]
    }
  })
}

resource "aws_cloudwatch_event_target" "origin_sync_target" {
  count     = var.enable_cloudfront ? 1 : 0
  rule      = aws_cloudwatch_event_rule.ec2_running_sync[0].name
  target_id = "SyncPaperGuardCloudFrontOrigin"
  arn       = aws_lambda_function.origin_sync[0].arn
}

resource "aws_lambda_permission" "allow_eventbridge_sync" {
  count         = var.enable_cloudfront ? 1 : 0
  statement_id  = "AllowExecutionFromEventBridgeSync"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.origin_sync[0].function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.ec2_running_sync[0].arn
}

# ---------------------------------------------------------------------------
# Optional Monthly AWS Budget Alert (set budget_alert_email in terraform.tfvars)
# ---------------------------------------------------------------------------
resource "aws_budgets_budget" "monthly" {
  count        = var.budget_alert_email != "" ? 1 : 0
  name         = "${var.project_name}-monthly-budget"
  budget_type  = "COST"
  limit_amount = var.monthly_budget_limit_usd
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 50
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.budget_alert_email]
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 80
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.budget_alert_email]
  }
}
