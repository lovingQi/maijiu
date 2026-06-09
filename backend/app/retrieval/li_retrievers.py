"""LlamaIndex DB 检索器 [R3 · D1]

将 PostgreSQL 侧的向量召回 / 关键词召回封装为 LlamaIndex BaseRetriever，
以便通过 QueryFusionRetriever（RRF）统一融合。节点 id 用切片 id，
保证两路召回可被 RRF 正确合并去重。
"""
from __future__ import annotations

from llama_index.core.retrievers import BaseRetriever
from llama_index.core.schema import NodeWithScore, QueryBundle, TextNode
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.knowledge.models import KnowledgeChunk, KnowledgeItem


def _ids_to_nodes(db: Session, ids: list[int]) -> list[NodeWithScore]:
    """按召回顺序把切片 id 转为带正文与元数据的 NodeWithScore（分值用位次倒数）。"""
    if not ids:
        return []
    rows = db.execute(
        select(KnowledgeChunk, KnowledgeItem)
        .join(KnowledgeItem, KnowledgeChunk.item_id == KnowledgeItem.id)
        .where(KnowledgeChunk.id.in_(ids))
    ).all()
    chunk_map = {chunk.id: (chunk, item) for chunk, item in rows}
    out: list[NodeWithScore] = []
    for rank, cid in enumerate(ids):
        if cid not in chunk_map:
            continue
        chunk, item = chunk_map[cid]
        node = TextNode(
            text=chunk.content,
            id_=str(cid),
            metadata={
                "chunk_id": chunk.id,
                "item_id": item.id,
                "title": item.title,
                "category": str(getattr(item.category, "value", item.category)),
                "chunk_meta": chunk.meta or {},
            },
        )
        out.append(NodeWithScore(node=node, score=1.0 / (rank + 1)))
    return out


class VectorDBRetriever(BaseRetriever):
    """pgvector 余弦相似向量召回。"""

    def __init__(self, db: Session, top_k: int) -> None:
        self._db = db
        self._top_k = top_k
        super().__init__()

    def _retrieve(self, query_bundle: QueryBundle) -> list[NodeWithScore]:
        from app.retrieval.embeddings import get_embedding_provider
        from app.retrieval.service import _vector_search

        qvec = get_embedding_provider().embed_one(query_bundle.query_str)
        ids = _vector_search(self._db, qvec, self._top_k)
        return _ids_to_nodes(self._db, ids)


class KeywordDBRetriever(BaseRetriever):
    """pg_trgm 关键词召回（不可用时降级 ILIKE）。"""

    def __init__(self, db: Session, top_k: int) -> None:
        self._db = db
        self._top_k = top_k
        super().__init__()

    def _retrieve(self, query_bundle: QueryBundle) -> list[NodeWithScore]:
        from app.retrieval.service import _keyword_search

        ids = _keyword_search(self._db, query_bundle.query_str, self._top_k)
        return _ids_to_nodes(self._db, ids)
