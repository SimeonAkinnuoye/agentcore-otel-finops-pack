# Architecture

## AWS infrastructure

```
┌─────────────────────────────────────────────────────────────────┐
│  Cognito User Pool (M2M only)                                   │
│    └── App Client (client_credentials)                          │
│          └── Client Secret → Secrets Manager                    │
└───────────────────────────┬─────────────────────────────────────┘
                            │  Bearer JWT (OIDC discovery)
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│  AgentCore Gateway  (MCP, CUSTOM_JWT)                           │
│    ├── Target → inventory_api Lambda  (check_inventory)         │
│    ├── Target → shipping_api Lambda   (track_shipment)          │
│    └── Target → supplier_api Lambda   (lookup_supplier)         │
└───────────────────────────┬─────────────────────────────────────┘
                            │  Streamable HTTP MCP
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│  AgentCore Runtime V2  (ECR image, linux/amd64, port 8080)      │
│    ├── Strands agent   (AGENT_FRAMEWORK=strands)                │
│    └── LangGraph agent (AGENT_FRAMEWORK=langgraph)              │
└───────────────────────────┬─────────────────────────────────────┘
                            │
              ┌─────────────┴──────────────┐
              ▼                            ▼
  DynamoDB sessions table        OTel Collector (OTLP)
  (PAY_PER_REQUEST, TTL)              │
                               ┌───────┴───────┐
                               ▼               ▼
                             Tempo           Prometheus
                           (traces)          (metrics)
                               └───────┬───────┘
                                       ▼
                                    Grafana
                              (FinOps dashboard)
```

All compute is serverless. There are no NAT Gateways, EKS clusters, OpenSearch instances, or persistent EC2 hosts. Cost at zero traffic is $0.

---

## Two-stage deploy

The AgentCore Runtime resource (`aws_bedrockagentcore_agent_runtime`) is gated behind `var.deploy_runtime` because AWS rejects creation if the ECR repository contains no image at the time of the API call.

**Stage 1** (`deploy_runtime=false`): Terraform creates ECR, IAM roles, Cognito, the AgentCore Gateway, Memory, and DynamoDB. The Runtime is not created.

**Build**: The agent image is built for `linux/amd64` and pushed to the ECR repository created in Stage 1.

**Stage 2** (`deploy_runtime=true`): Terraform creates the Runtime, which pulls the image that now exists in ECR.

The `Makefile` encodes this sequence as `stage1-up` → `build-push` → `stage2-up`.

---

## Module / root stack split

`modules/agentcore-platform/` contains all reusable infrastructure logic. It accepts a `gateway_targets` map and has no knowledge of Lambda handler code, supply-chain domain, or examples.

`terraform/` is the runnable root that:
1. Packages three inline Python 3.12 Lambda handlers via `archive_file`.
2. Passes their ARNs and tool schemas into `module.agentcore.gateway_targets`.
3. Passes Lambda function names into `alarm_lambda_function_names` so the module can create error rate alarms without knowing what the functions do.

This split means any team can drop `modules/agentcore-platform/` into their own Terraform root, provide their own Lambda tools, and get a fully functional AgentCore + Cognito + DynamoDB stack.

---

## OTel pipeline

```
Agent runtime / mock-traffic.py
        │
        │  OTLP gRPC (:4317)
        ▼
OTel Collector 0.167.0
        ├── transform/pii  ← OTTL redacts Bearer tokens and emails
        ├── filter/health  ← drops health-check spans
        │
        ├── traces pipeline  ──► Tempo (:4318 HTTP)
        │
        ├── metrics pipeline ──► Prometheus exporter (:8889)
        │       (gen_ai_client_token_usage counters)
        │
        ├── metrics/spanmetrics ──► Prometheus exporter (:8889)
        │       (call counts, error rates, latency histograms
        │        by gen_ai.request.model and mcp.tool.name)
        │
        └── metrics/collector ──► Prometheus exporter (:8889)
                (otelcol_receiver_*, otelcol_process_memory_rss, etc.)

Prometheus (:9090) ← scrapes :8888 (self) and :8889 (app+spanmetrics)
Grafana (:3000)    ← queries Prometheus + Tempo
```

Token counts (`gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`) are emitted as OTLP metric counter increments, not as span attributes on `spanmetrics` dimensions. This keeps `spanmetrics` cardinality bounded.

---

## FinOps cost calculation

USD cost is computed entirely in Grafana PromQL using per-1M-token rates. Keeping pricing in one place (the dashboard) means updating a model's price requires editing one panel query, not redeploying application code.

| Model | Input (per 1M tokens) | Output (per 1M tokens) |
|---|---|---|
| `amazon.nova-lite-v1:0` | $0.06 | $0.24 |
| `claude-haiku-4-5` | $1.00 | $5.00 |
| `claude-sonnet-4-5` | $3.00 | $15.00 |

Example PromQL for nova-lite estimated spend:

```promql
increase(gen_ai_client_token_usage_total{
  gen_ai_request_model="amazon.nova-lite-v1:0",
  gen_ai_token_type="input"
}[$__range]) * 0.06 / 1000000
+
increase(gen_ai_client_token_usage_total{
  gen_ai_request_model="amazon.nova-lite-v1:0",
  gen_ai_token_type="output"
}[$__range]) * 0.24 / 1000000
```

`increase(...[$__range])` is used on all Stat and Bar panels so benchmark totals remain visible after traffic stops.

---

## Security design

**Authentication**: The AgentCore Gateway enforces `CUSTOM_JWT` authorization using Cognito OIDC discovery. All agent connections present a Bearer token obtained via the `client_credentials` flow. The Cognito App Client secret is stored in Secrets Manager and retrieved at runtime by `auth.py`. It is never logged, printed as a Terraform output, or written to disk.

**Authorization**: The Gateway IAM role has `lambda:InvokeFunction` scoped to the exact ARN of each registered Lambda target — no wildcards. The Runtime IAM role has DynamoDB permissions scoped to the sessions table ARN only.

**Mutation rejection**: The `supplier_api` Lambda explicitly checks for a set of blocked parameter names (`action`, `bulk_export`, `payout`, `update`, `delete`) and returns HTTP 400 before reading any other input. This runs at the handler level, independent of the Gateway or IAM layer.

**PII redaction**: The OTel Collector's `transform/pii` processor uses OTTL `replace_pattern` to redact Bearer token values and email addresses from span attributes before they reach Tempo. The `mock-traffic.py` generator intentionally emits PII-bearing spans to exercise this path.

**No plaintext secrets**: Terraform outputs include `secrets_manager_secret_arn` but never the secret value. The `aws_cognito_user_pool_client` client secret is stored exclusively in Secrets Manager.
