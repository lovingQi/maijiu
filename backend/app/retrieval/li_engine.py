"""LlamaIndex 检索引擎 [R3 · D1]

用 LlamaIndex 承接"混合召回 -> RRF 融合 -> 重排"：
- QueryFusionRetriever(RECIPROCAL_RANK) 原生 RRF 融合向量/关键词两路召回
- BaseNodePostprocessor 包装内部重排器
对外 retrieve() 返回与旧 hybrid_search 一致的结构，调用方无感。
"""
from __future__ import annotations

from llama_index.core.llms import MockLLM
from llama_index.core.postprocessor.types import BaseNodePostprocessor
from llama_index.core.retrievers import QueryFusionRetriever
from llama_index.core.retrievers.fusion_retriever import FUSION_MODES
from llama_index.core.schema import NodeWithScore, QueryBundle
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.retrieval.li_retrievers import KeywordDBRetriever, VectorDBRetriever
from app.retrieval.rerank import get_reranker

settings = get_settings()


class RerankPostprocessor(BaseNodePostprocessor):
    """LlamaIndex 节点后处理：调用内部重排器对融合结果重排取 Top-K。"""

    top_k: int = 5

    @classmethod
    def class_name(cls) -> str:
        return "RerankPostprocessor"

    def _postprocess_nodes(
        self, nodes: list[NodeWithScore], query_bundle: QueryBundle | None = None
    ) -> list[NodeWithScore]:
        if not nodes:
            return []
        query = query_bundle.query_str if query_bundle else ""
        candidates: list[tuple[int, str]] = []
        node_by_id: dict[int, NodeWithScore] = {}
        for n in nodes:
            cid = int(n.node.metadata.get("chunk_id"))
            candidates.append((cid, n.node.text))
            node_by_id[cid] = n
        ranked = get_reranker().rerank(query, candidates, self.top_k)
        out: list[NodeWithScore] = []
        for cid, score in ranked:
            nws = node_by_id.get(cid)
            if nws is None:
                continue
            out.append(NodeWithScore(node=nws.node, score=float(score)))
        return out


def build_fusion_retriever(db: Session, candidate_k: int) -> QueryFusionRetriever:
    vec = VectorDBRetriever(db, candidate_k)
    kw = KeywordDBRetriever(db, candidate_k)
    return QueryFusionRetriever(
        [vec, kw],
        llm=MockLLM(),  # num_queries=1 不会真正调用 LLM，仅满足构造期校验
        mode=FUSION_MODES.RECIPROCAL_RANK,
        num_queries=1,
        similarity_top_k=candidate_k,
        use_async=False,
        verbose=False,
    )


def retrieve(db: Session, query: str, top_k: int | None = None) -> list[dict]:
    top_k = top_k or settings.retrieval_top_k
    candidate_k = settings.retrieval_candidate_k

    fusion = build_fusion_retriever(db, candidate_k)
    fused = fusion.retrieve(query)
    if not fused:
        return []

    reranked = RerankPostprocessor(top_k=top_k).postprocess_nodes(
        fused, query_bundle=QueryBundle(query)
    )

    results: list[dict] = []
    for n in reranked:
        md = n.node.metadata or {}
        results.append(
            {
                "chunk_id": md.get("chunk_id"),
                "item_id": md.get("item_id"),
                "title": md.get("title"),
                "category": md.get("category"),
                "content": n.node.text,
                "score": round(float(n.score or 0.0), 6),
                "meta": md.get("chunk_meta", {}),
            }
        )
    return results
