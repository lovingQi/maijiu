"""知识管理后台 API [S1 · Checklist #7]"""
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.knowledge import service
from app.knowledge.models import KnowledgeCategory, KnowledgeStatus
from app.knowledge.schemas import (
    KnowledgeItemCreate,
    KnowledgeItemList,
    KnowledgeItemRead,
    KnowledgeItemUpdate,
    PublishResult,
)

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


def _actor(x_actor: str | None = Header(default=None)) -> str:
    return x_actor or "system"


@router.post("/items", response_model=KnowledgeItemRead, status_code=201)
def create_item(
    payload: KnowledgeItemCreate,
    db: Session = Depends(get_db),
    actor: str = Depends(_actor),
):
    return service.create_item(db, payload, actor)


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
    actor: str = Depends(_actor),
):
    item = service.update_item(db, item_id, payload, actor)
    if item is None:
        raise HTTPException(status_code=404, detail="知识条目不存在")
    return item


@router.delete("/items/{item_id}", status_code=204)
def delete_item(item_id: int, db: Session = Depends(get_db), actor: str = Depends(_actor)):
    if not service.delete_item(db, item_id, actor):
        raise HTTPException(status_code=404, detail="知识条目不存在")


@router.post("/items/{item_id}/submit", response_model=KnowledgeItemRead)
def submit_for_review(item_id: int, db: Session = Depends(get_db), actor: str = Depends(_actor)):
    try:
        item = service.submit_for_review(db, item_id, actor)
    except service.KnowledgeError as e:
        raise HTTPException(status_code=409, detail=str(e))
    if item is None:
        raise HTTPException(status_code=404, detail="知识条目不存在")
    return item


@router.post("/items/{item_id}/publish", response_model=PublishResult)
def publish_item(item_id: int, db: Session = Depends(get_db), actor: str = Depends(_actor)):
    try:
        result = service.publish_item(db, item_id, actor)
    except service.KnowledgeError as e:
        raise HTTPException(status_code=409, detail=str(e))
    if result is None:
        raise HTTPException(status_code=404, detail="知识条目不存在")
    item, chunk_count = result
    return PublishResult(id=item.id, status=item.status, version=item.version, chunks=chunk_count)
