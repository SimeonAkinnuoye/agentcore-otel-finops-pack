"""LangGraph agent wrapped in BedrockAgentCoreApp, served on port 8080."""

import asyncio
import os
import sys
import time
import uuid

# Add shared utilities to path when running inside the container.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from bedrock_agentcore import BedrockAgentCoreApp
from langchain_aws import ChatBedrock
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.prebuilt import create_react_agent

from shared import auth, state, telemetry

_GATEWAY_URL = os.environ["GATEWAY_URL"]
_MODEL_ID = os.environ.get("MODEL_ID", "amazon.nova-lite-v1:0")
_TABLE_NAME = os.environ.get("DYNAMODB_TABLE_NAME", "")

app = BedrockAgentCoreApp()
tracer = telemetry.get_tracer("langgraph-agent")


async def _invoke(prompt: str, session_id: str) -> tuple[str, int, int]:
    token = auth.get_bearer_token()

    async with MultiServerMCPClient(
        {
            "agentcore-gateway": {
                "url": _GATEWAY_URL,
                "transport": "streamable_http",
                "headers": {"Authorization": f"Bearer {token}"},
            }
        }
    ) as mcp_client:
        tools = await mcp_client.get_tools()
        llm = ChatBedrock(model_id=_MODEL_ID)
        agent = create_react_agent(llm, tools)

        result = await agent.ainvoke({"messages": [("human", prompt)]})

    messages = result.get("messages", [])
    response_text = messages[-1].content if messages else ""

    # Extract token usage from LangChain response metadata when available.
    usage = {}
    for msg in reversed(messages):
        meta = getattr(msg, "response_metadata", {})
        if "usage" in meta:
            usage = meta["usage"]
            break

    input_tokens = int(usage.get("input_tokens", max(1, len(prompt) // 4)))
    output_tokens = int(usage.get("output_tokens", max(1, len(response_text) // 4)))
    return response_text, input_tokens, output_tokens


@app.entrypoint
def handle(payload: dict) -> dict:
    prompt: str = payload.get("prompt", "")
    session_id: str = payload.get("session_id", str(uuid.uuid4()))

    if not prompt:
        return {"error": "prompt is required"}

    if _TABLE_NAME:
        state.get_or_create(session_id, "langgraph")
        state.append_message(session_id, "user", prompt)

    with tracer.start_as_current_span("langgraph.agent.invoke") as span:
        span.set_attribute("gen_ai.request.model", _MODEL_ID)
        span.set_attribute("session.id", session_id)
        t0 = time.monotonic()

        response_text, input_tokens, output_tokens = asyncio.run(
            _invoke(prompt, session_id)
        )

        elapsed_ms = int((time.monotonic() - t0) * 1000)

        telemetry.record_token_usage(_MODEL_ID, input_tokens, output_tokens)
        span.set_attribute("gen_ai.usage.input_tokens", input_tokens)
        span.set_attribute("gen_ai.usage.output_tokens", output_tokens)
        span.set_attribute("agent.elapsed_ms", elapsed_ms)

    if _TABLE_NAME:
        state.append_message(session_id, "assistant", response_text)
        state.set_last_model(session_id, _MODEL_ID)

    return {
        "session_id": session_id,
        "framework": "langgraph",
        "model": _MODEL_ID,
        "response": response_text,
        "elapsed_ms": elapsed_ms,
    }


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
