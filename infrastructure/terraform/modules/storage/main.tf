variable "environment" {
  description = "Environment name"
  type        = string
}

# TODO: Implement S3 bucket for call recordings and assets

output "bucket_name" {
  value = "cognicall-${var.environment}-assets"
}
