"""Emit 200 realistic AgentCore / MCP / gen_ai.* OTLP traces to localhost:4317.

Also emits gen_ai_client_token_usage metric counters so the FinOps cost panels
populate without needing a live deployed agent.

Run against the local stack:
    python examples/mock-traffic.py

Run against a custom endpoint:
    OTEL_EXPORTER_OTLP_ENDPOINT=http://my-collector:4317 python examples/mock-traffic.py
"""

import os
import random
import time

from opentelemetry import metrics, trace
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import SpanKind, StatusCode

ENDPOINT = os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4317")
TOTAL_SPANS = 200

# Model distribution: ~100 nova-lite, ~60 haiku, ~40 sonnet
MODELS = (
    ["amazon.nova-lite-v1:0"] * 100
    + ["claude-haiku-4-5"] * 60
    + ["claude-sonnet-4-5"] * 40
)
random.shuffle(MODELS)

# Realistic token ranges per model tier
TOKEN_RANGES = {
    "amazon.nova-lite-v1:0": {"input": (80, 400),  "output": (50, 300)},
    "claude-haiku-4-5":      {"input": (100, 600), "output": (80, 500)},
    "claude-sonnet-4-5":     {"input": (150, 800), "output": (100, 700)},
}

MCP_TOOLS = ["check_inventory", "track_shipment", "lookup_supplier"]

# Latency buckets (ms): fast / normal / slow
LATENCY_BUCKETS = (
    [(10, 80)] * 60     # fast
    + [(100, 500)] * 100  # normal
    + [(800, 2500)] * 40  # slow
)
random.shuffle(LATENCY_BUCKETS)

# PII span indices — these carry Bearer token and email attributes to test OTTL redaction.
PII_INDICES = set(random.sample(range(TOTAL_SPANS), 10))

# Error span indices
ERROR_INDICES = set(random.sample(range(TOTAL_SPANS), 15))

resource = Resource.create({"service.name": "mock-traffic-generator"})

tracer_provider = TracerProvider(resource=resource)
tracer_provider.add_span_processor(
    BatchSpanProcessor(OTLPSpanExporter(endpoint=ENDPOINT, insecure=True))
)
trace.set_tracer_provider(tracer_provider)
tracer = trace.get_tracer("mock-traffic")

meter_provider = MeterProvider(
    resource=resource,
    metric_readers=[
        PeriodicExportingMetricReader(
            OTLPMetricExporter(endpoint=ENDPOINT, insecure=True),
            export_interval_millis=5_000,
        )
    ],
)
metrics.set_meter_provider(meter_provider)
meter = metrics.get_meter("mock-traffic.finops")
token_counter = meter.create_counter(
    name="gen_ai_client_token_usage",
    description="Cumulative token count by model and type.",
    unit="tokens",
)


def emit_span(index: int) -> None:
    model = MODELS[index]
    latency_range = LATENCY_BUCKETS[index]
    latency_ms = random.randint(*latency_range)
    is_error = index in ERROR_INDICES
    is_pii = index in PII_INDICES
    tool = random.choice(MCP_TOOLS)

    input_tokens = random.randint(*TOKEN_RANGES[model]["input"])
    output_tokens = random.randint(*TOKEN_RANGES[model]["output"])

    with tracer.start_as_current_span(
        "agentcore.invoke",
        kind=SpanKind.CLIENT,
    ) as root_span:
        root_span.set_attribute("gen_ai.request.model", model)
        root_span.set_attribute("gen_ai.usage.input_tokens", input_tokens)
        root_span.set_attribute("gen_ai.usage.output_tokens", output_tokens)
        root_span.set_attribute("gen_ai.system", "aws.bedrock")
        root_span.set_attribute("session.id", f"sess-{index:04d}")

        if is_pii:
            # These attributes are intentionally PII-laden to exercise OTTL redaction in the collector.
            root_span.set_attribute(
                "http.request.header.authorization",
                "Bearer eyJfake_token_for_pii_redaction_test.abc123",
            )
            root_span.set_attribute("user.email", "alice@example.com")

        # Simulate MCP tool call as a child span.
        with tracer.start_as_current_span(
            f"mcp.tool.{tool}",
            kind=SpanKind.CLIENT,
        ) as tool_span:
            tool_span.set_attribute("mcp.tool.name", tool)
            tool_span.set_attribute("mcp.protocol", "streamable_http")

            tool_latency = max(5, latency_ms // 3)
            time.sleep(tool_latency / 1000)

            if is_error:
                tool_span.set_status(StatusCode.ERROR, "mock tool error")
                tool_span.record_exception(
                    RuntimeError(f"Simulated failure on {tool} (span {index})")
                )
                root_span.set_status(StatusCode.ERROR, "agent invocation failed")

        # Simulate remaining processing time.
        remaining = max(0, latency_ms - tool_latency - 5)
        time.sleep(remaining / 1000)

    # Emit token metric counters separately — not as span attributes on spanmetrics dimensions.
    token_counter.add(
        input_tokens,
        {"gen_ai_request_model": model, "gen_ai_token_type": "input"},
    )
    token_counter.add(
        output_tokens,
        {"gen_ai_request_model": model, "gen_ai_token_type": "output"},
    )


def main() -> None:
    print(f"Sending {TOTAL_SPANS} spans to {ENDPOINT} ...")

    model_counts: dict[str, int] = {}
    for i in range(TOTAL_SPANS):
        model = MODELS[i]
        model_counts[model] = model_counts.get(model, 0) + 1
        emit_span(i)
        if (i + 1) % 25 == 0:
            print(f"  {i + 1}/{TOTAL_SPANS} spans sent")

    # Flush metrics before exit.
    meter_provider.force_flush(timeout_millis=10_000)
    tracer_provider.force_flush(timeout_millis=10_000)

    print("\nDone.")
    print(f"  Models:     {model_counts}")
    print(f"  Errors:     {len(ERROR_INDICES)} spans")
    print(f"  PII spans:  {len(PII_INDICES)} spans (Bearer token + email attributes)")
    print(f"\nOpen Grafana at http://localhost:3000 to view the FinOps dashboard.")


if __name__ == "__main__":
    main()
