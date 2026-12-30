"""Centralized domain exceptions and FastAPI error handlers."""

import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


class AppException(Exception):
    """Base application exception with HTTP status code."""

    def __init__(self, message: str, status_code: int = status.HTTP_400_BAD_REQUEST):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class BadRequestError(AppException):
    """Raised when a client request violates business rules."""

    def __init__(self, message: str = "Bad request"):
        super().__init__(message=message, status_code=status.HTTP_400_BAD_REQUEST)


class AuthenticationError(AppException):
    """Raised when authentication credentials or tokens are invalid."""

    def __init__(self, message: str = "Could not validate credentials"):
        super().__init__(message=message, status_code=status.HTTP_401_UNAUTHORIZED)


class AuthorizationError(AppException):
    """Raised when an authenticated user lacks permission for a resource."""

    def __init__(self, message: str = "Not authorized to access this resource"):
        super().__init__(message=message, status_code=status.HTTP_403_FORBIDDEN)


class NotFoundError(AppException):
    """Raised when a requested resource does not exist."""

    def __init__(self, message: str = "Resource not found"):
        super().__init__(message=message, status_code=status.HTTP_404_NOT_FOUND)


class ConflictError(AppException):
    """Raised when attempting to create a conflicting duplicate resource."""

    def __init__(self, message: str = "Resource already exists"):
        super().__init__(message=message, status_code=status.HTTP_409_CONFLICT)


class PayloadTooLargeError(AppException):
    """Raised when an uploaded file exceeds configured size limits."""

    def __init__(self, message: str = "Uploaded file exceeds maximum allowed size"):
        super().__init__(
            message=message,
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
        )


class UnprocessableDocumentError(AppException):
    """Raised when a document cannot be parsed or contains no extractable text."""

    def __init__(self, message: str = "Document could not be processed"):
        super().__init__(
            message=message,
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )


class AIServiceUnavailableError(AppException):
    """Raised when the AI provider is unconfigured or temporarily unavailable."""

    def __init__(self, message: str = "AI service is currently unavailable"):
        super().__init__(
            message=message,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )


class AIServiceError(AppException):
    """Raised when an AI provider call fails or returns an invalid response."""

    def __init__(
        self,
        message: str = "AI processing failed",
        status_code: int = status.HTTP_502_BAD_GATEWAY,
    ):
        super().__init__(message=message, status_code=status_code)


class RateLimitExceededError(AppException):
    """Raised when the upstream AI provider rate limit or daily quota is exceeded."""

    def __init__(
        self,
        message: str = "AI provider rate limit exceeded. Please retry shortly.",
        *,
        retry_after_seconds: int | None = None,
        quota_type: str | None = None,
    ):
        self.retry_after_seconds = retry_after_seconds
        self.quota_type = quota_type
        super().__init__(
            message=message,
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )


class GatewayTimeoutError(AppException):
    """Raised when an upstream AI request exceeds the configured timeout."""

    def __init__(self, message: str = "AI request timed out. Please try again."):
        super().__init__(
            message=message,
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
        )


def register_exception_handlers(app: FastAPI) -> None:
    """Register consistent JSON error handlers without leaking internal details."""

    @app.exception_handler(AppException)
    async def app_exception_handler(
        request: Request, exc: AppException
    ) -> JSONResponse:
        headers: dict[str, str] = {}
        if exc.status_code == status.HTTP_401_UNAUTHORIZED:
            headers["WWW-Authenticate"] = "Bearer"
        body: dict = {"status": "error", "message": exc.message}
        if isinstance(exc, RateLimitExceededError):
            if exc.retry_after_seconds is not None and exc.retry_after_seconds > 0:
                headers["Retry-After"] = str(int(exc.retry_after_seconds))
                body["retry_after_seconds"] = int(exc.retry_after_seconds)
            if exc.quota_type:
                body["quota_type"] = exc.quota_type
        return JSONResponse(
            status_code=exc.status_code,
            headers=headers or None,
            content=body,
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        headers = (
            {"WWW-Authenticate": "Bearer"}
            if exc.status_code == status.HTTP_401_UNAUTHORIZED
            else None
        )
        return JSONResponse(
            status_code=exc.status_code,
            headers=headers,
            content={
                "status": "error",
                "message": (
                    exc.detail if isinstance(exc.detail, str) else "Request failed"
                ),
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        sanitized_errors = [
            {
                "loc": [str(part) for part in err.get("loc", ())],
                "msg": err.get("msg", "Invalid value"),
                "type": err.get("type", "value_error"),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={
                "status": "error",
                "message": "Validation error",
                "errors": sanitized_errors,
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "status": "error",
                "message": "Internal server error",
            },
        )
