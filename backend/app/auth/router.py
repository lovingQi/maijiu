"""鉴权 API [R6 · D9]"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import service
from app.auth.deps import get_current_user
from app.auth.models import User
from app.auth.schemas import LoginRequest, TokenResponse, UserRead
from app.auth.security import create_access_token
from app.db.session import get_db

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    service.ensure_default_admin(db)
    user = service.authenticate(db, payload.username, payload.password)
    if user is None:
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    role = user.role.value if hasattr(user.role, "value") else str(user.role)
    token = create_access_token(user.username, role)
    return TokenResponse(access_token=token, role=role, username=user.username)


@router.get("/me", response_model=UserRead)
def me(user: User = Depends(get_current_user)):
    role = user.role.value if hasattr(user.role, "value") else str(user.role)
    return UserRead(id=user.id, username=user.username, role=role, active=user.active)
