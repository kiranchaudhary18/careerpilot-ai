"""Authentication API endpoints."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user, get_token_payload
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import MessageResponse, RegisterRequest, TokenResponse
from app.schemas.user import UserResponse
from app.services.auth_service import (
    authenticate_user,
    issue_token_for_user,
    register_user,
    revoke_token,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
)
def register(
    payload: RegisterRequest,
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Validate input, enforce password strength, hash with Argon2, and create user."""
    return register_user(db, payload)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate and obtain a JWT access token",
)
def login(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: Annotated[Session, Depends(get_db)],
) -> TokenResponse:
    """OAuth2 password flow login using email as the username field."""
    user = authenticate_user(db, form_data.username, form_data.password)
    return issue_token_for_user(user)


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get the currently authenticated user",
)
def read_auth_me(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Return the authenticated user's profile derived from the bearer JWT."""
    return current_user


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Revoke the current JWT access token",
)
def logout(
    payload: Annotated[dict[str, Any], Depends(get_token_payload)],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> MessageResponse:
    """Invalidate the current JWT server-side by storing its JTI in revoked_tokens.

    Note: Pure stateless JWTs cannot be revoked server-side by clearing client
    storage alone. Persisting revoked token JTIs ensures subsequent requests
    carrying this token are immediately rejected with 401 Unauthorized.
    """
    revoke_token(
        db=db,
        jti=str(payload["jti"]),
        user_id=current_user.id,
        exp_timestamp=int(payload["exp"]),
    )
    return MessageResponse(
        status="success",
        message="Successfully logged out and revoked access token",
    )
