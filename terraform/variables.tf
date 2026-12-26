variable "project_name" {
  description = "Base name for all resources."
  type        = string
  default     = "agentcore-otel-finops-pack"
}

variable "aws_region" {
  description = "AWS region for all resources."
  type        = string
  default     = "us-east-1"
}

variable "model_id" {
  description = "Bedrock model ID for the AgentCore Runtime. Override for paid accounts."
  type        = string
  default     = "amazon.nova-lite-v1:0"
}

variable "deploy_runtime" {
  description = "Set to true only after the ECR image has been pushed."
  type        = bool
  default     = false
}

variable "ecr_force_delete" {
  description = "Allow terraform destroy to remove the ECR repository even when images are present."
  type        = bool
  default     = true
}

variable "restrict_to_vpc_id" {
  description = "When non-empty, restricts AgentCore Gateway access to this VPC."
  type        = string
  default     = ""
}

variable "enable_alarms" {
  description = "Create CloudWatch alarms for Lambda errors, Runtime health, and DynamoDB throttles."
  type        = bool
  default     = false
}

variable "alarm_sns_topic_arn" {
  description = "SNS topic ARN for alarm notifications. No alarm actions attached when empty."
  type        = string
  default     = ""
}

variable "dynamodb_pitr_enabled" {
  description = "Enable DynamoDB point-in-time recovery."
  type        = bool
  default     = false
}

variable "disable_adot_observability" {
  description = "Set to 'false' for CloudWatch ADOT mode; 'true' for vendor-neutral OTLP/Grafana mode."
  type        = string
  default     = "true"
}

variable "otel_exporter_endpoint" {
  description = "OTLP exporter endpoint injected into the Runtime container."
  type        = string
  default     = "http://localhost:4317"
}
