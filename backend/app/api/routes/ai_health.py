"""Safe, secret-free AI provider health and usage status endpoint."""

from fastapi import APIRouter
from pydantic import BaseModel

from app.ai.providers import get_llm_provider, provider_usage_tracker
from app.core.config import get_settings

router = APIRouter(prefix="/ai", tags=["AI Provider"])


class AIProviderHealthResponse(BaseModel):
    status: str
    provider_name: str
    configured: bool
    model_name: str
    connection_status: str
    last_success_at: str | None = None
    last_request_status: str | None = None
    embedding_provider: str
    embedding_model: str
    embedding_configured: bool
    embedding_note: str
    usage_summary: dict


@router.get(
    "/provider-health",
    response_model=AIProviderHealthResponse,
    summary="Check active LLM provider configuration and safe operational status",
)
def ai_provider_health() -> AIProviderHealthResponse:
    """Return safe configuration metadata without invoking an expensive LLM request
    and without ever exposing API keys or secrets.
    """
    settings = get_settings()
    provider = get_llm_provider()
    snapshot = provider.health_check()
    usage = provider_usage_tracker.aggregate(provider_name=snapshot.provider_name)

    return AIProviderHealthResponse(
        status="success",
        provider_name=snapshot.provider_name,
        configured=snapshot.configured,
        model_name=snapshot.model_name,
        connection_status=snapshot.connection_status,
        last_success_at=snapshot.last_success_at,
        last_request_status=snapshot.last_request_status,
        embedding_provider="gemini",
        embedding_model=settings.gemini_embedding_model,
        embedding_configured=settings.is_gemini_configured,
        embedding_note=(
            "Semantic search and RAG embeddings remain on Gemini "
            f"({settings.gemini_embedding_model}, {settings.gemini_embedding_dimensions}d) "
            "to preserve existing pgvector compatibility."
        ),
        usage_summary=usage,
    )
