"""问答应用 API（物料问答，复用知识底座）[S2 · Checklist #12/#16]"""
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agent.react import answer_question
from app.auth.deps import get_current_user
from app.cache.rate_limit import rate_limiter
from app.db.session import get_db

router = APIRouter(prefix="/qa", tags=["qa"])


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1)
    top_k: int | None = Field(default=None, ge=1, le=20)
    model: str | None = Field(default=None, description="本次使用的模型 id；留空用默认主力")
    thinking: bool = Field(default=False, description="是否开启思考模式（仅支持思考的模型有效）")


class Source(BaseModel):
    chunk_id: int
    item_id: int
    title: str


class AskResponse(BaseModel):
    answer: str
    grounded: bool
    blocked: bool = False
    sources: list[Source] = []
    trace: list[dict] = []
    cached: bool = False


@router.post(
    "/ask",
    response_model=AskResponse,
    dependencies=[Depends(get_current_user), Depends(rate_limiter("qa", 30, 60))],
)
def ask(payload: AskRequest, include_trace: bool = Query(default=False), db: Session = Depends(get_db)):
    result = answer_question(db, payload.question, payload.top_k, payload.model, payload.thinking)
    if not include_trace:
        result["trace"] = []
    return AskResponse(**result)
