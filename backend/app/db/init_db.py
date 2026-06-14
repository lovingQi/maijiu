"""数据库初始化：创建 pgvector 扩展 + 建表。

用法（确保 PostgreSQL 已启动且 .env 配置正确）：
    python -m app.db.init_db
"""
from sqlalchemy import text

from app.core.logging import logger, setup_logging
from app.db.base import Base
from app.db.session import engine

# 导入模型以注册到 Base.metadata
from app.auth import models as auth_models  # noqa: F401
from app.capability import models as capability_models  # noqa: F401
from app.course import models as course_models  # noqa: F401
from app.knowledge import models  # noqa: F401
from app.metering import models as metering_models  # noqa: F401
from app.observability import models as observability_models  # noqa: F401
from app.persona import models as persona_models  # noqa: F401
from app.practice import models as practice_models  # noqa: F401
from app.safety import models as safety_models  # noqa: F401
from app.scoring import models as scoring_models  # noqa: F401


def init_db() -> None:
    setup_logging(console_only=True)
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))
    Base.metadata.create_all(bind=engine)

    # 轻量列迁移：为已存在的表补充新增列（create_all 不会 ALTER 既有表）
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE app_user ADD COLUMN IF NOT EXISTS avatar TEXT"))

    # 注入默认管理员账号 + 场景/角色种子
    from app.auth.service import ensure_default_admin
    from app.db.session import SessionLocal
    from app.persona.service import seed_personas

    db = SessionLocal()
    try:
        ensure_default_admin(db)
        seed_personas(db)
    finally:
        db.close()
    logger.info("数据库初始化完成：扩展 + 数据表 + 默认管理员 + 场景/角色种子")


if __name__ == "__main__":
    init_db()
