from app.core.constants import QUESTION_DIFFICULTIES, SUBJECTS
from app.schemas.domains import DomainsOut


def list_domains() -> DomainsOut:
    return DomainsOut(subjects=list(SUBJECTS), difficulties=list(QUESTION_DIFFICULTIES))
