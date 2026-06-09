"""基于 Redis 的简易限流 [R5 · D6]

固定窗口计数（INCR + EXPIRE）。Redis 不可用时 fail-open（放行）。
用法：在路由上挂 dependencies=[Depends(rate_limiter("qa", 30, 60))]。
"""
from __future__ import annotations

from collections.abc import Callable

from fastapi import HTTPException, Request

from app.cache.redis_client import redis_client
from app.core.logging import logger


def rate_limiter(scope: str, limit: int, window_seconds: int) -> Callable:
    def dependency(request: Request) -> None:
        ident = request.client.host if request.client else "anon"
        key = f"rl:{scope}:{ident}"
        try:
            current = redis_client.incr(key)
            if current == 1:
                redis_client.expire(key, window_seconds)
            if current > limit:
                raise HTTPException(status_code=429, detail="请求过于频繁，请稍后再试")
        except HTTPException:
            raise
        except Exception as e:  # noqa: BLE001 - 限流后端不可用则放行
            logger.debug(f"限流不可用，放行：{e}")

    return dependency
