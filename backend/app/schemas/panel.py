from pydantic import BaseModel

from app.core.constants import PRACTICE_DRAFTS_NOTICE


class PanelMemberOverviewOut(BaseModel):
    """Read-only preview for the setup page: who is on the board and what each person draws from."""

    id: str
    name: str
    role: str
    title: str
    categories: list[str]  # categories owned in full
    subjects: list[str] = []  # compulsory_subject subjects owned, if any
    available_questions: int  # count of bank questions this member would actually draw from


class PanelOverviewOut(BaseModel):
    chair: PanelMemberOverviewOut
    members: list[PanelMemberOverviewOut]
    notice: str = PRACTICE_DRAFTS_NOTICE
