"""Embedding 提供方 [S1 · Checklist #8]

提供统一接口 + 两种实现：
- HTTPEmbeddingProvider：OpenAI 兼容 /embeddings 接口（配置 Key 后启用，待客户提供真实服务）
- LocalHashEmbeddingProvider：无 Key 时的本地占位实现（确定性、可跑通管线与测试，
  但**不具语义**，仅用于开发/联调；上线前必须切换为真实 Embedding 服务）

通过 get_embedding_provider() 按配置自动选择。
"""
from __future__ import annotations

import hashlib
import math
from abc import ABC, abstractmethod

import httpx

from app.core.config import get_settings
from app.core.logging import logger

settings = get_settings()


class EmbeddingProvider(ABC):
    """Embedding 统一接口。"""

    @property
    @abstractmethod
    def is_placeholder(self) -> bool:
        """是否为占位实现（无语义）。"""

    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]:
        """批量文本 -> 向量。"""

    def embed_one(self, text: str) -> list[float]:
        return self.embed([text])[0]


class HTTPEmbeddingProvider(EmbeddingProvider):
    """OpenAI 兼容的云端 Embedding 服务。"""

    def __init__(self, api_key: str, base_url: str, model: str, dim: int):
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._dim = dim

    @property
    def is_placeholder(self) -> bool:
        return False

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        resp = httpx.post(
            f"{self._base_url}/embeddings",
            headers={"Authorization": f"Bearer {self._api_key}"},
            json={"model": self._model, "input": texts},
            timeout=30.0,
        )
        resp.raise_for_status()
        data = resp.json()["data"]
        return [item["embedding"] for item in data]


class LocalHashEmbeddingProvider(EmbeddingProvider):
    """无 Key 时的确定性占位 Embedding（基于字符 n-gram 哈希，L2 归一化）。

    仅用于让切片/检索管线在缺少真实服务时可运行、可测试；不具备语义相似性。
    """

    def __init__(self, dim: int):
        self._dim = dim

    @property
    def is_placeholder(self) -> bool:
        return True

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(t) for t in texts]

    def _embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self._dim
        text = text or ""
        grams = [text[i : i + 2] for i in range(max(len(text) - 1, 0))] or [text]
        for gram in grams:
            h = hashlib.md5(gram.encode("utf-8")).digest()
            idx = int.from_bytes(h[:4], "big") % self._dim
            sign = 1.0 if h[4] % 2 == 0 else -1.0
            vec[idx] += sign
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]


_provider: EmbeddingProvider | None = None


def reset_embedding_provider() -> None:
    """清空 Embedding 单例，下次按最新 settings 重建（供在线改 key 后即时生效）。"""
    global _provider
    _provider = None


def get_embedding_provider() -> EmbeddingProvider:
    global _provider
    if _provider is not None:
        return _provider
    if settings.embedding_api_key and settings.embedding_base_url and settings.embedding_model:
        _provider = HTTPEmbeddingProvider(
            api_key=settings.embedding_api_key,
            base_url=settings.embedding_base_url,
            model=settings.embedding_model,
            dim=settings.embedding_dim,
        )
        logger.info("Embedding: 使用云端 HTTP 服务")
    else:
        _provider = LocalHashEmbeddingProvider(dim=settings.embedding_dim)
        logger.warning("Embedding: 未配置 Key，回退本地占位实现（无语义，仅供开发联调）")
    return _provider
