"""评测编排服务 [S3 · Checklist #18-20]"""
from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.practice import analyzer
from app.practice.models import PracticeSession, Turn
from app.practice.state import SalesMoveAnalysis
from app.scoring import coach
from app.scoring import report as report_builder
from app.scoring import scorer
from app.scoring.deal import judge_deal
from app.scoring.dimensions import DEFAULT_DEAL_CONFIG, DEFAULT_DIMENSIONS
from app.scoring.llm_scorer import llm_score as compute_llm_scores
from app.scoring.models import DealConfig, ScoreDimension, ScoreResult, WarReport
from app.scoring.signals import compute_signals


class ScoringError(Exception):
    pass


def ensure_seed(db: Session) -> None:
    """首次运行注入默认维度与成交权重配置。"""
    has_dim = db.execute(select(ScoreDimension.id).limit(1)).first()
    if not has_dim:
        for d in DEFAULT_DIMENSIONS:
            db.add(
                ScoreDimension(
                    group=d["group"],
                    key=d["key"],
                    name=d["name"],
                    rule={"signal": d["signal"], "evidence_field": d["evidence_field"]},
                    weight=d["weight"],
                    scene_weight={},
                    personality_weight={},
                    active=True,
                )
            )
    has_deal = db.execute(select(DealConfig.id).limit(1)).first()
    if not has_deal:
        db.add(
            DealConfig(
                name=DEFAULT_DEAL_CONFIG["name"],
                weights=DEFAULT_DEAL_CONFIG["weights"],
                thresholds=DEFAULT_DEAL_CONFIG["thresholds"],
                scene_weight=DEFAULT_DEAL_CONFIG["scene_weight"],
                personality_weight=DEFAULT_DEAL_CONFIG["personality_weight"],
                active=True,
            )
        )
    db.commit()


def _active_dimensions(db: Session) -> list[dict]:
    rows = db.execute(
        select(ScoreDimension).where(ScoreDimension.active.is_(True))
    ).scalars().all()
    return [
        {
            "group": r.group,
            "key": r.key,
            "name": r.name,
            "rule": r.rule,
            "weight": r.weight,
            "scene_weight": r.scene_weight or {},
            "personality_weight": r.personality_weight or {},
        }
        for r in rows
    ]


def _active_deal_config(db: Session) -> dict:
    row = db.execute(
        select(DealConfig).where(DealConfig.active.is_(True)).limit(1)
    ).scalars().first()
    if row is None:
        return DEFAULT_DEAL_CONFIG
    return {
        "name": row.name,
        "weights": row.weights,
        "thresholds": row.thresholds,
        "scene_weight": row.scene_weight,
        "personality_weight": row.personality_weight,
    }


def evaluate_session(db: Session, session_id: int, review: bool = True) -> dict:
    session = db.get(PracticeSession, session_id)
    if session is None:
        raise ScoringError("会话不存在")
    ensure_seed(db)

    turns = db.execute(
        select(Turn).where(Turn.session_id == session_id).order_by(Turn.turn_no)
    ).scalars().all()

    per_turn: list[dict] = []
    ai_snapshots: list[dict] = []
    raised: set[str] = set()
    for t in turns:
        snap = t.hidden_state_snapshot or {}
        for obj in snap.get("objection_stack", []):
            raised.add(obj)
        if t.role == "sales":
            has_obj = bool(snap.get("objection_stack"))
            if t.analysis:
                # 复用陪练当轮已算分析，避免战报阶段逐轮重复调 LLM
                try:
                    analysis = SalesMoveAnalysis(**t.analysis)
                except (TypeError, ValueError):
                    analysis = analyzer.analyze_sales_move(t.content, has_objection=has_obj)
            else:
                # 历史旧会话无落库分析：仍用 LLM 逐轮分析
                analysis = analyzer.analyze_sales_move(t.content, has_objection=has_obj)
            per_turn.append({"turn_no": t.turn_no, "text": t.content, "analysis": analysis})
        else:
            ai_snapshots.append({"turn_no": t.turn_no, "state": snap})

    final_state = session.hidden_state or {}
    for obj in final_state.get("objection_stack", []):
        raised.add(obj)
    remaining = set(final_state.get("objection_stack", []))
    objections_raised = len(raised)
    objections_resolved = len(raised - remaining)

    initial_state = (session.persona or {}).get("initial_state", {})
    signals = compute_signals(
        initial_state,
        final_state,
        [p["analysis"] for p in per_turn],
        [p["text"] for p in per_turn],
        objections_raised,
        objections_resolved,
    )

    dims = _active_dimensions(db)
    conversation_text = "\n".join(
        f"{'销售' if t.role == 'sales' else '客户'}：{t.content}" for t in turns
    )
    llm_map = compute_llm_scores(conversation_text, dims)
    results = scorer.score_all(
        dims,
        signals,
        per_turn,
        llm_map=llm_map,
        scene_key=session.scene,
        personality_key=session.personality,
    )
    process = scorer.composite(results, "process")
    soft = scorer.composite(results, "soft")
    deal_score = judge_deal(final_state, session.scene, session.personality, _active_deal_config(db))

    curve = report_builder.build_curve(ai_snapshots)
    attributions = report_builder.build_attributions(per_turn)
    summary = report_builder.build_summary(session.outcome, process, soft, deal_score, session.summary)
    coach_review = (
        coach.generate_coach_review(conversation_text, results, session.outcome) if review else None
    )

    # 持久化：覆盖旧评分与战报
    db.execute(delete(ScoreResult).where(ScoreResult.session_id == session_id))
    for r in results:
        db.add(
            ScoreResult(
                session_id=session_id,
                dimension_key=r["dimension_key"],
                dimension_name=r["dimension_name"],
                group=r["group"],
                score=r["score"],
                evidence=r["evidence"],
                explanation=r["explanation"],
                extra=r.get("extra", {}),
            )
        )
    existing = db.execute(
        select(WarReport).where(WarReport.session_id == session_id)
    ).scalars().first()
    if existing is None:
        existing = WarReport(session_id=session_id)
        db.add(existing)
    existing.summary = summary
    existing.process_score = process
    existing.soft_score = soft
    existing.deal_score = deal_score
    existing.outcome = session.outcome
    existing.attributions = attributions
    existing.curve = curve
    existing.coach_review = coach_review
    db.commit()

    return _report_payload(
        session, results, process, soft, deal_score, summary, attributions, curve, coach_review
    )


def _report_payload(
    session, results, process, soft, deal_score, summary, attributions, curve, coach_review=None
) -> dict:
    return {
        "session_id": session.id,
        "outcome": session.outcome,
        "process_score": process,
        "soft_score": soft,
        "deal_score": deal_score,
        "summary": summary,
        "coach_review": coach_review,
        "dimensions": [
            {
                "group": r["group"],
                "dimension_key": r["dimension_key"],
                "dimension_name": r["dimension_name"],
                "score": r["score"],
                "evidence": r["evidence"],
                "explanation": r["explanation"],
                "extra": r.get("extra", {}),
            }
            for r in results
        ],
        "attributions": attributions,
        "curve": curve,
    }


def get_report(db: Session, session_id: int) -> dict | None:
    war = db.execute(
        select(WarReport).where(WarReport.session_id == session_id)
    ).scalars().first()
    if war is None:
        return None
    results = db.execute(
        select(ScoreResult).where(ScoreResult.session_id == session_id)
    ).scalars().all()
    return {
        "session_id": session_id,
        "outcome": war.outcome,
        "process_score": war.process_score,
        "soft_score": war.soft_score,
        "deal_score": war.deal_score,
        "summary": war.summary,
        "dimensions": [
            {
                "group": r.group,
                "dimension_key": r.dimension_key,
                "dimension_name": r.dimension_name,
                "score": r.score,
                "evidence": r.evidence,
                "explanation": r.explanation,
                "extra": r.extra or {},
            }
            for r in results
        ],
        "attributions": war.attributions,
        "curve": war.curve,
        "coach_review": war.coach_review,
    }


# ---------- 维度 / 成交权重配置（培训部后台可调）----------


def list_dimensions(db: Session) -> list[ScoreDimension]:
    return list(db.execute(select(ScoreDimension)).scalars().all())


def update_dimension(db: Session, key: str, data: dict) -> ScoreDimension | None:
    row = db.execute(
        select(ScoreDimension).where(ScoreDimension.key == key)
    ).scalars().first()
    if row is None:
        return None
    for field in ("name", "weight", "active", "rule", "scene_weight", "personality_weight"):
        if field in data and data[field] is not None:
            setattr(row, field, data[field])
    db.commit()
    db.refresh(row)
    return row


def get_deal_config(db: Session) -> DealConfig | None:
    return db.execute(
        select(DealConfig).where(DealConfig.active.is_(True)).limit(1)
    ).scalars().first()


def get_excellent_threshold(db: Session) -> float:
    """优秀率判定的综合分阈值（存于成交配置 thresholds.excellent_overall，缺省 80）。"""
    row = get_deal_config(db)
    if row and isinstance(row.thresholds, dict):
        try:
            return float(row.thresholds.get("excellent_overall", 80))
        except (TypeError, ValueError):
            return 80.0
    return 80.0


def update_deal_config(db: Session, data: dict) -> DealConfig:
    row = get_deal_config(db)
    if row is None:
        row = DealConfig(
            name="default",
            weights=DEFAULT_DEAL_CONFIG["weights"],
            thresholds=DEFAULT_DEAL_CONFIG["thresholds"],
            scene_weight=DEFAULT_DEAL_CONFIG["scene_weight"],
            personality_weight=DEFAULT_DEAL_CONFIG["personality_weight"],
            active=True,
        )
        db.add(row)
    for field in ("weights", "thresholds", "scene_weight", "personality_weight"):
        if field in data and data[field] is not None:
            setattr(row, field, data[field])
    db.commit()
    db.refresh(row)
    return row
