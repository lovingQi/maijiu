"""LangGraph ReAct 智能体 [R3 · D1+D2]

基于 langgraph.prebuilt.create_react_agent 构建"思考-行动(工具)-观察-作答"循环，
模型经 GatewayChatModel 路由到云端（支持 tool calling）。
仅在配置了真实可调用工具的 LLM 时启用；占位模式由上层走确定性兜底。
"""
from __future__ import annotations

from functools import lru_cache
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.prebuilt import create_react_agent
from sqlalchemy.orm import Session

from app.agent.tools import (
    collected_sources,
    langchain_tools,
    reset_agent_context,
    set_agent_context,
)
from app.model_gateway.langchain_adapter import (
    GatewayChatModel,
    reset_selected_model,
    reset_thinking,
    set_selected_model,
    set_thinking,
)

_SYSTEM_PROMPT = (
    "你是酒类销售知识助手。回答用户的物料/产品/话术类问题时，必须先调用 retrieve 工具"
    "检索知识库，并严格依据检索到的资料作答；若资料不足，请如实说明无法回答，不要编造。"
    "回答使用简洁中文。"
)


@lru_cache(maxsize=1)
def get_qa_agent() -> Any:
    model = GatewayChatModel(app="qa", temperature=0.3, max_tokens=800)
    return create_react_agent(model, langchain_tools())


def run_qa_agent(
    db: Session,
    question: str,
    top_k: int | None = None,
    model: str | None = None,
    thinking: bool = False,
) -> dict:
    """运行 LangGraph 智能体，返回 {answer, sources}。model 指定本次模型（None=默认主力）。"""
    agent = get_qa_agent()
    token = set_agent_context(db=db, top_k=top_k)
    model_token = set_selected_model(model)
    thinking_token = set_thinking(thinking)
    try:
        state = agent.invoke(
            {
                "messages": [
                    SystemMessage(content=_SYSTEM_PROMPT),
                    HumanMessage(content=question),
                ]
            }
        )
        messages = state.get("messages", [])
        answer = ""
        for m in reversed(messages):
            content = getattr(m, "content", "")
            if m.__class__.__name__ == "AIMessage" and content:
                answer = content if isinstance(content, str) else str(content)
                break
        sources = list(collected_sources())
    finally:
        reset_thinking(thinking_token)
        reset_selected_model(model_token)
        reset_agent_context(token)
    return {"answer": answer, "sources": sources}
