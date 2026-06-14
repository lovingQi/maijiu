"""场景/角色 CRUD API。

- 读：任意登录用户（供场景库/角色库浏览与下拉）。
- 写：admin/trainer（软删除）。写后失效 registry 缓存（见 service）。
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user, require_role
from app.db.session import get_db
from app.persona import service
from app.persona.schemas import (
    PersonalityCreate,
    PersonalityRead,
    PersonalityUpdate,
    SceneCreate,
    SceneRead,
    SceneUpdate,
)

router = APIRouter(prefix="/personas", tags=["personas"])

_manager = require_role("admin", "trainer")


# ---------- 场景 ----------


@router.get("/scenes", response_model=list[SceneRead], dependencies=[Depends(get_current_user)])
def list_scenes(include_inactive: bool = Query(default=False), db: Session = Depends(get_db)):
    return service.list_scenes(db, include_inactive=include_inactive)


@router.post(
    "/scenes", response_model=SceneRead, status_code=201, dependencies=[Depends(_manager)]
)
def create_scene(payload: SceneCreate, db: Session = Depends(get_db)):
    try:
        return service.create_scene(db, payload.model_dump())
    except service.PersonaError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.patch("/scenes/{key}", response_model=SceneRead, dependencies=[Depends(_manager)])
def update_scene(key: str, payload: SceneUpdate, db: Session = Depends(get_db)):
    row = service.update_scene(db, key, payload.model_dump(exclude_unset=True))
    if row is None:
        raise HTTPException(status_code=404, detail="场景不存在")
    return row


@router.delete("/scenes/{key}", response_model=SceneRead, dependencies=[Depends(_manager)])
def delete_scene(key: str, db: Session = Depends(get_db)):
    row = service.delete_scene(db, key)
    if row is None:
        raise HTTPException(status_code=404, detail="场景不存在")
    return row


# ---------- 角色（性格） ----------


@router.get(
    "/personalities", response_model=list[PersonalityRead], dependencies=[Depends(get_current_user)]
)
def list_personalities(include_inactive: bool = Query(default=False), db: Session = Depends(get_db)):
    return service.list_personalities(db, include_inactive=include_inactive)


@router.post(
    "/personalities",
    response_model=PersonalityRead,
    status_code=201,
    dependencies=[Depends(_manager)],
)
def create_personality(payload: PersonalityCreate, db: Session = Depends(get_db)):
    try:
        return service.create_personality(db, payload.model_dump())
    except service.PersonaError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.patch(
    "/personalities/{key}", response_model=PersonalityRead, dependencies=[Depends(_manager)]
)
def update_personality(key: str, payload: PersonalityUpdate, db: Session = Depends(get_db)):
    row = service.update_personality(db, key, payload.model_dump(exclude_unset=True))
    if row is None:
        raise HTTPException(status_code=404, detail="角色不存在")
    return row


@router.delete(
    "/personalities/{key}", response_model=PersonalityRead, dependencies=[Depends(_manager)]
)
def delete_personality(key: str, db: Session = Depends(get_db)):
    row = service.delete_personality(db, key)
    if row is None:
        raise HTTPException(status_code=404, detail="角色不存在")
    return row
