"""问答缓存（Redis）[R5 · D6]

一期实现精确缓存：按"归一化问题 + top_k"哈希命中即返回，降低重复问答的
模型/检索开销。预留语义相似缓存扩展点。Redis 不可用时 fail-open。
"""
from __future__ import annotations

import hashlib
import json

from app.cache.redis_client import redis_client
from app.core.logging import logger

_PREFIX = "qa:"
_TTL = 3600  # 1 小时


def _key(question: str, top_k: int | None) -> str:
    norm = " ".join((question or "").strip().lower().split())
    raw = f"{norm}|{top_k or 'default'}"
    return _PREFIX + hashlib.md5(raw.encode("utf-8")).hexdigest()


def get_cached_answer(question: str, top_k: int | None) -> dict | None:
    try:
        raw = redis_client.get(_key(question, top_k))
        if not raw:
            return None
        payload = json.loads(raw)
        payload["cached"] = True
        return payload
    except Exception as e:  # noqa: BLE001 - 缓存不可用则正常计算
        logger.debug(f"问答缓存读取失败（忽略）：{e}")
        return None


def cache_answer(question: str, top_k: int | None, payload: dict, ttl: int = _TTL) -> None:
    try:
        data = {k: v for k, v in payload.items() if k != "trace"}
        redis_client.set(_key(question, top_k), json.dumps(data, ensure_ascii=False), ex=ttl)
    except Exception as e:  # noqa: BLE001 - 缓存写失败不影响主流程
        logger.debug(f"问答缓存写入失败（忽略）：{e}")
