variable "instance_class" {
  description = "RDS instance class"
  type        = string
  default     = "db.t3.medium"
}

variable "environment" {
  description = "Environment name"
  type        = string
}

variable "vpc_id" {
  description = "VPC ID"
  type        = string
  default     = ""
}

variable "multi_az" {
  description = "Enable Multi-AZ deployment"
  type        = bool
  default     = false
}

variable "project_name" {
  type    = string
  default = "cognicall"
}

# TODO: Implement RDS PostgreSQL instance

output "database_endpoint" {
  value = "${var.project_name}-${var.environment}.placeholder.rds.amazonaws.com"
}
