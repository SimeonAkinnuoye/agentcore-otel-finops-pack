#!/bin/sh
set -e

AGENT_FRAMEWORK="${AGENT_FRAMEWORK:-strands}"

case "$AGENT_FRAMEWORK" in
  strands)
    APP="strands-agent/app.py"
    ;;
  langgraph)
    APP="langgraph-agent/app.py"
    ;;
  *)
    echo "Unknown AGENT_FRAMEWORK: $AGENT_FRAMEWORK. Must be 'strands' or 'langgraph'." >&2
    exit 1
    ;;
esac

# DISABLE_ADOT_OBSERVABILITY=false means CloudWatch ADOT mode — instrument via the OTel agent.
# Any other value (including 'true') uses plain Python with the vendor-neutral OTLP pipeline.
if [ "${DISABLE_ADOT_OBSERVABILITY}" = "false" ]; then
  exec opentelemetry-instrument python "$APP"
else
  exec python "$APP"
fi
