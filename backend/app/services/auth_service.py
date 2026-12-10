from datetime import timedelta
from functools import cache

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import throttle
from app.core.config import settings
from app.core.security import (
    create_access_token,
    generate_reset_token,
    hash_password,
    hash_reset_token,
    verify_password,
)
from app.models.base import ensure_utc, utcnow
from app.models.password_reset_token import PasswordResetToken
from app.models.user import User
from app.schemas.auth import ConsentFlag, ConsentOut, ConsentUpdateRequest, RegisterRequest, UpdateMeRequest
from app.services.password_reset_sender import get_password_reset_sender

INVALID_CREDENTIALS = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Incorrect email or password",
    headers={"WWW-Authenticate": "Bearer"},
)
CONSENT_KEYS = ("camera", "microphone", "research")


@cache
def _dummy_hash() -> str:
    # Used so that login for unknown emails costs the same as a real check.
    return hash_password("not-a-real-password")


def register_user(db: Session, req: RegisterRequest) -> User:
    email = req.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")
    user = User(email=email, full_name=req.full_name, hashed_password=hash_password(req.password), preferences={})
    db.add(user)
    try:
        db.commit()
    except IntegrityError:  # concurrent duplicate registration
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")
    db.refresh(user)
    return user


def authenticate_user(db: Session, email: str, password: str, *, client_ip: str) -> User:
    email = email.lower()
    locked_for = max(throttle.seconds_locked("email", email), throttle.seconds_locked("ip", client_ip))
    if locked_for > 0:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many failed login attempts. Try again later.",
            headers={"Retry-After": str(int(locked_for) + 1)},
        )
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(password, user.hashed_password) or not user.is_active:
        if user is None:
            verify_password(password, _dummy_hash())  # costs the same as a real check
        throttle.record_failure("email", email)
        throttle.record_failure("ip", client_ip)
        raise INVALID_CREDENTIALS
    throttle.record_success("email", email)
    throttle.record_success("ip", client_ip)
    return user


def update_profile(db: Session, user: User, req: UpdateMeRequest) -> User:
    if req.full_name is not None:
        user.full_name = req.full_name
    if req.preferences is not None:
        user.preferences = {**user.preferences, **req.preferences}
    db.commit()
    db.refresh(user)
    return user


def change_password(db: Session, user: User, current_password: str, new_password: str) -> str:
    """Verifies the current password, bumps token_version (revokes every other issued token), and
    returns a fresh access token for the session that just made this request."""
    if not verify_password(current_password, user.hashed_password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Current password is incorrect")
    user.hashed_password = hash_password(new_password)
    user.token_version += 1
    db.commit()
    db.refresh(user)
    return create_access_token(user.id, user.token_version)


def request_password_reset(db: Session, email: str) -> str | None:
    """Always succeeds (never reveals whether the email exists). Returns the raw token only in
    development mode (for ForgotPasswordResponse.dev_reset_token); None otherwise, including when the
    email doesn't match any account."""
    user = db.scalar(select(User).where(User.email == email.lower()))
    if user is None:
        return None
    raw_token = generate_reset_token()
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hash_reset_token(raw_token),
            expires_at=utcnow() + timedelta(minutes=settings.password_reset_token_expire_minutes),
        )
    )
    db.commit()
    get_password_reset_sender(settings.app_env).send(user.email, raw_token)
    return raw_token if settings.app_env == "development" else None


def reset_password(db: Session, raw_token: str, new_password: str) -> None:
    invalid = HTTPException(status.HTTP_400_BAD_REQUEST, "This reset link is invalid or has expired")
    record = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_reset_token(raw_token)))
    if record is None or record.used_at is not None or ensure_utc(record.expires_at) < utcnow():
        raise invalid
    user = db.get(User, record.user_id)
    if user is None:
        raise invalid
    user.hashed_password = hash_password(new_password)
    user.token_version += 1
    record.used_at = utcnow()
    db.commit()


def logout(db: Session, user: User) -> None:
    """Revokes every token the user currently holds (see the Part-1b plan for the trade-off: this logs
    out every session, not just the current one -- there is no per-device denylist)."""
    user.token_version += 1
    db.commit()


def delete_account(db: Session, user: User, password: str) -> None:
    if not verify_password(password, user.hashed_password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Password is incorrect")
    db.delete(user)
    db.commit()


def get_consent(user: User) -> ConsentOut:
    data = {k: user.consent.get(k) or {} for k in CONSENT_KEYS}
    return ConsentOut(**{k: ConsentFlag(**v) for k, v in data.items()})


def update_consent(db: Session, user: User, req: ConsentUpdateRequest) -> ConsentOut:
    consent = dict(user.consent)
    now = utcnow().isoformat()
    for key in CONSENT_KEYS:
        value = getattr(req, key)
        if value is not None:
            consent[key] = {"granted": value, "updated_at": now}
    user.consent = consent
    db.commit()
    db.refresh(user)
    return get_consent(user)
