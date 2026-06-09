"""检索 API [S1 · Checklist #9]"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.knowledge.schemas import SearchResponse, SearchResultItem
from app.retrieval.service import hybrid_search

router = APIRouter(prefix="/retrieval", tags=["retrieval"])


@router.get("/search", response_model=SearchResponse)
def search(
    q: str = Query(..., min_length=1, description="查询语句"),
    top_k: int | None = Query(default=None, ge=1, le=50),
    db: Session = Depends(get_db),
):
    results = hybrid_search(db, q, top_k)
    return SearchResponse(
        query=q,
        top_k=top_k or len(results),
        results=[SearchResultItem(**r) for r in results],
    )
