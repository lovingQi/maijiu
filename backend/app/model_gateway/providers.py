"""LLM 提供方 [S2 · Checklist #10]

- HTTPLLMProvider：OpenAI 兼容 /chat/completions（配置 Key 后启用）
- EchoLLMProvider：无 Key 时的确定性占位实现（仅供开发联调）
"""
from __future__ import annotations

import json
from abc import ABC, abstractmethod

import httpx

from app.model_gateway.schemas import ChatMessage, ChatResult, ToolCall, Usage


class LLMProvider(ABC):
    name: str = "base"

    @property
    @abstractmethod
    def is_placeholder(self) -> bool: ...

    @abstractmethod
    def chat(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        tools: list[dict] | None = None,
        tool_choice: str | dict | None = None,
        enable_thinking: bool | None = None,
    ) -> ChatResult: ...


class HTTPLLMProvider(LLMProvider):
    """OpenAI 兼容的云端 Chat 服务。"""

    def __init__(
        self, name: str, api_key: str, base_url: str, model: str, send_thinking: bool = True
    ):
        self.name = name
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model = model
        # 是否向该接口发送 enable_thinking（官方 DeepSeek 等非思考接口设 False，避免未知参数 400）
        self._send_thinking = send_thinking

    @property
    def is_placeholder(self) -> bool:
        return False

    def chat(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        tools: list[dict] | None = None,
        tool_choice: str | dict | None = None,
        enable_thinking: bool | None = None,
    ) -> ChatResult:
        payload: dict = {
            "model": self._model,
            "messages": [m.model_dump() for m in messages],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if self._send_thinking and enable_thinking is not None:
            payload["enable_thinking"] = enable_thinking
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = tool_choice if tool_choice is not None else "auto"
        resp = httpx.post(
            f"{self._base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self._api_key}"},
            json=payload,
            timeout=60.0,
        )
        resp.raise_for_status()
        data = resp.json()
        choice = data["choices"][0]
        message = choice["message"]
        content = message.get("content") or ""
        finish_reason = choice.get("finish_reason", "") or ""
        tool_calls = _parse_tool_calls(message.get("tool_calls"))
        usage_raw = data.get("usage", {}) or {}
        return ChatResult(
            content=content,
            model=self._model,
            provider=self.name,
            usage=Usage(
                prompt_tokens=usage_raw.get("prompt_tokens", 0),
                completion_tokens=usage_raw.get("completion_tokens", 0),
                total_tokens=usage_raw.get("total_tokens", 0),
            ),
            is_placeholder=False,
            tool_calls=tool_calls,
            finish_reason=finish_reason,
        )


class EchoLLMProvider(LLMProvider):
    """确定性占位 LLM：不调用外部服务，返回结构化占位文本。

    上层模块（如陪练客户回复、销售动作分析）在检测到 is_placeholder 时，
    应改用各自的确定性兜底逻辑，而非依赖本回显内容。
    """

    name = "echo"

    @property
    def is_placeholder(self) -> bool:
        return True

    def chat(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        tools: list[dict] | None = None,
        tool_choice: str | dict | None = None,
        enable_thinking: bool | None = None,
    ) -> ChatResult:
        last_user = next(
            (m.content for m in reversed(messages) if m.role == "user"), ""
        )
        content = f"[占位回复] 已收到：{last_user[:60]}"
        return ChatResult(
            content=content,
            model="echo",
            provider=self.name,
            usage=Usage(
                prompt_tokens=sum(len(m.content) for m in messages),
                completion_tokens=len(content),
                total_tokens=0,
            ),
            is_placeholder=True,
        )


def _parse_tool_calls(raw: list | None) -> list[ToolCall]:
    """解析 OpenAI 兼容响应里的 tool_calls。"""
    out: list[ToolCall] = []
    for tc in raw or []:
        fn = (tc or {}).get("function", {}) or {}
        name = fn.get("name")
        if not name:
            continue
        args_raw = fn.get("arguments", "{}")
        raw_str = args_raw if isinstance(args_raw, str) else json.dumps(args_raw, ensure_ascii=False)
        try:
            args = json.loads(args_raw) if isinstance(args_raw, str) else (args_raw or {})
        except json.JSONDecodeError:
            args = {}
        out.append(
            ToolCall(
                id=tc.get("id", ""),
                name=name,
                args=args if isinstance(args, dict) else {},
                raw_args=raw_str,
            )
        )
    return out
