from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.interview import (
    AbandonAck,
    AnswerAck,
    AnswerRequest,
    FollowUpAck,
    IntroductionAck,
    IntroductionRequest,
    InterviewDetail,
    InterviewOut,
    InterviewRef,
    NextResponse,
    StartInterviewRequest,
    StartInterviewResponse,
)
from app.schemas.observations import ObservationsIn, ObservationsSaved
from app.schemas.report import ReportOut
from app.services import interview_service, observation_service

router = APIRouter(prefix="/interviews", tags=["interviews"])


@router.post("/start", response_model=StartInterviewResponse, status_code=status.HTTP_201_CREATED)
def start(req: StartInterviewRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return interview_service.start_interview(db, user, req)


@router.post("/introduction", response_model=IntroductionAck)
def introduction(req: IntroductionRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Answer 'Tell me about yourself' (only for interviews started with `with_introduction`). Context only; not scored."""
    return interview_service.submit_introduction(db, user, req)


@router.post("/observations", response_model=ObservationsSaved)
def observations(req: ObservationsIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Browser-computed aggregate camera/voice numbers (never video, frames or landmarks)."""
    return observation_service.save(db, user, req)


@router.post("/answer", response_model=AnswerAck)
def answer(req: AnswerRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return interview_service.submit_answer(db, user, req)


@router.post("/follow-up", response_model=FollowUpAck)
def follow_up(req: AnswerRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Reply to a follow-up question returned by /answer (`follow_up_question`)."""
    return interview_service.submit_follow_up(db, user, req)


@router.post("/next", response_model=NextResponse)
def next_question(req: InterviewRef, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return interview_service.next_question(db, user, req.interview_id)


@router.post("/complete", response_model=ReportOut)
def complete(req: InterviewRef, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return interview_service.complete_interview(db, user, req.interview_id)


@router.post("/{interview_id}/abandon", response_model=AbandonAck)
def abandon(interview_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return interview_service.abandon_interview(db, user, interview_id)


# NOTE: /history must be declared before /{interview_id}
@router.get("/history", response_model=list[InterviewOut])
def history(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return interview_service.list_history(db, user, limit, offset)


@router.get("/{interview_id}", response_model=InterviewDetail)
def detail(interview_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return interview_service.get_detail(db, user, interview_id)
