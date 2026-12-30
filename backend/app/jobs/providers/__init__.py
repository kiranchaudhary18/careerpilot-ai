"""Job board provider adapters."""

from app.jobs.providers.youth4work_provider import (
    Youth4workProvider,
    get_youth4work_provider,
)

__all__ = ["Youth4workProvider", "get_youth4work_provider"]
