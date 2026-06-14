"""鉴权 API [R6 · D9]"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import service
from app.auth.deps import get_current_user, require_role
from app.auth.models import FEATURE_AI_COACH, User, UserRole
from app.auth.schemas import (
    ActiveUpdate,
    AvatarUpdate,
    FeatureUpdate,
    LoginRequest,
    PasswordReset,
    RoleUpdate,
    TokenResponse,
    UserCreate,
    UserList,
    UserRead,
)
from app.auth.security import create_access_token
from app.db.session import get_db

router = APIRouter(prefix="/auth", tags=["auth"])

_admin = require_role("admin")


def _parse_role(role: str) -> UserRole:
    try:
        return UserRole(role)
    except ValueError:
        raise HTTPException(status_code=400, detail="角色非法（仅 admin / trainer / sales）")


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    service.ensure_default_admin(db)
    user = service.authenticate(db, payload.username, payload.password)
    if user is None:
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    role = user.role.value if hasattr(user.role, "value") else str(user.role)
    token = create_access_token(user.username, role)
    return TokenResponse(
        access_token=token,
        role=role,
        username=user.username,
        onboarded=user.onboarded,
        avatar=user.avatar,
    )


@router.get("/me", response_model=UserRead)
def me(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    role = user.role.value if hasattr(user.role, "value") else str(user.role)
    return UserRead(
        id=user.id,
        username=user.username,
        role=role,
        active=user.active,
        onboarded=user.onboarded,
        ai_coach=service.is_feature_enabled(db, user.username, FEATURE_AI_COACH),
        avatar=user.avatar,
    )


@router.post("/me/avatar", response_model=UserRead)
def set_my_avatar(
    payload: AvatarUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        service.validate_avatar(payload.avatar)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    u = service.set_avatar(db, user, payload.avatar)
    role = u.role.value if hasattr(u.role, "value") else str(u.role)
    return UserRead(
        id=u.id,
        username=u.username,
        role=role,
        active=u.active,
        onboarded=u.onboarded,
        ai_coach=service.is_feature_enabled(db, u.username, FEATURE_AI_COACH),
        avatar=u.avatar,
    )


@router.get("/avatars")
def list_avatars(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return {"items": service.list_avatars(db)}


@router.post("/me/onboarded", response_model=UserRead)
def mark_onboarded(
    db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    u = service.set_onboarded(db, user, True)
    role = u.role.value if hasattr(u.role, "value") else str(u.role)
    return UserRead(
        id=u.id, username=u.username, role=role, active=u.active, onboarded=u.onboarded
    )


# ===== 用户管理（仅 admin）=====


@router.get("/users", response_model=UserList, dependencies=[Depends(_admin)])
def list_users(db: Session = Depends(get_db)):
    rows = service.list_users(db)
    items = [
        UserRead(
            id=u.id,
            username=u.username,
            role=u.role.value if hasattr(u.role, "value") else str(u.role),
            active=u.active,
            onboarded=u.onboarded,
            ai_coach=service.is_feature_enabled(db, u.username, FEATURE_AI_COACH),
            avatar=u.avatar,
        )
        for u in rows
    ]
    return UserList(total=len(items), items=items)


@router.patch("/users/{user_id}/avatar", response_model=UserRead, dependencies=[Depends(_admin)])
def set_user_avatar(user_id: int, payload: AvatarUpdate, db: Session = Depends(get_db)):
    target = service.get_by_id(db, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    try:
        service.validate_avatar(payload.avatar)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    u = service.set_avatar(db, target, payload.avatar)
    role = u.role.value if hasattr(u.role, "value") else str(u.role)
    return UserRead(
        id=u.id,
        username=u.username,
        role=role,
        active=u.active,
        onboarded=u.onboarded,
        ai_coach=service.is_feature_enabled(db, u.username, FEATURE_AI_COACH),
        avatar=u.avatar,
    )


@router.post("/users", response_model=UserRead, status_code=201, dependencies=[Depends(_admin)])
def create_user(payload: UserCreate, db: Session = Depends(get_db)):
    role = _parse_role(payload.role)
    try:
        return service.create_user(db, payload.username, payload.password, role)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.patch(
    "/users/{user_id}/password", response_model=UserRead, dependencies=[Depends(_admin)]
)
def reset_password(user_id: int, payload: PasswordReset, db: Session = Depends(get_db)):
    target = service.get_by_id(db, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    return service.set_password(db, target, payload.password)


@router.patch("/users/{user_id}/role", response_model=UserRead)
def update_role(
    user_id: int,
    payload: RoleUpdate,
    db: Session = Depends(get_db),
    current: User = Depends(_admin),
):
    target = service.get_by_id(db, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    new_role = _parse_role(payload.role)
    # 自我保护：不可降级自己；不可降级最后一个可用 admin
    if target.id == current.id and new_role != UserRole.admin:
        raise HTTPException(status_code=400, detail="不能修改自己的管理员角色")
    if (
        target.role == UserRole.admin
        and new_role != UserRole.admin
        and service.count_active_admins(db, exclude_id=target.id) == 0
    ):
        raise HTTPException(status_code=400, detail="必须至少保留一个可用管理员")
    return service.set_role(db, target, new_role)


@router.patch("/users/{user_id}/active", response_model=UserRead)
def update_active(
    user_id: int,
    payload: ActiveUpdate,
    db: Session = Depends(get_db),
    current: User = Depends(_admin),
):
    target = service.get_by_id(db, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    # 自我保护：不可停用自己；不可停用最后一个可用 admin
    if not payload.active:
        if target.id == current.id:
            raise HTTPException(status_code=400, detail="不能停用自己")
        if (
            target.role == UserRole.admin
            and service.count_active_admins(db, exclude_id=target.id) == 0
        ):
            raise HTTPException(status_code=400, detail="必须至少保留一个可用管理员")
    return service.set_active(db, target, payload.active)


@router.patch("/users/{user_id}/feature", response_model=UserRead, dependencies=[Depends(_admin)])
def update_feature(user_id: int, payload: FeatureUpdate, db: Session = Depends(get_db)):
    target = service.get_by_id(db, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    service.set_feature_flag(db, target.username, payload.feature, payload.enabled)
    role = target.role.value if hasattr(target.role, "value") else str(target.role)
    return UserRead(
        id=target.id,
        username=target.username,
        role=role,
        active=target.active,
        onboarded=target.onboarded,
        ai_coach=service.is_feature_enabled(db, target.username, FEATURE_AI_COACH),
    )


@router.delete("/users/{user_id}", status_code=204)
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    current: User = Depends(_admin),
):
    target = service.get_by_id(db, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    # 自我保护：不可删除自己；不可删除最后一个可用 admin
    if target.id == current.id:
        raise HTTPException(status_code=400, detail="不能删除自己")
    if (
        target.role == UserRole.admin
        and service.count_active_admins(db, exclude_id=target.id) == 0
    ):
        raise HTTPException(status_code=400, detail="必须至少保留一个可用管理员")
    service.delete_user(db, target, current.username)
