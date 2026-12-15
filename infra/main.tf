locals {
  name        = "loan-simulator"
  db_name     = "loansim"
  db_user     = "loansim"
  model_arn   = "arn:aws:bedrock:${var.region}::foundation-model/${var.bedrock_model_id}"
  common_tags = { Project = "loan-simulator" }

  # sslmode=require: RDS is reached over TLS.
  database_url = "postgresql+psycopg://${local.db_user}:${random_password.db.result}@${aws_db_instance.postgres.address}:5432/${local.db_name}?sslmode=require"
}

data "aws_vpc" "default" {
  default = true
}

data "aws_subnets" "default" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default.id]
  }
}

data "aws_ami" "al2023" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-2023.*-x86_64"]
  }

  filter {
    name   = "architecture"
    values = ["x86_64"]
  }
}

data "aws_ec2_managed_prefix_list" "cloudfront" {
  name = "com.amazonaws.global.cloudfront.origin-facing"
}

resource "random_password" "db" {
  length  = 32
  special = false
}

resource "random_password" "origin_secret" {
  length  = 48
  special = false
}

# --- SSM Parameter Store (read by the instance at boot) ---

resource "aws_ssm_parameter" "database_url" {
  name  = "/${local.name}/DATABASE_URL"
  type  = "SecureString"
  value = local.database_url
  tags  = local.common_tags
}

resource "aws_ssm_parameter" "origin_secret" {
  name  = "/${local.name}/ORIGIN_SECRET"
  type  = "SecureString"
  value = random_password.origin_secret.result
  tags  = local.common_tags
}

# --- IAM: Bedrock on one model, read of the two parameters, and Session Manager ---

data "aws_iam_policy_document" "assume_ec2" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

data "aws_iam_policy_document" "app" {
  # In-region foundation model only. If the "us." inference profile fallback is ever needed,
  # also allow that inference profile ARN plus the foundation model ARN with a wildcard in the
  # region segment only, because a cross-region profile routes the call to other regions.
  statement {
    sid       = "InvokeBedrockModel"
    actions   = ["bedrock:InvokeModel"]
    resources = [local.model_arn]
  }

  statement {
    sid     = "ReadAppParameters"
    actions = ["ssm:GetParameter"]
    resources = [
      aws_ssm_parameter.database_url.arn,
      aws_ssm_parameter.origin_secret.arn,
    ]
  }
}

resource "aws_iam_role" "app" {
  name               = "${local.name}-app"
  assume_role_policy = data.aws_iam_policy_document.assume_ec2.json
  tags               = local.common_tags
}

resource "aws_iam_role_policy" "app" {
  name   = "app"
  role   = aws_iam_role.app.id
  policy = data.aws_iam_policy_document.app.json
}

# Needed for SSM Session Manager, the only way in (there is no SSH).
resource "aws_iam_role_policy_attachment" "session_manager" {
  role       = aws_iam_role.app.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_instance_profile" "app" {
  name = "${local.name}-app"
  role = aws_iam_role.app.name
}

# --- EC2 ---

resource "aws_security_group" "app" {
  name_prefix = "${local.name}-app-"
  description = "API server: reachable from CloudFront only, no SSH"
  vpc_id      = data.aws_vpc.default.id
  tags        = local.common_tags

  # The CloudFront prefix list counts as many rules against the security group quota.
  ingress {
    description     = "CloudFront origin-facing to the API"
    from_port       = 8000
    to_port         = 8000
    protocol        = "tcp"
    prefix_list_ids = [data.aws_ec2_managed_prefix_list.cloudfront.id]
  }

  egress {
    description = "Package installs, SSM, Bedrock, RDS"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_instance" "app" {
  ami                         = data.aws_ami.al2023.id
  instance_type               = var.instance_type
  subnet_id                   = data.aws_subnets.default.ids[0]
  vpc_security_group_ids      = [aws_security_group.app.id]
  iam_instance_profile        = aws_iam_instance_profile.app.name
  associate_public_ip_address = true
  user_data_replace_on_change = true
  tags                        = merge(local.common_tags, { Name = local.name })

  # replace() strips carriage returns: a Windows git checkout may have turned LF into CRLF, which breaks bash.
  user_data = replace(templatefile("${path.module}/user_data.sh.tftpl", {
    region           = var.region
    python_version   = var.python_version
    repo_url         = var.repo_url
    repo_ref         = var.repo_ref
    bedrock_model_id = var.bedrock_model_id
    cors_origin      = var.cors_origin
  }), "\r", "")

  metadata_options {
    http_endpoint = "enabled"
    http_tokens   = "required"
  }

  root_block_device {
    volume_size = 20
    encrypted   = true
  }

  # The boot script reads both parameters, so they must exist first.
  depends_on = [aws_ssm_parameter.database_url, aws_ssm_parameter.origin_secret]
}

resource "aws_eip" "app" {
  domain   = "vpc"
  instance = aws_instance.app.id
  tags     = local.common_tags
}
