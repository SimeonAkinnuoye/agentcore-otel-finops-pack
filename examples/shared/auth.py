"""Cognito M2M Bearer token retrieval with in-process caching."""

import os
import time
from typing import Optional

import boto3
import requests

_secrets_client = boto3.client(
    "secretsmanager",
    region_name=os.environ.get("AWS_REGION", "us-east-1"),
)

_TOKEN_URL = os.environ.get("COGNITO_TOKEN_URL", "")
_CLIENT_ID = os.environ.get("COGNITO_CLIENT_ID", "")
_SECRET_ARN = os.environ.get("COGNITO_CLIENT_SECRET_ARN") or os.environ.get("COGNITO_SECRET_ARN", "")
_SCOPE = os.environ.get("COGNITO_SCOPE", "agentcore-gateway/invoke")

# Cache: (token_string, expiry_unix_timestamp)
_cache: tuple[str, float] = ("", 0.0)


def _get_client_secret() -> str:
    response = _secrets_client.get_secret_value(SecretId=_SECRET_ARN)
    return response["SecretString"]


def get_bearer_token() -> str:
    """Return a valid Bearer token, refreshing from Cognito when within 60s of expiry."""
    global _cache
    token, expiry = _cache

    if token and time.time() < expiry - 60:
        return token

    secret = _get_client_secret()

    resp = requests.post(
        _TOKEN_URL,
        data={
            "grant_type": "client_credentials",
            "client_id": _CLIENT_ID,
            "client_secret": secret,
            "scope": _SCOPE,
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        timeout=10,
    )
    resp.raise_for_status()
    payload = resp.json()

    new_token: str = payload["access_token"]
    expires_in: int = int(payload.get("expires_in", 3600))
    _cache = (new_token, time.time() + expires_in)

    # Intentionally not logging the token value.
    return new_token


def get_auth_headers() -> dict[str, str]:
    """Return Authorization header dict ready for use in MCP client calls."""
    return {"Authorization": f"Bearer {get_bearer_token()}"}
