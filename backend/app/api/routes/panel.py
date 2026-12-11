from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.panel import PanelOverviewOut
from app.services import panel_service

router = APIRouter(prefix="/panel", tags=["panel"])


@router.get("", response_model=PanelOverviewOut)
def panel_overview(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return panel_service.get_panel_overview(db)
