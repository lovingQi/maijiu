"""混合检索服务 [S1 · Checklist #9]

向量召回 + 关键词召回 -> RRF 融合 -> 重排 -> Top-K。
仅检索已发布（published）的知识。
"""
from __future__ import annotations

import re

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import logger
from app.knowledge.models import KnowledgeChunk, KnowledgeItem, KnowledgeStatus
from app.retrieval.embeddings import get_embedding_provider
from app.retrieval.fusion import rrf_fuse
from app.retrieval.rerank import get_reranker

settings = get_settings()

_MAX_TERMS = 12
# 关键词检索后端：pg_trgm（word_similarity）；不可用时自动降级 ILIKE
KEYWORD_BACKEND = "pg_trgm"
_TRGM_MIN_SIMILARITY = 0.1


def _extract_terms(query: str) -> list[str]:
    """从查询中抽取关键词：英文/数字按词；中文取整词 + 2-gram。"""
    raw = [t for t in re.split(r"[\s,，、。.;；:：?？!！]+", query) if t]
    terms: list[str] = []
    seen: set[str] = set()

    def _add(term: str) -> None:
        if term and term not in seen:
            seen.add(term)
            terms.append(term)

    for token in raw:
        if re.search(r"[a-zA-Z0-9]", token):
            _add(token.lower())
        else:
            _add(token)
            for i in range(len(token) - 1):
                _add(token[i : i + 2])
    return terms[:_MAX_TERMS]


def _vector_search(db: Session, query_vec: list[float], limit: int) -> list[int]:
    stmt = (
        select(KnowledgeChunk.id)
        .join(KnowledgeItem, KnowledgeChunk.item_id == KnowledgeItem.id)
        .where(KnowledgeItem.status == KnowledgeStatus.published)
        .where(KnowledgeChunk.embedding.isnot(None))
        .order_by(KnowledgeChunk.embedding.cosine_distance(query_vec))
        .limit(limit)
    )
    return [row[0] for row in db.execute(stmt).all()]


def _keyword_search(db: Session, query: str, limit: int) -> list[int]:
    """关键词召回：优先 PostgreSQL pg_trgm（word_similarity 排序），失败降级 ILIKE。"""
    if KEYWORD_BACKEND == "pg_trgm":
        try:
            return _keyword_search_trgm(db, query, limit)
        except Exception as e:  # noqa: BLE001 - 扩展缺失/兼容性问题时降级
            db.rollback()
            logger.warning(f"pg_trgm 关键词检索不可用，降级 ILIKE：{e}")
    return _keyword_search_ilike(db, query, limit)


def _keyword_search_trgm(db: Session, query: str, limit: int) -> list[int]:
    """基于 pg_trgm word_similarity 的 DB 侧关键词相似检索（替换 Python 词项计数）。"""
    ws = func.word_similarity(query, KnowledgeChunk.content)
    stmt = (
        select(KnowledgeChunk.id)
        .join(KnowledgeItem, KnowledgeChunk.item_id == KnowledgeItem.id)
        .where(KnowledgeItem.status == KnowledgeStatus.published)
        .where(ws > _TRGM_MIN_SIMILARITY)
        .order_by(ws.desc())
        .limit(limit)
    )
    return [row[0] for row in db.execute(stmt).all()]


def _keyword_search_ilike(db: Session, query: str, limit: int) -> list[int]:
    """降级方案：ILIKE 子串匹配 + 命中词项计数排序。"""
    terms = _extract_terms(query)
    if not terms:
        return []
    conds = [KnowledgeChunk.content.ilike(f"%{t}%") for t in terms]
    stmt = (
        select(KnowledgeChunk.id, KnowledgeChunk.content)
        .join(KnowledgeItem, KnowledgeChunk.item_id == KnowledgeItem.id)
        .where(KnowledgeItem.status == KnowledgeStatus.published)
        .where(or_(*conds))
        .limit(limit * 5)
    )
    rows = db.execute(stmt).all()
    scored = [(cid, sum(1 for t in terms if t in content)) for cid, content in rows]
    scored.sort(key=lambda x: x[1], reverse=True)
    return [cid for cid, _ in scored[:limit]]


def hybrid_search(db: Session, query: str, top_k: int | None = None) -> list[dict]:
    """混合检索：默认走 LlamaIndex（QueryFusionRetriever RRF + 重排）。

    LlamaIndex 管线异常时降级到内置 RRF 融合实现，保证检索可用。
    """
    query = (query or "").strip()
    if not query:
        return []
    try:
        from app.retrieval.li_engine import retrieve as li_retrieve

        return li_retrieve(db, query, top_k)
    except Exception as e:  # noqa: BLE001 - LlamaIndex 异常时降级内置融合
        db.rollback()
        logger.warning(f"LlamaIndex 检索失败，降级内置 RRF：{e}")
        return _hybrid_search_legacy(db, query, top_k)


def _hybrid_search_legacy(db: Session, query: str, top_k: int | None = None) -> list[dict]:
    top_k = top_k or settings.retrieval_top_k
    cand = settings.retrieval_candidate_k

    query_vec = get_embedding_provider().embed_one(query)
    vector_ids = _vector_search(db, query_vec, cand)
    keyword_ids = _keyword_search(db, query, cand)

    fused = rrf_fuse([vector_ids, keyword_ids])
    candidate_ids = [cid for cid, _ in fused[:cand]]
    if not candidate_ids:
        return []

    # 拉取候选切片明细
    rows = db.execute(
        select(KnowledgeChunk, KnowledgeItem)
        .join(KnowledgeItem, KnowledgeChunk.item_id == KnowledgeItem.id)
        .where(KnowledgeChunk.id.in_(candidate_ids))
    ).all()
    chunk_map = {chunk.id: (chunk, item) for chunk, item in rows}

    ordered = [(cid, chunk_map[cid][0].content) for cid in candidate_ids if cid in chunk_map]
    reranked = get_reranker().rerank(query, ordered, top_k)

    results: list[dict] = []
    for cid, score in reranked:
        chunk, item = chunk_map[cid]
        results.append(
            {
                "chunk_id": chunk.id,
                "item_id": item.id,
                "title": item.title,
                "category": item.category,
                "content": chunk.content,
                "score": round(float(score), 6),
                "meta": chunk.meta or {},
            }
        )
    return results
