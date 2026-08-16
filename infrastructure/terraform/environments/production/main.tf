terraform {
  required_version = ">= 1.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "environment" {
  type = string
}

variable "project_name" {
  type    = string
  default = "cognicall"
}

module "network" {
  source      = "../../modules/network"
  environment = var.environment
  vpc_cidr    = "10.2.0.0/16"
}

module "database" {
  source          = "../../modules/database"
  environment     = var.environment
  instance_class  = "db.r6g.large"
  multi_az        = true
  vpc_id          = module.network.vpc_id
}

module "redis" {
  source           = "../../modules/redis"
  environment      = var.environment
  node_type        = "cache.r6g.large"
  num_cache_nodes  = 2
  vpc_id           = module.network.vpc_id
}

module "storage" {
  source      = "../../modules/storage"
  environment = var.environment
}

output "vpc_id" {
  value = module.network.vpc_id
}

output "database_endpoint" {
  value = module.database.database_endpoint
}

output "redis_endpoint" {
  value = module.redis.redis_endpoint
}

output "storage_bucket" {
  value = module.storage.bucket_name
}
