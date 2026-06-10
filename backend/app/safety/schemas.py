"""内容安全 API Schemas：敏感词库。"""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class SensitiveWordCreate(BaseModel):
    word: str = Field(..., min_length=1, max_length=128)


class SensitiveWordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    word: str
    created_by: str | None = None
    created_at: datetime


class SensitiveWordList(BaseModel):
    total: int
    items: list[SensitiveWordRead]
