"""评测引擎 ORM 模型 [S3 · Checklist #18-20]

对应《技术设计文档》§7：score_dimension / score_result / war_report（+ deal_config）。
"""
from datetime import datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ScoreDimension(Base):
    """评分维度配置（培训部后台可调）。group: process=过程力 / soft=软实力。"""

    __tablename__ = "score_dimension"
    __table_args__ = (UniqueConstraint("key", name="uq_score_dimension_key"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    group: Mapped[str] = mapped_column(String(16), nullable=False)  # process / soft
    key: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    rule: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)  # {signal, evidence_field}
    weight: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    scene_weight: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    personality_weight: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ScoreResult(Base):
    __tablename__ = "score_result"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("practice_session.id", ondelete="CASCADE"), index=True, nullable=False
    )
    dimension_key: Mapped[str] = mapped_column(String(64), nullable=False)
    dimension_name: Mapped[str] = mapped_column(String(128), nullable=False)
    group: Mapped[str] = mapped_column(String(16), nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    evidence: Mapped[list] = mapped_column(JSON, default=list, nullable=False)  # [{turn_no, snippet}]
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    extra: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)  # {rule_score, llm_score, eff_weight}
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class WarReport(Base):
    __tablename__ = "war_report"
    __table_args__ = (UniqueConstraint("session_id", name="uq_war_report_session"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("practice_session.id", ondelete="CASCADE"), index=True, nullable=False
    )
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    process_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    soft_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    deal_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    outcome: Mapped[str | None] = mapped_column(String(32), nullable=True)
    attributions: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    curve: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    coach_review: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class DealConfig(Base):
    """成交判定权重配置（培训部后台可调，不发版）。"""

    __tablename__ = "deal_config"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64), default="default", nullable=False)
    weights: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)  # {trust,emotion,purchase_intent}
    thresholds: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)  # {deal_intent,deal_trust}
    scene_weight: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)  # {scene_key: mult}
    personality_weight: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
