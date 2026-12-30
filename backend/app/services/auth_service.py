"""Authentication and user account business logic."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError, ConflictError
from app.core.security import create_access_token, hash_password, verify_password
from app.models.resume import RevokedToken
from app.models.user import User
from app.schemas.auth import RegisterRequest, TokenResponse
from app.schemas.user import UserUpdateRequest


def get_user_by_email(db: Session, email: str) -> User | None:
    """Fetch a user by normalized lowercase email address."""
    stmt = select(User).where(User.email == email.strip().lower())
    return db.execute(stmt).scalar_one_or_none()


def get_user_by_id(db: Session, user_id: str) -> User | None:
    """Fetch a user by primary key."""
    stmt = select(User).where(User.id == user_id)
    return db.execute(stmt).scalar_one_or_none()


def register_user(db: Session, payload: RegisterRequest) -> User:
    """Create a new user account with an Argon2-hashed password."""
    existing = get_user_by_email(db, str(payload.email))
    if existing is not None:
        raise ConflictError("An account with this email already exists")

    user = User(
        full_name=payload.full_name,
        email=str(payload.email).strip().lower(),
        hashed_password=hash_password(payload.password),
        is_active=True,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("An account with this email already exists") from exc
    db.refresh(user)
    return user


def authenticate_user(db: Session, email: str, password: str) -> User:
    """Verify email/password credentials and return the active user."""
    user = get_user_by_email(db, email)
    if user is None or not verify_password(password, user.hashed_password):
        raise AuthenticationError("Invalid email or password")
    if not user.is_active:
        raise AuthenticationError("Account is inactive")
    return user


def issue_token_for_user(user: User) -> TokenResponse:
    """Generate a signed JWT access token response for the given user."""
    settings = get_settings()
    token, _, _ = create_access_token(subject=user.id)
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=settings.access_token_expire_minutes * 60,
    )


def revoke_token(db: Session, jti: str, user_id: str, exp_timestamp: int) -> None:
    """Persist a token JTI to the server-side revocation blocklist."""
    existing = db.get(RevokedToken, jti)
    if existing is not None:
        return

    expires_at = datetime.fromtimestamp(exp_timestamp, tz=timezone.utc)
    record = RevokedToken(
        jti=jti,
        user_id=user_id,
        expires_at=expires_at,
    )
    db.add(record)
    db.commit()


def is_token_revoked(db: Session, jti: str) -> bool:
    """Check whether a token JTI has been revoked on the server."""
    return db.get(RevokedToken, jti) is not None


def update_user_profile(
    db: Session,
    user: User,
    payload: UserUpdateRequest,
) -> User:
    """Update allowed profile fields for an authenticated user."""
    if payload.full_name is not None:
        user.full_name = payload.full_name
    db.add(user)
    db.commit()
    db.refresh(user)
    return user
