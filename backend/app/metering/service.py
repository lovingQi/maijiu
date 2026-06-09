"""计量服务 [S4 · Checklist #23]

record_usage 为尽力而为：DB 不可用时静默跳过，绝不影响主对话链路。
"""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.logging import logger
from app.db.session import SessionLocal
from app.metering.models import UsageLog
from app.metering.pricing import get_cost
from app.model_gateway.schemas import ChatResult


def record_usage(
    app: str, result: ChatResult, latency_ms: int = 0, user_id: str | None = None
) -> None:
    """记录一次模型调用用量（尽力而为）。"""
    try:
        cost = get_cost(result.model, result.usage.prompt_tokens, result.usage.completion_tokens)
        with SessionLocal() as db:
            db.add(
                UsageLog(
                    app=app,
                    user_id=user_id,
                    provider=result.provider,
                    model=result.model,
                    prompt_tokens=result.usage.prompt_tokens,
                    completion_tokens=result.usage.completion_tokens,
                    total_tokens=result.usage.total_tokens
                    or (result.usage.prompt_tokens + result.usage.completion_tokens),
                    cost=cost,
                    latency_ms=latency_ms,
                    placeholder=result.is_placeholder,
                )
            )
            db.commit()
    except Exception as e:  # noqa: BLE001 - 计量不得影响主流程
        logger.debug(f"用量记录跳过（DB 不可用或异常）：{e}")


def get_dashboard(db: Session, recent_limit: int = 20) -> dict:
    totals_row = db.execute(
        select(
            func.count(UsageLog.id),
            func.coalesce(func.sum(UsageLog.prompt_tokens), 0),
            func.coalesce(func.sum(UsageLog.completion_tokens), 0),
            func.coalesce(func.sum(UsageLog.total_tokens), 0),
            func.coalesce(func.sum(UsageLog.cost), 0.0),
        )
    ).one()

    by_model = db.execute(
        select(
            UsageLog.model,
            func.count(UsageLog.id),
            func.coalesce(func.sum(UsageLog.total_tokens), 0),
            func.coalesce(func.sum(UsageLog.cost), 0.0),
        ).group_by(UsageLog.model)
    ).all()

    by_app = db.execute(
        select(
            UsageLog.app,
            func.count(UsageLog.id),
            func.coalesce(func.sum(UsageLog.total_tokens), 0),
            func.coalesce(func.sum(UsageLog.cost), 0.0),
        ).group_by(UsageLog.app)
    ).all()

    recent = db.execute(
        select(UsageLog).order_by(UsageLog.ts.desc()).limit(recent_limit)
    ).scalars().all()

    return {
        "totals": {
            "calls": totals_row[0],
            "prompt_tokens": int(totals_row[1]),
            "completion_tokens": int(totals_row[2]),
            "total_tokens": int(totals_row[3]),
            "cost": round(float(totals_row[4]), 6),
        },
        "by_model": [
            {"model": m or "(unknown)", "calls": c, "total_tokens": int(t), "cost": round(float(cost), 6)}
            for m, c, t, cost in by_model
        ],
        "by_app": [
            {"app": a, "calls": c, "total_tokens": int(t), "cost": round(float(cost), 6)}
            for a, c, t, cost in by_app
        ],
        "recent": [
            {
                "ts": log.ts.isoformat() if log.ts else None,
                "app": log.app,
                "model": log.model,
                "total_tokens": log.total_tokens,
                "cost": round(log.cost, 6),
                "latency_ms": log.latency_ms,
                "placeholder": log.placeholder,
            }
            for log in recent
        ],
    }
