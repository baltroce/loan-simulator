output "cloudfront_url" {
  description = "HTTPS base URL of the API (use it as VITE_API_BASE_URL and for MCP)"
  value       = "https://${aws_cloudfront_distribution.app.domain_name}"
}

output "instance_id" {
  description = "EC2 instance id, for starting an SSM Session Manager session"
  value       = aws_instance.app.id
}

output "origin_secret" {
  description = "X-Origin-Secret value (read with: terraform output -raw origin_secret)"
  value       = random_password.origin_secret.result
  sensitive   = true
}
