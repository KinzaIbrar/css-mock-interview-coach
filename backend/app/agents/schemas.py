"""Shapes the LLM must return. Kept deliberately plain (no defaults/constraints) so they convert cleanly to
Gemini's response schema; range and content checks happen in the agents, which reject out-of-range output
instead of silently 'fixing' it."""

from pydantic import BaseModel


class EvaluationLLMOutput(BaseModel):
    """The `css_subject_v1` rubric's response shape (data/domains/css/rubric.json). Field names must match
    that rubric's dimension ids exactly - a mismatch is caught by
    tests/test_rubric.py::test_schema_fields_match_rubric_dimensions, not silently."""

    constitutional_understanding: float
    analytical_depth: float
    subject_expertise: float
    policy_awareness: float
    strengths: list[str]
    weaknesses: list[str]
    missing_info: list[str]
    follow_up_question: str  # empty string when no follow-up is needed


class VivaEvaluationLLMOutput(BaseModel):
    """The `css_viva_v1` rubric's response shape (data/domains/css/rubric.json), used for board-panel
    viva questions (viva_personal / viva_situational categories). See EvaluationLLMOutput's note."""

    clarity: float
    honesty_consistency: float
    reasoning: float
    awareness: float
    strengths: list[str]
    weaknesses: list[str]
    missing_info: list[str]
    follow_up_question: str


class FeedbackLLMOutput(BaseModel):
    summary: str
    improvements: list[str]
    revision_topics: list[str]
