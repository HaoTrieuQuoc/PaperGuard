# GitHub Actions deploy: look up the EC2 public IP at deploy time (it changes on every start),
# using short-lived OIDC credentials instead of a stored IP or AWS access keys.

variable "github_repository" {
  description = "Repository in GitHub's OIDC sub claim (owner@owner_id/repo@repo_id), allowed on main only"
  type        = string
  # GitHub puts immutable IDs in the sub claim, so a renamed or re-registered name cannot match.
  default = "HaoTrieuQuoc@216803116/PaperGuard@1363798095"
}

resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}

resource "aws_iam_role" "github_deploy" {
  name = "${var.project_name}-github-deploy"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Federated = aws_iam_openid_connect_provider.github.arn }
      Action    = "sts:AssumeRoleWithWebIdentity"
      Condition = {
        StringEquals = {
          "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
          "token.actions.githubusercontent.com:sub" = "repo:${var.github_repository}:ref:refs/heads/${var.git_branch}"
        }
      }
    }]
  })
}

# Read-only: DescribeInstances cannot be scoped to one instance, and it exposes no secrets.
resource "aws_iam_role_policy" "github_deploy" {
  name = "describe-ec2"
  role = aws_iam_role.github_deploy.id
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "ec2:DescribeInstances", Resource = "*" }]
  })
}

output "github_deploy_role_arn" {
  description = "Role assumed by .github/workflows/deploy.yml to find the EC2 public IP"
  value       = aws_iam_role.github_deploy.arn
}
