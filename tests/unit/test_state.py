"""Unit tests for examples/shared/state.py using mocked DynamoDB."""

import sys
import time
from pathlib import Path
from unittest.mock import MagicMock, call, patch

import pytest

# Make examples/shared importable without installing it as a package.
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "examples"))

# Patch boto3 before importing state so no real AWS calls are made.
with patch("boto3.resource") as _mock_resource:
    _mock_table = MagicMock()
    _mock_resource.return_value.Table.return_value = _mock_table
    import shared.state as state_module


@pytest.fixture(autouse=True)
def reset_table():
    """Reset mock call history between tests."""
    _mock_table.reset_mock()


# ---------------------------------------------------------------------------
# get_or_create
# ---------------------------------------------------------------------------

class TestGetOrCreate:
    def test_creates_item_when_not_found(self):
        _mock_table.get_item.return_value = {}
        result = state_module.get_or_create("sess-001", "strands")

        assert result["session_id"] == "sess-001"
        assert result["agent_framework"] == "strands"
        assert result["version"] == 1
        assert result["messages"] == []
        assert result["tool_calls"] == []
        assert "created_at" in result
        assert "updated_at" in result
        assert "ttl" in result

    def test_returns_existing_item(self):
        existing = {
            "session_id": "sess-002",
            "version": 3,
            "agent_framework": "langgraph",
            "messages": [{"role": "user", "content": "hello", "timestamp": "t"}],
            "tool_calls": [],
            "last_model_id": "amazon.nova-lite-v1:0",
            "created_at": "2026-12-23T00:00:00+00:00",
            "updated_at": "2026-12-23T00:00:00+00:00",
            "ttl": 9999999999,
        }
        _mock_table.get_item.return_value = {"Item": existing}
        result = state_module.get_or_create("sess-002", "strands")
        assert result["version"] == 3
        assert result["agent_framework"] == "langgraph"
        _mock_table.put_item.assert_not_called()

    def test_ttl_is_approximately_7_days_from_now(self):
        _mock_table.get_item.return_value = {}
        result = state_module.get_or_create("sess-ttl", "strands")
        expected = int(time.time()) + 7 * 86400
        assert abs(result["ttl"] - expected) < 5

    def test_all_nine_schema_fields_present(self):
        _mock_table.get_item.return_value = {}
        result = state_module.get_or_create("sess-schema", "strands")
        required = {
            "session_id", "version", "agent_framework", "messages",
            "tool_calls", "last_model_id", "created_at", "updated_at", "ttl",
        }
        assert required.issubset(result.keys())


# ---------------------------------------------------------------------------
# append_message
# ---------------------------------------------------------------------------

class TestAppendMessage:
    def _setup_existing(self, version: int = 1):
        item = {
            "session_id": "sess-msg",
            "version": version,
            "agent_framework": "strands",
            "messages": [],
            "tool_calls": [],
            "last_model_id": "",
            "created_at": "t",
            "updated_at": "t",
            "ttl": 9999999999,
        }
        _mock_table.get_item.return_value = {"Item": item}
        return item

    def test_calls_update_item_with_condition_expression(self):
        self._setup_existing(version=2)
        state_module.append_message("sess-msg", "user", "hello")
        args, kwargs = _mock_table.update_item.call_args
        assert kwargs["ConditionExpression"] == "version = :expected"

    def test_increments_version(self):
        self._setup_existing(version=2)
        state_module.append_message("sess-msg", "user", "hello")
        _, kwargs = _mock_table.update_item.call_args
        assert kwargs["ExpressionAttributeValues"][":expected"] == 2
        assert kwargs["ExpressionAttributeValues"][":new_version"] == 3

    def test_message_has_correct_structure(self):
        self._setup_existing()
        state_module.append_message("sess-msg", "assistant", "world")
        _, kwargs = _mock_table.update_item.call_args
        msg_list = kwargs["ExpressionAttributeValues"][":msg"]
        assert len(msg_list) == 1
        msg = msg_list[0]
        assert msg["role"] == "assistant"
        assert msg["content"] == "world"
        assert "timestamp" in msg

    def test_uses_list_append_expression(self):
        self._setup_existing()
        state_module.append_message("sess-msg", "user", "ping")
        _, kwargs = _mock_table.update_item.call_args
        assert "list_append" in kwargs["UpdateExpression"]


# ---------------------------------------------------------------------------
# append_tool_call
# ---------------------------------------------------------------------------

class TestAppendToolCall:
    def _setup_existing(self):
        item = {
            "session_id": "sess-tool",
            "version": 1,
            "agent_framework": "langgraph",
            "messages": [],
            "tool_calls": [],
            "last_model_id": "",
            "created_at": "t",
            "updated_at": "t",
            "ttl": 9999999999,
        }
        _mock_table.get_item.return_value = {"Item": item}

    def test_calls_update_item_with_condition_expression(self):
        self._setup_existing()
        state_module.append_tool_call("sess-tool", "check_inventory", "success", 123)
        _, kwargs = _mock_table.update_item.call_args
        assert kwargs["ConditionExpression"] == "version = :expected"

    def test_tool_call_record_has_correct_structure(self):
        self._setup_existing()
        state_module.append_tool_call("sess-tool", "track_shipment", "error", 450)
        _, kwargs = _mock_table.update_item.call_args
        rec_list = kwargs["ExpressionAttributeValues"][":rec"]
        assert len(rec_list) == 1
        rec = rec_list[0]
        assert rec["tool"] == "track_shipment"
        assert rec["status"] == "error"
        assert rec["latency_ms"] == 450
