"""DEVELOPMENT-ONLY answer evaluator.

This is NOT an AI evaluation. It is a crude, deterministic heuristic (keyword coverage, answer length,
sentence/connector counts) used so the rest of the platform can be built and tested before the Gemini
integration exists, and as the labelled fallback when Gemini is unavailable. It cannot judge factual
correctness.

Which score each rubric dimension gets is itself data-driven (specs/agent.md §5): each dimension in
data/domains/css/rubric.json names a `heuristic_signal`, one of the keys in SIGNALS below. Adding a new
rubric or dimension needs no change here, as long as it names an existing signal (or a new one is added).
An unknown signal name falls back to the lowest-ceiling generic signal rather than raising - a bad rubric
value must never crash an interview, and this is still clearly labelled dev_heuristic either way.
"""

import re
from dataclasses import dataclass

from app.agents.rubric import Rubric
from app.models.question import Question

SOURCE = "dev_heuristic"

CONNECTORS = (
    "because", "therefore", "however", "hence", "thus", "moreover", "consequently",
    "as a result", "for example", "for instance", "whereas", "due to", "in contrast",
)
RECENCY_WORDS = ("currently", "recently", "2024", "2023", "2022", "recent")


def _clamp(x: float) -> float:
    return round(max(0.0, min(10.0, x)), 1)


@dataclass
class _Signals:
    coverage: float  # fraction of the question's keywords mentioned, 0-1
    connectors: int  # count of reasoning/linking words used
    length_factor: float  # answer length relative to a "well-developed" ~80 words, capped at 1
    avg_sentence_len: float  # average words per sentence
    recency: bool  # mentions a recent-sounding word


SIGNALS = {
    # constitutional_understanding (css_subject_v1): keyword coverage, with a small bonus for a
    # developed answer.
    "coverage_with_length_bonus": lambda s: _clamp(s.coverage * 12 + (1 if s.length_factor >= 0.25 else 0)),
    # analytical_depth (css_subject_v1) / reasoning (css_viva_v1): reasoning/linking words plus some
    # credit for coverage (an argument usually touches the expected points too).
    "reasoning_connectors": lambda s: _clamp(1 + s.connectors * 2 + s.coverage * 3),
    # subject_expertise (css_subject_v1): coverage scaled by how developed the answer is.
    "coverage_depth": lambda s: _clamp(s.coverage * 10 * (0.5 + 0.5 * s.length_factor)),
    # policy_awareness (css_subject_v1) / awareness (css_viva_v1): a crude recency-word check.
    "recency_mentions": lambda s: _clamp(5 + (2 if s.recency else 0)),
    # clarity (css_viva_v1): a developed answer, in reasonably sized sentences (not one long run-on,
    # not a string of fragments).
    "length_quality": lambda s: _clamp(3 + s.length_factor * 5 + (1 if 8 <= s.avg_sentence_len <= 30 else 0)),
    # honesty_consistency (css_viva_v1) and any unrecognised signal name: no keyword signal applies, so
    # this just rewards a developed answer - a neutral, clearly-labelled-as-crude baseline.
    "baseline_length": lambda s: _clamp(3 + s.length_factor * 4),
}


def evaluate(question: Question, answer_text: str, rubric: Rubric) -> dict:
    text = answer_text.strip()
    lower = text.lower()
    words = re.findall(r"[a-z0-9']+", lower)
    n = len(words)
    keywords = [k for k in (question.keywords or []) if k]
    matched = [k for k in keywords if k.lower() in lower]
    missing = [k for k in keywords if k.lower() not in lower]
    coverage = len(matched) / len(keywords) if keywords else 0.0

    if n < 5:
        return {
            **{d.id: 0.0 for d in rubric.dimensions},
            "overall": 0.0,
            "strengths": [],
            "weaknesses": ["No substantive answer was given."],
            "missing_info": [f"Key point not mentioned: {k}" for k in missing[:6]],
            "source": SOURCE,
            "is_ai_generated": False,
        }

    length_factor = min(1.0, n / 80)
    sentences = [s for s in re.split(r"[.!?]+\s*", text) if s.strip()]
    connectors = sum(lower.count(c) for c in CONNECTORS)
    avg_sentence_len = n / max(1, len(sentences))
    signals = _Signals(
        coverage=coverage,
        connectors=connectors,
        length_factor=length_factor,
        avg_sentence_len=avg_sentence_len,
        recency=any(word in lower for word in RECENCY_WORDS),
    )

    scores = {d.id: SIGNALS.get(d.heuristic_signal, SIGNALS["baseline_length"])(signals) for d in rubric.dimensions}
    overall = round(sum(scores.values()) / len(scores), 1)

    strengths, weaknesses = [], []
    if keywords and coverage >= 0.6:
        strengths.append(f"Covers most expected key points ({len(matched)} of {len(keywords)} key terms).")
    if connectors >= 2:
        strengths.append("Uses linking words to connect ideas and build an argument.")
    if n >= 60:
        strengths.append("Gives a reasonably developed answer.")
    if keywords and coverage < 0.4:
        weaknesses.append("Covers few of the key points expected for this question.")
    if n < 30:
        weaknesses.append("The answer is very short; develop your points with explanation and examples.")
    if connectors == 0:
        weaknesses.append("Little explicit reasoning; explain causes, effects and links between points.")

    return {
        **scores,
        "overall": overall,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "missing_info": [f"Key point not mentioned: {k}" for k in missing[:6]],
        "source": SOURCE,
        "is_ai_generated": False,
    }
