"""FastAPI 应用入口。"""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.core.config import get_settings
from app.core.logging import logger, request_id_var, setup_logging
from app.core.middleware import RequestLogMiddleware

settings = get_settings()
setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"启动 {settings.app_name} (env={settings.app_env})")
    # 预热：把库内敏感词加载进内存审核器（失败不阻断启动）
    try:
        from app.db.session import SessionLocal
        from app.safety.service import reload_into_safety

        db = SessionLocal()
        try:
            reload_into_safety(db)
        finally:
            db.close()
    except Exception as e:  # noqa: BLE001
        logger.warning(f"敏感词预热失败（忽略）：{e}")
    # 启动时清理一次超期的错误日志（失败不阻断启动）
    try:
        from app.db.session import SessionLocal
        from app.observability.service import purge_old_error_logs

        db = SessionLocal()
        try:
            purge_old_error_logs(db, settings.log_error_retention_days)
        finally:
            db.close()
    except Exception as e:  # noqa: BLE001
        logger.warning(f"错误日志启动清理失败（忽略）：{e}")
    yield
    logger.info(f"关闭 {settings.app_name}")


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 开发期放开；上线由 Nginx/网关按域名收敛
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# 最外层中间件：尽早生成 request_id 并贯穿后续所有日志
app.add_middleware(RequestLogMiddleware)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """未处理异常：记完整堆栈（ERROR→error 文件+入库），返回带 request_id 的统一 500。"""
    rid = request_id_var.get()
    logger.opt(exception=exc).error("未处理异常 {} {}", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "服务器内部错误，请稍后重试", "request_id": rid},
        headers={"X-Request-ID": rid},
    )


app.include_router(api_router, prefix="/api")


@app.get("/")
def root() -> dict:
    return {"service": settings.app_name, "docs": "/docs", "health": "/api/health"}
