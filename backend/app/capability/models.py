"""销售能力管理 ORM 模型。

training_assignment：培训部/管理员向销售下发的定向训练任务。
完成度按「场景+性格+结束时间窗」匹配的已结束会话数实时计算（见 service）。
"""
from datetime import datetime

from sqlalchemy import JSON, BigInteger, DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class TrainingAssignment(Base):
    __tablename__ = "training_assignment"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    sales_username: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    scene: Mapped[str] = mapped_column(String(64), nullable=False)
    personality: Mapped[str] = mapped_column(String(64), nullable=False)
    target_dims: Mapped[list] = mapped_column(JSON, default=list, nullable=False)  # [dimension_key]
    required_count: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    language: Mapped[str] = mapped_column(String(8), default="zh", nullable=False)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="open", nullable=False)  # open/completed/cancelled
    created_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
