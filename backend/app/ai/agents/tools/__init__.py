"""Registry and exports for CareerPilot AI agent tools."""

from typing import Any, Callable

from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.models.user import User


class ToolContext(BaseModel):
    """Per-request execution context injected into every agent tool."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    db: Session
    user: User
    gemini_client: Any = None
    llm_client: Any = None


class ToolDefinition:
    """Declarative specification wrapping a Pydantic schema and handler callable."""

    def __init__(
        self,
        *,
        name: str,
        description: str,
        args_schema: type[BaseModel],
        handler: Callable[[ToolContext, BaseModel], dict[str, Any]],
        parameters_json_schema: dict[str, Any],
    ) -> None:
        self.name = name
        self.description = description
        self.args_schema = args_schema
        self.handler = handler
        self.parameters_json_schema = parameters_json_schema
