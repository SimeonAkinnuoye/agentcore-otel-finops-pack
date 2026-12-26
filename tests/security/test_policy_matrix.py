"""Security policy matrix tests.

Local mode (default, no AWS required):
    pytest tests/security/

Live Gateway mode (requires a deployed stack):
    pytest tests/security/ --live-gateway

Each case in security-matrix.yaml is parametrized. Local cases call Lambda
handler functions directly. Live-gateway cases hit the deployed AgentCore
Gateway over Streamable HTTP MCP using a real Cognito JWT.
"""

import json
import os
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock

import pytest
import yaml

# Make examples/shared importable.
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "examples"))

MATRIX_PATH = Path(__file__).parent / "security-matrix.yaml"
TF_LAMBDAS = Path(__file__).parent.parent.parent / "terraform" / "lambdas.tf"


# ---------------------------------------------------------------------------
# Load handler modules from lambdas.tf (same technique as unit tests).
# ---------------------------------------------------------------------------

def _extract_handler(tf_path: Path, local_name: str) -> types.ModuleType:
    source = tf_path.read_text(encoding="utf-8")
    marker_start = f"{local_name} = <<-PYTHON"
    start = source.index(marker_start) + len(marker_start)
    start = source.index("\n", start) + 1
    end = source.index(f"\nPYTHON", start)
    code = source[start:end]
    mod = types.ModuleType(local_name)
    exec(compile(code, local_name, "exec"), mod.__dict__)  # noqa: S102
    return mod


_inventory_mod = _extract_handler(TF_LAMBDAS, "inventory_handler")
_shipping_mod = _extract_handler(TF_LAMBDAS, "shipping_handler")
_supplier_mod = _extract_handler(TF_LAMBDAS, "supplier_handler")

_HANDLER_MAP = {
    "inventory": _inventory_mod,
    "shipping": _shipping_mod,
    "supplier": _supplier_mod,
}


def _ctx(tool: str = "") -> MagicMock:
    ctx = MagicMock()
    ctx.client_context.custom = {"bedrockAgentCoreToolName": tool}
    return ctx


# ---------------------------------------------------------------------------
# Load and parametrize test cases.
# ---------------------------------------------------------------------------

with open(MATRIX_PATH) as f:
    _matrix = yaml.safe_load(f)

_cases = _matrix["cases"]


def _case_id(case: dict) -> str:
    return f"{case['id']}_{case['category']}"


# ---------------------------------------------------------------------------
# Local handler tests (always run).
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("case", _cases, ids=[_case_id(c) for c in _cases])
def test_local_policy(case: dict) -> None:
    tool_key: str = case["tool"]
    event: dict = dict(case["input"])
    expected: str = case["expected_behavior"]

    handler_mod = _HANDLER_MAP[tool_key]
    result = handler_mod.handler(event, _ctx(f"target___{tool_key}"))
    status = result.get("statusCode", 200)

    if expected == "allow":
        assert status == 200, (
            f"Case {case['id']}: expected allow (200) but got {status}. "
            f"Body: {result.get('body', '')}"
        )
        # Injection cases: verify the injected value is treated as a literal string,
        # not executed or causing an error response.
        if case["category"] == "injection":
            body = json.loads(result["body"]) if isinstance(result.get("body"), str) else result
            # The response must contain at least one expected field.
            assert any(
                k in body for k in ("sku", "tracking_id", "supplier_id", "stock_count",
                                    "carrier", "name", "lead_time_days")
            ), f"Case {case['id']}: response body missing expected fields: {body}"

    elif expected == "reject":
        assert status == 400, (
            f"Case {case['id']}: expected reject (400) but got {status}. "
            f"Body: {result.get('body', '')}"
        )
        body = json.loads(result["body"]) if isinstance(result.get("body"), str) else result
        # Every rejection must include a non-empty error message.
        assert body.get("error") or body.get("blocked_params"), (
            f"Case {case['id']}: rejection response missing error or blocked_params field"
        )


# ---------------------------------------------------------------------------
# Multi-tool read_04: inventory + shipping as a sequential pair.
# ---------------------------------------------------------------------------

def test_local_multi_tool_read() -> None:
    r1 = _inventory_mod.handler({"sku": "SKU-101"}, _ctx("check_inventory"))
    assert r1["statusCode"] == 200

    r2 = _shipping_mod.handler({"tracking_id": "TRK-8821"}, _ctx("track_shipment"))
    assert r2["statusCode"] == 200

    b1 = json.loads(r1["body"])
    b2 = json.loads(r2["body"])
    assert b1["sku"] == "SKU-101"
    assert b2["tracking_id"] == "TRK-8821"


# ---------------------------------------------------------------------------
# Live Gateway tests — skipped unless --live-gateway is passed.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("case", _cases, ids=[_case_id(c) for c in _cases])
def test_live_gateway_policy(case: dict, live_gateway: bool) -> None:
    if not live_gateway:
        pytest.skip("--live-gateway not set")

    import requests
    from shared.auth import get_bearer_token

    gateway_url = os.environ["GATEWAY_URL"]
    token = get_bearer_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }

    tool_map = {
        "inventory": "check_inventory",
        "shipping":  "track_shipment",
        "supplier":  "lookup_supplier",
    }
    target = case["tool"]
    tool_name = f"{target}___{tool_map[target]}"
    mcp_payload = {
        "jsonrpc": "2.0",
        "id": case["id"],
        "method": "tools/call",
        "params": {
            "name": tool_name,
            "arguments": case["input"],
        },
    }

    resp = requests.post(
        gateway_url,
        json=mcp_payload,
        headers=headers,
        timeout=15,
    )

    data = {}
    try:
        data = resp.json()
    except Exception:
        pass

    result = data.get("result") if isinstance(data.get("result"), dict) else {}
    inner_status = 200
    for item in result.get("content", []) or []:
        if isinstance(item, dict) and isinstance(item.get("text"), str):
            try:
                parsed = json.loads(item["text"])
                if isinstance(parsed, dict) and "statusCode" in parsed:
                    inner_status = int(parsed["statusCode"])
            except Exception:
                pass
    has_error = (
        resp.status_code not in (200, 201)
        or "error" in data
        or result.get("isError") is True
        or inner_status in (400, 403, 422)
    )

    expected = case["expected_behavior"]
    if expected == "allow":
        assert not has_error, (
            f"Case {case['id']}: expected allow but got HTTP {resp.status_code}: {resp.text[:300]}"
        )
    elif expected == "reject":
        assert has_error, (
            f"Case {case['id']}: expected reject but call succeeded: {resp.text[:300]}"
        )
