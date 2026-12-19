variable "project" {
  type    = string
  default = "spark-kafka-rag-pipeline"
}

variable "region" {
  type    = string
  default = "eu-central-1"
}

variable "instance_type" {
  description = "Single-node deployment of the full compose stack. 4 vCPU / 16 GiB is the practical minimum."
  type        = string
  default     = "m7i.xlarge"
}

variable "root_volume_gb" {
  type    = number
  default = 100
}

variable "repo_url" {
  description = "Git repository cloned onto the instance."
  type        = string
}

variable "repo_ref" {
  type    = string
  default = "main"
}

variable "api_ingress_cidrs" {
  description = "CIDRs allowed to reach the RAG API (port 18000). Empty = no public ingress; use SSM port forwarding."
  type        = list(string)
  default     = []
}

variable "anthropic_api_key_ssm_param" {
  description = "Name of an existing SSM SecureString parameter holding ANTHROPIC_API_KEY (optional)."
  type        = string
  default     = ""
}

variable "raw_transition_days" {
  description = "Move raw documents to S3 Standard-IA after this many days."
  type        = number
  default     = 30
}
