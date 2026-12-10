from sqlalchemy import JSON, Boolean, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base
from app.models.base import TimestampMixin


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)  # stored lower-case
    full_name: Mapped[str] = mapped_column(String(100))
    hashed_password: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    preferences: Mapped[dict] = mapped_column(JSON, default=dict)
    # Migration 0006: bumped on logout/change-password/reset-password to revoke every previously
    # issued token for this user (checked in app.core.deps.get_current_user).
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # {"camera": {"granted": bool, "updated_at": iso|null}, "microphone": {...}, "research": {...}}.
    # Storage only -- does not yet gate camera/mic capture (see app/services/observation_service.py).
    consent: Mapped[dict] = mapped_column(JSON, default=dict)

    interviews = relationship("Interview", back_populates="user", cascade="all, delete-orphan")
    progress = relationship("Progress", back_populates="user", cascade="all, delete-orphan")
