"""DynamoDB session state with optimistic locking."""

import os
import time
from datetime import datetime, timezone
from typing import Any

import boto3
from boto3.dynamodb.conditions import Attr

_TABLE_NAME = os.environ.get("DYNAMODB_TABLE_NAME", "agentcore-otel-finops-pack-sessions")
_dynamodb = boto3.resource("dynamodb", region_name=os.environ.get("AWS_REGION", "us-east-1"))
_table = _dynamodb.Table(_TABLE_NAME)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _ttl() -> int:
    # Items expire after 7 days; DynamoDB TTL deletes them asynchronously.
    return int(time.time()) + 7 * 86400


def get_or_create(session_id: str, framework: str) -> dict[str, Any]:
    """Return an existing session item or create a new one."""
    response = _table.get_item(Key={"session_id": session_id})
    item = response.get("Item")
    if item:
        return item

    now = _now_iso()
    new_item: dict[str, Any] = {
        "session_id": session_id,
        "version": 1,
        "agent_framework": framework,
        "messages": [],
        "tool_calls": [],
        "last_model_id": "",
        "created_at": now,
        "updated_at": now,
        "ttl": _ttl(),
    }
    # Fail silently if another process created the item between get and put.
    try:
        _table.put_item(
            Item=new_item,
            ConditionExpression=Attr("session_id").not_exists(),
        )
    except _dynamodb.meta.client.exceptions.ConditionalCheckFailedException:
        response = _table.get_item(Key={"session_id": session_id})
        return response["Item"]

    return new_item


def append_message(session_id: str, role: str, content: str) -> None:
    """Append a message and increment version atomically."""
    item = get_or_create(session_id, "")
    expected_version = int(item["version"])
    now = _now_iso()
    message = {"role": role, "content": content, "timestamp": now}

    _table.update_item(
        Key={"session_id": session_id},
        # Optimistic lock: reject the update if another writer incremented version first.
        ConditionExpression="version = :expected",
        UpdateExpression=(
            "SET #msgs = list_append(#msgs, :msg), "
            "version = :new_version, "
            "updated_at = :now"
        ),
        ExpressionAttributeNames={"#msgs": "messages"},
        ExpressionAttributeValues={
            ":expected": expected_version,
            ":new_version": expected_version + 1,
            ":msg": [message],
            ":now": now,
        },
    )


def append_tool_call(session_id: str, tool: str, status: str, latency_ms: int) -> None:
    """Append a tool call record and increment version atomically."""
    item = get_or_create(session_id, "")
    expected_version = int(item["version"])
    now = _now_iso()
    record = {"tool": tool, "status": status, "latency_ms": latency_ms}

    _table.update_item(
        Key={"session_id": session_id},
        ConditionExpression="version = :expected",
        UpdateExpression=(
            "SET tool_calls = list_append(tool_calls, :rec), "
            "version = :new_version, "
            "updated_at = :now"
        ),
        ExpressionAttributeValues={
            ":expected": expected_version,
            ":new_version": expected_version + 1,
            ":rec": [record],
            ":now": now,
        },
    )


def set_last_model(session_id: str, model_id: str) -> None:
    """Update last_model_id without touching the version lock."""
    _table.update_item(
        Key={"session_id": session_id},
        UpdateExpression="SET last_model_id = :m, updated_at = :now",
        ExpressionAttributeValues={":m": model_id, ":now": _now_iso()},
    )
