"""系统错误日志 ORM 模型（error_log）。

仅承载 ERROR/CRITICAL 级别日志（量小可控），供前端「系统日志」页查看/筛选；
全量与访问日志走文件，不入库。
"""
from datetime import datetime

from sqlalchemy import JSON, BigInteger, DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ErrorLog(Base):
    __tablename__ = "error_log"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True, nullable=False
    )
    level: Mapped[str] = mapped_column(String(32), nullable=False)
    logger_name: Mapped[str] = mapped_column(String(128), default="", nullable=False)
    module: Mapped[str] = mapped_column(String(128), default="", nullable=False)
    func: Mapped[str] = mapped_column(String(128), default="", nullable=False)
    line: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    traceback: Mapped[str | None] = mapped_column(Text, nullable=True)
    extra: Mapped[dict | None] = mapped_column(JSON, nullable=True)
