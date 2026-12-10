from sqlalchemy import JSON, Boolean, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base
from app.models.base import TimestampMixin


class Question(Base, TimestampMixin):
    __tablename__ = "questions"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    subject: Mapped[str] = mapped_column(String(64), index=True)
    topic: Mapped[str] = mapped_column(String(128))
    difficulty: Mapped[str] = mapped_column(String(16), index=True)  # easy | medium | hard
    text: Mapped[str] = mapped_column(Text)
    reference_answer: Mapped[str] = mapped_column(Text, default="")
    keywords: Mapped[list] = mapped_column(JSON, default=list)  # dataset field: important_concepts
    is_sample: Mapped[bool] = mapped_column(Boolean, default=True)
    # Added in migration 0002 (Phase 5)
    evaluation_criteria: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")
    tags: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")
    explanation: Mapped[str] = mapped_column(Text, default="", server_default="")
    # Added in migration 0007 (Phase 2 upgrade: dataset schema v2, specs/dataset.md §3)
    domain: Mapped[str] = mapped_column(String(32), default="css", server_default="css")
    category: Mapped[str] = mapped_column(String(32), default="compulsory_subject", server_default="compulsory_subject", index=True)
    syllabus_ref: Mapped[str] = mapped_column(Text, default="", server_default="")
    follow_up_seeds: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")
    source_refs: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")
    time_sensitive: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    valid_as_of: Mapped[str | None] = mapped_column(String(10), nullable=True)
    review_status: Mapped[str] = mapped_column(String(16), default="draft", server_default="draft", index=True)
    reviewed_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    reviewed_on: Mapped[str | None] = mapped_column(String(10), nullable=True)
    generated_with_ai: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
