"""知识底座 Pydantic Schemas [S1 · Checklist #6]"""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.knowledge.models import KnowledgeCategory, KnowledgeStatus


class KnowledgeItemBase(BaseModel):
    category: KnowledgeCategory
    title: str = Field(..., min_length=1, max_length=512)
    body: str = ""
    attrs: dict = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)
    product_ref: str | None = None
    source: str | None = None


class KnowledgeItemCreate(KnowledgeItemBase):
    pass


class KnowledgeItemUpdate(BaseModel):
    category: KnowledgeCategory | None = None
    title: str | None = Field(default=None, min_length=1, max_length=512)
    body: str | None = None
    attrs: dict | None = None
    tags: list[str] | None = None
    product_ref: str | None = None
    source: str | None = None


class KnowledgeItemRead(KnowledgeItemBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    version: int
    status: KnowledgeStatus
    updated_by: str | None = None
    created_at: datetime
    updated_at: datetime


class KnowledgeItemList(BaseModel):
    total: int
    items: list[KnowledgeItemRead]


class PublishResult(BaseModel):
    id: int
    status: KnowledgeStatus
    version: int
    chunks: int


class SearchResultItem(BaseModel):
    chunk_id: int
    item_id: int
    title: str
    category: KnowledgeCategory
    content: str
    score: float
    meta: dict = Field(default_factory=dict)


class SearchResponse(BaseModel):
    query: str
    top_k: int
    results: list[SearchResultItem]
