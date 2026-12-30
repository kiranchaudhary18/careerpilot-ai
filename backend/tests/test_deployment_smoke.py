"""Offline deployment smoke tests verifying startup, probes, routes, RAG, and agent safety."""

import time

from fastapi.testclient import TestClient

from app.ai.agents.nodes import TOOL_REGISTRY
from app.core.error_tracking import LoggingErrorTracker, scrub_error_context
from app.main import app


def test_deployment_smoke_startup_probes_and_routes(client: TestClient) -> None:
    t0 = time.perf_counter()
    live = client.get("/health/live")
    elapsed_ms = (time.perf_counter() - t0) * 1000
    assert live.status_code == 200
    assert elapsed_ms < 2000

    ready = client.get("/health/ready")
    assert ready.status_code == 200
    body = ready.json()
    assert body["checks"]["database"] == "ok"
    assert body["checks"]["gemini"] in {"configured", "not_configured"}
    assert "api_key" not in str(body).lower()

    paths = app.openapi()["paths"]
    assert len(paths) >= 90
    for required_route in (
        "/api/v1/auth/register",
        "/api/v1/auth/login",
        "/api/v1/resumes/upload",
        "/api/v1/jobs/semantic-search",
        "/api/v1/assistant/chat",
        "/api/v1/knowledge/chat",
        "/api/v1/resume-improvement/tailor",
        "/api/v1/interviews/sessions",
        "/api/v1/career/roadmaps/generate",
        "/api/v1/career/intelligence/readiness",
    ):
        assert required_route in paths, f"Missing route: {required_route}"

    # Verify RAG and LangGraph agent tool registry initialized safely
    assert len(TOOL_REGISTRY) == 31
    assert "query_user_knowledge" in TOOL_REGISTRY
    assert "search_knowledge_base" in TOOL_REGISTRY
    assert "assess_career_readiness" in TOOL_REGISTRY

    # Verify metrics expose error_rate_percentage & gemini_failure_rate_percentage
    met = client.get("/api/v1/metrics").json()
    assert "error_rate_percentage" in met
    assert "gemini_failure_rate_percentage" in met


def test_error_tracker_scrubs_secrets_and_pii() -> None:
    ctx = {
        "password": "secret-password",
        "authorization": "Bearer eyJhbGciOiJIUzI1NiJ9.abc.def",
        "gemini_api_key": "AIzaSyExampleKeyValue1234567890",
        "resume_text": "Private resume contents",
        "email": "user@example.com",
        "note": "Failed call with Bearer token12345",
        "retry_count": 2,
    }
    cleaned = scrub_error_context(ctx)
    assert cleaned["password"] == "[REDACTED]"
    assert cleaned["authorization"] == "[REDACTED]"
    assert cleaned["gemini_api_key"] == "[REDACTED]"
    assert cleaned["resume_text"] == "[REDACTED]"
    assert cleaned["email"] == "[REDACTED]"
    assert "token12345" not in cleaned["note"]
    assert cleaned["retry_count"] == 2

    tracker = LoggingErrorTracker()
    assert tracker.active_provider == "local_logging_only"
    tracker.capture_exception(RuntimeError("smoke"), category="test", request_id="r1", context=ctx)
