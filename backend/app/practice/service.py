"""陪练编排服务 [S2 · Checklist #16]

打通一轮文字对练：安全审核 -> 记录销售发言 -> 分析动作 -> 状态推演 ->
选策略/可能提异议 -> 生成客户回复 -> 输出审核 -> 记录 -> 收尾判定。
"""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.cache import session_cache
from app.memory.memory import rolling_summary, should_refresh_summary, window
from app.persona.sampler import sample_persona
from app.practice import analyzer, customer
from app.practice.models import PracticeSession, SessionStatus, Turn
from app.practice.state import (
    HiddenState,
    Outcome,
    Strategy,
    apply_move,
    fuse_calibration,
    judge_manual_end,
    maybe_new_objection,
    select_strategy,
    should_end,
)
from app.persona.catalog import PERSONALITIES
from app.safety.filter import get_content_safety

MAX_TURNS = 30


class PracticeError(Exception):
    pass


def start_session(
    db: Session,
    scene_key: str | None = None,
    user_id: str | None = None,
    seed: int | None = None,
    language: str = "zh",
    personality_key: str | None = None,
) -> PracticeSession:
    persona = sample_persona(
        scene_key, seed=seed, language=language, personality_key=personality_key
    )
    state = HiddenState.from_dict(persona.initial_state)
    session = PracticeSession(
        user_id=user_id,
        scene=persona.scene.key,
        personality=persona.personality.key,
        persona=persona.to_dict(),
        hidden_state=state.to_dict(),
        summary="",
        turn_count=0,
        status=SessionStatus.active,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    session_cache.set_state(session.id, session.hidden_state)
    return session


def get_session(db: Session, session_id: int) -> PracticeSession | None:
    return db.get(PracticeSession, session_id)


def _deal_thresholds(db: Session) -> tuple[int, int]:
    """读取 active 成交配置阈值（deal_intent, deal_trust）；缺失回退默认。"""
    from app.practice.state import DEFAULT_DEAL_INTENT, DEFAULT_DEAL_TRUST
    from app.scoring.models import DealConfig

    row = db.execute(
        select(DealConfig).where(DealConfig.active.is_(True)).limit(1)
    ).scalars().first()
    th = (row.thresholds if row else None) or {}
    return (
        int(th.get("deal_intent", DEFAULT_DEAL_INTENT)),
        int(th.get("deal_trust", DEFAULT_DEAL_TRUST)),
    )


def end_session(db: Session, session_id: int) -> PracticeSession:
    """手动结束本局：按当前隐藏状态三态判定（成交/未成交/未决）并收尾。"""
    session = db.get(PracticeSession, session_id)
    if session is None:
        raise PracticeError("会话不存在")
    if session.status == SessionStatus.ended:
        raise PracticeError("会话已结束")
    state = HiddenState.from_dict(session.hidden_state or {})
    deal_intent, _deal_trust = _deal_thresholds(db)
    outcome = judge_manual_end(state, deal_intent)
    session.status = SessionStatus.ended
    session.outcome = outcome.value if outcome != Outcome.undecided else None
    session.ended_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(session)
    session_cache.set_state(session_id, session.hidden_state)
    return session


def seq_of(db: Session, s: PracticeSession) -> int:
    """该会话在同一用户下、按 id 升序的名次（最早=1）。id 随创建单调递增，故与筛选无关。"""
    return db.execute(
        select(func.count(PracticeSession.id)).where(
            PracticeSession.user_id == s.user_id, PracticeSession.id <= s.id
        )
    ).scalar_one()


def _seq_map(db: Session, items: list[PracticeSession]) -> dict[int, int]:
    """为本页会话计算"每用户从 1 的顺序号"。"""
    user_ids = {s.user_id for s in items}
    if not user_ids:
        return {}
    rows = db.execute(
        select(PracticeSession.id, PracticeSession.user_id)
        .where(PracticeSession.user_id.in_(user_ids))
        .order_by(PracticeSession.user_id, PracticeSession.id)
    ).all()
    counter: dict = {}
    seq_map: dict[int, int] = {}
    for sid, uid in rows:
        counter[uid] = counter.get(uid, 0) + 1
        seq_map[sid] = counter[uid]
    return seq_map


def list_sessions(
    db: Session,
    *,
    user_id: str | None = None,
    scene: str | None = None,
    personality: str | None = None,
    outcome: str | None = None,
    status: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[int, list[PracticeSession], dict[int, int]]:
    """列出对练会话；user_id 为 None 时不限用户（管理/培训查全部）。返回 (总数, 本页, 顺序号映射)。"""
    stmt = select(PracticeSession)
    count_stmt = select(func.count(PracticeSession.id))
    filters = []
    if user_id is not None:
        filters.append(PracticeSession.user_id == user_id)
    if scene:
        filters.append(PracticeSession.scene == scene)
    if personality:
        filters.append(PracticeSession.personality == personality)
    if outcome == "undecided":
        filters.append(PracticeSession.outcome.is_(None))
    elif outcome:
        filters.append(PracticeSession.outcome == outcome)
    if status:
        filters.append(PracticeSession.status == status)
    for f in filters:
        stmt = stmt.where(f)
        count_stmt = count_stmt.where(f)
    total = db.execute(count_stmt).scalar_one()
    stmt = stmt.order_by(PracticeSession.created_at.desc()).limit(limit).offset(offset)
    items = list(db.execute(stmt).scalars().all())
    return total, items, _seq_map(db, items)


def get_turns(db: Session, session_id: int) -> list[Turn]:
    """返回某会话的全部轮次（按 turn_no 升序），供恢复对话与历史查看。"""
    return list(
        db.execute(
            select(Turn).where(Turn.session_id == session_id).order_by(Turn.turn_no)
        ).scalars().all()
    )


def _history(db: Session, session_id: int) -> list[dict]:
    rows = db.execute(
        select(Turn).where(Turn.session_id == session_id).order_by(Turn.turn_no)
    ).scalars().all()
    return [{"role": t.role, "content": t.content} for t in rows]


def _personality_dynamics(personality_key: str) -> dict:
    pers = PERSONALITIES.get(personality_key)
    return pers.dynamics if pers else {}


def handle_turn(
    db: Session,
    session_id: int,
    utterance: str,
    reveal: bool = False,
    model: str | None = None,
    thinking: bool = False,
    heuristic: bool = False,
) -> dict:
    session = db.get(PracticeSession, session_id)
    if session is None:
        raise PracticeError("会话不存在")
    if session.status == SessionStatus.ended:
        raise PracticeError("会话已结束")

    safety = get_content_safety()
    in_check = safety.check_input(utterance)
    next_turn_no = session.turn_count * 2 + 1

    # 输入命中敏感词：拒绝本轮，不推进状态
    if not in_check.allowed:
        db.add(
            Turn(
                session_id=session.id,
                turn_no=next_turn_no,
                role="sales",
                content=in_check.filtered_text,
                hidden_state_snapshot=session.hidden_state,
            )
        )
        db.commit()
        return {
            "session_id": session.id,
            "turn_no": next_turn_no,
            "reply": "（系统提示：你的发言包含不当内容，请文明沟通）",
            "strategy": Strategy.cooperate.value,
            "ended": False,
            "outcome": None,
            "blocked": True,
            "hidden_state": session.hidden_state if reveal else None,
        }

    # 隐藏状态优先读缓存（写穿），不可用时回退 DB
    cached_state = session_cache.get_state(session_id)
    state = HiddenState.from_dict(cached_state if cached_state is not None else session.hidden_state)
    history = _history(db, session_id)

    # 分析（先算，便于落库复用，避免战报阶段重复调 LLM）
    analysis = analyzer.analyze_sales_move(
        utterance, has_objection=bool(state.objection_stack), model=model, heuristic=heuristic
    )

    # 记录销售发言（含本轮分析，供战报复用）
    db.add(
        Turn(
            session_id=session.id,
            turn_no=next_turn_no,
            role="sales",
            content=utterance,
            hidden_state_snapshot=state.to_dict(),
            analysis=asdict(analysis),
        )
    )

    # 状态推演（客观底盘）
    machine_state = apply_move(state, analysis, _personality_dynamics(session.personality))

    # 选策略；必要时提出新异议（策略基于校准前的状态机结果）
    strategy = select_strategy(machine_state, session.personality)
    if strategy == Strategy.object and not machine_state.objection_stack:
        new_obj = maybe_new_objection(machine_state, session.scene)
        if new_obj:
            machine_state.objection_stack.append(new_obj)

    # 生成客户回复 + 输出审核（同一次调用带回状态校准）
    history_with_sales = history + [{"role": "sales", "content": utterance}]
    raw_reply, calibration = customer.generate_customer_reply(
        session.persona, machine_state, strategy, window(history_with_sales), utterance,
        model=model, thinking=thinking,
    )
    out_check = safety.check_output(raw_reply)
    reply = out_check.filtered_text

    # 融合：状态机底盘 + LLM 校准（calibration 为 None 时退化为纯状态机）
    final_state = fuse_calibration(state, machine_state, calibration)

    # 记录客户回复
    ai_turn_no = next_turn_no + 1
    db.add(
        Turn(
            session_id=session.id,
            turn_no=ai_turn_no,
            role="ai_customer",
            content=reply,
            strategy=strategy.value,
            hidden_state_snapshot=final_state.to_dict(),
        )
    )

    # 更新会话
    session.turn_count += 1
    session.hidden_state = final_state.to_dict()
    if should_refresh_summary(session.turn_count):
        session.summary = rolling_summary(
            history_with_sales + [{"role": "ai_customer", "content": reply}], session.summary,
            model=model, heuristic=heuristic,
        )

    deal_intent, deal_trust = _deal_thresholds(db)
    ended, outcome = should_end(final_state, session.turn_count, MAX_TURNS, deal_intent, deal_trust)
    if ended:
        session.status = SessionStatus.ended
        session.outcome = outcome.value
        session.ended_at = datetime.now(timezone.utc)

    db.commit()
    session_cache.set_state(session_id, session.hidden_state)

    try:
        from app.observability.langfuse_client import record_event

        record_event(
            name="practice.turn",
            input_payload=utterance,
            output_payload=reply,
            metadata={
                "session_id": session.id,
                "turn_no": ai_turn_no,
                "strategy": strategy.value,
                "ended": ended,
                "outcome": outcome.value if ended else None,
            },
        )
    except Exception:  # noqa: BLE001 - 追踪不得影响主流程
        pass

    return {
        "session_id": session.id,
        "turn_no": ai_turn_no,
        "reply": reply,
        "strategy": strategy.value,
        "ended": ended,
        "outcome": outcome.value if ended else None,
        "blocked": False,
        "hidden_state": final_state.to_dict() if reveal else None,
    }
