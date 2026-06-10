"""评测与战报 API + 评分配置后台 [S3 · Checklist #18-20 / R6 · D9]

评分配置（seed / 维度 / 成交权重）属管理操作，需 admin/trainer。
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.deps import require_role
from app.db.session import get_db
from app.scoring import service
from app.scoring.schemas import (
    DealConfigRead,
    DealConfigUpdate,
    DimensionRead,
    DimensionUpdate,
    ReportResponse,
)

router = APIRouter(prefix="/scoring", tags=["scoring"])

_admin = require_role("admin", "trainer")


@router.post("/sessions/{session_id}/evaluate", response_model=ReportResponse)
def evaluate(session_id: int, review: bool = True, db: Session = Depends(get_db)):
    try:
        return service.evaluate_session(db, session_id, review=review)
    except service.ScoringError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/sessions/{session_id}/report", response_model=ReportResponse)
def get_report(session_id: int, db: Session = Depends(get_db)):
    report = service.get_report(db, session_id)
    if report is None:
        raise HTTPException(status_code=404, detail="战报不存在，请先评估")
    return report


@router.post("/dimensions/seed", response_model=list[DimensionRead], dependencies=[Depends(_admin)])
def seed_dimensions(db: Session = Depends(get_db)):
    service.ensure_seed(db)
    return service.list_dimensions(db)


@router.get("/dimensions", response_model=list[DimensionRead])
def list_dimensions(db: Session = Depends(get_db)):
    return service.list_dimensions(db)


@router.patch("/dimensions/{key}", response_model=DimensionRead, dependencies=[Depends(_admin)])
def update_dimension(key: str, payload: DimensionUpdate, db: Session = Depends(get_db)):
    row = service.update_dimension(db, key, payload.model_dump(exclude_unset=True))
    if row is None:
        raise HTTPException(status_code=404, detail="维度不存在")
    return row


@router.get("/deal-config", response_model=DealConfigRead)
def get_deal_config(db: Session = Depends(get_db)):
    service.ensure_seed(db)
    row = service.get_deal_config(db)
    if row is None:
        raise HTTPException(status_code=404, detail="成交配置不存在")
    return row


@router.patch("/deal-config", response_model=DealConfigRead, dependencies=[Depends(_admin)])
def update_deal_config(payload: DealConfigUpdate, db: Session = Depends(get_db)):
    return service.update_deal_config(db, payload.model_dump(exclude_unset=True))
