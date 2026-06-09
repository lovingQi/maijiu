"""接口层冒烟测试（TestClient，无需 DB）[交付测试]

仅覆盖不依赖 PostgreSQL 的路径：
- 公开端点：根 / 健康 / 语音状态
- 鉴权拦截：受保护端点缺/错 token 返回 401/403（在触达 DB 前即拒绝）
- WebSocket：缺 token 被拒
依赖 DB 的端到端用例见《测试方案与用例》中标注的"待 Postgres 环境"用例。
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


# ---------- 公开端点 ----------


def test_root_ok():
    r = client.get("/")
    assert r.status_code == 200
    assert "service" in r.json()


def test_health_ok():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_voice_status_placeholder():
    r = client.get("/api/voice/status")
    assert r.status_code == 200
    body = r.json()
    assert body["asr_ready"] is False and body["tts_ready"] is False
    assert len(body["voices"]) >= 3


def test_voice_voices_ok():
    r = client.get("/api/voice/voices")
    assert r.status_code == 200
    assert len(r.json()["voices"]) >= 3


# ---------- 鉴权拦截（缺/错 token 在触达 DB 前即拒绝）----------


def test_me_requires_token():
    assert client.get("/api/auth/me").status_code == 401


def test_me_rejects_bad_token():
    r = client.get("/api/auth/me", headers={"Authorization": "Bearer not.a.jwt"})
    assert r.status_code == 401


def test_knowledge_write_requires_token():
    r = client.post(
        "/api/knowledge/items",
        json={"category": "product", "title": "x", "body": "y"},
    )
    assert r.status_code == 401


def test_qa_requires_token():
    r = client.post("/api/qa/ask", json={"question": "白酒多少钱"})
    assert r.status_code == 401


def test_metering_requires_token():
    assert client.get("/api/metering/dashboard").status_code == 401


def test_scoring_config_requires_token():
    r = client.patch("/api/scoring/dimensions/product_presentation", json={"weight": 2.0})
    assert r.status_code == 401


def test_practice_start_requires_token():
    r = client.post("/api/practice/sessions", json={"scene_key": None})
    assert r.status_code == 401


# ---------- WebSocket 鉴权 ----------


def test_voice_ws_requires_token():
    from starlette.websockets import WebSocketDisconnect

    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/api/voice/ws") as ws:
            ws.receive_text()


def test_voice_ws_rejects_bad_token():
    from starlette.websockets import WebSocketDisconnect

    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/api/voice/ws?token=bad") as ws:
            ws.receive_text()
