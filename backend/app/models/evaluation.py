from sqlalchemy import JSON, Boolean, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base
from app.models.base import TimestampMixin


class Evaluation(Base, TimestampMixin):
    __tablename__ = "evaluations"

    id: Mapped[int] = mapped_column(primary_key=True)
    answer_id: Mapped[int] = mapped_column(ForeignKey("answers.id", ondelete="CASCADE"), unique=True)
    # Rubric-as-data (migration 0008, specs/agent.md §5): {dimension_id: score}, 0-10 each. Which
    # dimension ids appear depends on the question's category -> rubric (app.agents.rubric); today that
    # is always the 4 css_subject_v1 ids. Nullable because rows written before migration 0005 were
    # scored under the old 6-criteria rubric and have no value here - see `legacy_scores`. Every
    # evaluation created by this codebase from now on sets it.
    scores: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    # Migration 0005: archived old 6-criteria scores for rows evaluated before the new
    # dimensions existed (relevance, subject_knowledge, accuracy, reasoning, structure, clarity).
    # NULL for every evaluation created under a rubric-as-data (or the earlier fixed-column) scheme.
    legacy_scores: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    overall: Mapped[float] = mapped_column(Float)  # 0-10 (average of the rubric's dimensions)
    strengths: Mapped[list] = mapped_column(JSON, default=list)
    weaknesses: Mapped[list] = mapped_column(JSON, default=list)
    missing_info: Mapped[list] = mapped_column(JSON, default=list)
    source: Mapped[str] = mapped_column(String(32), default="dev_heuristic")
    is_ai_generated: Mapped[bool] = mapped_column(Boolean, default=False)
    model: Mapped[str | None] = mapped_column(String(64), nullable=True)  # LLM id when AI-generated

    answer = relationship("Answer", back_populates="evaluation")
