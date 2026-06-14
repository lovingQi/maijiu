"""首页概览 API（按角色 + 统计周期聚合，任意登录用户可访问）。"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.auth.models import User
from app.db.session import get_db
from app.overview import service

router = APIRouter(prefix="/overview", tags=["overview"])


@router.get("")
def get_overview(
    period: str = Query("month"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return service.build_overview(db, user, period=period)


@router.get("/trend")
def get_trend(
    days: int = Query(7),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return {"items": service.build_trend(db, user, days=days)}
