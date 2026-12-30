"""Security hardening, observability, rate-limiting, and probe tests (Step 12)."""

import io
import zipfile
from pathlib import Path

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.exceptions import AuthenticationError
from app.core.rate_limiter import reset_local_rate_limiter
from app.core.security import decode_access_token
from app.main import create_application
from tests.conftest import register_and_login


def test_production_config_refuses_insecure_defaults() -> None:
    # Default placeholder secret refused
    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(app_env="production")

    # Debug mode refused
    with pytest.raises(ValueError, match="DEBUG"):
        Settings(
            app_env="production",
            debug=True,
            secret_key="x" * 40,
            frontend_url="https://app.example.com",
        )

    # Wildcard CORS refused
    with pytest.raises(ValueError, match="wildcard"):
        Settings(
            app_env="production",
            debug=False,
            secret_key="x" * 40,
            frontend_url="*",
        )

    # Disallowed JWT algorithm refused
    with pytest.raises(ValueError, match="algorithm"):
        Settings(jwt_algorithm="none")

    # Valid production config succeeds
    valid = Settings(
        app_env="production",
        debug=False,
        secret_key="a-very-strong-non-default-prod-secret-value",
        frontend_url="https://careerpilot.example.org",
    )
    assert valid.app_env == "production"


def test_jwt_requires_iat_and_rejects_none_algorithm(test_env) -> None:
    settings, _ = test_env
    # Missing 'iat' rejected
    token_no_iat = jwt.encode(
        {"sub": "u1", "jti": "j1", "exp": 9999999999, "type": "access"},
        settings.secret_key,
        algorithm="HS256",
    )
    with pytest.raises(AuthenticationError):
        decode_access_token(token_no_iat)

    # Unsigned 'none' token rejected
    unsigned = jwt.encode(
        {"sub": "u1", "jti": "j1", "iat": 1, "exp": 9999999999, "type": "access"},
        None,
        algorithm="none",
    )
    with pytest.raises(AuthenticationError):
        decode_access_token(unsigned)


def test_security_headers_request_id_health_probes_and_metrics(client: TestClient) -> None:
    for path in ("/health", "/health/live", "/health/ready", "/api/v1/health"):
        resp = client.get(path)
        assert resp.status_code == 200, f"{path} failed: {resp.text}"
        assert resp.headers.get("X-Content-Type-Options") == "nosniff"
        assert resp.headers.get("X-Frame-Options") == "DENY"
        assert resp.headers.get("Cache-Control") == "no-store"
        assert resp.headers.get("X-Request-ID")

    ready = client.get("/health/ready").json()
    assert ready["status"] == "ready"
    assert ready["checks"]["database"] == "ok"

    met = client.get("/api/v1/metrics")
    assert met.status_code == 200
    body = met.json()
    assert body["total_requests"] >= 5
    assert "secret_key" not in str(body).lower()


def test_rate_limiter_returns_429_and_retry_after(monkeypatch: pytest.MonkeyPatch, test_env, db_session) -> None:
    from app.db.session import get_db

    settings, _ = test_env
    tight = settings.model_copy(update={"rate_limit_enabled": True, "rate_limit_auth_per_minute": 2})
    monkeypatch.setattr("app.core.middleware.get_settings", lambda: tight)
    reset_local_rate_limiter()

    app = create_application()
    app.dependency_overrides[get_db] = lambda: (yield db_session)
    with TestClient(app) as tc:
        r1 = tc.post("/api/v1/auth/login", data={"username": "a@b.com", "password": "wrong"})
        r2 = tc.post("/api/v1/auth/login", data={"username": "a@b.com", "password": "wrong"})
        r3 = tc.post("/api/v1/auth/login", data={"username": "a@b.com", "password": "wrong"})
        assert r1.status_code == 401
        assert r2.status_code == 401
        assert r3.status_code == 429
        assert int(r3.headers["Retry-After"]) >= 1
        assert r3.headers["X-RateLimit-Limit"] == "2"
    app.dependency_overrides.clear()


def test_docx_zip_bomb_entry_count_rejected(client: TestClient) -> None:
    _user, token = register_and_login(client, email="zipbomb@example.com")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", "<Types/>")
        zf.writestr("word/document.xml", "<w:document/>")
        for i in range(520):
            zf.writestr(f"junk/file_{i}.txt", "x")
    resp = client.post(
        "/api/v1/resumes/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={
            "file": (
                "bomb.docx",
                buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert resp.status_code == 400
    assert "entries" in resp.json()["message"].lower()


def test_malicious_filename_traversal_and_error_safety(client: TestClient) -> None:
    _user, token = register_and_login(client, email="trav@example.com")
    resp = client.post(
        "/api/v1/resumes/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("../../etc/passwd.pdf", b"%PDF-1.4\n%%EOF", "application/pdf")},
    )
    assert resp.status_code == 400
    assert "etc/passwd" not in resp.json()["message"]
