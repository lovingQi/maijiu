"""敏感词后台 API（admin/trainer）。"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.deps import require_role
from app.auth.models import User
from app.db.session import get_db
from app.safety import service
from app.safety.schemas import SensitiveWordCreate, SensitiveWordList, SensitiveWordRead

router = APIRouter(prefix="/safety", tags=["safety"])

_editor = require_role("admin", "trainer")


@router.get("/sensitive-words", response_model=SensitiveWordList, dependencies=[Depends(_editor)])
def list_words(db: Session = Depends(get_db)):
    total, rows = service.list_words(db)
    return SensitiveWordList(total=total, items=rows)


@router.post("/sensitive-words", response_model=SensitiveWordRead, status_code=201)
def add_word(
    payload: SensitiveWordCreate,
    db: Session = Depends(get_db),
    user: User = Depends(_editor),
):
    return service.add_word(db, payload.word, user.username)


@router.delete("/sensitive-words/{word_id}", status_code=204, dependencies=[Depends(_editor)])
def delete_word(word_id: int, db: Session = Depends(get_db)):
    if not service.delete_word(db, word_id):
        raise HTTPException(status_code=404, detail="敏感词不存在")
