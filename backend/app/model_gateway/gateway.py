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
    def __init__(self, providers: list[LLMProvider]):
        # 至少保证有一个 provider（Echo 兜底）
        self._providers = providers or [EchoLLMProvider()]

    @property
    def is_placeholder(self) -> bool:
        """当前唯一可用的是占位实现时为 True。"""
        return all(p.is_placeholder for p in self._providers)

    def chat(
        self,
        messages: list[ChatMessage],
        *,
        app: str = "system",
        user_id: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        tools: list[dict] | None = None,
    ) -> ChatResult:
        import time

        last_error: Exception | None = None
        for provider in self._providers:
            try:
                t0 = time.perf_counter()
                result = provider.chat(
                    messages, temperature=temperature, max_tokens=max_tokens, tools=tools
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
        result = EchoLLMProvider().chat(messages, temperature=temperature, max_tokens=max_tokens, tools=tools)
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


_gateway: ModelGateway | None = None


def get_model_gateway() -> ModelGateway:
    global _gateway
    if _gateway is None:
        _gateway = ModelGateway(_build_providers())
    return _gateway
