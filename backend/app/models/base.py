from datetime import datetime, timezone

from sqlalchemy import DateTime
from sqlalchemy.orm import Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def ensure_utc(dt: datetime) -> datetime:
    """A `DateTime(timezone=True)` column round-trips as timezone-aware on Postgres but naive on
    SQLite (verified: SQLite has no native datetime type). Every such column here is always written
    via `utcnow()`, so a naive value read back is always already UTC -- this makes it comparable to a
    fresh `utcnow()` on both backends without changing the instant it represents."""
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
