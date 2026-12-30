"""Isolated Pytest fixtures for CareerPilot AI backend tests."""

import io
import zipfile
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.db.base import Base
from app.db.session import get_db
from app.main import create_application


def make_valid_pdf_bytes(text: str = "CareerPilot AI Sample Resume") -> bytes:
    """Create minimal valid PDF bytes with the %PDF- header."""
    return (
        f"%PDF-1.4\n1 0 obj << /Type /Catalog >> endobj\n"
        f"% {text}\n%%EOF\n"
    ).encode("utf-8")


def make_valid_docx_bytes(content: str = "Sample resume text") -> bytes:
    """Create a minimal valid DOCX ZIP archive containing required OOXML members."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"></Types>',
        )
        zf.writestr(
            "word/document.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            f"<w:document><w:body><w:p><w:r><w:t>{content}</w:t></w:r></w:p></w:body></w:document>",
        )
    return buffer.getvalue()


@pytest.fixture()
def test_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Settings, Path]:
    """Configure an isolated test database and temporary upload storage directory."""
    db_path = tmp_path / "test_careerpilot.db"
    storage_dir = tmp_path / "resumes"
    storage_dir.mkdir(parents=True, exist_ok=True)

    test_settings = Settings(
        _env_file=None,
        app_name="CareerPilot AI Test",
        app_env="testing",
        secret_key="test-secret-key-at-least-32-bytes-long",
        access_token_expire_minutes=30,
        database_url=f"sqlite:///{db_path.as_posix()}",
        frontend_url="http://localhost:3000",
        max_upload_size_mb=5,
        storage_dir=str(storage_dir),
        groq_api_key=None,
        gemini_api_key=None,
        run_live_groq_tests=False,
    )

    from app.ai.providers.provider_factory import reset_provider_cache
    from app.core.observability import metrics
    from app.core.rate_limiter import reset_local_rate_limiter

    reset_provider_cache()
    reset_local_rate_limiter()
    metrics.reset()
    get_settings.cache_clear()
    monkeypatch.setattr("app.core.config.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.core.security.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.core.middleware.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.api.routes.health.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.api.routes.ai_health.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.services.auth_service.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.services.resume_service.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.services.resume_analysis_service.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.ai.config.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.ai.providers.provider_factory.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.main.get_settings", lambda: test_settings)

    return test_settings, storage_dir


@pytest.fixture()
def db_session(test_env: tuple[Settings, Path]) -> Generator[Session, None, None]:
    """Create a fresh schema per test against the isolated SQLite database."""
    test_settings, _ = test_env
    engine = create_engine(
        test_settings.database_url,
        connect_args={"check_same_thread": False},
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _enable_sqlite_foreign_keys(dbapi_connection, connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
        class_=Session,
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """Return a FastAPI TestClient wired to the isolated test DB session."""
    app = create_application()

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def register_and_login(
    client: TestClient,
    full_name: str = "Alex Morgan",
    email: str = "alex@example.com",
    password: str = "StrongPass1!",
) -> tuple[dict, str]:
    """Helper registering a user and returning (user_json, access_token)."""
    reg_resp = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": full_name,
            "email": email,
            "password": password,
            "confirm_password": password,
        },
    )
    assert reg_resp.status_code == 201, reg_resp.text

    login_resp = client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": password},
    )
    assert login_resp.status_code == 200, login_resp.text
    token = login_resp.json()["access_token"]
    return reg_resp.json(), token
