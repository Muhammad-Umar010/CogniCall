variable "instance_class" {
  description = "RDS instance class"
  type        = string
  default     = "db.t3.medium"
}

variable "environment" {
  description = "Environment name"
  type        = string
}

# TODO: Implement RDS PostgreSQL instance with multi-AZ for production

output "database_endpoint" {
  value = "placeholder"
}
