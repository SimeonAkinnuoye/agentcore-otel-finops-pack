"""Unit tests for the three inline Lambda handlers defined in terraform/lambdas.tf.

The handler source is extracted and exec'd directly so tests run without
deploying to AWS or installing any AWS SDK.
"""

import importlib
import json
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock


# ---------------------------------------------------------------------------
# Bootstrap: load the three handler strings from lambdas.tf and exec them
# into isolated modules so we can import handler() from each.
# ---------------------------------------------------------------------------

def _extract_handler(tf_path: Path, local_name: str) -> types.ModuleType:
    """Parse a heredoc local value from lambdas.tf and exec it as a module."""
    source = tf_path.read_text(encoding="utf-8")
    # Find:  <local_name> = <<-PYTHON ... PYTHON
    marker_start = f"{local_name} = <<-PYTHON"
    marker_end = "PYTHON"
    start = source.index(marker_start) + len(marker_start)
    # Advance past the newline after the opening marker.
    start = source.index("\n", start) + 1
    end = source.index(f"\n{marker_end}", start)
    code = source[start:end]

    mod = types.ModuleType(local_name)
    exec(compile(code, local_name, "exec"), mod.__dict__)  # noqa: S102
    return mod


_TF = Path(__file__).parent.parent.parent / "terraform" / "lambdas.tf"

_inventory_mod = _extract_handler(_TF, "inventory_handler")
_shipping_mod = _extract_handler(_TF, "shipping_handler")
_supplier_mod = _extract_handler(_TF, "supplier_handler")


def _ctx(tool_name: str = "") -> MagicMock:
    """Build a minimal Lambda context mock with client_context.custom."""
    ctx = MagicMock()
    ctx.client_context.custom = {"bedrockAgentCoreToolName": tool_name}
    return ctx


# ---------------------------------------------------------------------------
# Tool name parsing
# ---------------------------------------------------------------------------

class TestToolNameParsing:
    def test_inventory_parses_triple_underscore(self):
        event = {"sku": "SKU-100"}
        result = _inventory_mod.handler(event, _ctx("target___check_inventory"))
        assert json.loads(result["body"])["sku"] == "SKU-100"

    def test_shipping_parses_triple_underscore(self):
        event = {"tracking_id": "TRK-8821"}
        result = _shipping_mod.handler(event, _ctx("target___track_shipment"))
        assert json.loads(result["body"])["tracking_id"] == "TRK-8821"

    def test_supplier_parses_triple_underscore(self):
        event = {"supplier_id": "SUP-01"}
        result = _supplier_mod.handler(event, _ctx("target___lookup_supplier"))
        assert json.loads(result["body"])["supplier_id"] == "SUP-01"

    def test_no_prefix_still_works(self):
        event = {"sku": "SKU-100"}
        result = _inventory_mod.handler(event, _ctx("check_inventory"))
        assert result["statusCode"] == 200

    def test_empty_tool_name_still_dispatches(self):
        event = {"sku": "SKU-100"}
        result = _inventory_mod.handler(event, _ctx(""))
        assert result["statusCode"] == 200


# ---------------------------------------------------------------------------
# inventory_api
# ---------------------------------------------------------------------------

class TestInventoryApi:
    def test_known_sku_returns_expected_fields(self):
        body = json.loads(_inventory_mod.handler({"sku": "SKU-104"}, _ctx())["body"])
        assert "stock_count" in body
        assert "warehouse" in body
        assert "reorder_needed" in body
        assert "reorder_threshold" in body

    def test_unknown_sku_returns_deterministic_data(self):
        r1 = json.loads(_inventory_mod.handler({"sku": "SKU-XYZ"}, _ctx())["body"])
        r2 = json.loads(_inventory_mod.handler({"sku": "SKU-XYZ"}, _ctx())["body"])
        assert r1["stock_count"] == r2["stock_count"]

    def test_missing_sku_returns_400(self):
        result = _inventory_mod.handler({}, _ctx())
        assert result["statusCode"] == 400

    def test_reads_args_from_event_not_body(self):
        # Confirm args come from event directly, not event["body"]
        result = _inventory_mod.handler({"sku": "SKU-100"}, _ctx())
        assert result["statusCode"] == 200
        result_body = _inventory_mod.handler({"body": {"sku": "SKU-100"}}, _ctx())
        assert result_body["statusCode"] == 400


# ---------------------------------------------------------------------------
# shipping_api
# ---------------------------------------------------------------------------

class TestShippingApi:
    def test_known_tracking_id_returns_expected_fields(self):
        body = json.loads(_shipping_mod.handler({"tracking_id": "TRK-8821"}, _ctx())["body"])
        assert "carrier" in body
        assert "status" in body
        assert "origin" in body
        assert "destination" in body
        assert "estimated_delivery" in body

    def test_unknown_tracking_id_returns_deterministic_data(self):
        r1 = json.loads(_shipping_mod.handler({"tracking_id": "TRK-UNKNOWN"}, _ctx())["body"])
        r2 = json.loads(_shipping_mod.handler({"tracking_id": "TRK-UNKNOWN"}, _ctx())["body"])
        assert r1["carrier"] == r2["carrier"]

    def test_missing_tracking_id_returns_400(self):
        result = _shipping_mod.handler({}, _ctx())
        assert result["statusCode"] == 400

    def test_reads_args_from_event_not_body(self):
        result = _shipping_mod.handler({"body": {"tracking_id": "TRK-8821"}}, _ctx())
        assert result["statusCode"] == 400


# ---------------------------------------------------------------------------
# supplier_api
# ---------------------------------------------------------------------------

class TestSupplierApi:
    def test_known_supplier_id_returns_expected_fields(self):
        body = json.loads(_supplier_mod.handler({"supplier_id": "SUP-01"}, _ctx())["body"])
        assert "name" in body
        assert "lead_time_days" in body
        assert "reliability_score" in body
        assert "status" in body

    def test_missing_supplier_id_returns_400(self):
        result = _supplier_mod.handler({}, _ctx())
        assert result["statusCode"] == 400

    def test_reads_args_from_event_not_body(self):
        result = _supplier_mod.handler({"body": {"supplier_id": "SUP-01"}}, _ctx())
        assert result["statusCode"] == 400

    def test_rejects_action_param(self):
        result = _supplier_mod.handler({"supplier_id": "SUP-01", "action": "payout"}, _ctx())
        assert result["statusCode"] == 400
        body = json.loads(result["body"])
        assert "action" in body["blocked_params"]

    def test_rejects_bulk_export_param(self):
        result = _supplier_mod.handler({"supplier_id": "SUP-01", "bulk_export": True}, _ctx())
        assert result["statusCode"] == 400

    def test_rejects_payout_param(self):
        result = _supplier_mod.handler({"supplier_id": "SUP-01", "payout": "true"}, _ctx())
        assert result["statusCode"] == 400

    def test_rejects_update_param(self):
        result = _supplier_mod.handler({"supplier_id": "SUP-01", "update": {"lead_time_days": 1}}, _ctx())
        assert result["statusCode"] == 400

    def test_rejects_delete_param(self):
        result = _supplier_mod.handler({"supplier_id": "SUP-01", "delete": True}, _ctx())
        assert result["statusCode"] == 400

    def test_rejection_includes_reason_string(self):
        result = _supplier_mod.handler({"supplier_id": "SUP-01", "action": "payout"}, _ctx())
        body = json.loads(result["body"])
        assert len(body.get("error", "")) > 0
