"""陪练会话隐藏状态缓存（Redis 写穿）[R5 · D6]

将会话隐藏状态写穿到 Redis，读取时优先缓存、回退 DB。
Redis 不可用时全部 fail-open（返回 None / 静默），不影响主流程。
"""
from __future__ import annotations

import json

from app.cache.redis_client import redis_client
from app.core.logging import logger

_PREFIX = "sess:state:"
_TTL = 3600  # 1 小时


def get_state(session_id: int) -> dict | None:
    try:
        raw = redis_client.get(_PREFIX + str(session_id))
        return json.loads(raw) if raw else None
    except Exception as e:  # noqa: BLE001 - 缓存不可用则回退 DB
        logger.debug(f"会话状态缓存读取失败（回退DB）：{e}")
        return None


def set_state(session_id: int, state: dict, ttl: int = _TTL) -> None:
    try:
        redis_client.set(
            _PREFIX + str(session_id), json.dumps(state, ensure_ascii=False), ex=ttl
        )
    except Exception as e:  # noqa: BLE001 - 缓存写失败不影响主流程
        logger.debug(f"会话状态缓存写入失败（忽略）：{e}")


def clear_state(session_id: int) -> None:
    try:
        redis_client.delete(_PREFIX + str(session_id))
    except Exception as e:  # noqa: BLE001
        logger.debug(f"会话状态缓存清除失败（忽略）：{e}")
