"""陪练 API [S2 · Checklist #16 / R6 · D9]"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.auth.models import User
from app.cache.rate_limit import rate_limiter
from app.db.session import get_db
from app.practice import service
from app.practice.schemas import (
    MessageRequest,
    MessageResponse,
    SessionRead,
    StartSessionRequest,
)

router = APIRouter(prefix="/practice", tags=["practice"])


def _to_session_read(s) -> SessionRead:
    persona = s.persona or {}
    return SessionRead(
        id=s.id,
        scene=s.scene,
        scene_name=persona.get("scene_name", s.scene),
        personality_name=persona.get("personality_name", s.personality),
        display_name=persona.get("display_name", "客户"),
        status=s.status.value if hasattr(s.status, "value") else str(s.status),
        outcome=s.outcome,
        turn_count=s.turn_count,
        created_at=s.created_at,
    )


@router.post("/sessions", response_model=SessionRead, status_code=201)
def start_session(
    payload: StartSessionRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    s = service.start_session(db, payload.scene_key, payload.user_id or user.username, payload.seed)
    return _to_session_read(s)


@router.get(
    "/sessions/{session_id}",
    response_model=SessionRead,
    dependencies=[Depends(get_current_user)],
)
def get_session(session_id: int, db: Session = Depends(get_db)):
    s = service.get_session(db, session_id)
    if s is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    return _to_session_read(s)


@router.post(
    "/sessions/{session_id}/messages",
    response_model=MessageResponse,
    dependencies=[Depends(get_current_user), Depends(rate_limiter("practice", 60, 60))],
)
def send_message(
    session_id: int,
    payload: MessageRequest,
    reveal: bool = Query(default=False, description="教学模式：回传隐藏状态"),
    db: Session = Depends(get_db),
):
    try:
        result = service.handle_turn(db, session_id, payload.content, reveal=reveal)
    except service.PracticeError as e:
        raise HTTPException(status_code=409, detail=str(e))
    return MessageResponse(**result)
