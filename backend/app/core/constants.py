SUBJECTS = [
    "Pakistan Affairs",
    "Current Affairs",
    "Islamic Studies",
    "General Knowledge",
    "English",
    "International Relations",
    "Governance and Constitutional Studies",
]

QUESTION_DIFFICULTIES = ["easy", "medium", "hard"]
INTERVIEW_DIFFICULTIES = QUESTION_DIFFICULTIES + ["mixed"]
INTERVIEW_MODES = ["mock", "practice"]

# Dataset schema v2 (specs/dataset.md §3)
DOMAINS = ["css"]
CATEGORIES = ["viva_personal", "viva_situational", "compulsory_subject", "governance", "ir", "optional_subject"]
SUBJECT_RESTRICTED_CATEGORIES = ["compulsory_subject", "governance", "ir"]  # subject must be in SUBJECTS
SYLLABUS_REF_REQUIRED_CATEGORIES = ["compulsory_subject", "governance", "ir", "optional_subject"]
REVIEW_STATUSES = ["draft", "reviewed", "verified"]
REVIEWED_OR_VERIFIED = frozenset({"reviewed", "verified"})
TIME_SENSITIVE_EXPIRY_DAYS = 183  # ~6 months; a time_sensitive question past this drops back to draft

CRITERIA = ["constitutional_understanding", "analytical_depth", "subject_expertise", "policy_awareness"]

DEV_EVAL_NOTICE = (
    "DEVELOPMENT MODE: this evaluation is produced by a simple keyword/length heuristic, "
    "NOT by an AI model. Scores are indicative only."
)
AI_EVAL_NOTICE = (
    "AI-generated evaluation by {model}. AI can make mistakes: scores are indicative, and the reference "
    "answers used for comparison are unverified study aids."
)
MIXED_EVAL_NOTICE = (
    "Mixed evaluation: some answers were evaluated by {model}; the others fell back to the development "
    "keyword heuristic (NOT AI) because Gemini was unavailable. See the per-question source."
)
SAMPLE_DATA_NOTICE = (
    "Sample question bank: questions and reference answers are unverified study aids, "
    "not official CSS material."
)
PRACTICE_DRAFTS_NOTICE = (
    "This session includes unverified sample questions (practice drafts) that have not been reviewed "
    "yet. Reference answers are study aids, not official CSS material."
)
