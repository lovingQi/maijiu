"""首页概览聚合（按角色）。

- sales：仅本人数据。
- admin/trainer：全体销售（团队）数据。
指标：今日/本月练习局数、已完成任务/课程、优秀率(综合分≥80)、近14日趋势、
能力雷达(维度均分)、最近练习记录（不含用量/成本）。
时间一律按 UTF 自然日分桶（部署服务器按 UTC，避免 DB 方言差异）。
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.models import User
from app.capability.models import TrainingAssignment
from app.capability.service import list_sales
from app.course.models import CourseEnrollment
from app.persona import registry
from app.practice.models import PracticeSession
from app.scoring.models import ScoreDimension, ScoreResult, WarReport

_TREND_DAYS = 14
_RECENT_LIMIT = 10


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _scene_name(key: str) -> str:
    s = registry.get_scene(key)
    return s.name if s else key


def _personality_name(key: str) -> str:
    p = registry.get_personality(key)
    return p.name if p else key


def build_overview(db: Session, user: User) -> dict:
    role = user.role.value if hasattr(user.role, "value") else str(user.role)
    is_team = role in ("admin", "trainer")
    usernames = list_sales(db) if is_team else [user.username]
    scope = "team" if is_team else "personal"

    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    trend_start = today_start - timedelta(days=_TREND_DAYS - 1)

    if not usernames:
        return {
            "scope": scope,
            "role": role,
            "member_count": 0 if is_team else None,
            "today_sessions": 0,
            "month_sessions": 0,
            "completed_tasks": 0,
            "completed_courses": 0,
            "excellence_rate": 0.0,
            "trend": [
                {"date": (trend_start + timedelta(days=i)).date().isoformat(), "count": 0}
                for i in range(_TREND_DAYS)
            ],
            "radar": [],
            "recent": [],
        }

    # 会话：用于今日/本月计数 + 趋势分桶
    srows = db.execute(
        select(PracticeSession.created_at).where(PracticeSession.user_id.in_(usernames))
    ).all()
    today_sessions = 0
    month_sessions = 0
    buckets = {(trend_start + timedelta(days=i)).date(): 0 for i in range(_TREND_DAYS)}
    for (created_at,) in srows:
        ts = _as_utc(created_at)
        if ts is None:
            continue
        if ts >= today_start:
            today_sessions += 1
        if ts >= month_start:
            month_sessions += 1
        d = ts.date()
        if d in buckets:
            buckets[d] += 1
    trend = [{"date": d.isoformat(), "count": c} for d, c in sorted(buckets.items())]

    # 已完成任务 / 课程
    completed_tasks = (
        db.execute(
            select(func.count(TrainingAssignment.id)).where(
                TrainingAssignment.sales_username.in_(usernames),
                TrainingAssignment.status == "completed",
            )
        ).scalar()
        or 0
    )
    completed_courses = (
        db.execute(
            select(func.count(CourseEnrollment.id)).where(
                CourseEnrollment.sales_username.in_(usernames),
                CourseEnrollment.status == "completed",
            )
        ).scalar()
        or 0
    )

    # 优秀率：综合分 = (process+soft+deal)/3 ≥ 80
    reps = db.execute(
        select(WarReport.process_score, WarReport.soft_score, WarReport.deal_score)
        .join(PracticeSession, WarReport.session_id == PracticeSession.id)
        .where(PracticeSession.user_id.in_(usernames))
    ).all()
    total_reports = len(reps)
    excellent = sum(1 for r in reps if (r.process_score + r.soft_score + r.deal_score) / 3 >= 80)
    excellence_rate = round(excellent / total_reports, 3) if total_reports else 0.0

    # 能力雷达：各启用维度均分
    avg_rows = db.execute(
        select(ScoreResult.dimension_key, func.avg(ScoreResult.score))
        .join(PracticeSession, ScoreResult.session_id == PracticeSession.id)
        .where(PracticeSession.user_id.in_(usernames))
        .group_by(ScoreResult.dimension_key)
    ).all()
    avg_map = {k: float(v) for k, v in avg_rows}
    dims = list(
        db.execute(
            select(ScoreDimension)
            .where(ScoreDimension.active.is_(True))
            .order_by(ScoreDimension.id)
        ).scalars().all()
    )
    radar = [
        {"key": d.key, "name": d.name, "group": d.group, "score": round(avg_map.get(d.key, 0.0), 1)}
        for d in dims
    ]

    # 最近练习记录（有战报的）
    recent_rows = db.execute(
        select(
            PracticeSession.id,
            PracticeSession.user_id,
            PracticeSession.scene,
            PracticeSession.personality,
            PracticeSession.outcome,
            WarReport.process_score,
            WarReport.soft_score,
            WarReport.deal_score,
            WarReport.created_at,
        )
        .join(WarReport, WarReport.session_id == PracticeSession.id)
        .where(PracticeSession.user_id.in_(usernames))
        .order_by(WarReport.created_at.desc())
        .limit(_RECENT_LIMIT)
    ).all()
    recent = [
        {
            "session_id": r.id,
            "username": r.user_id,
            "scene_name": _scene_name(r.scene),
            "personality_name": _personality_name(r.personality),
            "outcome": r.outcome,
            "overall": round((r.process_score + r.soft_score + r.deal_score) / 3, 1),
            "created_at": _as_utc(r.created_at),
        }
        for r in recent_rows
    ]

    return {
        "scope": scope,
        "role": role,
        "member_count": len(usernames) if is_team else None,
        "today_sessions": today_sessions,
        "month_sessions": month_sessions,
        "completed_tasks": int(completed_tasks),
        "completed_courses": int(completed_courses),
        "excellence_rate": excellence_rate,
        "trend": trend,
        "radar": radar,
        "recent": recent,
    }
