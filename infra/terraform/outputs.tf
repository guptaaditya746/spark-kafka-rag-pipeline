output "bucket" {
  value = aws_s3_bucket.docs.bucket
}

output "instance_id" {
  value = aws_instance.node.id
}

output "api_port_forward" {
  description = "Reach the API from your machine without opening any port."
  value       = "aws ssm start-session --region ${var.region} --target ${aws_instance.node.id} --document-name AWS-StartPortForwardingSession --parameters portNumber=18000,localPortNumber=18000"
}

output "airflow_port_forward" {
  value = "aws ssm start-session --region ${var.region} --target ${aws_instance.node.id} --document-name AWS-StartPortForwardingSession --parameters portNumber=18080,localPortNumber=18080"
}
