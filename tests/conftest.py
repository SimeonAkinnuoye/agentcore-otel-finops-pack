"""Shared pytest fixtures and CLI options for all test suites."""

import os
import sys
from pathlib import Path

import pytest

# Make examples/shared importable from every test file without installation.
sys.path.insert(0, str(Path(__file__).parent.parent / "examples"))


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--live-gateway",
        action="store_true",
        default=False,
        help=(
            "Run tests against the deployed AgentCore Gateway. "
            "Requires GATEWAY_URL, COGNITO_TOKEN_URL, COGNITO_CLIENT_ID, "
            "and COGNITO_CLIENT_SECRET_ARN environment variables to be set."
        ),
    )


@pytest.fixture(scope="session")
def live_gateway(request: pytest.FixtureRequest) -> bool:
    """True when --live-gateway was passed on the command line."""
    return bool(request.config.getoption("--live-gateway"))


@pytest.fixture(scope="session")
def gateway_url(live_gateway: bool) -> str:
    """AgentCore Gateway URL — only meaningful in live-gateway mode."""
    if live_gateway:
        url = os.environ.get("GATEWAY_URL", "")
        if not url:
            pytest.fail("--live-gateway requires GATEWAY_URL to be set.")
        return url
    return ""


@pytest.fixture()
def lambda_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Set minimal env vars required by Lambda handler imports."""
    monkeypatch.setenv("AWS_REGION", "us-east-1")
    monkeypatch.setenv("DYNAMODB_TABLE_NAME", "test-sessions")
    monkeypatch.setenv("GATEWAY_URL", "http://localhost:8080")
    monkeypatch.setenv("MODEL_ID", "amazon.nova-lite-v1:0")
    monkeypatch.setenv("COGNITO_TOKEN_URL", "http://localhost/token")
    monkeypatch.setenv("COGNITO_CLIENT_ID", "test-client-id")
    monkeypatch.setenv("COGNITO_CLIENT_SECRET_ARN", "arn:aws:secretsmanager:us-east-1:123456789012:secret:test")
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4317")
