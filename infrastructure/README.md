# CogniCall Infrastructure

Infrastructure as Code (IaC) for provisioning cloud resources.

## Terraform

```bash
cd infrastructure/terraform/environments/dev
terraform init
terraform plan
terraform apply
```

## Modules

| Module | Resources |
|--------|-----------|
| `network` | VPC, subnets, security groups |
| `database` | RDS PostgreSQL instance |
| `redis` | ElastiCache Redis cluster |
| `storage` | S3/Supabase storage buckets |

## Environments

- `dev` — Development environment
- `staging` — Pre-production staging
- `production` — Production environment
