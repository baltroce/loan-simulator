variable "region" {
  description = "AWS region for everything"
  type        = string
  default     = "us-east-2"
}

variable "instance_type" {
  description = "EC2 instance type for the API"
  type        = string
  default     = "t3.micro"
}

variable "python_version" {
  description = "Python minor version installed with dnf (use 3.13 if 3.14 is not available yet)"
  type        = string
  default     = "3.14"
}

variable "repo_url" {
  description = "HTTPS git URL of this repository (must be readable without credentials)"
  type        = string
}

variable "repo_ref" {
  description = "Git branch or tag to deploy"
  type        = string
  default     = "main"
}

variable "bedrock_model_id" {
  description = "In-region Bedrock model id. IAM is scoped to exactly this model."
  type        = string
  default     = "amazon.nova-lite-v1:0"
}

variable "cors_origin" {
  description = "Allowed CORS origin(s), comma separated. Use * only for the first deploy, then set the Amplify domain."
  type        = string
  default     = "*"
}

variable "postgres_version" {
  description = "RDS PostgreSQL major version"
  type        = string
  default     = "16"
}

variable "enable_budget" {
  description = "Create the 20 USD monthly budget alert"
  type        = bool
  default     = true
}

variable "budget_email" {
  description = "Email that receives budget alerts (required when enable_budget is true)"
  type        = string
  default     = ""
}
