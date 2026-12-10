from fastapi import APIRouter, Depends

from app.core.deps import get_current_user
from app.models.user import User
from app.schemas.domains import DomainsOut
from app.services import domain_service

router = APIRouter(tags=["domains"])


@router.get("/domains", response_model=DomainsOut)
def domains(_: User = Depends(get_current_user)):
    return domain_service.list_domains()
