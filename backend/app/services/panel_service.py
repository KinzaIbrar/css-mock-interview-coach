from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agents.panel import PanelMember, load_panel
from app.models.question import Question
from app.schemas.panel import PanelMemberOverviewOut, PanelOverviewOut


def _count_for_member(db: Session, member: PanelMember) -> int:
    """How many bank questions this member would actually draw from right now (honest, not estimated)."""
    total = 0
    for o in member.owns:
        stmt = select(func.count()).select_from(Question).where(Question.category == o.category)
        if o.category == "compulsory_subject" and o.subjects:
            stmt = stmt.where(Question.subject.in_(o.subjects))
        total += db.scalar(stmt) or 0
    return total


def _overview(member: PanelMember, db: Session) -> PanelMemberOverviewOut:
    categories = [o.category for o in member.owns]
    subjects = [s for o in member.owns if o.category == "compulsory_subject" for s in (o.subjects or [])]
    return PanelMemberOverviewOut(
        id=member.id,
        name=member.name,
        role=member.role,
        title=member.title,
        categories=categories,
        subjects=subjects,
        available_questions=_count_for_member(db, member),
    )


def get_panel_overview(db: Session) -> PanelOverviewOut:
    """Setup-page preview of the board's composition -- read-only; the candidate does not pick
    categories, the panel fixes them (specs/agent.md §3)."""
    panel = load_panel()
    return PanelOverviewOut(chair=_overview(panel.chair, db), members=[_overview(m, db) for m in panel.members])
