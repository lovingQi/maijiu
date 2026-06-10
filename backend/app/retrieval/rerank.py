"""重排器 [S1 · Checklist #9]

- HTTPReranker：云端 rerank 服务（配置 Key 后启用）
- PassthroughReranker：无 Key 时保持融合顺序（不改变排序）

通过 get_reranker() 按配置自动选择。
"""
from __future__ import annotations

from abc import ABC, abstractmethod

import httpx

from app.core.config import get_settings
from app.core.logging import logger

settings = get_settings()


class Reranker(ABC):
    @property
    @abstractmethod
    def is_placeholder(self) -> bool: ...

    @abstractmethod
    def rerank(self, query: str, candidates: list[tuple[int, str]], top_k: int) -> list[tuple[int, float]]:
        """对候选 [(id, text), ...] 按与 query 的相关性重排，返回 [(id, score), ...]。"""


class HTTPReranker(Reranker):
    def __init__(self, api_key: str, base_url: str, model: str):
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model = model

    @property
    def is_placeholder(self) -> bool:
        return False

    def rerank(self, query: str, candidates: list[tuple[int, str]], top_k: int) -> list[tuple[int, float]]:
        if not candidates:
            return []
        documents = [text for _, text in candidates]
        resp = httpx.post(
            f"{self._base_url}/rerank",
            headers={"Authorization": f"Bearer {self._api_key}"},
            json={"model": self._model, "query": query, "documents": documents, "top_n": top_k},
            timeout=30.0,
        )
        resp.raise_for_status()
        results = resp.json()["results"]
        out: list[tuple[int, float]] = []
        for r in results:
            cand_id = candidates[r["index"]][0]
            out.append((cand_id, float(r.get("relevance_score", 0.0))))
        return out[:top_k]


class PassthroughReranker(Reranker):
    """保持输入顺序，分数按位次线性递减。"""

    @property
    def is_placeholder(self) -> bool:
        return True

    def rerank(self, query: str, candidates: list[tuple[int, str]], top_k: int) -> list[tuple[int, float]]:
        n = len(candidates)
        return [(cid, (n - i) / n) for i, (cid, _) in enumerate(candidates[:top_k])]


_reranker: Reranker | None = None


def reset_reranker() -> None:
    """清空 Rerank 单例，下次按最新 settings 重建（供在线改 key 后即时生效）。"""
    global _reranker
    _reranker = None


def get_reranker() -> Reranker:
    global _reranker
    if _reranker is not None:
        return _reranker
    if settings.rerank_api_key and settings.rerank_base_url and settings.rerank_model:
        _reranker = HTTPReranker(
            api_key=settings.rerank_api_key,
            base_url=settings.rerank_base_url,
            model=settings.rerank_model,
        )
        logger.info("Rerank: 使用云端 HTTP 服务")
    else:
        _reranker = PassthroughReranker()
        logger.warning("Rerank: 未配置 Key，回退 passthrough（不改变融合顺序）")
    return _reranker
