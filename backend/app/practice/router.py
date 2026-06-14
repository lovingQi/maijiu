"""陪练 API [S2 · Checklist #16 / R6 · D9]"""
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.auth.models import FEATURE_AI_COACH, User
from app.auth.service import is_feature_enabled
from app.cache.rate_limit import rate_limiter
from app.db.session import get_db
from app.persona import registry
from app.practice import coach, service
from app.scoring.tasks import evaluate_in_background
from app.practice.schemas import (
    MessageRequest,
    MessageResponse,
    SceneInfo,
    SessionList,
    SessionRead,
    StartSessionRequest,
    SuggestRequest,
    SuggestResponse,
    TurnList,
    TurnRead,
)

router = APIRouter(prefix="/practice", tags=["practice"])

_MANAGER_ROLES = {"admin", "trainer"}


def _to_session_read(s, seq: int = 0) -> SessionRead:
    persona = s.persona or {}
    return SessionRead(
        id=s.id,
        user_id=s.user_id,
        seq=seq,
        scene=s.scene,
        scene_name=persona.get("scene_name", s.scene),
        personality_name=persona.get("personality_name", s.personality),
        display_name=persona.get("display_name", "客户"),
        gender=persona.get("gender"),
        language=persona.get("language"),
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
    s = service.start_session(
        db, payload.scene_key, payload.user_id or user.username, payload.seed,
        language=payload.language, personality_key=payload.personality_key,
    )
    return _to_session_read(s, service.seq_of(db, s))


@router.get("/scenes", response_model=list[SceneInfo], dependencies=[Depends(get_current_user)])
def list_scenes():
    return [SceneInfo(key=s.key, name=s.name) for s in registry.active_scenes()]


@router.get("/sessions", response_model=SessionList)
def list_sessions(
    scene: str | None = None,
    personality: str | None = None,
    outcome: str | None = None,
    status: str | None = None,
    all: bool = Query(default=False, description="管理/培训可查全部用户"),
    student: str | None = Query(default=None, description="管理员查看全部时按学员用户名收窄"),
    limit: int = Query(default=20, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    view_all = all and user.role in _MANAGER_ROLES
    effective_user = None if view_all else user.username
    if view_all and student and user.role == "admin":
        effective_user = student
    total, items, seq_map = service.list_sessions(
        db,
        user_id=effective_user,
        scene=scene,
        personality=personality,
        outcome=outcome,
        status=status,
        limit=limit,
        offset=offset,
    )
    return SessionList(total=total, items=[_to_session_read(s, seq_map.get(s.id, 0)) for s in items])


@router.get(
    "/sessions/{session_id}",
    response_model=SessionRead,
    dependencies=[Depends(get_current_user)],
)
def get_session(session_id: int, db: Session = Depends(get_db)):
    s = service.get_session(db, session_id)
    if s is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    return _to_session_read(s, service.seq_of(db, s))


@router.get("/sessions/{session_id}/turns", response_model=TurnList)
def get_turns(
    session_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    s = service.get_session(db, session_id)
    if s is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    if s.user_id != user.username and user.role not in _MANAGER_ROLES:
        raise HTTPException(status_code=403, detail="无权查看该会话")
    rows = service.get_turns(db, session_id)
    items = [
        TurnRead(
            turn_no=t.turn_no,
            role=t.role,
            content=t.content,
            strategy=t.strategy,
            hidden_state=t.hidden_state_snapshot,
            created_at=t.created_at,
        )
        for t in rows
    ]
    return TurnList(session_id=session_id, items=items)


@router.post(
    "/sessions/{session_id}/end",
    response_model=SessionRead,
    dependencies=[Depends(get_current_user)],
)
def end_session(
    session_id: int,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
):
    try:
        s = service.end_session(db, session_id)
    except service.PracticeError as e:
        raise HTTPException(status_code=409, detail=str(e))
    # 会话结束后异步生成战报，保证能力档案数据完整（B2）
    if str(getattr(s.status, "value", s.status)) == "ended":
        background.add_task(evaluate_in_background, session_id, True)
    return _to_session_read(s, service.seq_of(db, s))


@router.post(
    "/sessions/{session_id}/messages",
    response_model=MessageResponse,
    dependencies=[Depends(get_current_user), Depends(rate_limiter("practice", 60, 60))],
)
def send_message(
    session_id: int,
    payload: MessageRequest,
    background: BackgroundTasks,
    reveal: bool = Query(default=False, description="教学模式：回传隐藏状态"),
    db: Session = Depends(get_db),
):
    try:
        result = service.handle_turn(
            db, session_id, payload.content, reveal=reveal,
            model=payload.model, thinking=payload.thinking, heuristic=payload.heuristic,
        )
    except service.PracticeError as e:
        raise HTTPException(status_code=409, detail=str(e))
    # 本轮自然结束（成交/未成交/到达上限）后异步生成战报（B2）
    if result.get("ended"):
        background.add_task(evaluate_in_background, session_id, True)
    return MessageResponse(**result)


@router.post(
    "/sessions/{session_id}/suggestions",
    response_model=SuggestResponse,
    dependencies=[Depends(rate_limiter("practice_suggest", 60, 60))],
)
def suggestions(
    session_id: int,
    payload: SuggestRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    s = service.get_session(db, session_id)
    if s is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    if s.user_id != user.username:
        raise HTTPException(status_code=403, detail="无权获取该会话的建议")
    if str(getattr(s.status, "value", s.status)) == "ended":
        return SuggestResponse(suggestions=[])
    # 服务端开关校验：关闭则不生成（即使前端误调也不耗模型）
    if not is_feature_enabled(db, user.username, FEATURE_AI_COACH):
        return SuggestResponse(suggestions=[])
    items = coach.generate_sales_suggestions(db, s, model=payload.model, thinking=payload.thinking)
    return SuggestResponse(suggestions=items)
