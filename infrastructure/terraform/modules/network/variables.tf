variable "vpc_cidr" {
  description = "CIDR block for VPC"
  type        = string
  default     = "10.0.0.0/16"
}

variable "environment" {
  description = "Environment name"
  type        = string
}

variable "project_name" {
  type    = string
  default = "cognicall"
}

# TODO: Implement VPC, public/private subnets, NAT gateway, security groups

output "vpc_id" {
  value = "vpc-${var.project_name}-${var.environment}-placeholder"
}

output "private_subnet_ids" {
  value = []
}

output "public_subnet_ids" {
  value = []
}
