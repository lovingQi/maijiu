"""日志配置（loguru）。

落地策略：
- stderr 彩色输出：永远开启，供 `docker logs` 兜底（即使总开关关闭也保留）。
- 全量 JSON 文件 / 错误 JSON 文件 / DB error_log 入库：受总开关 LOG_ENABLED 控制。
- request_id 通过 ContextVar + loguru patcher 贯穿同一请求内的所有日志记录。
- 多 worker 安全：文件名带进程号 {pid}，各 worker 写各自文件；文件 sink 用 enqueue=True。
- 测试/初始化（COACH_DISABLE_DOTENV 或 console_only）只挂 stderr，避免副作用与连库。
"""
import os
import sys
from contextvars import ContextVar
from pathlib import Path
from urllib.parse import parse_qsl, urlencode

from loguru import logger

from app.core.config import get_settings

# 当前请求的 request_id（同一 asyncio 任务内可见，跨中间件/异常处理器有效）
request_id_var: ContextVar[str] = ContextVar("request_id", default="-")

# 总开关运行时状态（运行时可切换，无需重启）
_runtime = {"enabled": True}

# query string 中需脱敏的敏感键
_SENSITIVE_QS_KEYS = {
    "password",
    "passwd",
    "pwd",
    "token",
    "secret",
    "api_key",
    "apikey",
    "key",
    "authorization",
    "access_token",
}


def _patcher(record) -> None:
    """为每条日志注入当前 request_id（默认 '-'）。"""
    record["extra"]["request_id"] = request_id_var.get()


def mask_query(query: str) -> str:
    """对 query string 中的敏感键值脱敏，返回脱敏后的 query 串。"""
    if not query:
        return ""
    pairs = parse_qsl(query, keep_blank_values=True)
    masked = [(k, "***" if k.lower() in _SENSITIVE_QS_KEYS else v) for k, v in pairs]
    return urlencode(masked)


def is_logging_enabled() -> bool:
    return _runtime["enabled"]


def set_logging_enabled(enabled: bool) -> None:
    _runtime["enabled"] = bool(enabled)


def _db_sink(message) -> None:
    """DB sink：把 ERROR+ 记录写入 error_log 表（惰性导入，吞错且绝不再调用 logger 防递归）。"""
    try:
        from app.observability.service import write_error_log_record

        write_error_log_record(message.record)
    except Exception:  # noqa: BLE001 - 日志 sink 失败必须静默，避免影响主流程/递归
        pass


_STDERR_FORMAT = (
    "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
    "<level>{level: <8}</level> | "
    "<magenta>{extra[request_id]}</magenta> | "
    "<cyan>{name}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>"
)


def setup_logging(console_only: bool = False) -> None:
    s = get_settings()
    logger.remove()
    logger.configure(patcher=_patcher)

    # stderr：常开兜底
    logger.add(sys.stderr, level=s.log_level.upper(), format=_STDERR_FORMAT)

    # 总开关初始值
    _runtime["enabled"] = bool(s.log_enabled)

    # 测试/初始化只用 stderr
    if console_only or os.getenv("COACH_DISABLE_DOTENV"):
        return

    log_dir = Path(s.log_dir)
    pid = os.getpid()
    retention = f"{s.log_retention_days} days"

    def _switch_filter(record) -> bool:
        return _runtime["enabled"]

    # 全量 JSON 文件
    logger.add(
        log_dir / f"backend_{pid}.jsonl",
        level=s.log_level.upper(),
        serialize=True,
        rotation=s.log_rotation,
        retention=retention,
        enqueue=True,
        filter=_switch_filter,
    )
    # 错误 JSON 文件（WARNING+；diagnose=False 防堆栈泄露局部变量值）
    logger.add(
        log_dir / f"error_{pid}.jsonl",
        level="WARNING",
        serialize=True,
        rotation=s.log_rotation,
        retention=retention,
        enqueue=True,
        backtrace=True,
        diagnose=False,
        filter=_switch_filter,
    )
    # DB error_log 入库（ERROR+）
    logger.add(
        _db_sink,
        level="ERROR",
        enqueue=True,
        filter=_switch_filter,
    )


__all__ = [
    "logger",
    "setup_logging",
    "request_id_var",
    "mask_query",
    "is_logging_enabled",
    "set_logging_enabled",
]
