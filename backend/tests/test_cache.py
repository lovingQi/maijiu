"""Redis 缓存 / 限流单测（fake redis）[R5 · D6]"""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.cache import rate_limit, semantic_cache, session_cache


class FakeRedis:
    def __init__(self) -> None:
        self.store: dict = {}

    def get(self, k):
        return self.store.get(k)

    def set(self, k, v, ex=None):
        self.store[k] = v

    def delete(self, k):
        self.store.pop(k, None)

    def incr(self, k):
        self.store[k] = int(self.store.get(k, 0)) + 1
        return self.store[k]

    def expire(self, k, s):
        return True


class BrokenRedis:
    def __getattr__(self, _name):
        def _raise(*a, **k):
            raise RuntimeError("redis down")

        return _raise


def test_session_cache_roundtrip(monkeypatch):
    fake = FakeRedis()
    monkeypatch.setattr(session_cache, "redis_client", fake)
    assert session_cache.get_state(1) is None
    session_cache.set_state(1, {"trust": 50})
    assert session_cache.get_state(1) == {"trust": 50}
    session_cache.clear_state(1)
    assert session_cache.get_state(1) is None


def test_session_cache_fail_open(monkeypatch):
    monkeypatch.setattr(session_cache, "redis_client", BrokenRedis())
    assert session_cache.get_state(1) is None  # 不抛错
    session_cache.set_state(1, {"a": 1})  # 不抛错


def test_semantic_cache_roundtrip(monkeypatch):
    fake = FakeRedis()
    monkeypatch.setattr(semantic_cache, "redis_client", fake)
    payload = {"answer": "A", "grounded": True, "blocked": False, "sources": [], "trace": [1]}
    semantic_cache.cache_answer("白酒 多少钱", 5, payload)
    got = semantic_cache.get_cached_answer("白酒  多少钱", 5)  # 归一化大小写/空白
    assert got is not None and got["answer"] == "A" and got["cached"] is True
    assert "trace" not in got  # 缓存不存 trace


def test_rate_limiter_blocks_over_limit(monkeypatch):
    fake = FakeRedis()
    monkeypatch.setattr(rate_limit, "redis_client", fake)
    dep = rate_limit.rate_limiter("test", limit=2, window_seconds=60)
    req = SimpleNamespace(client=SimpleNamespace(host="1.2.3.4"))
    dep(req)
    dep(req)
    with pytest.raises(HTTPException) as ei:
        dep(req)
    assert ei.value.status_code == 429


def test_rate_limiter_fail_open(monkeypatch):
    monkeypatch.setattr(rate_limit, "redis_client", BrokenRedis())
    dep = rate_limit.rate_limiter("test", limit=1, window_seconds=60)
    req = SimpleNamespace(client=SimpleNamespace(host="9.9.9.9"))
    dep(req)
    dep(req)  # redis 故障时放行，不抛错
