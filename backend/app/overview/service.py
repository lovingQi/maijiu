"""首页概览聚合（按角色 + 统计周期）。

- sales：仅本人数据。
- admin/trainer：全体销售（团队）数据。
- 统计周期：本日/本周/本月/本年/全部，默认本月；周期内计算训练次数、平均综合得分、
  优秀率、能力雷达，并叠加「上一同类周期」雷达对照（全部无对照）。
- 训练趋势为独立接口（build_trend），自带范围（近 N 天），与统计周期互不影响。
- 时间一律按北京时间 Asia/Shanghai 自然日历界定，再换算 UTC 与 DB 比较。
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.models import User
from app.capability.models import TrainingAssignment
from app.capability.service import list_sales
from app.course.models import CourseEnrollment
from app.persona import registry
from app.practice.models import PracticeSession
from app.scoring.models import ScoreDimension, ScoreResult, WarReport
from app.scoring.service import get_excellent_threshold

SH = ZoneInfo("Asia/Shanghai")
_RECENT_LIMIT = 10
_VALID_PERIODS = ("day", "week", "month", "year", "all")
_TREND_ALLOWED = (7, 14, 30)

_PERIOD_LABEL = {"day": "本日", "week": "本周", "month": "本月", "year": "本年", "all": "全部"}
_COMPARE_LABEL = {"day": "昨日", "week": "上周", "month": "上月", "year": "上年"}


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _local_midnight_utc(d: date) -> datetime:
    """北京时间某日 00:00 对应的 UTC 时刻。"""
    return datetime.combine(d, time.min, tzinfo=SH).astimezone(timezone.utc)


def _avg(vals: list[float]) -> float:
    return round(sum(vals) / len(vals), 1) if vals else 0.0


def _scene_name(key: str) -> str:
    s = registry.get_scene(key)
    return s.name if s else key


def _personality_name(key: str) -> str:
    p = registry.get_personality(key)
    return p.name if p else key


def _period_window(period: str, now_utc: datetime):
    """返回 (start_utc, end_utc, prev_start_utc, prev_end_utc)，按北京时间自然日历。

    start/end 为 None 表示该侧无界（仅 all）。prev 为 None 表示无上一周期。
    """
    today = now_utc.astimezone(SH).date()
    if period == "day":
        start, end = today, today + timedelta(days=1)
        pstart, pend = today - timedelta(days=1), today
    elif period == "week":
        monday = today - timedelta(days=today.weekday())
        start, end = monday, monday + timedelta(days=7)
        pstart, pend = monday - timedelta(days=7), monday
    elif period == "year":
        start, end = date(today.year, 1, 1), date(today.year + 1, 1, 1)
        pstart, pend = date(today.year - 1, 1, 1), date(today.year, 1, 1)
    elif period == "all":
        return None, None, None, None
    else:  # month（默认）
        start = today.replace(day=1)
        end = (start + timedelta(days=32)).replace(day=1)
        pstart = (start - timedelta(days=1)).replace(day=1)
        pend = start
    return (
        _local_midnight_utc(start),
        _local_midnight_utc(end),
        _local_midnight_utc(pstart),
        _local_midnight_utc(pend),
    )


def _between(col, start: datetime | None, end: datetime | None) -> list:
    conds = []
    if start is not None:
        conds.append(col >= start)
    if end is not None:
        conds.append(col < end)
    return conds


def _radar_map(db: Session, usernames: list[str], start, end) -> dict[str, float]:
    rows = db.execute(
        select(ScoreResult.dimension_key, func.avg(ScoreResult.score))
        .join(PracticeSession, ScoreResult.session_id == PracticeSession.id)
        .where(
            PracticeSession.user_id.in_(usernames),
            *_between(PracticeSession.created_at, start, end),
        )
        .group_by(ScoreResult.dimension_key)
    ).all()
    return {k: float(v) for k, v in rows}


def _empty_overview(scope: str, role: str, is_team: bool, period: str) -> dict:
    return {
        "scope": scope,
        "role": role,
        "member_count": 0 if is_team else None,
        "period": period,
        "period_label": _PERIOD_LABEL.get(period, period),
        "compare_label": _COMPARE_LABEL.get(period),
        "today_sessions": 0,
        "period_sessions": 0,
        "avg_overall": 0.0,
        "excellence_rate": 0.0,
        "excellence_threshold": 80.0,
        "completed_tasks": 0,
        "completed_courses": 0,
        "radar": [],
        "radar_compare": None,
        "recent": [],
    }


def build_overview(db: Session, user: User, period: str = "month") -> dict:
    if period not in _VALID_PERIODS:
        period = "month"
    role = user.role.value if hasattr(user.role, "value") else str(user.role)
    is_team = role in ("admin", "trainer")
    usernames = list_sales(db) if is_team else [user.username]
    scope = "team" if is_team else "personal"

    if not usernames:
        return _empty_overview(scope, role, is_team, period)

    now = datetime.now(timezone.utc)
    today = now.astimezone(SH).date()
    today_start = _local_midnight_utc(today)
    today_end = _local_midnight_utc(today + timedelta(days=1))
    start, end, pstart, pend = _period_window(period, now)
    threshold = get_excellent_threshold(db)

    # 今日训练人次（恒为今日，不随周期）
    today_sessions = (
        db.execute(
            select(func.count(PracticeSession.id)).where(
                PracticeSession.user_id.in_(usernames),
                PracticeSession.created_at >= today_start,
                PracticeSession.created_at < today_end,
            )
        ).scalar()
        or 0
    )

    # 周期训练次数
    period_sessions = (
        db.execute(
            select(func.count(PracticeSession.id)).where(
                PracticeSession.user_id.in_(usernames),
                *_between(PracticeSession.created_at, start, end),
            )
        ).scalar()
        or 0
    )

    # 周期内战报：平均综合分 + 优秀率
    reps = db.execute(
        select(WarReport.process_score, WarReport.soft_score, WarReport.deal_score)
        .join(PracticeSession, WarReport.session_id == PracticeSession.id)
        .where(
            PracticeSession.user_id.in_(usernames),
            *_between(PracticeSession.created_at, start, end),
        )
    ).all()
    overalls = [(r.process_score + r.soft_score + r.deal_score) / 3 for r in reps]
    avg_overall = _avg(overalls)
    excellent = sum(1 for o in overalls if o >= threshold)
    excellence_rate = round(excellent / len(overalls), 3) if overalls else 0.0

    # 已完成任务 / 课程（累计口径）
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

    # 能力雷达：周期内各启用维度均分 + 上一同类周期对照
    avg_map = _radar_map(db, usernames, start, end)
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
    radar_compare = None
    if pstart is not None:
        prev_map = _radar_map(db, usernames, pstart, pend)
        if prev_map:
            radar_compare = {d.key: round(prev_map.get(d.key, 0.0), 1) for d in dims}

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
        "period": period,
        "period_label": _PERIOD_LABEL.get(period, period),
        "compare_label": _COMPARE_LABEL.get(period),
        "today_sessions": int(today_sessions),
        "period_sessions": int(period_sessions),
        "avg_overall": avg_overall,
        "excellence_rate": excellence_rate,
        "excellence_threshold": threshold,
        "completed_tasks": int(completed_tasks),
        "completed_courses": int(completed_courses),
        "radar": radar,
        "radar_compare": radar_compare,
        "recent": recent,
    }


def build_trend(db: Session, user: User, days: int = 7) -> list[dict]:
    """最近 days 个北京自然日的 {date, count, avg_score}（独立于统计周期）。"""
    if days not in _TREND_ALLOWED:
        days = 7
    role = user.role.value if hasattr(user.role, "value") else str(user.role)
    is_team = role in ("admin", "trainer")
    usernames = list_sales(db) if is_team else [user.username]

    now = datetime.now(timezone.utc)
    today = now.astimezone(SH).date()
    day_list = [today - timedelta(days=days - 1 - i) for i in range(days)]
    if not usernames:
        return [{"date": d.isoformat(), "count": 0, "avg_score": 0.0} for d in day_list]

    start_utc = _local_midnight_utc(day_list[0])
    count_buckets = {d: 0 for d in day_list}
    score_buckets: dict[date, list[float]] = {d: [] for d in day_list}

    srows = db.execute(
        select(PracticeSession.created_at).where(
            PracticeSession.user_id.in_(usernames),
            PracticeSession.created_at >= start_utc,
        )
    ).all()
    for (created_at,) in srows:
        ts = _as_utc(created_at)
        if ts is None:
            continue
        d = ts.astimezone(SH).date()
        if d in count_buckets:
            count_buckets[d] += 1

    rrows = db.execute(
        select(
            WarReport.process_score,
            WarReport.soft_score,
            WarReport.deal_score,
            PracticeSession.created_at,
        )
        .join(PracticeSession, WarReport.session_id == PracticeSession.id)
        .where(
            PracticeSession.user_id.in_(usernames),
            PracticeSession.created_at >= start_utc,
        )
    ).all()
    for r in rrows:
        ts = _as_utc(r.created_at)
        if ts is None:
            continue
        d = ts.astimezone(SH).date()
        if d in score_buckets:
            score_buckets[d].append((r.process_score + r.soft_score + r.deal_score) / 3)

    return [
        {
            "date": d.isoformat(),
            "count": count_buckets[d],
            "avg_score": _avg(score_buckets[d]),
        }
        for d in day_list
    ]
