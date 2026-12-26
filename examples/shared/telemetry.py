"""OTel tracer and token-usage metric initialisation for AgentCore agents."""

import os

from opentelemetry import metrics, trace
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

_ENDPOINT = os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4317")
_SERVICE_NAME = os.environ.get("OTEL_SERVICE_NAME", "agentcore-agent")

_resource = Resource.create({"service.name": _SERVICE_NAME})

# Tracer provider
_tracer_provider = TracerProvider(resource=_resource)
_tracer_provider.add_span_processor(
    BatchSpanProcessor(OTLPSpanExporter(endpoint=_ENDPOINT, insecure=True))
)
trace.set_tracer_provider(_tracer_provider)

# Meter provider — exports gen_ai_client_token_usage counter via OTLP metrics pipeline.
_meter_provider = MeterProvider(
    resource=_resource,
    metric_readers=[
        PeriodicExportingMetricReader(
            OTLPMetricExporter(endpoint=_ENDPOINT, insecure=True),
            export_interval_millis=15_000,
        )
    ],
)
metrics.set_meter_provider(_meter_provider)

_meter = metrics.get_meter("agentcore.finops")

# Only low-cardinality labels: model and token type.
# Token counts must NOT be dimensions to avoid cardinality explosion in spanmetrics.
_token_counter = _meter.create_counter(
    name="gen_ai_client_token_usage",
    description="Cumulative token count by model and type.",
    unit="tokens",
)


def get_tracer(name: str) -> trace.Tracer:
    return trace.get_tracer(name)


def record_token_usage(model: str, input_tokens: int, output_tokens: int) -> None:
    """Emit input and output token counts as separate counter increments."""
    _token_counter.add(input_tokens, {"gen_ai_request_model": model, "gen_ai_token_type": "input"})
    _token_counter.add(output_tokens, {"gen_ai_request_model": model, "gen_ai_token_type": "output"})
