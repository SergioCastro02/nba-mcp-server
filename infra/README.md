# Deploy — AWS ECS Fargate

Terraform stack that runs the MCP server's **streamable HTTP** transport as a
Fargate service behind an Application Load Balancer.

```
Internet ──HTTP:80──► ALB ──► Target group (/healthz check)
                                   │
                          ECS Fargate task  (nba-mcp-server --http)
                                   │
                          CloudWatch Logs  +  Container Insights
```

## What it creates

| Resource | Notes |
|----------|-------|
| ECR repository | `nba-mcp-server`, scan-on-push |
| ECS cluster + service + task definition | Fargate, Container Insights on |
| Application Load Balancer + target group + listener | health check on `/healthz` |
| 2 security groups | ALB open to `allowed_cidr`; tasks reachable only from the ALB |
| 2 IAM roles | execution role (managed policy); task role **empty** — the app needs no AWS APIs |
| CloudWatch log group | `/ecs/nba-mcp-server`, 14-day retention |

Uses the account's **default VPC** to keep the demo cheap. For production, replace
the `aws_vpc.default` / `aws_subnets.default` data sources with a VPC module and
put the tasks in private subnets behind a NAT gateway.

## Deploy

```bash
cd infra
terraform init
terraform apply                 # creates the ECR repo (and everything else)

# build & push the image to the repo Terraform just made
ECR=$(terraform output -raw ecr_repository_url)
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin "${ECR%/*}"
docker build -t "$ECR:latest" ..
docker push "$ECR:latest"

# roll the service onto the new image
aws ecs update-service --cluster nba-mcp-server --service nba-mcp-server --force-new-deployment
```

Then:

```bash
curl "$(terraform output -raw health_url)"     # {"status":"ok",...}
```

Point an MCP client at `terraform output -raw mcp_url`.

## Cost

~1 Fargate task (0.25 vCPU / 0.5 GB) + 1 ALB ≈ a few USD/month. `terraform destroy`
when you're done demoing.

## CI/CD

`.github/workflows/ci.yml` builds the image on every PR. To add continuous
deployment, configure OIDC (`aws-actions/configure-aws-credentials`) and append a
`push` job that runs the build/push/update-service steps above.
