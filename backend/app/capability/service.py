"""销售能力管理服务（实时聚合，方案 A1）。

- 能力档案/团队视图：按需 join 战报与评分明细实时计算，不做预计算冗余。
- 定向训练：完成度按「场景+性格+结束时间窗」匹配的已结束会话数实时计算（C1）。
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.models import User, UserRole
from app.capability.models import TrainingAssignment
from app.persona.catalog import PERSONALITIES, SCENES
from app.practice.models import PracticeSession, SessionStatus
from app.scoring.models import ScoreDimension, ScoreResult, WarReport


def _avg(vals: list[float]) -> float:
    return round(sum(vals) / len(vals), 1) if vals else 0.0


def list_sales(db: Session) -> list[str]:
    """启用中的销售账号用户名列表。"""
    rows = db.execute(
        select(User.username)
        .where(User.role == UserRole.sales, User.active.is_(True))
        .order_by(User.username)
    ).scalars().all()
    return list(rows)


def _active_dims(db: Session) -> list[ScoreDimension]:
    return list(
        db.execute(
            select(ScoreDimension)
            .where(ScoreDimension.active.is_(True))
            .order_by(ScoreDimension.id)
        ).scalars().all()
    )


def build_profile(db: Session, username: str, recent_n: int = 20) -> dict:
    """个人能力档案：三大分均值、成交率、局数、10 维均分、最近 N 局趋势。"""
    reports = db.execute(
        select(
            WarReport.process_score,
            WarReport.soft_score,
            WarReport.deal_score,
            WarReport.outcome,
        )
        .join(PracticeSession, WarReport.session_id == PracticeSession.id)
        .where(PracticeSession.user_id == username)
        .order_by(WarReport.created_at)
    ).all()

    sessions = len(reports)
    deals = sum(1 for r in reports if r.outcome == "deal")
    process_avg = _avg([r.process_score for r in reports])
    soft_avg = _avg([r.soft_score for r in reports])
    deal_avg = _avg([r.deal_score for r in reports])
    deal_rate = round(deals / sessions, 3) if sessions else 0.0

    # 趋势（E1）：取最近 recent_n 局，按时间升序连点
    recent = reports[-recent_n:]
    trend = [
        {
            "seq": i + 1,
            "process": round(r.process_score, 1),
            "soft": round(r.soft_score, 1),
            "deal": round(r.deal_score, 1),
        }
        for i, r in enumerate(recent)
    ]

    # 10 维均分（雷达），以启用维度为骨架，缺数据补 0
    avg_rows = db.execute(
        select(ScoreResult.dimension_key, func.avg(ScoreResult.score))
        .join(PracticeSession, ScoreResult.session_id == PracticeSession.id)
        .where(PracticeSession.user_id == username)
        .group_by(ScoreResult.dimension_key)
    ).all()
    avg_map = {k: float(v) for k, v in avg_rows}
    dimensions = [
        {
            "key": d.key,
            "name": d.name,
            "group": d.group,
            "score": round(avg_map.get(d.key, 0.0), 1),
        }
        for d in _active_dims(db)
    ]

    return {
        "username": username,
        "sessions": sessions,
        "deals": deals,
        "deal_rate": deal_rate,
        "process_avg": process_avg,
        "soft_avg": soft_avg,
        "deal_avg": deal_avg,
        "dimensions": dimensions,
        "trend": trend,
    }


def build_team_overview(db: Session) -> dict:
    """团队视图：成员排行榜（F3）+ 维度能力分布（F2）。"""
    sales = list_sales(db)
    members: list[dict] = []
    distribution: list[dict] = []
    if not sales:
        return {"members": members, "distribution": distribution}

    # 成员战报汇总
    rows = db.execute(
        select(
            PracticeSession.user_id,
            WarReport.process_score,
            WarReport.soft_score,
            WarReport.deal_score,
            WarReport.outcome,
        )
        .join(PracticeSession, WarReport.session_id == PracticeSession.id)
        .where(PracticeSession.user_id.in_(sales))
    ).all()
    by_user: dict[str, list] = {u: [] for u in sales}
    for r in rows:
        by_user.setdefault(r.user_id, []).append(r)
    for u in sales:
        rs = by_user.get(u, [])
        n = len(rs)
        deals = sum(1 for r in rs if r.outcome == "deal")
        process_avg = _avg([r.process_score for r in rs])
        soft_avg = _avg([r.soft_score for r in rs])
        deal_avg = _avg([r.deal_score for r in rs])
        overall = _avg([process_avg, soft_avg, deal_avg]) if n else 0.0
        members.append(
            {
                "username": u,
                "sessions": n,
                "deals": deals,
                "deal_rate": round(deals / n, 3) if n else 0.0,
                "process_avg": process_avg,
                "soft_avg": soft_avg,
                "deal_avg": deal_avg,
                "overall": overall,
            }
        )
    members.sort(key=lambda m: m["overall"], reverse=True)

    # 维度分布：全体销售各维度 min/avg/max
    dist_rows = db.execute(
        select(
            ScoreResult.dimension_key,
            func.min(ScoreResult.score),
            func.avg(ScoreResult.score),
            func.max(ScoreResult.score),
        )
        .join(PracticeSession, ScoreResult.session_id == PracticeSession.id)
        .where(PracticeSession.user_id.in_(sales))
        .group_by(ScoreResult.dimension_key)
    ).all()
    dist_map = {k: (mn, av, mx) for k, mn, av, mx in dist_rows}
    for d in _active_dims(db):
        mn, av, mx = dist_map.get(d.key, (0.0, 0.0, 0.0))
        distribution.append(
            {
                "key": d.key,
                "name": d.name,
                "group": d.group,
                "min": round(float(mn), 1),
                "avg": round(float(av), 1),
                "max": round(float(mx), 1),
            }
        )

    return {"members": members, "distribution": distribution}


# ---------- 定向训练指派 ----------


def _scene_name(key: str) -> str:
    s = SCENES.get(key)
    return s.name if s else key


def _personality_name(key: str) -> str:
    p = PERSONALITIES.get(key)
    return p.name if p else key


def _assignment_progress(db: Session, a: TrainingAssignment) -> tuple[int, bool, list[dict]]:
    """按「场景+性格+结束+创建时间窗」匹配已结束会话，返回 (进度, 是否完成, 目标维度均分)。"""
    matched = db.execute(
        select(PracticeSession.id)
        .where(
            PracticeSession.user_id == a.sales_username,
            PracticeSession.scene == a.scene,
            PracticeSession.personality == a.personality,
            PracticeSession.status == SessionStatus.ended,
            PracticeSession.created_at >= a.created_at,
        )
    ).scalars().all()
    progress = len(matched)
    completed = progress >= a.required_count

    # 惰性写回完成状态
    if completed and a.status == "open":
        a.status = "completed"
        a.completed_at = datetime.now(timezone.utc)
        db.commit()

    dim_scores: list[dict] = []
    if matched and a.target_dims:
        rows = db.execute(
            select(
                ScoreResult.dimension_key,
                ScoreResult.dimension_name,
                ScoreResult.group,
                func.avg(ScoreResult.score),
            )
            .where(
                ScoreResult.session_id.in_(list(matched)),
                ScoreResult.dimension_key.in_(list(a.target_dims)),
            )
            .group_by(ScoreResult.dimension_key, ScoreResult.dimension_name, ScoreResult.group)
        ).all()
        dim_scores = [
            {"key": k, "name": name, "group": grp, "score": round(float(avg), 1)}
            for k, name, grp, avg in rows
        ]
    return progress, completed, dim_scores


def _to_assignment_read(db: Session, a: TrainingAssignment) -> dict:
    progress, completed, dim_scores = _assignment_progress(db, a)
    return {
        "id": a.id,
        "sales_username": a.sales_username,
        "scene": a.scene,
        "scene_name": _scene_name(a.scene),
        "personality": a.personality,
        "personality_name": _personality_name(a.personality),
        "target_dims": a.target_dims or [],
        "required_count": a.required_count,
        "language": a.language,
        "note": a.note,
        "status": a.status,
        "created_by": a.created_by,
        "created_at": a.created_at,
        "completed_at": a.completed_at,
        "progress": progress,
        "completed": completed,
        "target_dim_scores": dim_scores,
    }


def create_assignment(db: Session, data: dict, created_by: str | None) -> dict:
    a = TrainingAssignment(
        sales_username=data["sales_username"],
        scene=data["scene"],
        personality=data["personality"],
        target_dims=data.get("target_dims", []),
        required_count=data.get("required_count", 3),
        language=data.get("language", "zh"),
        note=data.get("note", ""),
        status="open",
        created_by=created_by,
    )
    db.add(a)
    db.commit()
    db.refresh(a)
    return _to_assignment_read(db, a)


def list_assignments(
    db: Session, *, sales: str | None = None, status: str | None = None
) -> tuple[int, list[dict]]:
    stmt = select(TrainingAssignment)
    if sales:
        stmt = stmt.where(TrainingAssignment.sales_username == sales)
    if status:
        stmt = stmt.where(TrainingAssignment.status == status)
    stmt = stmt.order_by(TrainingAssignment.created_at.desc())
    rows = list(db.execute(stmt).scalars().all())
    items = [_to_assignment_read(db, a) for a in rows]
    return len(items), items


def update_assignment(db: Session, assignment_id: int, data: dict) -> dict | None:
    a = db.get(TrainingAssignment, assignment_id)
    if a is None:
        return None
    for field in ("status", "note", "required_count"):
        if field in data and data[field] is not None:
            setattr(a, field, data[field])
    if data.get("status") == "completed" and a.completed_at is None:
        a.completed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(a)
    return _to_assignment_read(db, a)
