"""Strands agent wrapped in BedrockAgentCoreApp, served on port 8080."""

import os
import sys
import time
import uuid

# Add shared utilities to path when running inside the container.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from bedrock_agentcore import BedrockAgentCoreApp
from mcp.client.streamable_http import streamablehttp_client
from strands import Agent
from strands.tools.mcp import MCPClient

from shared import auth, state, telemetry

_GATEWAY_URL = os.environ["GATEWAY_URL"]
_MODEL_ID = os.environ.get("MODEL_ID", "amazon.nova-lite-v1:0")
_TABLE_NAME = os.environ.get("DYNAMODB_TABLE_NAME", "")

app = BedrockAgentCoreApp()
tracer = telemetry.get_tracer("strands-agent")


@app.entrypoint
def handle(payload: dict) -> dict:
    prompt: str = payload.get("prompt", "")
    session_id: str = payload.get("session_id", str(uuid.uuid4()))

    if not prompt:
        return {"error": "prompt is required"}

    if _TABLE_NAME:
        state.get_or_create(session_id, "strands")
        state.append_message(session_id, "user", prompt)

    with tracer.start_as_current_span("strands.agent.invoke") as span:
        span.set_attribute("gen_ai.request.model", _MODEL_ID)
        span.set_attribute("session.id", session_id)
        t0 = time.monotonic()

        token = auth.get_bearer_token()

        with MCPClient(
            lambda: streamablehttp_client(
                _GATEWAY_URL,
                headers={"Authorization": f"Bearer {token}"},
            )
        ) as mcp_client:
            tools = mcp_client.list_tools_sync()
            agent = Agent(model=_MODEL_ID, tools=tools)
            response = agent(prompt)

        elapsed_ms = int((time.monotonic() - t0) * 1000)
        response_text = str(response)

        # Token usage is not reliably available from Strands sync API;
        # emit approximate counts based on character length as a best-effort proxy.
        input_tokens = max(1, len(prompt) // 4)
        output_tokens = max(1, len(response_text) // 4)
        telemetry.record_token_usage(_MODEL_ID, input_tokens, output_tokens)

        span.set_attribute("gen_ai.usage.input_tokens", input_tokens)
        span.set_attribute("gen_ai.usage.output_tokens", output_tokens)
        span.set_attribute("agent.elapsed_ms", elapsed_ms)

    if _TABLE_NAME:
        state.append_message(session_id, "assistant", response_text)
        state.set_last_model(session_id, _MODEL_ID)

    return {
        "session_id": session_id,
        "framework": "strands",
        "model": _MODEL_ID,
        "response": response_text,
        "elapsed_ms": elapsed_ms,
    }


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
