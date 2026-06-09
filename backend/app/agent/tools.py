"""智能体工具集 [S2 · Checklist #12 / R3 · D2]

提供三类工具：检索 / 记忆 / 状态。
- retrieval_tool：供确定性 ReAct 兜底路径直接调用（显式传 db）。
- LangChain 工具（retrieve / get_memory / get_hidden_state）：供 LangGraph
  create_react_agent 调度；运行期所需的 db / top_k / session_id 通过
  contextvars 注入（同线程同步执行，工具内读取上下文）。
"""
from __future__ import annotations

import contextvars
from typing import Any

from langchain_core.tools import tool
from sqlalchemy.orm import Session

from app.retrieval.service import hybrid_search

# 运行期上下文（在调用 LangGraph 智能体前 set，工具内 get）
_AGENT_CTX: contextvars.ContextVar[dict] = contextvars.ContextVar("agent_ctx")


def set_agent_context(
    db: Session, top_k: int | None = None, session_id: int | None = None
) -> contextvars.Token:
    """设置当前智能体运行上下文，返回 token 供 reset。"""
    return _AGENT_CTX.set(
        {"db": db, "top_k": top_k, "session_id": session_id, "sources": []}
    )


def reset_agent_context(token: contextvars.Token) -> None:
    _AGENT_CTX.reset(token)


def _ctx() -> dict:
    try:
        return _AGENT_CTX.get()
    except LookupError:
        return {}


def collected_sources() -> list[dict]:
    """读取本次智能体运行中检索工具累计命中的来源。"""
    return _ctx().get("sources", [])


def retrieval_tool(db: Session, query: str, top_k: int | None = None) -> list[dict]:
    """检索工具（普通函数）：返回 Top-K 相关知识切片。"""
    return hybrid_search(db, query, top_k)


# ---------- LangChain 工具（供 LangGraph 调度）----------


@tool
def retrieve(query: str) -> str:
    """检索白酒销售知识库（产品/物料/话术/品牌史/客户画像），返回与查询最相关的资料片段。"""
    ctx = _ctx()
    db = ctx.get("db")
    if db is None:
        return "（检索不可用：缺少数据库上下文）"
    results = hybrid_search(db, query, ctx.get("top_k"))
    ctx.setdefault("sources", []).extend(results)
    if not results:
        return "未检索到相关资料。"
    lines = [f"[{i + 1}] {r['title']}：{r['content']}" for i, r in enumerate(results)]
    return "\n".join(lines)


@tool
def get_memory(session_id: int) -> str:
    """获取指定陪练会话的对话摘要与最近若干轮上下文。"""
    from app.memory.memory import window
    from app.practice.models import PracticeSession, Turn

    ctx = _ctx()
    db = ctx.get("db")
    if db is None:
        return "（记忆不可用：缺少数据库上下文）"
    session = db.get(PracticeSession, session_id)
    if session is None:
        return "（未找到该会话）"
    from sqlalchemy import select

    turns = db.execute(
        select(Turn).where(Turn.session_id == session_id).order_by(Turn.turn_no)
    ).scalars().all()
    history = [{"role": t.role, "content": t.content} for t in turns]
    recent = window([{"role": h["role"], "content": h["content"]} for h in history])
    recent_text = "\n".join(
        f"{'客户' if h['role'] == 'ai_customer' else '销售'}：{h['content']}" for h in recent
    )
    return f"摘要：{session.summary or '（暂无）'}\n最近对话：\n{recent_text}"


@tool
def get_hidden_state(session_id: int) -> str:
    """获取指定陪练会话客户的隐藏状态（信任/情绪/购买意愿/未化解异议）。"""
    from app.practice.models import PracticeSession

    ctx = _ctx()
    db = ctx.get("db")
    if db is None:
        return "（状态不可用：缺少数据库上下文）"
    session = db.get(PracticeSession, session_id)
    if session is None:
        return "（未找到该会话）"
    st = session.hidden_state or {}
    return (
        f"信任={st.get('trust')} 情绪={st.get('emotion')} "
        f"购买意愿={st.get('purchase_intent')} 未化解异议={st.get('objection_stack', [])}"
    )


def langchain_tools() -> list[Any]:
    """供 LangGraph create_react_agent 注册的工具列表。"""
    return [retrieve, get_memory, get_hidden_state]
