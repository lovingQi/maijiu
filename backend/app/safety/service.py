"""敏感词库服务：CRUD + 刷新到内存审核器。

库内敏感词与内置 DEFAULT_SENSITIVE_WORDS 合并后注入 ContentSafety 单例；
增删后即时刷新，应用启动时由 main.lifespan 调用 reload_into_safety 预热。
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.safety.filter import DEFAULT_SENSITIVE_WORDS, get_content_safety
from app.safety.models import SensitiveWord


def list_words(db: Session) -> tuple[int, list[SensitiveWord]]:
    rows = list(
        db.execute(select(SensitiveWord).order_by(SensitiveWord.created_at.desc())).scalars().all()
    )
    return len(rows), rows


def add_word(db: Session, word: str, actor: str = "system") -> SensitiveWord:
    word = word.strip()
    existing = db.execute(
        select(SensitiveWord).where(SensitiveWord.word == word)
    ).scalars().first()
    if existing is not None:
        return existing
    row = SensitiveWord(word=word, created_by=actor)
    db.add(row)
    db.commit()
    db.refresh(row)
    reload_into_safety(db)
    return row


def delete_word(db: Session, word_id: int) -> bool:
    row = db.get(SensitiveWord, word_id)
    if row is None:
        return False
    db.delete(row)
    db.commit()
    reload_into_safety(db)
    return True


def reload_into_safety(db: Session) -> None:
    stored = {r.word for r in db.execute(select(SensitiveWord)).scalars().all()}
    get_content_safety().set_words(set(DEFAULT_SENSITIVE_WORDS) | stored)
