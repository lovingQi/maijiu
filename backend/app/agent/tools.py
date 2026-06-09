"""智能体工具集 [S2 · Checklist #12]

一期工具：知识检索。后续可扩展记忆/状态等工具。
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.retrieval.service import hybrid_search


def retrieval_tool(db: Session, query: str, top_k: int | None = None) -> list[dict]:
    """检索工具：返回 Top-K 相关知识切片。"""
    return hybrid_search(db, query, top_k)
