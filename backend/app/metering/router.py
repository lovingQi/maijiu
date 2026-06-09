"""计量看板 API [S4 · Checklist #23 / R6 · D9]

计量看板属管理数据，需 admin/trainer。
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.deps import require_role
from app.db.session import get_db
from app.metering.service import get_dashboard

router = APIRouter(prefix="/metering", tags=["metering"])


@router.get("/dashboard", dependencies=[Depends(require_role("admin", "trainer"))])
def dashboard(
    recent_limit: int = Query(default=20, ge=1, le=100), db: Session = Depends(get_db)
):
    return get_dashboard(db, recent_limit)
