"""计量看板 API [S4 · Checklist #23]"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.metering.service import get_dashboard

router = APIRouter(prefix="/metering", tags=["metering"])


@router.get("/dashboard")
def dashboard(
    recent_limit: int = Query(default=20, ge=1, le=100), db: Session = Depends(get_db)
):
    return get_dashboard(db, recent_limit)
