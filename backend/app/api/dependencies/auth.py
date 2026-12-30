"""Authentication and authorization dependencies."""

from typing import Annotated, Any

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.exceptions import AuthenticationError, AuthorizationError
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import User
from app.services.auth_service import get_user_by_id, is_token_revoked

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")
oauth2_scheme_optional = OAuth2PasswordBearer(
    tokenUrl="/api/v1/auth/login",
    auto_error=False,
)


def get_token_payload(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Validate JWT signature/expiry and verify it has not been revoked."""
    payload = decode_access_token(token)
    jti = payload.get("jti")
    if not isinstance(jti, str) or is_token_revoked(db, jti):
        raise AuthenticationError("Token has been revoked")
    return payload


def get_current_user(
    payload: Annotated[dict[str, Any], Depends(get_token_payload)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Resolve the active authenticated User from a validated JWT payload."""
    user_id = payload.get("sub")
    if not isinstance(user_id, str):
        raise AuthenticationError("Invalid token subject")

    user = get_user_by_id(db, user_id)
    if user is None:
        raise AuthenticationError("User not found")
    if not user.is_active:
        raise AuthenticationError("Inactive user account")
    return user


def get_optional_current_user(
    token: Annotated[str | None, Depends(oauth2_scheme_optional)],
    db: Annotated[Session, Depends(get_db)],
) -> User | None:
    """Return authenticated User when a valid Bearer JWT is present, else None."""
    if not token:
        return None
    try:
        payload = decode_access_token(token)
        jti = payload.get("jti")
        if not isinstance(jti, str) or is_token_revoked(db, jti):
            return None
        user_id = payload.get("sub")
        if not isinstance(user_id, str):
            return None
        user = get_user_by_id(db, user_id)
        if user is None or not user.is_active:
            return None
        return user
    except Exception:
        return None


def require_admin_user(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Require an authenticated user with administrative privileges."""
    if not current_user.is_admin:
        raise AuthorizationError("Administrator privileges required")
    return current_user
