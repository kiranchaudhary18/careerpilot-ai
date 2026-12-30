"""FastAPI application entry point for CareerPilot AI."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.ai_health import router as ai_health_router
from app.api.routes.assistant import router as assistant_router
from app.api.routes.auth import router as auth_router
from app.api.routes.career import router as career_router
from app.api.routes.career_intelligence import router as career_intelligence_router
from app.api.routes.health import liveness_check, readiness_check, router as health_router, health_check
from app.api.routes.interviews import router as interviews_router
from app.api.routes.jobs import router as jobs_router
from app.api.routes.knowledge import router as knowledge_router
from app.api.routes.matching import router as matching_router
from app.api.routes.resume_analysis import router as resume_analysis_router
from app.api.routes.resume_improvement import router as resume_improvement_router
from app.api.routes.resumes import router as resumes_router
from app.api.routes.users import router as users_router
from app.api.routes.discovery import router as discovery_router
from app.api.routes.youth4work import router as youth4work_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.middleware import RequestObservabilityMiddleware
from app.core.observability import configure_logging


def create_application() -> FastAPI:
    """Application factory creating and configuring the FastAPI instance."""
    settings = get_settings()
    configure_logging(settings.log_level)

    show_docs = settings.expose_docs and (
        settings.app_env.lower() != "production" or settings.debug
    )
    application = FastAPI(
        title=f"{settings.app_name} API",
        description=(
            "Backend API for CareerPilot AI – AI Resume & Job Matching Agent. "
            "Provides authentication, user profile management, secure resume uploads, "
            "AI analysis, hybrid job matching, RAG, LangGraph agent, interviews, and roadmaps."
        ),
        version="1.0.0",
        docs_url="/docs" if show_docs else None,
        redoc_url="/redoc" if show_docs else None,
        openapi_url="/openapi.json" if show_docs else None,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "Accept",
            "X-Request-ID",
        ],
        expose_headers=[
            "X-Request-ID",
            "X-RateLimit-Limit",
            "X-RateLimit-Remaining",
            "Retry-After",
        ],
    )
    application.add_middleware(RequestObservabilityMiddleware)

    register_exception_handlers(application)

    # Root-level health probes for container orchestrators
    application.add_api_route("/health", health_check, methods=["GET"], tags=["Health"])
    application.add_api_route("/health/live", liveness_check, methods=["GET"], tags=["Health"])
    application.add_api_route("/health/ready", readiness_check, methods=["GET"], tags=["Health"])

    prefix = settings.api_v1_prefix
    application.include_router(health_router, prefix=prefix)
    application.include_router(ai_health_router, prefix=prefix)
    application.include_router(auth_router, prefix=prefix)
    application.include_router(users_router, prefix=prefix)
    application.include_router(resumes_router, prefix=prefix)
    application.include_router(resume_analysis_router, prefix=prefix)
    application.include_router(resume_improvement_router, prefix=prefix)
    application.include_router(discovery_router, prefix=prefix)
    application.include_router(youth4work_router, prefix=prefix)
    application.include_router(jobs_router, prefix=prefix)
    application.include_router(matching_router, prefix=prefix)
    application.include_router(assistant_router, prefix=prefix)
    application.include_router(knowledge_router, prefix=prefix)
    application.include_router(interviews_router, prefix=prefix)
    application.include_router(career_router, prefix=prefix)
    application.include_router(career_intelligence_router, prefix=prefix)

    return application


app = create_application()
