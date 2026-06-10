"""LangChain Chat Model 适配器 [R3 · D1]

把内部 ModelGateway 包装为 LangChain BaseChatModel，使其可被 LangGraph
（create_react_agent）驱动，同时保留网关的多模型路由 / 降级 / 计量能力。

工具调用：bind_tools 时将工具转为 OpenAI tool schema，经网关下发给云端模型；
响应中的 tool_calls 透传回 LangChain 的 AIMessage，供 LangGraph 调度工具。
"""
from __future__ import annotations

import contextvars
from typing import Any, Sequence

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.utils.function_calling import convert_to_openai_tool

from app.model_gateway.gateway import get_model_gateway
from app.model_gateway.schemas import ChatMessage

# 本次智能体运行选定的模型（None=用默认主力）；在 invoke 前 set，_generate 内 get。
_SELECTED_MODEL: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "selected_model", default=None
)
# 本次智能体运行是否开启"思考"。
_THINKING: contextvars.ContextVar[bool] = contextvars.ContextVar("thinking", default=False)


def set_selected_model(model: str | None) -> contextvars.Token:
    return _SELECTED_MODEL.set(model)


def reset_selected_model(token: contextvars.Token) -> None:
    _SELECTED_MODEL.reset(token)


def set_thinking(thinking: bool) -> contextvars.Token:
    return _THINKING.set(thinking)


def reset_thinking(token: contextvars.Token) -> None:
    _THINKING.reset(token)


def _to_chat_messages(messages: Sequence[BaseMessage]) -> list[ChatMessage]:
    out: list[ChatMessage] = []
    for m in messages:
        if isinstance(m, SystemMessage):
            role = "system"
        elif isinstance(m, AIMessage):
            role = "assistant"
        elif isinstance(m, ToolMessage):
            role = "tool"
        else:  # HumanMessage / 其它
            role = "user"
        content = m.content if isinstance(m.content, str) else str(m.content)
        out.append(ChatMessage(role=role, content=content))
    return out


class GatewayChatModel(BaseChatModel):
    """经内部网关路由的 LangChain Chat Model。"""

    app: str = "agent"
    temperature: float = 0.3
    max_tokens: int = 800

    @property
    def _llm_type(self) -> str:
        return "gateway-chat-model"

    def bind_tools(self, tools: Sequence[Any], **kwargs: Any):  # type: ignore[override]
        formatted = [convert_to_openai_tool(t) for t in tools]
        return self.bind(tools=formatted, **kwargs)

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        tools = kwargs.get("tools")
        chat_messages = _to_chat_messages(messages)
        thinking = _THINKING.get()
        if thinking:
            from app.core.config import get_settings

            max_tokens = get_settings().llm_think_max_tokens
        else:
            max_tokens = self.max_tokens
        result = get_model_gateway().chat(
            chat_messages,
            app=self.app,
            temperature=self.temperature,
            max_tokens=max_tokens,
            tools=tools,
            model=_SELECTED_MODEL.get(),
            thinking=thinking,
        )
        if result.tool_calls:
            ai = AIMessage(
                content=result.content or "",
                tool_calls=[
                    {"name": tc.name, "args": tc.args, "id": tc.id or tc.name}
                    for tc in result.tool_calls
                ],
            )
        else:
            ai = AIMessage(content=result.content)
        return ChatResult(generations=[ChatGeneration(message=ai)])
