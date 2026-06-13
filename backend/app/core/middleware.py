"""请求级访问日志中间件：生成/透传 request_id，记录方法/路径/状态/耗时。

- request_id：优先取上游 X-Request-ID，否则生成短 UUID；写入响应头便于报错对账。
- 脱敏：仅记录 method/路径(脱敏 query)/状态/耗时/client_ip，不记录请求体与 Authorization 头。
- 未处理异常：此处仅记访问行（WARNING，不入库），完整堆栈由全局异常处理器记 ERROR 入库。
"""
import time
from uuid import uuid4

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.core.logging import logger, mask_query, request_id_var


class RequestLogMiddleware(BaseHTTPMiddleware):
    @staticmethod
    def _target(request: Request) -> str:
        q = mask_query(request.url.query)
        return request.url.path + (("?" + q) if q else "")

    @staticmethod
    def _client(request: Request) -> str:
        return request.client.host if request.client else "-"

    async def dispatch(self, request: Request, call_next):
        rid = request.headers.get("X-Request-ID") or uuid4().hex[:12]
        request_id_var.set(rid)
        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            latency_ms = (time.perf_counter() - start) * 1000
            logger.warning(
                "请求异常 {} {} | {:.1f}ms | client={}",
                request.method,
                self._target(request),
                latency_ms,
                self._client(request),
            )
            raise
        latency_ms = (time.perf_counter() - start) * 1000
        status = response.status_code
        msg = "请求 {} {} | {} | {:.1f}ms | client={}"
        args = (request.method, self._target(request), status, latency_ms, self._client(request))
        if status >= 500:
            logger.error(msg, *args)
        elif status >= 400:
            logger.warning(msg, *args)
        else:
            logger.info(msg, *args)
        response.headers["X-Request-ID"] = rid
        return response
