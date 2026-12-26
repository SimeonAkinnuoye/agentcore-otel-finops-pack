# Contributing

## Local development setup

Install test dependencies:

```bash
pip install -r tests/requirements.txt
```

Start the full observability stack locally (no AWS account needed):

```bash
make local-up
make local-demo   # sends 200 mock traces to populate the dashboard
```

Open Grafana at http://localhost:3000. The AgentCore OTel FinOps dashboard loads automatically.

Stop the stack:

```bash
make local-down
```

## Running tests

Unit tests and local security matrix (no AWS required):

```bash
make test
```

Live Gateway security tests (requires a deployed stack):

```bash
export GATEWAY_URL=<your-gateway-url>
export COGNITO_TOKEN_URL=<token-endpoint>
export COGNITO_CLIENT_ID=<client-id>
export COGNITO_CLIENT_SECRET_ARN=<secret-arn>
make test-security
```

## Terraform code style

- Run `terraform fmt -recursive terraform/` before every commit.
- Variable descriptions must be present on every `variable` block.
- Do not add `count` or `for_each` logic inside `modules/agentcore-platform/` that depends on domain knowledge (tool names, SKUs, etc.). Keep the module generic.
- Never hardcode ARNs, account IDs, or region strings. Use variables or `data` sources.
- State backend defaults to local. The commented-out S3 backend block in `versions.tf` is intentional — do not remove it.

## Repo separation rule

The directories `terraform/`, `otel-collector/`, `dashboards/`, `tests/`, and `ci/` must remain reusable by any engineering team. Zero supply-chain logic or demo-specific code belongs in those directories.

All demo agent code (Strands, LangGraph, mock traffic, Dockerfile) stays inside `examples/`.

## PR checklist

Before opening a pull request:

- [ ] `terraform fmt -check -recursive terraform/` passes
- [ ] `terraform -chdir=terraform validate` passes
- [ ] `pytest tests/` passes with no failures
- [ ] No hardcoded ARNs, account IDs, secrets, or region strings in any file
- [ ] No new IAM wildcard actions or resources added without documented justification
- [ ] `examples/` is the only place containing demo/domain-specific code
- [ ] New Checkov skips are documented with an accurate justification comment in `ci/checkov-config.yaml`
- [ ] CloudWatch log groups set `retention_in_days = 3`
- [ ] No `NAT Gateway`, `EKS`, `OpenSearch Serverless`, or `AgentCore Web Search` resources added
