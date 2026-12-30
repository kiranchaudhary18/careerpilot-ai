"""Application configuration loaded from environment variables."""

import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Typed application settings backed by environment variables."""

    app_name: str = "CareerPilot AI"
    app_env: str = "development"
    debug: bool = False
    secret_key: str = Field(
        default="change-me-in-production-use-at-least-32-chars",
        min_length=16,
    )
    access_token_expire_minutes: int = Field(default=30, gt=0, le=1440)
    jwt_algorithm: str = "HS256"

    # Database connection & pool tuning (applied to PostgreSQL / Neon)
    database_url: str = (
        "postgresql+psycopg://postgres:password@localhost:5432/careerpilot_ai"
    )
    database_url_unpooled: str | None = None
    db_pool_size: int = Field(default=10, ge=1, le=100)
    db_max_overflow: int = Field(default=20, ge=0, le=200)
    db_pool_timeout_seconds: int = Field(default=30, ge=1, le=120)
    db_pool_recycle_seconds: int = Field(default=1800, ge=60, le=86400)

    # Rate limiting & optional Redis backend
    rate_limit_enabled: bool = True
    rate_limit_default_per_minute: int = Field(default=120, ge=1)
    rate_limit_expensive_per_minute: int = Field(default=20, ge=1)
    rate_limit_auth_per_minute: int = Field(default=15, ge=1)
    redis_url: str | None = None

    # SMTP Email & Password Reset OTP settings (strictly backend-only)
    smtp_host: str | None = None
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_secure: bool = False
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from: str | None = None
    password_reset_otp_expire_minutes: int = Field(default=10, ge=1, le=60)
    password_reset_otp_max_attempts: int = Field(default=5, ge=1, le=10)
    password_reset_otp_cooldown_seconds: int = Field(default=60, ge=0, le=600)

    # Observability & API exposure
    log_level: str = "INFO"
    expose_docs: bool = True
    max_docx_uncompressed_mb: int = Field(default=50, ge=5, le=200)
    max_docx_entries: int = Field(default=500, ge=10, le=5000)

    frontend_url: str = "http://localhost:3000"

    max_upload_size_mb: int = Field(default=5, gt=0)
    storage_dir: str = "storage/resumes"

    # Active LLM generation provider configuration (Groq)
    llm_provider: str = "groq"
    groq_api_key: str | None = None
    groq_model: str = "openai/gpt-oss-120b"
    groq_temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    groq_max_tokens: int = Field(default=4096, gt=0, le=65536)
    groq_timeout: int = Field(default=60, gt=0, le=300)
    groq_max_retries: int = Field(default=3, ge=0, le=6)
    run_live_groq_tests: bool = False

    # Legacy Gemini generation settings & active Gemini embedding settings (strictly backend-only)
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash"
    gemini_temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    gemini_max_output_tokens: int = Field(default=4096, gt=0, le=65536)
    ai_request_timeout: int = Field(default=60, gt=0, le=300)
    max_resume_text_chars: int = Field(default=50000, gt=0)
    max_resume_pdf_pages: int = Field(default=20, gt=0)

    # Gemini Embeddings & pgvector settings
    gemini_embedding_model: str = "gemini-embedding-001"
    gemini_embedding_dimensions: int = Field(default=768, gt=0, le=3072)
    resume_embedding_task_type: str = "RETRIEVAL_DOCUMENT"
    job_embedding_task_type: str = "RETRIEVAL_DOCUMENT"
    query_embedding_task_type: str = "RETRIEVAL_QUERY"
    embedding_batch_size: int = Field(default=20, gt=0, le=100)
    embedding_version: str = "v1.0"

    # Configurable Hybrid Job Matching weights (sum = 1.0)
    match_weight_semantic: float = Field(default=0.40, ge=0.0, le=1.0)
    match_weight_skills: float = Field(default=0.30, ge=0.0, le=1.0)
    match_weight_experience: float = Field(default=0.15, ge=0.0, le=1.0)
    match_weight_education: float = Field(default=0.05, ge=0.0, le=1.0)
    match_weight_preferences: float = Field(default=0.10, ge=0.0, le=1.0)
    match_scoring_version: str = "hybrid-v1.0"
    enable_ai_match_explanations: bool = False

    # LangGraph Agentic Career Assistant settings
    agent_max_iterations: int = Field(default=5, gt=0, le=12)
    agent_max_history_messages: int = Field(default=20, gt=0, le=100)
    agent_tool_timeout_seconds: int = Field(default=30, gt=0, le=120)
    agent_prompt_version: str = "career-agent-v1.0"

    # Advanced RAG settings
    rag_storage_dir: str = "storage/knowledge"
    rag_chunk_size: int = Field(default=800, ge=100, le=8000)
    rag_chunk_overlap: int = Field(default=120, ge=0, le=2000)
    rag_top_k: int = Field(default=5, ge=1, le=50)
    rag_similarity_threshold: float = Field(default=0.50, ge=0.0, le=1.0)
    rag_max_context_chunks: int = Field(default=8, ge=1, le=30)
    rag_rrf_k: int = Field(default=60, ge=1)
    rag_enable_reranking: bool = True
    rag_max_context_chars: int = Field(default=16000, ge=1000, le=100000)
    rag_prompt_version: str = "rag-answer-v1.0"
    # Backward-compatible aliases
    chunk_size: int | None = Field(default=None, ge=100, le=8000)
    chunk_overlap: int | None = Field(default=None, ge=0, le=2000)

    # Resume Improvement & Export settings
    export_storage_dir: str = "storage/exports"
    improvement_prompt_version: str = "resume-improve-v1.0"

    # AI Interview Preparation & Mock Interview settings
    interview_prompt_version: str = "interview-agent-v1.0"
    interview_max_follow_up_depth: int = Field(default=2, ge=0, le=5)
    interview_default_max_questions: int = Field(default=6, ge=1, le=20)

    # AI Career Roadmap, Learning Planner & Progress settings
    roadmap_prompt_version: str = "career-roadmap-v1.0"
    roadmap_default_weekly_hours: float = Field(default=10.0, gt=0.0, le=80.0)

    # AI Career Mentor & Growth Intelligence settings
    intelligence_prompt_version: str = "career-intelligence-v1.0"

    api_v1_prefix: str = "/api/v1"

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @model_validator(mode="after")
    def validate_match_weights(self) -> "Settings":
        total = (
            self.match_weight_semantic
            + self.match_weight_skills
            + self.match_weight_experience
            + self.match_weight_education
            + self.match_weight_preferences
        )
        if abs(total - 1.0) > 1e-6:
            raise ValueError(
                f"Hybrid match weights must sum to 1.0 (got {total:.4f})"
            )
        if self.jwt_algorithm not in {"HS256", "HS384", "HS512"}:
            raise ValueError(
                f"Unsupported JWT algorithm '{self.jwt_algorithm}'. Allowed: HS256, HS384, HS512."
            )
        if self.app_env.lower() == "production":
            insecure_defaults = {
                "change-me-in-production-use-at-least-32-chars",
                "replace_with_secure_random_secret",
            }
            if self.secret_key in insecure_defaults or len(self.secret_key) < 32:
                raise ValueError(
                    "Production startup refused: SECRET_KEY must be a non-default secret of at least 32 characters."
                )
            if self.debug:
                raise ValueError("Production startup refused: DEBUG must be false.")
            if "*" in self.cors_origins:
                raise ValueError("Production startup refused: FRONTEND_URL cannot contain wildcard '*'.")
        return self

    @property
    def cors_origins(self) -> list[str]:
        """Parse comma-separated CORS origins from FRONTEND_URL."""
        return [
            origin.strip().rstrip("/")
            for origin in self.frontend_url.split(",")
            if origin.strip()
        ]

    @property
    def max_upload_size_bytes(self) -> int:
        """Return maximum allowed upload size in bytes."""
        return self.max_upload_size_mb * 1024 * 1024

    @staticmethod
    def _resolve_storage_dir(raw: str) -> Path:
        """Resolve storage directory; use writable /tmp on Vercel serverless runtime."""
        path = Path(raw)
        if not path.is_absolute():
            if os.environ.get("VERCEL") == "1":
                return (Path("/tmp/careerpilot_storage") / path).resolve()
            path = BACKEND_ROOT / path
        return path.resolve()

    @property
    def resolved_storage_dir(self) -> Path:
        """Resolve upload storage path safely relative to backend root (or /tmp on Vercel)."""
        return self._resolve_storage_dir(self.storage_dir)

    @property
    def resolved_rag_storage_dir(self) -> Path:
        """Resolve RAG document storage path safely relative to backend root (or /tmp on Vercel)."""
        return self._resolve_storage_dir(self.rag_storage_dir)

    @property
    def resolved_export_storage_dir(self) -> Path:
        """Resolve approved resume export storage path safely relative to backend root (or /tmp on Vercel)."""
        return self._resolve_storage_dir(self.export_storage_dir)

    @staticmethod
    def _normalize_db_url(raw_url: str) -> str:
        """Ensure PostgreSQL URLs use the installed psycopg v3 SQLAlchemy driver."""
        url = raw_url.strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://") :]
        if url.startswith("postgresql://"):
            return "postgresql+psycopg://" + url[len("postgresql://") :]
        return url

    @property
    def normalized_database_url(self) -> str:
        """Return DATABASE_URL normalized for SQLAlchemy + psycopg v3."""
        return self._normalize_db_url(self.database_url)

    @property
    def migrations_database_url(self) -> str:
        """Prefer DATABASE_URL_UNPOOLED (direct connection) for Alembic DDL migrations."""
        raw = self.database_url_unpooled or self.database_url
        return self._normalize_db_url(raw)

    @property
    def is_groq_configured(self) -> bool:
        """Return True when a non-placeholder Groq API key is configured."""
        if not self.groq_api_key:
            return False
        cleaned = self.groq_api_key.strip()
        placeholders = {
            "",
            "your_groq_api_key",
            "replace_with_groq_api_key",
            "gsk_your_key_here",
        }
        return bool(cleaned) and cleaned.lower() not in placeholders

    @property
    def is_gemini_configured(self) -> bool:
        """Return True when a non-placeholder Gemini API key is configured (used for embeddings)."""
        if not self.gemini_api_key:
            return False
        cleaned = self.gemini_api_key.strip()
        return bool(cleaned) and cleaned != "your_gemini_api_key"

    @property
    def is_smtp_configured(self) -> bool:
        """Return True when SMTP host, user, and password are configured."""
        return bool(
            self.smtp_host
            and self.smtp_host.strip()
            and self.smtp_user
            and self.smtp_user.strip()
            and self.smtp_password
            and self.smtp_password.strip()
        )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
