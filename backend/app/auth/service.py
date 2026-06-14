"""鉴权服务 [R6 · D9]"""
from __future__ import annotations

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.auth.models import User, UserFeatureFlag, UserRole
from app.auth.security import hash_password, verify_password
from app.capability.models import TrainingAssignment
from app.core.config import get_settings
from app.core.logging import logger
from app.knowledge.models import AuditLog
from app.metering.models import UsageLog
from app.practice.models import PracticeSession

settings = get_settings()


def get_by_username(db: Session, username: str) -> User | None:
    return db.execute(select(User).where(User.username == username)).scalars().first()


def get_by_id(db: Session, user_id: int) -> User | None:
    return db.get(User, user_id)


def username_exists(db: Session, username: str) -> bool:
    return get_by_username(db, username) is not None


def list_users(db: Session) -> list[User]:
    return list(db.execute(select(User).order_by(User.id)).scalars().all())


def count_active_admins(db: Session, exclude_id: int | None = None) -> int:
    stmt = select(func.count(User.id)).where(
        User.role == UserRole.admin, User.active.is_(True)
    )
    if exclude_id is not None:
        stmt = stmt.where(User.id != exclude_id)
    return db.execute(stmt).scalar_one()


def set_password(db: Session, user: User, password: str) -> User:
    user.password_hash = hash_password(password)
    db.commit()
    db.refresh(user)
    return user


def set_active(db: Session, user: User, active: bool) -> User:
    user.active = active
    db.commit()
    db.refresh(user)
    return user


def set_role(db: Session, user: User, role: UserRole) -> User:
    user.role = role
    db.commit()
    db.refresh(user)
    return user


def set_onboarded(db: Session, user: User, value: bool = True) -> User:
    user.onboarded = value
    db.commit()
    db.refresh(user)
    return user


_AVATAR_PREFIXES = (
    "data:image/png;base64,",
    "data:image/jpeg;base64,",
    "data:image/webp;base64,",
)


def validate_avatar(value: str | None) -> None:
    """校验头像 data-url：None 放行（清除）；否则须为 png/jpeg/webp 的 base64 且 ≤ 700KB 文本。"""
    if value is None:
        return
    if not isinstance(value, str) or not value.startswith(_AVATAR_PREFIXES):
        raise ValueError("头像格式不支持（仅 png/jpeg/webp）")
    if len(value) > 700_000:
        raise ValueError("头像过大，请压缩后再上传")


def set_avatar(db: Session, user: User, avatar: str | None) -> User:
    user.avatar = avatar
    db.commit()
    db.refresh(user)
    return user


def list_avatars(db: Session) -> dict[str, str]:
    """返回有头像的启用用户的 {用户名: data-url} 映射。"""
    rows = db.execute(
        select(User.username, User.avatar).where(
            User.active.is_(True), User.avatar.is_not(None)
        )
    ).all()
    return {u: a for u, a in rows if a}


def is_feature_enabled(db: Session, username: str, feature: str) -> bool:
    """该用户某功能是否开启（无记录视为关闭）。"""
    row = db.execute(
        select(UserFeatureFlag).where(
            UserFeatureFlag.username == username, UserFeatureFlag.feature == feature
        )
    ).scalars().first()
    return bool(row and row.enabled)


def get_features(db: Session, username: str) -> dict[str, bool]:
    """返回该用户的全部功能开关映射。"""
    rows = db.execute(
        select(UserFeatureFlag).where(UserFeatureFlag.username == username)
    ).scalars().all()
    return {r.feature: r.enabled for r in rows}


def set_feature_flag(db: Session, username: str, feature: str, enabled: bool) -> None:
    """设置某用户某功能开关（upsert）。"""
    row = db.execute(
        select(UserFeatureFlag).where(
            UserFeatureFlag.username == username, UserFeatureFlag.feature == feature
        )
    ).scalars().first()
    if row is None:
        db.add(UserFeatureFlag(username=username, feature=feature, enabled=enabled))
    else:
        row.enabled = enabled
    db.commit()


def authenticate(db: Session, username: str, password: str) -> User | None:
    username = username.strip()
    user = get_by_username(db, username)
    if user is None or not user.active:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user


def create_user(db: Session, username: str, password: str, role: UserRole) -> User:
    username = username.strip()
    if username_exists(db, username):
        raise ValueError("用户名已存在")
    user = User(username=username, password_hash=hash_password(password), role=role, active=True)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def delete_user(db: Session, user: User, actor: str) -> None:
    """彻底删除用户及其名下全部历史数据（单事务）。

    practice_session 的子表 turn / score_result / war_report 由 PostgreSQL
    外键 ON DELETE CASCADE 自动级联清理。
    """
    username = user.username
    role_value = user.role.value if hasattr(user.role, "value") else str(user.role)
    active_value = user.active
    user_id = user.id

    sessions_deleted = db.execute(
        delete(PracticeSession).where(PracticeSession.user_id == username),
        execution_options={"synchronize_session": False},
    ).rowcount
    assignments_deleted = db.execute(
        delete(TrainingAssignment).where(TrainingAssignment.sales_username == username),
        execution_options={"synchronize_session": False},
    ).rowcount
    usage_logs_deleted = db.execute(
        delete(UsageLog).where(UsageLog.user_id == username),
        execution_options={"synchronize_session": False},
    ).rowcount
    flags_deleted = db.execute(
        delete(UserFeatureFlag).where(UserFeatureFlag.username == username),
        execution_options={"synchronize_session": False},
    ).rowcount

    db.add(
        AuditLog(
            actor=actor,
            action="delete",
            target_type="app_user",
            target_id=str(user_id),
            before={
                "username": username,
                "role": role_value,
                "active": active_value,
                "sessions_deleted": sessions_deleted,
                "assignments_deleted": assignments_deleted,
                "usage_logs_deleted": usage_logs_deleted,
                "flags_deleted": flags_deleted,
            },
        )
    )
    db.delete(user)
    db.commit()


def ensure_default_admin(db: Session) -> None:
    """首次运行注入默认管理员账号。"""
    has_any = db.execute(select(User.id).limit(1)).first()
    if has_any:
        return
    create_user(
        db,
        settings.auth_default_admin_username,
        settings.auth_default_admin_password,
        UserRole.admin,
    )
    logger.warning(
        "已创建默认管理员账号 %s，请登录后立即修改密码！",
        settings.auth_default_admin_username,
    )
