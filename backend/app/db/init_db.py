"""数据库初始化：创建 pgvector 扩展 + 建表。

用法（确保 PostgreSQL 已启动且 .env 配置正确）：
    python -m app.db.init_db
"""
from sqlalchemy import text

from app.core.logging import logger, setup_logging
from app.db.base import Base
from app.db.session import engine

# 导入模型以注册到 Base.metadata
from app.knowledge import models  # noqa: F401
from app.metering import models as metering_models  # noqa: F401
from app.practice import models as practice_models  # noqa: F401
from app.scoring import models as scoring_models  # noqa: F401


def init_db() -> None:
    setup_logging()
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(bind=engine)
    logger.info("数据库初始化完成：pgvector 扩展 + 数据表")


if __name__ == "__main__":
    init_db()
