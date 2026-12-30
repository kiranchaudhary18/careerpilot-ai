"""Authentication Pydantic schemas."""

import re

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

PASSWORD_REGEX_UPPER = re.compile(r"[A-Z]")
PASSWORD_REGEX_LOWER = re.compile(r"[a-z]")
PASSWORD_REGEX_DIGIT = re.compile(r"\d")
PASSWORD_REGEX_SPECIAL = re.compile(r"[^A-Za-z0-9]")


class RegisterRequest(BaseModel):
    """Payload for creating a new user account."""

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("full_name")
    @classmethod
    def strip_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters long")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        if not PASSWORD_REGEX_UPPER.search(value):
            raise ValueError("Password must include at least one uppercase letter")
        if not PASSWORD_REGEX_LOWER.search(value):
            raise ValueError("Password must include at least one lowercase letter")
        if not PASSWORD_REGEX_DIGIT.search(value):
            raise ValueError("Password must include at least one number")
        if not PASSWORD_REGEX_SPECIAL.search(value):
            raise ValueError("Password must include at least one special character")
        return value

    @model_validator(mode="after")
    def verify_passwords_match(self) -> "RegisterRequest":
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match")
        return self


class TokenResponse(BaseModel):
    """OAuth2-compatible JWT token response."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(
        ...,
        description="Access token lifetime in seconds.",
    )


class MessageResponse(BaseModel):
    """Standard status message response."""

    status: str = "success"
    message: str


def _check_password_strength(value: str) -> str:
    if not PASSWORD_REGEX_UPPER.search(value):
        raise ValueError("Password must include at least one uppercase letter")
    if not PASSWORD_REGEX_LOWER.search(value):
        raise ValueError("Password must include at least one lowercase letter")
    if not PASSWORD_REGEX_DIGIT.search(value):
        raise ValueError("Password must include at least one number")
    if not PASSWORD_REGEX_SPECIAL.search(value):
        raise ValueError("Password must include at least one special character")
    return value


class ChangePasswordRequest(BaseModel):
    """Payload for changing password when the user knows their current password."""

    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_new_password_strength(cls, value: str) -> str:
        return _check_password_strength(value)

    @model_validator(mode="after")
    def verify_passwords(self) -> "ChangePasswordRequest":
        if self.new_password != self.confirm_password:
            raise ValueError("Passwords do not match")
        if self.new_password == self.current_password:
            raise ValueError("New password must be different from your current password")
        return self


class ForgotPasswordRequest(BaseModel):
    """Payload for requesting a 6-digit email OTP to reset a forgotten password."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class ResetPasswordWithOTPRequest(BaseModel):
    """Payload for resetting a password using a 6-digit emailed OTP."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    otp: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")
    new_password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("new_password")
    @classmethod
    def validate_new_password_strength(cls, value: str) -> str:
        return _check_password_strength(value)

    @model_validator(mode="after")
    def verify_passwords_match(self) -> "ResetPasswordWithOTPRequest":
        if self.new_password != self.confirm_password:
            raise ValueError("Passwords do not match")
        return self
