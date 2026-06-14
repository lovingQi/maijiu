"""课程 ORM 模型 [阶段3]

course：可复用模板（标题 + 描述）。
course_task：课程内有序任务规格（场景 + 性格 + 目标维度 + 次数）。
course_enrollment：把课程指派给某销售的报名。
course_task_assignment：报名下每个任务生成的 TrainingAssignment 关联
    （用关联表而非给 training_assignment 加列，避免 ALTER 既有表）。
"""
from datetime import datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Course(Base):
    __tablename__ = "course"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class CourseTask(Base):
    __tablename__ = "course_task"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("course.id", ondelete="CASCADE"), index=True, nullable=False
    )
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    scene_key: Mapped[str] = mapped_column(String(64), nullable=False)
    personality_key: Mapped[str] = mapped_column(String(64), nullable=False)
    target_dims: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    required_count: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    language: Mapped[str] = mapped_column(String(8), default="zh", nullable=False)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)


class CourseEnrollment(Base):
    __tablename__ = "course_enrollment"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("course.id", ondelete="CASCADE"), index=True, nullable=False
    )
    sales_username: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    assigned_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="open", nullable=False)  # open/completed/cancelled
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CourseTaskAssignment(Base):
    __tablename__ = "course_task_assignment"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    enrollment_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("course_enrollment.id", ondelete="CASCADE"), index=True, nullable=False
    )
    course_task_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("course_task.id", ondelete="CASCADE"), index=True, nullable=False
    )
    assignment_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("training_assignment.id", ondelete="CASCADE"), index=True, nullable=False
    )
