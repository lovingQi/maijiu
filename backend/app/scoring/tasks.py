"""战报异步任务：会话结束后在后台生成战报（B2）。

通过 FastAPI BackgroundTasks 调度，独立开一个数据库会话，
失败仅记录日志、不影响主请求与对练流程。
"""
from __future__ import annotations

from app.core.logging import logger
from app.db.session import SessionLocal
from app.scoring import service


def evaluate_in_background(session_id: int, review: bool = True) -> None:
    """后台为指定会话生成/刷新战报。异步执行，不阻塞用户对练。"""
    db = SessionLocal()
    try:
        service.evaluate_session(db, session_id, review=review)
    except Exception as e:  # noqa: BLE001 - 后台战报失败不得影响主流程
        logger.warning(f"自动生成战报失败（session={session_id}）：{e}")
    finally:
        db.close()
