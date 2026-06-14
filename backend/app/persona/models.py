"""场景/角色（性格）ORM 模型 [阶段2/3 · 静态配置迁库]

由 persona/registry.py 读入内存缓存供陪练实时链路使用；CRUD 见 persona/router.py。
软删除：active=False，保留 key 与历史会话/任务引用。
"""
from datetime import datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    Float,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PersonaScene(Base):
    __tablename__ = "persona_scene"
    __table_args__ = (UniqueConstraint("key", name="uq_persona_scene_key"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    context: Mapped[str] = mapped_column(Text, default="", nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class PersonaPersonality(Base):
    __tablename__ = "persona_personality"
    __table_args__ = (UniqueConstraint("key", name="uq_persona_personality_key"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    style: Mapped[str] = mapped_column(Text, default="", nullable=False)
    sample_weight: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    init_trust: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    init_emotion: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    init_purchase_intent: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    dynamics: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
