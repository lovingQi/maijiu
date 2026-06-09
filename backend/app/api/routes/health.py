"""健康检查与就绪检查。"""
from fastapi import APIRouter

from app.cache.redis_client import redis_client
from app.core.config import get_settings
from app.db.session import engine
from sqlalchemy import text

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    """存活检查：进程是否可响应（不依赖外部组件）。"""
    settings = get_settings()
    return {"status": "ok", "app": settings.app_name, "env": settings.app_env}


@router.get("/health/ready")
def readiness() -> dict:
    """就绪检查：探测数据库与 Redis 连接。"""
    db_ok = False
    redis_ok = False

    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        db_ok = True
    except Exception:  # noqa: BLE001 - 就绪检查需吞掉异常并返回状态
        db_ok = False

    try:
        redis_ok = bool(redis_client.ping())
    except Exception:  # noqa: BLE001
        redis_ok = False

    ready = db_ok and redis_ok
    return {"ready": ready, "database": db_ok, "redis": redis_ok}
