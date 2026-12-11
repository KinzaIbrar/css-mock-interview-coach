from pydantic import BaseModel, ConfigDict

from app.core.constants import SAMPLE_DATA_NOTICE


class QuestionOut(BaseModel):
    """Question-bank view (includes the expected/reference answer).

    `keywords` holds the dataset's `important_concepts`; `reference_answer` is the dataset's `expected_answer`.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int
    subject: str
    topic: str
    difficulty: str
    text: str
    reference_answer: str
    keywords: list[str]
    evaluation_criteria: list[str] = []
    tags: list[str] = []
    explanation: str = ""
    is_sample: bool
    review_status: str = "draft"
    score: float | None = None  # relevance score; only set for keyword searches


class BoardMemberPublic(BaseModel):
    """Board panel mode only (specs/agent.md §3): who is asking this question."""

    id: str
    name: str
    role: str
    title: str


class QuestionPublic(BaseModel):
    """Interview view: never includes the reference answer, keywords or criteria."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    subject: str
    topic: str
    difficulty: str
    text: str
    category: str = "compulsory_subject"
    # Board panel mode only; None for subject_practice and set manually after model_validate(...)
    # (these aren't Question attributes, so from_attributes can't fill them).
    board_member: BoardMemberPublic | None = None
    speaker_transition: str | None = None


class QuestionList(BaseModel):
    items: list[QuestionOut]
    total: int
    limit: int
    offset: int
    notice: str = SAMPLE_DATA_NOTICE


class TopicMeta(BaseModel):
    topic: str
    count: int


class SubjectMeta(BaseModel):
    subject: str
    count: int
    difficulties: dict[str, int]
    review_statuses: dict[str, int] = {}
    topics: list[TopicMeta]


class QuestionMeta(BaseModel):
    """What the question bank contains: used to populate filters."""

    total: int
    subjects: list[SubjectMeta]
    tags: list[str]
    notice: str = SAMPLE_DATA_NOTICE
