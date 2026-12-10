from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.passwords import is_too_common

MIN_PASSWORD_LENGTH = 10


def validate_new_password(v: str) -> str:
    """Shared by every place a password is being SET (register, change-password, reset-password) --
    never by login, which must keep accepting shorter/weaker passwords created before this policy."""
    if len(v) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters")
    if len(v.encode("utf-8")) > 72:
        raise ValueError("Password must be at most 72 bytes")
    if is_too_common(v):
        raise ValueError("That password is one of the most common leaked passwords; choose another")
    return v


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    full_name: str = Field(min_length=1, max_length=100)

    @field_validator("password")
    @classmethod
    def _password_strength(cls, v: str) -> str:
        return validate_new_password(v)

    @field_validator("full_name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Name must not be blank")
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    created_at: datetime
    preferences: dict


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class UpdateMeRequest(BaseModel):
    """Partial update: omitted fields are left unchanged; `preferences` is shallow-merged, not replaced."""

    full_name: str | None = Field(default=None, min_length=1, max_length=100)
    preferences: dict | None = Field(default=None)

    @field_validator("full_name")
    @classmethod
    def strip_name(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.strip()
        if not v:
            raise ValueError("Name must not be blank")
        return v

    @field_validator("preferences")
    @classmethod
    def cap_preferences_size(cls, v: dict | None) -> dict | None:
        if v is not None and len(v) > 50:
            raise ValueError("Too many preference keys")
        return v


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: str

    @field_validator("new_password")
    @classmethod
    def _password_strength(cls, v: str) -> str:
        return validate_new_password(v)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ForgotPasswordResponse(BaseModel):
    message: str = "If an account exists for that email, a reset link has been sent."
    # DEV ONLY (settings.app_env == "development"): no email service exists yet, so the raw link is
    # returned directly here (and logged) purely for local testing. Never set in production.
    dev_reset_token: str | None = None


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=1, max_length=200)
    new_password: str

    @field_validator("new_password")
    @classmethod
    def _password_strength(cls, v: str) -> str:
        return validate_new_password(v)


class DeleteAccountRequest(BaseModel):
    password: str = Field(min_length=1, max_length=200)


class ConsentFlag(BaseModel):
    granted: bool = False
    updated_at: datetime | None = None


class ConsentOut(BaseModel):
    camera: ConsentFlag
    microphone: ConsentFlag
    research: ConsentFlag


class ConsentUpdateRequest(BaseModel):
    """Partial update: omitted flags are left unchanged."""

    camera: bool | None = None
    microphone: bool | None = None
    research: bool | None = None
