from pydantic import BaseModel


class DomainsOut(BaseModel):
    subjects: list[str]
    difficulties: list[str]
