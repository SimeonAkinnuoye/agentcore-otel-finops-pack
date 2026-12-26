# AgentCore OTel FinOps Pack

A reusable, fully serverless AWS infrastructure module and OpenTelemetry observability stack for Bedrock AgentCore Runtime V2. It tracks LLM token usage, estimated USD cost per model, and MCP tool reliability — with zero idle cost on a Free Plan account.

The `modules/agentcore-platform/` directory is domain-agnostic and can be dropped into any engineering team's stack. The `terraform/` root and `examples/` directory demonstrate it with three mock supply-chain Lambda tools and two agent implementations (Strands and LangGraph).

**Repo:** https://github.com/SimeonAkinnuoye/agentcore-otel-finops-pack  
**License:** Apache-2.0

---

## Prerequisites

- Terraform >= 1.10
- AWS CLI v2, configured with credentials for `us-east-1` (or your chosen region)
- Docker with `buildx` plugin (for `linux/amd64` builds)
- Python 3.12
- `make`

---

## Local Observability Stack (no AWS required)

Start the full OTel stack — Collector, Tempo, Prometheus, Grafana — with one command:

```bash
make local-up
```

Then emit 200 realistic traces to populate the dashboard:

```bash
make local-demo
```

Open Grafana at http://localhost:3000. The AgentCore OTel FinOps dashboard loads automatically. No login required.

Stop the stack:

```bash
make local-down
```

---

## AWS Deploy

The deploy runs in two stages because AWS rejects AgentCore Runtime creation if the ECR image does not exist yet.

### Stage 1 — Infrastructure (no Runtime)

```bash
make stage1-up
```

Creates: ECR, IAM, Cognito, AgentCore Gateway, Memory, DynamoDB. Does not create the Runtime.

### Build and push the agent image

```bash
make build-push
```

Requires `AWS_ACCOUNT_ID` and `AWS_REGION` to be set, or pass them inline:

```bash
AWS_ACCOUNT_ID=123456789012 AWS_REGION=us-east-1 make build-push
```

### Stage 2 — Runtime

```bash
make stage2-up
```

Creates the AgentCore Runtime V2 pointing at the image pushed in the previous step.

### Invoke the agent

```bash
make invoke-strands
# or
make invoke-langgraph
```

Customize the prompt:

```bash
python examples/invoke.py --framework strands --prompt "Look up supplier SUP-09 lead time"
```

### Tear down

```bash
make down
```

Runs `terraform destroy -auto-approve`. ECR repository is force-deleted (`ecr_force_delete = true`).

---

## Running Tests

Unit tests and local security matrix (no AWS required):

```bash
make test
```

Live gateway security tests (requires a deployed stack and env vars set):

```bash
make test-security
```

---

## Makefile Targets

| Target | Description |
|---|---|
| `local-up` | Start the local OTel stack |
| `local-demo` | Emit mock traces against the local stack |
| `local-down` | Stop the local stack |
| `test` | Run unit and local security tests |
| `stage1-up` | Terraform apply without Runtime |
| `build-push` | Build and push the agent Docker image to ECR |
| `stage2-up` | Terraform apply with Runtime |
| `invoke-strands` | Invoke the deployed Strands agent |
| `invoke-langgraph` | Invoke the deployed LangGraph agent |
| `test-security` | Run security matrix against the live Gateway |
| `down` | Terraform destroy |

---

## Configuration

Copy `terraform/terraform.tfvars.example` to `terraform/terraform.tfvars` and fill in the values. Key variables:

| Variable | Default | Description |
|---|---|---|
| `project_name` | `agentcore-otel-finops-pack` | Prefix for all resource names |
| `aws_region` | `us-east-1` | Deployment region |
| `model_id` | `amazon.nova-lite-v1:0` | Bedrock model for the agent Runtime |
| `deploy_runtime` | `false` | Set to `true` after pushing the ECR image |
| `enable_alarms` | `false` | Create CloudWatch alarms |

For paid accounts switching to Claude or GPT models, set `model_id` to the desired model ID.

---

## Architecture

See [docs/architecture.md](docs/architecture.md) for a full diagram and design notes.

---

## Cost

This stack costs $0 when idle. All compute is serverless (Lambda, AgentCore Runtime billed per invocation). No NAT Gateways, EKS clusters, or persistent search clusters.

CloudWatch log retention is set to 3 days. DynamoDB uses PAY_PER_REQUEST billing.
