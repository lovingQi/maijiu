"""鉴权 ORM 模型 [R6 · D9]"""
import enum
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, String, Text, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

# 用户级功能开关键
FEATURE_AI_COACH = "ai_coach"  # AI 销售建议（陪练时给销售话术候选）


class UserRole(str, enum.Enum):
    admin = "admin"  # 管理员（全部权限）
    trainer = "trainer"  # 培训部（知识/评分配置/看板）
    sales = "sales"  # 销售（陪练/问答）


class User(Base):
    __tablename__ = "app_user"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role"), default=UserRole.sales, nullable=False
    )
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    onboarded: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    avatar: Mapped[str | None] = mapped_column(Text, nullable=True)  # 头像 data-url（裁剪压缩后）
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class UserFeatureFlag(Base):
    """用户级功能开关（按账户控制；无记录视为关闭）。"""

    __tablename__ = "user_feature_flag"
    __table_args__ = (UniqueConstraint("username", "feature", name="uq_user_feature"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    feature: Mapped[str] = mapped_column(String(64), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
