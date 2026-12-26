# Changelog

All notable changes to this project will be documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).
This project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-23

### Added

- `modules/agentcore-platform/` — reusable Terraform module for Bedrock AgentCore Runtime V2:
  - Cognito User Pool with M2M App Client and Secrets Manager secret storage
  - AgentCore Gateway (MCP, CUSTOM_JWT) with dynamic `gateway_targets` input
  - AgentCore Runtime V2 gated behind `var.deploy_runtime` (two-stage deploy pattern)
  - AgentCore Memory with 7-day event expiry
  - DynamoDB session state table with TTL and optimistic locking support
  - ECR repository with lifecycle policy (keep last 5 images)
  - IAM roles for runtime and gateway with least-privilege scoping
  - CloudWatch Log Groups with 3-day retention
  - Optional CloudWatch alarms (Lambda error rate, Runtime unhealthy, DynamoDB throttles)
- `terraform/` — runnable root stack calling the platform module with three mock supply-chain Lambda tools:
  - `inventory_api` / `check_inventory`
  - `shipping_api` / `track_shipment`
  - `supplier_api` / `lookup_supplier` (mutation rejection built in)
- `otel-collector/otel-collector-config.yaml` — OTel Collector 0.167.0 configuration with:
  - Traces → Tempo pipeline with OTTL PII redaction
  - Metrics → Prometheus pipeline (app metrics + spanmetrics connector)
  - Collector self-metrics on port 8888
- `dashboards/agentcore-finops.json` — Grafana FinOps dashboard with:
  - Token usage and estimated USD cost by model (PromQL with per-1M-token rates)
  - MCP tool reliability table (error rate + P99 latency per tool)
  - Collector health panels
- `examples/` — demo agents and local stack:
  - `strands-agent/app.py` — Strands agent wrapped in `BedrockAgentCoreApp`
  - `langgraph-agent/app.py` — LangGraph agent wrapped in `BedrockAgentCoreApp`
  - `shared/telemetry.py`, `shared/state.py`, `shared/auth.py` — shared utilities
  - `Dockerfile` — single `linux/amd64` image with `AGENT_FRAMEWORK` selector
  - `entrypoint.sh` — ADOT / plain Python launcher
  - `invoke.py` — CLI helper for `bedrock-agentcore invoke-agent-runtime`
  - `mock-traffic.py` — 200 realistic OTLP traces with FinOps attributes
  - `local-stack/` — `docker-compose.yml` with OTel Collector, Tempo, Prometheus, Grafana
- `tests/unit/` — unit tests for Lambda handlers and DynamoDB state
- `tests/security/` — 13-case security matrix (read, mutation, injection); `--live-gateway` mode
- `.github/workflows/ci.yml` — 5-stage CI (Terraform, Checkov, OTel validate, pytest, Docker build)
- `Makefile` — `local-up`, `local-demo`, `stage1-up`, `build-push`, `stage2-up`, `invoke-*`, `test-security`, `down`
- `docs/architecture.md` — architecture diagram and design notes
