"""Answer Evaluation Agent.

Uses the LLM to score an answer on the dimensions of whichever rubric applies to the question's category
(app.agents.rubric; specs/agent.md §5). If no provider is configured, or the call fails or returns invalid
output, it falls back to the clearly labelled development heuristic - it never invents an AI result.
`overall` is always computed here from the validated per-dimension scores, not taken from the model.
"""

import logging
from dataclasses import dataclass, field

from app.agents import runtime
from app.agents.errors import LLMError, LLMInvalidOutput
from app.agents.rubric import Rubric, rubric_for_category
from app.agents.schemas import EvaluationLLMOutput, VivaEvaluationLLMOutput
from app.models.question import Question
from app.prompts import evaluation as prompt
from app.prompts.common import mask_pii
from app.rag.vector import evidence as rag_evidence
from app.services import dev_evaluator

logger = logging.getLogger("app.agents")
MAX_ITEMS = 6
MAX_ITEM_CHARS = 300
# Each rubric in data/domains/css/rubric.json that is actually sent to Gemini needs a concrete pydantic
# response schema here (dynamic per-rubric schema generation would lose per-field structured-output
# enforcement) - field names must match that rubric's dimension ids exactly, which
# tests/test_rubric.py guards.
SCHEMA_BY_RUBRIC: dict[str, type] = {
    "css_subject_v1": EvaluationLLMOutput,
    "css_viva_v1": VivaEvaluationLLMOutput,
}


@dataclass
class EvaluationOutcome:
    scores: dict[str, float]
    overall: float
    strengths: list[str]
    weaknesses: list[str]
    missing_info: list[str]
    follow_up_question: str
    source: str  # "gemini" | "dev_heuristic"
    is_ai_generated: bool
    model: str | None
    fallback_reason: str | None = None
    # True when something that looked like a CNIC, phone number or email was masked before this
    # evaluation's prompt was sent to the LLM (safety.md §4). Response-only: never persisted (like
    # fallback_reason), and never affects the stored answer text.
    pii_masked: bool = False
    extra: dict = field(default_factory=dict)
    # Internal only (see app.rag.vector.evidence.EvidenceItem) -- never persisted, never serialized into
    # an API response. [] whenever RAG is disabled, unavailable, or found nothing for this question.
    citations: list = field(default_factory=list)

    def columns(self) -> dict:
        """Column values for the Evaluation row."""
        return {
            "scores": self.scores,
            "overall": self.overall,
            "strengths": self.strengths,
            "weaknesses": self.weaknesses,
            "missing_info": self.missing_info,
            "source": self.source,
            "is_ai_generated": self.is_ai_generated,
            "model": self.model,
        }


def _clean_list(items: list[str]) -> list[str]:
    out = [s.strip()[:MAX_ITEM_CHARS] for s in items if isinstance(s, str) and s.strip()]
    return out[:MAX_ITEMS]


def _from_llm(out, model: str, citations: list, rubric: Rubric, pii_masked: bool = False) -> EvaluationOutcome:
    scores = {c: getattr(out, c) for c in rubric.dimension_ids}
    for name, value in scores.items():
        if not 0 <= value <= 10:
            raise LLMInvalidOutput(f"score for {name} is outside 0-10", "invalid_score")
    scores = {c: round(float(v), 1) for c, v in scores.items()}
    return EvaluationOutcome(
        scores=scores,
        overall=round(sum(scores.values()) / len(scores), 1),
        strengths=_clean_list(out.strengths),
        weaknesses=_clean_list(out.weaknesses),
        missing_info=_clean_list(out.missing_info),
        follow_up_question=(out.follow_up_question or "").strip()[:400],
        source="gemini",
        is_ai_generated=True,
        model=model,
        citations=citations,
        pii_masked=pii_masked,
    )


class EvaluationAgent:
    def evaluate(
        self,
        question: Question,
        answer_text: str,
        *,
        follow_up: tuple[str, str] | None = None,
        context: list[dict] | None = None,
        follow_up_allowed: bool = False,
        introduction: str | None = None,
        reply_only: bool = False,
    ) -> EvaluationOutcome:
        """Evaluate an answer; with `reply_only` evaluate just the follow-up reply (the original answer is context)."""
        # Resolved once, outside the fallback try/except below: a bad rubric mapping is a configuration
        # bug (every dataset category is covered by exactly one rubric - tests/test_rubric.py guards
        # this), not a transient AI failure, so it should fail loudly rather than be swallowed as a
        # labelled fallback.
        rubric = rubric_for_category(question.category)
        provider = runtime.get_provider()
        if follow_up and reply_only:
            combined = follow_up[1]  # the heuristic fallback scores the reply itself
        else:
            combined = answer_text if not follow_up else f"{answer_text}\n\n[Follow-up reply] {follow_up[1]}"
        if provider is None:
            return self._fallback(question, combined, rubric, "not_configured")
        try:
            # Evidence lookup is feature-flagged and self-contained: when RAG_EVIDENCE_ENABLED is False
            # (the default) this returns [] immediately without loading FAISS/the embedding model.
            citations = rag_evidence.get_evidence(question.text)
            # Mask obvious PII on the COPY that reaches the LLM only (safety.md §4) -- `answer_text`/
            # `follow_up` themselves stay untouched for `combined`/the dev-heuristic fallback above, and
            # the stored Answer row is built from the request's original text, never from these copies.
            masked_answer, answer_masked = mask_pii(answer_text)
            masked_introduction, introduction_masked = mask_pii(introduction) if introduction else (introduction, False)
            masked_follow_up = follow_up
            follow_up_masked = False
            if follow_up:
                fq, fa = follow_up
                masked_fa, follow_up_masked = mask_pii(fa)
                masked_follow_up = (fq, masked_fa)
            pii_masked = answer_masked or introduction_masked or follow_up_masked
            out = provider.generate_json(
                system=prompt.build_system(rubric),
                prompt=prompt.build_prompt(
                    subject=question.subject,
                    topic=question.topic,
                    difficulty=question.difficulty,
                    question=question.text,
                    reference_answer=question.reference_answer,
                    concepts=list(question.keywords or []),
                    criteria=list(question.evaluation_criteria or []),
                    answer_text=masked_answer,
                    follow_up=masked_follow_up,
                    context=context or [],
                    follow_up_allowed=follow_up_allowed,
                    introduction=masked_introduction,
                    reply_only=reply_only,
                    evidence_block=rag_evidence.format_for_prompt(citations),
                ),
                schema=SCHEMA_BY_RUBRIC[rubric.id],
            )
            return _from_llm(out, provider.model, citations, rubric, pii_masked)
        except LLMError as exc:
            logger.warning("Evaluation fell back to dev heuristic: %s", exc.code)
            return self._fallback(question, combined, rubric, exc.code)
        except Exception as exc:  # noqa: BLE001 - an AI-layer bug must never block the interview
            logger.warning("Evaluation fell back to dev heuristic: unexpected %s", type(exc).__name__)
            return self._fallback(question, combined, rubric, "unexpected_error")

    @staticmethod
    def _fallback(question: Question, text: str, rubric: Rubric, reason: str) -> EvaluationOutcome:
        d = dev_evaluator.evaluate(question, text, rubric)
        return EvaluationOutcome(
            scores={c: d[c] for c in rubric.dimension_ids},
            overall=d["overall"],
            strengths=d["strengths"],
            weaknesses=d["weaknesses"],
            missing_info=d["missing_info"],
            follow_up_question="",
            source=d["source"],
            is_ai_generated=False,
            model=None,
            fallback_reason=reason,
        )
