"""FastAPI 应用入口。"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import get_settings
from app.core.logging import logger, setup_logging

settings = get_settings()
setup_logging(settings.log_level)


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

app.include_router(api_router, prefix="/api")


@app.get("/")
def root() -> dict:
    return {"service": settings.app_name, "docs": "/docs", "health": "/api/health"}
