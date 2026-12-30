"""Verified official documentation resource lookup (zero fabricated URLs or courses)."""

from app.ai.roadmap.planner import validate_resource_url
from app.ai.roadmap.schemas import VerifiedResourceItem

# Strictly canonical official documentation roots only — never fabricated links.
_OFFICIAL_DOCS_CATALOG: dict[str, VerifiedResourceItem] = {
    "python": VerifiedResourceItem(
        title="Python Official Documentation",
        resource_type="official_documentation",
        url="https://docs.python.org/3/",
        provider="Python Software Foundation",
        difficulty="beginner",
        related_skill="Python",
        relevance_reason="Canonical reference for Python language syntax, standard library, and typing.",
    ),
    "fastapi": VerifiedResourceItem(
        title="FastAPI Official Documentation",
        resource_type="official_documentation",
        url="https://fastapi.tiangolo.com/",
        provider="Tiangolo / FastAPI",
        difficulty="intermediate",
        related_skill="FastAPI",
        relevance_reason="Official guide covering routing, Pydantic validation, dependencies, and OpenAPI.",
    ),
    "postgresql": VerifiedResourceItem(
        title="PostgreSQL Documentation",
        resource_type="official_documentation",
        url="https://www.postgresql.org/docs/",
        provider="PostgreSQL Global Development Group",
        difficulty="intermediate",
        related_skill="PostgreSQL",
        relevance_reason="Official reference for SQL querying, indexing, transactions, and tuning.",
    ),
    "react": VerifiedResourceItem(
        title="React Official Documentation",
        resource_type="official_documentation",
        url="https://react.dev/",
        provider="Meta Open Source",
        difficulty="beginner",
        related_skill="React",
        relevance_reason="Official interactive documentation for React components, hooks, and state.",
    ),
    "next.js": VerifiedResourceItem(
        title="Next.js Documentation",
        resource_type="official_documentation",
        url="https://nextjs.org/docs",
        provider="Vercel",
        difficulty="intermediate",
        related_skill="Next.js",
        relevance_reason="Official App Router, Server Components, and deployment documentation.",
    ),
    "docker": VerifiedResourceItem(
        title="Docker Official Documentation",
        resource_type="official_documentation",
        url="https://docs.docker.com/",
        provider="Docker Inc.",
        difficulty="intermediate",
        related_skill="Docker",
        relevance_reason="Official guide for Dockerfiles, containers, Compose, and local orchestration.",
    ),
    "javascript": VerifiedResourceItem(
        title="MDN Web Docs — JavaScript",
        resource_type="official_documentation",
        url="https://developer.mozilla.org/en-US/docs/Web/JavaScript",
        provider="MDN Web Docs",
        difficulty="beginner",
        related_skill="JavaScript",
        relevance_reason="Reputable reference for core JavaScript, async/await, and browser APIs.",
    ),
    "typescript": VerifiedResourceItem(
        title="TypeScript Handbook",
        resource_type="official_documentation",
        url="https://www.typescriptlang.org/docs/",
        provider="Microsoft",
        difficulty="intermediate",
        related_skill="TypeScript",
        relevance_reason="Official handbook for static typing, generics, and strict configuration.",
    ),
    "gemini": VerifiedResourceItem(
        title="Google Gemini API Documentation",
        resource_type="official_documentation",
        url="https://ai.google.dev/gemini-api/docs",
        provider="Google AI for Developers",
        difficulty="intermediate",
        related_skill="Gemini API",
        relevance_reason="Official guide for structured outputs, embeddings, and function calling.",
    ),
    "langgraph": VerifiedResourceItem(
        title="LangGraph Documentation",
        resource_type="official_documentation",
        url="https://langchain-ai.github.io/langgraph/",
        provider="LangChain",
        difficulty="advanced",
        related_skill="LangGraph",
        relevance_reason="Official documentation for stateful agent graphs, edges, and tool workflows.",
    ),
}


def get_verified_official_resources(skills: list[str] | None = None) -> list[VerifiedResourceItem]:
    """Return validated official-documentation resources matching requested skills."""
    if not skills:
        return [r for r in _OFFICIAL_DOCS_CATALOG.values() if validate_resource_url(r.url)]

    matched: list[VerifiedResourceItem] = []
    seen: set[str] = set()
    for skill in skills:
        key = skill.strip().lower()
        for cat_key, item in _OFFICIAL_DOCS_CATALOG.items():
            if cat_key == key or cat_key in key or key in cat_key:
                if item.url not in seen and validate_resource_url(item.url):
                    seen.add(item.url)
                    matched.append(item)
    return matched
