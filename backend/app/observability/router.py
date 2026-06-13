"""系统错误日志 / 日志总开关 API（仅 admin）。"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.deps import require_role
from app.db.session import get_db
from app.observability import service
from app.observability.schemas import (
    ErrorLogList,
    LoggingStatusRead,
    LoggingStatusUpdate,
)

router = APIRouter(prefix="/admin", tags=["observability"])

_admin = require_role("admin")


@router.get("/logging", response_model=LoggingStatusRead, dependencies=[Depends(_admin)])
def get_logging_status():
    return LoggingStatusRead(enabled=service.read_log_enabled())


@router.put("/logging", response_model=LoggingStatusRead, dependencies=[Depends(_admin)])
def put_logging_status(payload: LoggingStatusUpdate):
    service.write_log_enabled(payload.enabled)
    return LoggingStatusRead(enabled=service.read_log_enabled())


@router.get("/error-logs", response_model=ErrorLogList, dependencies=[Depends(_admin)])
def list_error_logs(
    level: str | None = None,
    request_id: str | None = None,
    q: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    total, rows = service.list_error_logs(
        db, level=level, request_id=request_id, q=q, limit=limit, offset=offset
    )
    return ErrorLogList(total=total, items=rows)
