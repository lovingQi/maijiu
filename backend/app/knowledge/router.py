"""知识管理后台 API [S1 · Checklist #7 / R6 · D9]

写操作需 admin/trainer 角色；actor 取自登录用户。
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth.deps import require_role
from app.auth.models import User
from app.db.session import get_db
from app.knowledge import service
from app.knowledge.models import KnowledgeCategory, KnowledgeStatus
from app.knowledge.schemas import (
    AuditLogList,
    KnowledgeItemCreate,
    KnowledgeItemList,
    KnowledgeItemRead,
    KnowledgeItemUpdate,
    PublishResult,
)

router = APIRouter(prefix="/knowledge", tags=["knowledge"])

_editor = require_role("admin", "trainer")


@router.post("/items", response_model=KnowledgeItemRead, status_code=201)
def create_item(
    payload: KnowledgeItemCreate,
    db: Session = Depends(get_db),
    user: User = Depends(_editor),
):
    return service.create_item(db, payload, user.username)


@router.get("/items", response_model=KnowledgeItemList)
def list_items(
    category: KnowledgeCategory | None = None,
    status: KnowledgeStatus | None = None,
    q: str | None = None,
    limit: int = Query(default=20, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    total, items = service.list_items(
        db, category=category, status=status, q=q, limit=limit, offset=offset
    )
    return KnowledgeItemList(total=total, items=items)


@router.get("/audit-logs", response_model=AuditLogList, dependencies=[Depends(_editor)])
def list_audit_logs(
    action: str | None = None,
    target_type: str | None = None,
    actor: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    total, rows = service.list_audit(
        db, action=action, target_type=target_type, actor=actor, limit=limit, offset=offset
    )
    return AuditLogList(total=total, items=rows)


@router.get("/items/{item_id}", response_model=KnowledgeItemRead)
def get_item(item_id: int, db: Session = Depends(get_db)):
    item = service.get_item(db, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="知识条目不存在")
    return item


@router.patch("/items/{item_id}", response_model=KnowledgeItemRead)
def update_item(
    item_id: int,
    payload: KnowledgeItemUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(_editor),
):
    item = service.update_item(db, item_id, payload, user.username)
    if item is None:
        raise HTTPException(status_code=404, detail="知识条目不存在")
    return item


@router.delete("/items/{item_id}", status_code=204)
def delete_item(item_id: int, db: Session = Depends(get_db), user: User = Depends(_editor)):
    if not service.delete_item(db, item_id, user.username):
        raise HTTPException(status_code=404, detail="知识条目不存在")


@router.post("/items/{item_id}/submit", response_model=KnowledgeItemRead)
def submit_for_review(item_id: int, db: Session = Depends(get_db), user: User = Depends(_editor)):
    try:
        item = service.submit_for_review(db, item_id, user.username)
    except service.KnowledgeError as e:
        raise HTTPException(status_code=409, detail=str(e))
    if item is None:
        raise HTTPException(status_code=404, detail="知识条目不存在")
    return item


@router.post("/items/{item_id}/publish", response_model=PublishResult)
def publish_item(item_id: int, db: Session = Depends(get_db), user: User = Depends(_editor)):
    try:
        result = service.publish_item(db, item_id, user.username)
    except service.KnowledgeError as e:
        raise HTTPException(status_code=409, detail=str(e))
    if result is None:
        raise HTTPException(status_code=404, detail="知识条目不存在")
    item, chunk_count = result
    return PublishResult(id=item.id, status=item.status, version=item.version, chunks=chunk_count)
