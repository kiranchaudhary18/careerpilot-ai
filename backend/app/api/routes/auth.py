"""Authentication API endpoints."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user, get_token_payload
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    MessageResponse,
    RegisterRequest,
    ResetPasswordWithOTPRequest,
    TokenResponse,
)
from app.schemas.user import UserResponse
from app.services.auth_service import (
    authenticate_user,
    change_user_password,
    issue_token_for_user,
    register_user,
    request_password_reset_otp,
    reset_password_with_otp,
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


@router.post(
    "/change-password",
    response_model=MessageResponse,
    summary="Change password using the current password",
)
def change_password(
    payload: ChangePasswordRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> MessageResponse:
    """Verify the authenticated user's current password and save a new password."""
    change_user_password(db, current_user, payload)
    return MessageResponse(
        status="success",
        message="Password updated successfully",
    )


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    summary="Send a 6-digit password reset OTP to email",
)
def forgot_password(
    payload: ForgotPasswordRequest,
    db: Annotated[Session, Depends(get_db)],
) -> MessageResponse:
    """Generate and email a single-use 6-digit OTP when the account exists."""
    request_password_reset_otp(db, str(payload.email))
    return MessageResponse(
        status="success",
        message="If an account exists with this email, a 6-digit verification code has been sent.",
    )


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    summary="Reset password using an emailed 6-digit OTP",
)
def reset_password(
    payload: ResetPasswordWithOTPRequest,
    db: Annotated[Session, Depends(get_db)],
) -> MessageResponse:
    """Verify the 6-digit OTP and activate the user's new password."""
    reset_password_with_otp(db, payload)
    return MessageResponse(
        status="success",
        message="Your password has been reset successfully. You can now sign in.",
    )
