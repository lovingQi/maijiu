"""知识条目 CRUD + 发布生效工作流 + 操作日志 [S1 · Checklist #7]"""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.knowledge.ingest import ingest_item
from app.knowledge.models import AuditLog, KnowledgeChunk, KnowledgeItem, KnowledgeStatus
from app.knowledge.schemas import KnowledgeItemCreate, KnowledgeItemUpdate


class KnowledgeError(Exception):
    """业务异常（如状态流转非法）。"""


def _snapshot(item: KnowledgeItem) -> dict:
    return {
        "id": item.id,
        "category": item.category.value,
        "title": item.title,
        "status": item.status.value,
        "version": item.version,
    }


def write_audit(
    db: Session,
    *,
    actor: str,
    action: str,
    target_id: str | None,
    before: dict | None = None,
    after: dict | None = None,
    target_type: str = "knowledge_item",
) -> None:
    db.add(
        AuditLog(
            actor=actor,
            action=action,
            target_type=target_type,
            target_id=target_id,
            before=before,
            after=after,
        )
    )


def create_item(db: Session, payload: KnowledgeItemCreate, actor: str = "system") -> KnowledgeItem:
    item = KnowledgeItem(
        category=payload.category,
        title=payload.title,
        body=payload.body,
        attrs=payload.attrs,
        tags=payload.tags,
        product_ref=payload.product_ref,
        source=payload.source,
        status=KnowledgeStatus.draft,
        version=1,
        updated_by=actor,
    )
    db.add(item)
    db.flush()
    write_audit(db, actor=actor, action="create", target_id=str(item.id), after=_snapshot(item))
    db.commit()
    db.refresh(item)
    return item


def get_item(db: Session, item_id: int) -> KnowledgeItem | None:
    return db.get(KnowledgeItem, item_id)


def list_items(
    db: Session,
    *,
    category=None,
    status=None,
    q: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[int, list[KnowledgeItem]]:
    stmt = select(KnowledgeItem)
    count_stmt = select(func.count(KnowledgeItem.id))
    if category is not None:
        stmt = stmt.where(KnowledgeItem.category == category)
        count_stmt = count_stmt.where(KnowledgeItem.category == category)
    if status is not None:
        stmt = stmt.where(KnowledgeItem.status == status)
        count_stmt = count_stmt.where(KnowledgeItem.status == status)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(KnowledgeItem.title.ilike(like))
        count_stmt = count_stmt.where(KnowledgeItem.title.ilike(like))
    total = db.execute(count_stmt).scalar_one()
    stmt = stmt.order_by(KnowledgeItem.updated_at.desc()).limit(limit).offset(offset)
    items = list(db.execute(stmt).scalars().all())
    return total, items


def update_item(
    db: Session, item_id: int, payload: KnowledgeItemUpdate, actor: str = "system"
) -> KnowledgeItem | None:
    item = db.get(KnowledgeItem, item_id)
    if item is None:
        return None
    before = _snapshot(item)
    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        setattr(item, field, value)
    item.updated_by = actor
    # 已发布条目被编辑后回到草稿，需重新发布才生效（保证线上口径稳定）
    if item.status == KnowledgeStatus.published:
        item.status = KnowledgeStatus.draft
    db.flush()
    write_audit(db, actor=actor, action="update", target_id=str(item.id), before=before, after=_snapshot(item))
    db.commit()
    db.refresh(item)
    return item


def submit_for_review(db: Session, item_id: int, actor: str = "system") -> KnowledgeItem | None:
    item = db.get(KnowledgeItem, item_id)
    if item is None:
        return None
    if item.status not in (KnowledgeStatus.draft, KnowledgeStatus.archived):
        raise KnowledgeError(f"状态 {item.status.value} 不可提审")
    before = _snapshot(item)
    item.status = KnowledgeStatus.review
    item.updated_by = actor
    db.flush()
    write_audit(db, actor=actor, action="submit_review", target_id=str(item.id), before=before, after=_snapshot(item))
    db.commit()
    db.refresh(item)
    return item


def publish_item(db: Session, item_id: int, actor: str = "system") -> tuple[KnowledgeItem, int] | None:
    """发布生效：状态置 published，版本号 +1，重建切片与向量。"""
    item = db.get(KnowledgeItem, item_id)
    if item is None:
        return None
    if item.status == KnowledgeStatus.published:
        raise KnowledgeError("条目已是发布状态")
    before = _snapshot(item)
    item.status = KnowledgeStatus.published
    item.version += 1
    item.updated_by = actor
    db.flush()
    chunk_count = ingest_item(db, item)
    write_audit(db, actor=actor, action="publish", target_id=str(item.id), before=before, after=_snapshot(item))
    db.commit()
    db.refresh(item)
    return item, chunk_count


def list_audit(
    db: Session,
    *,
    action: str | None = None,
    target_type: str | None = None,
    actor: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[int, list[AuditLog]]:
    stmt = select(AuditLog)
    count_stmt = select(func.count(AuditLog.id))
    filters = []
    if action:
        filters.append(AuditLog.action == action)
    if target_type:
        filters.append(AuditLog.target_type == target_type)
    if actor:
        filters.append(AuditLog.actor == actor)
    for f in filters:
        stmt = stmt.where(f)
        count_stmt = count_stmt.where(f)
    total = db.execute(count_stmt).scalar_one()
    stmt = stmt.order_by(AuditLog.ts.desc()).limit(limit).offset(offset)
    rows = list(db.execute(stmt).scalars().all())
    return total, rows


def delete_item(db: Session, item_id: int, actor: str = "system") -> bool:
    item = db.get(KnowledgeItem, item_id)
    if item is None:
        return False
    before = _snapshot(item)
    db.delete(item)  # 级联删除切片
    write_audit(db, actor=actor, action="delete", target_id=str(item_id), before=before)
    db.commit()
    return True
