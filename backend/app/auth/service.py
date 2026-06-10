"""鉴权服务 [R6 · D9]"""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.models import User, UserRole
from app.auth.security import hash_password, verify_password
from app.core.config import get_settings
from app.core.logging import logger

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


def authenticate(db: Session, username: str, password: str) -> User | None:
    user = get_by_username(db, username)
    if user is None or not user.active:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user


def create_user(db: Session, username: str, password: str, role: UserRole) -> User:
    if username_exists(db, username):
        raise ValueError("用户名已存在")
    user = User(username=username, password_hash=hash_password(password), role=role, active=True)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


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
