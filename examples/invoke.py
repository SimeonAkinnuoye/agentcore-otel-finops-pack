"""CLI helper for invoking a deployed AgentCore Runtime."""

import argparse
import json
import os
import sys
import time
import uuid

import boto3

DEFAULT_PROMPT = "Check stock for SKU-104 and track shipment TRK-8821"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Invoke a deployed AgentCore Runtime agent.")
    p.add_argument(
        "--framework",
        choices=["strands", "langgraph"],
        default="strands",
        help="Agent framework to target (default: strands).",
    )
    p.add_argument(
        "--session-id",
        default=str(uuid.uuid4()),
        help="Session ID passed to the agent (default: random UUID).",
    )
    p.add_argument(
        "--prompt",
        default=DEFAULT_PROMPT,
        help=f'Prompt text (default: "{DEFAULT_PROMPT}").',
    )
    p.add_argument(
        "--runtime-arn",
        default=os.environ.get("AGENTCORE_RUNTIME_ARN", ""),
        help="AgentCore Runtime ARN. Falls back to AGENTCORE_RUNTIME_ARN env var.",
    )
    p.add_argument(
        "--region",
        default=os.environ.get("AWS_REGION", "us-east-1"),
        help="AWS region (default: us-east-1).",
    )
    p.add_argument(
        "--raw",
        action="store_true",
        help="Dump raw JSON response chunks instead of pretty-printing.",
    )
    return p.parse_args()


def invoke(runtime_arn: str, payload: dict, region: str) -> tuple[str, list]:
    client = boto3.client("bedrock-agentcore", region_name=region)
    response = client.invoke_agent_runtime(
        agentRuntimeArn=runtime_arn,
        runtimeSessionId=payload.get("session_id", str(uuid.uuid4())),
        payload=json.dumps(payload).encode("utf-8"),
        contentType="application/json",
        accept="application/json",
    )

    body_stream = response.get("response")
    raw_text = ""
    if body_stream is not None and hasattr(body_stream, "read"):
        raw_text = body_stream.read().decode("utf-8", errors="replace")
    elif isinstance(body_stream, bytes):
        raw_text = body_stream.decode("utf-8", errors="replace")
    elif isinstance(body_stream, str):
        raw_text = body_stream

    chunks = [raw_text] if raw_text else []
    text_out = raw_text
    try:
        decoded = json.loads(raw_text)
        if isinstance(decoded, dict):
            text_out = str(
                decoded.get("response")
                or decoded.get("result")
                or decoded.get("text")
                or decoded.get("message")
                or json.dumps(decoded, indent=2)
            )
        else:
            text_out = str(decoded)
    except Exception:
        sse_parts = [l[5:].strip() for l in raw_text.splitlines() if l.startswith("data:")]
        if sse_parts:
            text_out = "\n".join(sse_parts)

    return text_out.strip(), chunks

def main() -> None:
    args = parse_args()

    if not args.runtime_arn:
        print(
            "Error: --runtime-arn is required or set AGENTCORE_RUNTIME_ARN.",
            file=sys.stderr,
        )
        sys.exit(1)

    payload = {
        "prompt": args.prompt,
        "session_id": args.session_id,
    }

    t0 = time.monotonic()
    response_text, raw_chunks = invoke(args.runtime_arn, payload, args.region)
    elapsed_ms = int((time.monotonic() - t0) * 1000)

    if args.raw:
        print(json.dumps(raw_chunks, indent=2, default=str))
        return

    print(response_text)
    print(
        f"\n[framework={args.framework} session={args.session_id} elapsed={elapsed_ms}ms]"
    )


if __name__ == "__main__":
    main()
