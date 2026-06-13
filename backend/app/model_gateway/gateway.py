"""多模型路由网关 [S2 · Checklist #10]

按"主力 -> 备用"顺序调用，主力失败自动降级；均无 Key 时回退 Echo 占位。
"""
from __future__ import annotations

from app.core.config import get_settings
from app.core.logging import logger
from app.model_gateway.providers import EchoLLMProvider, HTTPLLMProvider, LLMProvider
from app.model_gateway.schemas import ChatMessage, ChatResult

settings = get_settings()


class ModelGateway:
    def __init__(
        self,
        providers: list[LLMProvider],
        catalog: dict[str, LLMProvider] | None = None,
        catalog_items: list[dict] | None = None,
        default_model: str = "",
    ):
        # 至少保证有一个 provider（Echo 兜底）
        self._providers = providers or [EchoLLMProvider()]
        # 可选模型菜单：model_id -> provider；用于"按次主动选模型"
        self._catalog = catalog or {}
        self._catalog_items = catalog_items or []
        self._default_model = default_model

    @property
    def is_placeholder(self) -> bool:
        """当前唯一可用的是占位实现时为 True。"""
        return all(p.is_placeholder for p in self._providers)

    def catalog_items(self) -> list[dict]:
        """返回可选模型菜单 [{id, name}]（供前端下拉）。"""
        return list(self._catalog_items)

    def default_model(self) -> str:
        """返回默认模型 id（即主力模型）。"""
        return self._default_model

    def chat(
        self,
        messages: list[ChatMessage],
        *,
        app: str = "system",
        user_id: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        tools: list[dict] | None = None,
        tool_choice: str | dict | None = None,
        model: str | None = None,
        thinking: bool | None = None,
    ) -> ChatResult:
        import time

        # 有效模型：显式选定优先，未指定则回退默认主力。
        # 若有效模型在白名单（菜单）内，则该 provider 优先、失败仍按主力->备用降级。
        effective = model or self._default_model
        providers = self._providers
        if effective and effective in self._catalog:
            selected = self._catalog[effective]
            providers = [selected] + [
                p for p in self._providers if getattr(p, "_model", None) != effective
            ]

        last_error: Exception | None = None
        for provider in providers:
            try:
                t0 = time.perf_counter()
                result = provider.chat(
                    messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    tools=tools,
                    tool_choice=tool_choice,
                    enable_thinking=thinking,
                )
                self._record(app, result, t0, user_id)
                return result
            except Exception as e:  # noqa: BLE001 - 路由需捕获以降级到下一个 provider
                last_error = e
                logger.warning(f"模型 provider [{provider.name}] 调用失败，降级：{e}")
                continue
        # 所有真实 provider 失败 -> Echo 兜底
        logger.error(f"全部模型 provider 失败，回退 Echo 占位：{last_error}")
        t0 = time.perf_counter()
        result = EchoLLMProvider().chat(
            messages, temperature=temperature, max_tokens=max_tokens, tools=tools, tool_choice=tool_choice
        )
        self._record(app, result, t0, user_id)
        return result

    @staticmethod
    def _record(app: str, result: ChatResult, t0: float, user_id: str | None) -> None:
        import time

        latency_ms = int((time.perf_counter() - t0) * 1000)
        try:
            from app.metering.service import record_usage

            record_usage(app, result, latency_ms, user_id)
        except Exception:  # noqa: BLE001 - 计量不得影响主流程
            pass
        try:
            from app.observability.langfuse_client import record_generation

            record_generation(
                name=f"llm.{app}",
                model=result.model,
                output_payload=result.content,
                usage=result.usage,
                latency_ms=latency_ms,
                metadata={"provider": result.provider, "app": app, "user_id": user_id},
            )
        except Exception:  # noqa: BLE001 - 追踪不得影响主流程
            pass


def _build_providers() -> list[LLMProvider]:
    import os

    providers: list[LLMProvider] = []
    p_key = os.getenv("LLM_PRIMARY_API_KEY", "")
    p_url = os.getenv("LLM_PRIMARY_BASE_URL", "")
    p_model = os.getenv("LLM_PRIMARY_MODEL", "")
    if p_key and p_url and p_model:
        providers.append(HTTPLLMProvider("primary", p_key, p_url, p_model))

    f_key = os.getenv("LLM_FALLBACK_API_KEY", "")
    f_url = os.getenv("LLM_FALLBACK_BASE_URL", "")
    f_model = os.getenv("LLM_FALLBACK_MODEL", "")
    if f_key and f_url and f_model:
        providers.append(HTTPLLMProvider("fallback", f_key, f_url, f_model))

    if not providers:
        logger.warning("未配置任何 LLM Key，模型网关回退 Echo 占位（无语义，仅供开发联调）")
        providers.append(EchoLLMProvider())
    return providers


def _build_catalog() -> tuple[dict[str, LLMProvider], list[dict]]:
    """解析可选模型菜单，返回 (model_id->provider, [{id,name,think}])。

    - LLM_CATALOG：共用 LLM_CATALOG_API_KEY/BASE_URL 的菜单；条目 model_id|显示名|think，逗号分隔。
    - 官方 DeepSeek：独立 LLM_API_KEY/LLM_BASE_URL/LLM_CHAT_MODEL，作为额外菜单项追加（非思考模型）。
    """
    import os

    catalog: dict[str, LLMProvider] = {}
    items: list[dict] = []

    # 1) 共享凭证菜单（SiliconFlow 等）
    key = os.getenv("LLM_CATALOG_API_KEY", "")
    url = os.getenv("LLM_CATALOG_BASE_URL", "")
    raw = os.getenv("LLM_CATALOG", "")
    if key and url and raw:
        for entry in raw.split(","):
            entry = entry.strip()
            if not entry:
                continue
            parts = [p.strip() for p in entry.split("|")]
            mid = parts[0] if parts else ""
            name = (parts[1] if len(parts) > 1 and parts[1] else mid)
            think = len(parts) > 2 and parts[2].lower() == "think"
            if not mid or mid in catalog:
                continue
            catalog[mid] = HTTPLLMProvider(mid, key, url, mid)
            items.append({"id": mid, "name": name, "think": think})

    # 2) 官方 DeepSeek（独立凭证，仅菜单可选；非思考模型，不发 enable_thinking）
    o_key = os.getenv("LLM_API_KEY", "")
    o_url = os.getenv("LLM_BASE_URL", "")
    o_model = os.getenv("LLM_CHAT_MODEL", "")
    if o_key and o_url and o_model and o_model not in catalog:
        catalog[o_model] = HTTPLLMProvider(
            "deepseek-official", o_key, o_url, o_model, send_thinking=False
        )
        items.append({"id": o_model, "name": "DeepSeek-chat（官方）", "think": False})

    return catalog, items


_gateway: ModelGateway | None = None


def reset_gateway() -> None:
    """清空网关单例，下次 get_model_gateway() 按最新环境变量重建（供在线改 key 后即时生效）。"""
    global _gateway
    _gateway = None


def get_model_gateway() -> ModelGateway:
    import os

    global _gateway
    if _gateway is None:
        catalog, items = _build_catalog()
        _gateway = ModelGateway(
            _build_providers(),
            catalog=catalog,
            catalog_items=items,
            default_model=os.getenv("LLM_PRIMARY_MODEL", ""),
        )
    return _gateway
