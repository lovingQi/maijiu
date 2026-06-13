"""系统错误日志服务：DB sink 写入、节流清理、查询；日志总开关读写。"""
from __future__ import annotations

import json
import os
import traceback as tb_module
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.observability.models import ErrorLog

# 上次清理时间（节流：距上次 >1 天才真正执行一次 DELETE）
_last_purge: datetime | None = None


def _json_safe_extra(extra: dict | None) -> dict | None:
    """去掉 request_id，并把非 JSON 安全的值转成字符串。"""
    if not extra:
        return None
    out: dict = {}
    for k, v in extra.items():
        if k == "request_id":
            continue
        try:
            json.dumps(v)
            out[k] = v
        except (TypeError, ValueError):
            out[k] = str(v)
    return out or None


def write_error_log_record(record: dict) -> None:
    """从 loguru record 提取字段写入 error_log；随后做节流清理。全程吞错、绝不调用 logger。"""
    from app.db.session import SessionLocal

    exc = record.get("exception")
    tb_text = None
    if exc is not None:
        try:
            tb_text = "".join(tb_module.format_exception(exc.type, exc.value, exc.traceback))
        except Exception:  # noqa: BLE001
            tb_text = None

    db = SessionLocal()
    try:
        db.add(
            ErrorLog(
                ts=record["time"],
                level=record["level"].name,
                logger_name=record["name"] or "",
                module=record["module"] or "",
                func=record["function"] or "",
                line=record["line"] or 0,
                message=record["message"] or "",
                request_id=record["extra"].get("request_id"),
                traceback=tb_text,
                extra=_json_safe_extra(record.get("extra")),
            )
        )
        db.commit()
        _maybe_purge(db)
    except Exception:  # noqa: BLE001
        try:
            db.rollback()
        except Exception:  # noqa: BLE001
            pass
    finally:
        db.close()


def _maybe_purge(db: Session) -> None:
    global _last_purge
    now = datetime.now(timezone.utc)
    if _last_purge is not None and (now - _last_purge) < timedelta(days=1):
        return
    try:
        purge_old_error_logs(db, get_settings().log_error_retention_days)
        _last_purge = now
    except Exception:  # noqa: BLE001
        pass


def purge_old_error_logs(db: Session, days: int) -> int:
    """删除超过保留期的错误记录，返回删除行数。"""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    result = db.execute(delete(ErrorLog).where(ErrorLog.ts < cutoff))
    db.commit()
    return result.rowcount or 0


def list_error_logs(
    db: Session,
    *,
    level: str | None = None,
    request_id: str | None = None,
    q: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[int, list[ErrorLog]]:
    stmt = select(ErrorLog)
    count_stmt = select(func.count(ErrorLog.id))
    filters = []
    if level:
        filters.append(ErrorLog.level == level)
    if request_id:
        filters.append(ErrorLog.request_id == request_id)
    if q:
        filters.append(ErrorLog.message.ilike(f"%{q}%"))
    for f in filters:
        stmt = stmt.where(f)
        count_stmt = count_stmt.where(f)
    total = db.execute(count_stmt).scalar_one()
    stmt = stmt.order_by(ErrorLog.ts.desc()).limit(limit).offset(offset)
    rows = list(db.execute(stmt).scalars().all())
    return total, rows


def read_log_enabled() -> bool:
    from app.core.logging import is_logging_enabled

    return is_logging_enabled()


def write_log_enabled(enabled: bool) -> None:
    """写回 .env LOG_ENABLED + 更新 os.environ/settings + 即时切换运行时状态。"""
    from app.admin_config.service import _env_path, _set_env_vars
    from app.core.logging import logger, set_logging_enabled

    val = "true" if enabled else "false"
    _set_env_vars(str(_env_path()), {"LOG_ENABLED": val})
    os.environ["LOG_ENABLED"] = val
    get_settings().log_enabled = enabled
    set_logging_enabled(enabled)
    logger.info("日志总开关已切换为：%s", "开启" if enabled else "关闭")
