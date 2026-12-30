"""Authentication and user account business logic."""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets

from sqlalchemy import desc, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import (
    AuthenticationError,
    BadRequestError,
    ConflictError,
    RateLimitExceededError,
)
from app.core.security import create_access_token, hash_password, verify_password
from app.models.resume import RevokedToken
from app.models.user import PasswordResetOTP, User
from app.schemas.auth import (
    ChangePasswordRequest,
    RegisterRequest,
    ResetPasswordWithOTPRequest,
    TokenResponse,
)
from app.schemas.user import UserUpdateRequest
from app.services.email_service import send_password_reset_otp_email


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


def _hash_otp(user_id: str, otp_code: str) -> str:
    """Compute a keyed SHA-256 HMAC digest so plaintext OTPs are never stored."""
    secret = get_settings().secret_key.encode("utf-8")
    message = f"{user_id}:{otp_code}".encode("utf-8")
    return hmac.new(secret, message, hashlib.sha256).hexdigest()


def _ensure_utc(dt: datetime) -> datetime:
    """Normalize naive datetimes (e.g., SQLite tests) to timezone-aware UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def change_user_password(
    db: Session,
    user: User,
    payload: ChangePasswordRequest,
) -> None:
    """Verify the user's current password and replace it with a new Argon2 hash."""
    if not verify_password(payload.current_password, user.hashed_password):
        raise AuthenticationError("Current password is incorrect")

    user.hashed_password = hash_password(payload.new_password)
    db.add(user)
    db.commit()


def request_password_reset_otp(db: Session, email: str) -> None:
    """Generate, persist (hashed), and email a 6-digit password reset OTP.

    Always returns normally when the email is not registered so attackers cannot
    enumerate existing accounts.
    """
    settings = get_settings()
    normalized_email = email.strip().lower()
    user = get_user_by_email(db, normalized_email)
    if user is None or not user.is_active:
        return

    now = datetime.now(timezone.utc)
    cooldown = settings.password_reset_otp_cooldown_seconds
    if cooldown > 0:
        latest_stmt = (
            select(PasswordResetOTP)
            .where(PasswordResetOTP.user_id == user.id)
            .order_by(desc(PasswordResetOTP.created_at))
            .limit(1)
        )
        latest = db.execute(latest_stmt).scalar_one_or_none()
        if latest is not None:
            elapsed = (now - _ensure_utc(latest.created_at)).total_seconds()
            if elapsed < cooldown:
                wait_seconds = max(1, int(cooldown - elapsed))
                raise RateLimitExceededError(
                    f"Please wait {wait_seconds} seconds before requesting another code.",
                    retry_after_seconds=wait_seconds,
                    quota_type="otp_cooldown",
                )

    otp_code = f"{secrets.randbelow(1_000_000):06d}"
    expires_at = now + timedelta(minutes=settings.password_reset_otp_expire_minutes)

    # Invalidate any previously issued unused OTPs for this account
    db.execute(
        update(PasswordResetOTP)
        .where(
            PasswordResetOTP.user_id == user.id,
            PasswordResetOTP.is_used.is_(False),
        )
        .values(is_used=True)
    )

    record = PasswordResetOTP(
        user_id=user.id,
        email=normalized_email,
        otp_hash=_hash_otp(user.id, otp_code),
        attempts=0,
        max_attempts=settings.password_reset_otp_max_attempts,
        is_used=False,
        expires_at=expires_at,
        created_at=now,
    )
    db.add(record)
    db.flush()

    try:
        send_password_reset_otp_email(
            recipient_email=user.email,
            recipient_name=user.full_name,
            otp_code=otp_code,
            expires_minutes=settings.password_reset_otp_expire_minutes,
        )
    except Exception:
        db.rollback()
        raise

    db.commit()


def reset_password_with_otp(
    db: Session,
    payload: ResetPasswordWithOTPRequest,
) -> None:
    """Validate an emailed 6-digit OTP and replace the user's password."""
    normalized_email = str(payload.email).strip().lower()
    stmt = (
        select(PasswordResetOTP)
        .where(
            PasswordResetOTP.email == normalized_email,
            PasswordResetOTP.is_used.is_(False),
        )
        .order_by(desc(PasswordResetOTP.created_at))
        .limit(1)
    )
    record = db.execute(stmt).scalar_one_or_none()
    if record is None:
        raise BadRequestError("Invalid or expired verification code")

    now = datetime.now(timezone.utc)
    if _ensure_utc(record.expires_at) <= now:
        record.is_used = True
        db.add(record)
        db.commit()
        raise BadRequestError("Verification code has expired. Please request a new one.")

    if record.attempts >= record.max_attempts:
        record.is_used = True
        db.add(record)
        db.commit()
        raise BadRequestError(
            "Too many invalid attempts. Please request a new verification code."
        )

    expected_hash = _hash_otp(record.user_id, payload.otp.strip())
    if not hmac.compare_digest(record.otp_hash, expected_hash):
        record.attempts += 1
        if record.attempts >= record.max_attempts:
            record.is_used = True
        db.add(record)
        db.commit()
        remaining = max(0, record.max_attempts - record.attempts)
        if remaining == 0:
            raise BadRequestError(
                "Too many invalid attempts. Please request a new verification code."
            )
        raise BadRequestError(
            f"Invalid verification code. {remaining} attempt(s) remaining."
        )

    user = get_user_by_id(db, record.user_id)
    if user is None or not user.is_active:
        record.is_used = True
        db.add(record)
        db.commit()
        raise BadRequestError("Invalid or expired verification code")

    user.hashed_password = hash_password(payload.new_password)
    record.is_used = True
    db.add(user)
    db.add(record)
    db.commit()
