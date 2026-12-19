data "aws_iam_policy_document" "ec2_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "node" {
  name_prefix        = "${var.project}-node-"
  assume_role_policy = data.aws_iam_policy_document.ec2_assume.json
}

# Least privilege: only this bucket, no s3:* on the account.
data "aws_iam_policy_document" "node" {
  statement {
    sid       = "ListBucket"
    actions   = ["s3:ListBucket", "s3:GetBucketLocation"]
    resources = [aws_s3_bucket.docs.arn]
  }
  statement {
    sid       = "ObjectRW"
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:AbortMultipartUpload"]
    resources = ["${aws_s3_bucket.docs.arn}/*"]
  }
  dynamic "statement" {
    for_each = var.anthropic_api_key_ssm_param == "" ? [] : [1]
    content {
      sid       = "ReadLlmKey"
      actions   = ["ssm:GetParameter"]
      resources = ["arn:aws:ssm:${var.region}:${data.aws_caller_identity.me.account_id}:parameter/${trimprefix(var.anthropic_api_key_ssm_param, "/")}"]
    }
  }
}

data "aws_caller_identity" "me" {}

resource "aws_iam_role_policy" "node" {
  role   = aws_iam_role.node.id
  policy = data.aws_iam_policy_document.node.json
}

# Shell access through SSM Session Manager instead of SSH keys / open port 22.
resource "aws_iam_role_policy_attachment" "ssm" {
  role       = aws_iam_role.node.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_instance_profile" "node" {
  name_prefix = "${var.project}-node-"
  role        = aws_iam_role.node.name
}
