"""场景/角色服务：种子导入 + CRUD（软删除）。写操作后失效 registry 缓存。"""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.persona import registry
from app.persona.catalog import PERSONALITIES, SCENES
from app.persona.models import PersonaPersonality, PersonaScene


class PersonaError(Exception):
    """场景/角色业务错误（如 key 重复）。"""


def seed_personas(db: Session) -> None:
    """首次为空时，从 catalog 静态配置导入场景/角色（幂等）。"""
    if db.execute(select(func.count(PersonaScene.id))).scalar() == 0:
        for i, s in enumerate(SCENES.values()):
            db.add(
                PersonaScene(
                    key=s.key, name=s.name, context=s.context, sort_order=i, active=True
                )
            )
    if db.execute(select(func.count(PersonaPersonality.id))).scalar() == 0:
        for i, p in enumerate(PERSONALITIES.values()):
            db.add(
                PersonaPersonality(
                    key=p.key,
                    name=p.name,
                    description=p.description,
                    style=p.style,
                    sample_weight=p.sample_weight,
                    init_trust=p.init_trust,
                    init_emotion=p.init_emotion,
                    init_purchase_intent=p.init_purchase_intent,
                    dynamics=dict(p.dynamics),
                    sort_order=i,
                    active=True,
                )
            )
    db.commit()
    registry.invalidate()


# ---------- 场景 ----------

_SCENE_FIELDS = ("name", "context", "sort_order", "active")


def list_scenes(db: Session, include_inactive: bool = False) -> list[PersonaScene]:
    stmt = select(PersonaScene).order_by(PersonaScene.sort_order, PersonaScene.id)
    if not include_inactive:
        stmt = stmt.where(PersonaScene.active.is_(True))
    return list(db.execute(stmt).scalars().all())


def get_scene_row(db: Session, key: str) -> PersonaScene | None:
    return db.execute(select(PersonaScene).where(PersonaScene.key == key)).scalar_one_or_none()


def create_scene(db: Session, data: dict) -> PersonaScene:
    if get_scene_row(db, data["key"]) is not None:
        raise PersonaError("场景 key 已存在")
    row = PersonaScene(
        key=data["key"],
        name=data["name"],
        context=data.get("context", ""),
        sort_order=data.get("sort_order", 0),
        active=data.get("active", True),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    registry.invalidate()
    return row


def update_scene(db: Session, key: str, data: dict) -> PersonaScene | None:
    row = get_scene_row(db, key)
    if row is None:
        return None
    for f in _SCENE_FIELDS:
        if f in data and data[f] is not None:
            setattr(row, f, data[f])
    db.commit()
    db.refresh(row)
    registry.invalidate()
    return row


def delete_scene(db: Session, key: str) -> PersonaScene | None:
    """软删除：置 active=False。"""
    row = get_scene_row(db, key)
    if row is None:
        return None
    row.active = False
    db.commit()
    db.refresh(row)
    registry.invalidate()
    return row


# ---------- 角色（性格） ----------

_PERSONALITY_FIELDS = (
    "name",
    "description",
    "style",
    "sample_weight",
    "init_trust",
    "init_emotion",
    "init_purchase_intent",
    "dynamics",
    "sort_order",
    "active",
)


def list_personalities(db: Session, include_inactive: bool = False) -> list[PersonaPersonality]:
    stmt = select(PersonaPersonality).order_by(PersonaPersonality.sort_order, PersonaPersonality.id)
    if not include_inactive:
        stmt = stmt.where(PersonaPersonality.active.is_(True))
    return list(db.execute(stmt).scalars().all())


def get_personality_row(db: Session, key: str) -> PersonaPersonality | None:
    return db.execute(
        select(PersonaPersonality).where(PersonaPersonality.key == key)
    ).scalar_one_or_none()


def create_personality(db: Session, data: dict) -> PersonaPersonality:
    if get_personality_row(db, data["key"]) is not None:
        raise PersonaError("角色 key 已存在")
    row = PersonaPersonality(
        key=data["key"],
        name=data["name"],
        description=data.get("description", ""),
        style=data.get("style", ""),
        sample_weight=data.get("sample_weight", 1.0),
        init_trust=data.get("init_trust", 30),
        init_emotion=data.get("init_emotion", 50),
        init_purchase_intent=data.get("init_purchase_intent", 25),
        dynamics=data.get("dynamics") or {},
        sort_order=data.get("sort_order", 0),
        active=data.get("active", True),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    registry.invalidate()
    return row


def update_personality(db: Session, key: str, data: dict) -> PersonaPersonality | None:
    row = get_personality_row(db, key)
    if row is None:
        return None
    for f in _PERSONALITY_FIELDS:
        if f in data and data[f] is not None:
            setattr(row, f, data[f])
    db.commit()
    db.refresh(row)
    registry.invalidate()
    return row


def delete_personality(db: Session, key: str) -> PersonaPersonality | None:
    row = get_personality_row(db, key)
    if row is None:
        return None
    row.active = False
    db.commit()
    db.refresh(row)
    registry.invalidate()
    return row
