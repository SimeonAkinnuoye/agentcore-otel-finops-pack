output "gateway_endpoint" {
  description = "MCP Gateway endpoint URL for agent connections."
  value       = module.agentcore.gateway_endpoint
}

output "gateway_id" {
  description = "AgentCore Gateway identifier."
  value       = module.agentcore.gateway_id
}

output "runtime_arn" {
  description = "AgentCore Runtime ARN. Empty string when deploy_runtime is false."
  value       = module.agentcore.runtime_arn
}

output "ecr_repository_url" {
  description = "ECR repository URL. Use this to tag and push agent images."
  value       = module.agentcore.ecr_repository_url
}

output "memory_id" {
  description = "AgentCore Memory identifier."
  value       = module.agentcore.memory_id
}

output "dynamodb_table_name" {
  description = "DynamoDB session state table name."
  value       = module.agentcore.dynamodb_table_name
}

output "cognito_client_id" {
  description = "Cognito M2M App Client ID."
  value       = module.agentcore.cognito_client_id
}

output "cognito_discovery_url" {
  description = "Cognito OIDC discovery URL."
  value       = module.agentcore.cognito_discovery_url
}

output "secrets_manager_secret_arn" {
  description = "ARN of the Secrets Manager secret holding the Cognito client secret."
  value       = module.agentcore.secrets_manager_secret_arn
}

output "cognito_token_url" {
  description = "OAuth2 token endpoint for client credentials flow."
  value       = module.agentcore.cognito_token_url
}

output "cognito_scope" {
  description = "OAuth2 scope required for Gateway invocation."
  value       = module.agentcore.cognito_scope
}

output "log_group_name" {
  description = "CloudWatch Log Group name for AgentCore Runtime logs."
  value       = module.agentcore.log_group_name
}

output "gateway_role_arn" {
  description = "IAM role ARN assumed by the AgentCore Gateway."
  value       = module.agentcore.gateway_role_arn
}

output "runtime_role_arn" {
  description = "IAM role ARN assumed by the AgentCore Runtime."
  value       = module.agentcore.runtime_role_arn
}
