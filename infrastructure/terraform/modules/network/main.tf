variable "vpc_cidr" {
  description = "CIDR block for VPC"
  type        = string
  default     = "10.0.0.0/16"
}

variable "environment" {
  description = "Environment name"
  type        = string
}

# TODO: Implement VPC, subnets, NAT gateway, security groups

output "vpc_id" {
  value = "placeholder"
}
