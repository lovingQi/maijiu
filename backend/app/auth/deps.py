"""鉴权依赖：当前用户 / 角色校验 [R6 · D9]"""
from __future__ import annotations

from collections.abc import Callable

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.auth.models import User
from app.auth.security import decode_token
from app.auth.service import get_by_username
from app.db.session import get_db


def _extract_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return authorization.strip()


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    token = _extract_token(authorization)
    if not token:
        raise HTTPException(status_code=401, detail="未提供凭证")
    payload = decode_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="凭证无效或已过期")
    user = get_by_username(db, payload.get("sub", ""))
    if user is None or not user.active:
        raise HTTPException(status_code=401, detail="账号不存在或被禁用")
    return user


def require_role(*roles: str) -> Callable:
    allowed = set(roles)

    def dependency(user: User = Depends(get_current_user)) -> User:
        role_value = user.role.value if hasattr(user.role, "value") else str(user.role)
        if allowed and role_value not in allowed:
            raise HTTPException(status_code=403, detail="权限不足")
        return user

    return dependency
