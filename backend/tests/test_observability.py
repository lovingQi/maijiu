"""可观测 no-op 安全性单测 [R4 · D5]

测试环境未配置 Langfuse Key，get_langfuse 应返回 None，
record_generation/record_event 调用必须静默成功（不抛错）。
"""
from app.observability import langfuse_client


def test_get_langfuse_none_without_keys():
    langfuse_client.get_langfuse.cache_clear()
    assert langfuse_client.get_langfuse() is None


def test_record_generation_noop():
    # 不应抛出任何异常
    langfuse_client.record_generation(
        name="llm.test", model="echo", output_payload="hi", usage=None, latency_ms=5
    )


def test_record_event_noop():
    langfuse_client.record_event(name="qa.answer", input_payload="q", output_payload="a")
