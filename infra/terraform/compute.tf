data "aws_vpc" "default" { default = true }

data "aws_ssm_parameter" "ubuntu_ami" {
  name = "/aws/service/canonical/ubuntu/server/24.04/stable/current/amd64/hvm/ebs-gp3/ami-id"
}

resource "aws_security_group" "node" {
  name_prefix = "${var.project}-node-"
  vpc_id      = data.aws_vpc.default.id
  description = "RAG platform node: no inbound except optional API CIDRs"

  dynamic "ingress" {
    for_each = length(var.api_ingress_cidrs) > 0 ? [1] : []
    content {
      description = "RAG API"
      from_port   = 18000
      to_port     = 18000
      protocol    = "tcp"
      cidr_blocks = var.api_ingress_cidrs
    }
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_instance" "node" {
  ami                    = data.aws_ssm_parameter.ubuntu_ami.value
  instance_type          = var.instance_type
  iam_instance_profile   = aws_iam_instance_profile.node.name
  vpc_security_group_ids = [aws_security_group.node.id]

  metadata_options {
    http_tokens                 = "required" # IMDSv2 only
    http_put_response_hop_limit = 2          # containers reach the instance role
  }

  root_block_device {
    volume_size = var.root_volume_gb
    volume_type = "gp3"
    encrypted   = true
  }

  user_data = templatefile("${path.module}/user_data.sh.tftpl", {
    repo_url      = var.repo_url
    repo_ref      = var.repo_ref
    region        = var.region
    bucket        = aws_s3_bucket.docs.bucket
    llm_key_param = var.anthropic_api_key_ssm_param
    api_public    = length(var.api_ingress_cidrs) > 0
  })
  user_data_replace_on_change = true

  tags = { Name = "${var.project}-node" }
}
