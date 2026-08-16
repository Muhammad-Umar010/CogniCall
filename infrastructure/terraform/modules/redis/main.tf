variable "node_type" {
  description = "ElastiCache node type"
  type        = string
  default     = "cache.t3.medium"
}

variable "num_cache_nodes" {
  description = "Number of cache nodes"
  type        = number
  default     = 1
}

variable "environment" {
  description = "Environment name"
  type        = string
}

variable "vpc_id" {
  description = "VPC ID"
  type        = string
}

# TODO: Implement ElastiCache Redis cluster

output "redis_endpoint" {
  value = "${var.project_name}-${var.environment}.placeholder.cache.amazonaws.com"
}

variable "project_name" {
  type    = string
  default = "cognicall"
}
