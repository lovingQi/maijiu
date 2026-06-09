"""Langfuse 客户端封装 [R4 · D5]

- get_langfuse(): 配置了 Key 时返回 Langfuse 客户端，否则返回 None。
- record_generation()/record_event(): 全程 try/except，无 Key 或出错时静默 no-op，
  保证可观测埋点绝不影响主流程。
"""
from __future__ import annotations

from functools import lru_cache
from typing import Any

from app.core.config import get_settings
from app.core.logging import logger


@lru_cache(maxsize=1)
def get_langfuse() -> Any | None:
    s = get_settings()
    if not (s.langfuse_public_key and s.langfuse_secret_key):
        return None
    try:
        from langfuse import Langfuse

        client = Langfuse(
            public_key=s.langfuse_public_key,
            secret_key=s.langfuse_secret_key,
            host=s.langfuse_host,
        )
        logger.info("Langfuse 可观测已启用")
        return client
    except Exception as e:  # noqa: BLE001 - 初始化失败则禁用追踪
        logger.warning(f"Langfuse 初始化失败，禁用追踪：{e}")
        return None


def record_generation(
    *,
    name: str,
    model: str = "",
    input_payload: Any = None,
    output_payload: Any = None,
    usage: Any = None,
    latency_ms: int | None = None,
    metadata: dict | None = None,
) -> None:
    client = get_langfuse()
    if client is None:
        return
    try:
        usage_details = None
        if usage is not None:
            usage_details = {
                "input": getattr(usage, "prompt_tokens", 0),
                "output": getattr(usage, "completion_tokens", 0),
                "total": getattr(usage, "total_tokens", 0),
            }
        meta = dict(metadata or {})
        if latency_ms is not None:
            meta["latency_ms"] = latency_ms
        obs = client.start_observation(
            name=name,
            as_type="generation",
            input=input_payload,
            output=output_payload,
            model=model,
            usage_details=usage_details,
            metadata=meta,
        )
        obs.end()
    except Exception as e:  # noqa: BLE001 - 追踪不得影响主流程
        logger.debug(f"Langfuse 记录 generation 失败（忽略）：{e}")


def record_event(
    *,
    name: str,
    input_payload: Any = None,
    output_payload: Any = None,
    metadata: dict | None = None,
) -> None:
    client = get_langfuse()
    if client is None:
        return
    try:
        client.create_event(
            name=name,
            input=input_payload,
            output=output_payload,
            metadata=metadata or {},
        )
    except Exception as e:  # noqa: BLE001 - 追踪不得影响主流程
        logger.debug(f"Langfuse 记录 event 失败（忽略）：{e}")
