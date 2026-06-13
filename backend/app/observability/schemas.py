"""系统错误日志 / 日志总开关 Pydantic Schemas（仅 admin）。"""
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ErrorLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ts: datetime
    level: str
    logger_name: str
    module: str
    func: str
    line: int
    message: str
    request_id: str | None = None
    traceback: str | None = None
    extra: dict | None = None


class ErrorLogList(BaseModel):
    total: int
    items: list[ErrorLogRead]


class LoggingStatusRead(BaseModel):
    enabled: bool


class LoggingStatusUpdate(BaseModel):
    enabled: bool
