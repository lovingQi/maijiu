"""场景/角色内存缓存（读 DB，供陪练实时链路与各消费点使用）。

- 首次访问惰性加载；CRUD 写入后 invalidate() 置空，下次自动重载。
- 缓存含全部行（active+inactive）用于按 key 反查历史名称；
  active_* 仅返回启用项，供抽样与下拉菜单。
- 复用 catalog.py 的 Scene / PersonalityVariant dataclass 作为内存形态。
"""
from __future__ import annotations

from sqlalchemy import select

from app.db.session import SessionLocal
from app.persona.catalog import PersonalityVariant, Scene
from app.persona.models import PersonaPersonality, PersonaScene

_scenes: dict[str, Scene] | None = None
_personalities: dict[str, PersonalityVariant] | None = None
_active_scene_keys: set[str] = set()
_active_personality_keys: set[str] = set()


def _row_to_scene(r: PersonaScene) -> Scene:
    return Scene(key=r.key, name=r.name, context=r.context)


def _row_to_personality(r: PersonaPersonality) -> PersonalityVariant:
    return PersonalityVariant(
        key=r.key,
        name=r.name,
        sample_weight=r.sample_weight,
        description=r.description,
        style=r.style,
        init_trust=r.init_trust,
        init_emotion=r.init_emotion,
        init_purchase_intent=r.init_purchase_intent,
        dynamics=dict(r.dynamics or {}),
    )


def _load() -> None:
    global _scenes, _personalities, _active_scene_keys, _active_personality_keys
    with SessionLocal() as db:
        srows = (
            db.execute(select(PersonaScene).order_by(PersonaScene.sort_order, PersonaScene.id))
            .scalars()
            .all()
        )
        prows = (
            db.execute(
                select(PersonaPersonality).order_by(
                    PersonaPersonality.sort_order, PersonaPersonality.id
                )
            )
            .scalars()
            .all()
        )
    _scenes = {r.key: _row_to_scene(r) for r in srows}
    _personalities = {r.key: _row_to_personality(r) for r in prows}
    _active_scene_keys = {r.key for r in srows if r.active}
    _active_personality_keys = {r.key for r in prows if r.active}


def _ensure() -> None:
    if _scenes is None or _personalities is None:
        _load()


def invalidate() -> None:
    """CRUD 写入后调用：下次访问重载缓存。"""
    global _scenes, _personalities
    _scenes = None
    _personalities = None


def get_scene(key: str) -> Scene | None:
    _ensure()
    return _scenes.get(key) if _scenes else None


def get_personality(key: str) -> PersonalityVariant | None:
    _ensure()
    return _personalities.get(key) if _personalities else None


def active_scenes() -> list[Scene]:
    _ensure()
    return [s for k, s in (_scenes or {}).items() if k in _active_scene_keys]


def active_personalities() -> list[PersonalityVariant]:
    _ensure()
    return [p for k, p in (_personalities or {}).items() if k in _active_personality_keys]
