output "ecr_repository_url" {
  description = "Push the image here"
  value       = aws_ecr_repository.this.repository_url
}

output "mcp_url" {
  description = "Streamable HTTP MCP endpoint"
  value       = "http://${aws_lb.this.dns_name}/mcp"
}

output "health_url" {
  description = "Liveness endpoint"
  value       = "http://${aws_lb.this.dns_name}/healthz"
}
