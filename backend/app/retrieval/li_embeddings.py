"""LlamaIndex Embedding 适配器 [R3 · D1]

把内部 EmbeddingProvider 包装为 LlamaIndex BaseEmbedding，供 LlamaIndex
检索管线统一调用（保留无 Key 时的本地占位回退）。
"""
from __future__ import annotations

from typing import Any

from llama_index.core.embeddings import BaseEmbedding

from app.retrieval.embeddings import get_embedding_provider


class GatewayEmbedding(BaseEmbedding):
    """经内部 EmbeddingProvider 的 LlamaIndex 嵌入模型。"""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(model_name="gateway-embedding", **kwargs)

    def _get_query_embedding(self, query: str) -> list[float]:
        return get_embedding_provider().embed_one(query)

    def _get_text_embedding(self, text: str) -> list[float]:
        return get_embedding_provider().embed_one(text)

    def _get_text_embeddings(self, texts: list[str]) -> list[list[float]]:
        return get_embedding_provider().embed(texts)

    async def _aget_query_embedding(self, query: str) -> list[float]:
        return self._get_query_embedding(query)

    async def _aget_text_embedding(self, text: str) -> list[float]:
        return self._get_text_embedding(text)
