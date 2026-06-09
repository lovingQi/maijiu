"""端到端集成测试（需 PostgreSQL；本机无库时整体自动跳过）[交付测试]

覆盖完整业务链路：登录鉴权 -> 知识发布 -> 混合检索 -> 陪练一轮 -> 评分战报 ->
物料问答 -> 计量看板 -> RBAC 越权拦截。

运行前置（联调/上线环境）：
    docker compose up -d            # 起 PostgreSQL(pgvector)+Redis
    python -m app.db.init_db        # 建扩展/表/默认管理员
    env -u PYTHONPATH PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 pytest tests/integration
"""
from __future__ import annotations

import pytest


def _db_available() -> bool:
    try:
        from sqlalchemy import create_engine, text

        from app.core.config import get_settings

        eng = create_engine(
            get_settings().database_url, connect_args={"connect_timeout": 2}
        )
        with eng.connect() as c:
            c.execute(text("SELECT 1"))
        eng.dispose()
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _db_available(), reason="需要 PostgreSQL（本机不可用）")


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient

    from app.db.init_db import init_db
    from app.main import app

    init_db()
    return TestClient(app)


@pytest.fixture(scope="module")
def admin_token(client):
    r = client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def test_login_me(client, admin_token):
    r = client.get("/api/auth/me", headers=_auth(admin_token))
    assert r.status_code == 200 and r.json()["role"] == "admin"


def test_knowledge_publish_and_search(client, admin_token):
    r = client.post(
        "/api/knowledge/items",
        headers=_auth(admin_token),
        json={"category": "product", "title": "飞天茅台",
              "body": "53度酱香型白酒，核心单品，口感醇厚，回味悠长。"},
    )
    assert r.status_code == 201, r.text
    item_id = r.json()["id"]
    r = client.post(f"/api/knowledge/items/{item_id}/publish", headers=_auth(admin_token))
    assert r.status_code == 200, r.text
    assert r.json()["chunks"] >= 1
    r = client.get("/api/retrieval/search", params={"q": "酱香型白酒", "top_k": 5})
    assert r.status_code == 200


def test_practice_and_report(client, admin_token):
    r = client.post(
        "/api/practice/sessions",
        headers=_auth(admin_token),
        json={"scene_key": "store_reception"},
    )
    assert r.status_code == 201, r.text
    sid = r.json()["id"]
    r = client.post(
        f"/api/practice/sessions/{sid}/messages?reveal=true",
        headers=_auth(admin_token),
        json={"content": "您好，给您推荐我们的飞天茅台，53度酱香口感醇厚。"},
    )
    assert r.status_code == 200, r.text
    assert "reply" in r.json()
    r = client.post(f"/api/scoring/sessions/{sid}/evaluate", headers=_auth(admin_token))
    assert r.status_code == 200, r.text
    body = r.json()
    assert "process_score" in body and "soft_score" in body and "dimensions" in body


def test_qa(client, admin_token):
    r = client.post(
        "/api/qa/ask", headers=_auth(admin_token), json={"question": "飞天茅台多少度？"}
    )
    assert r.status_code == 200, r.text
    assert "answer" in r.json()


def test_metering_dashboard(client, admin_token):
    r = client.get("/api/metering/dashboard", headers=_auth(admin_token))
    assert r.status_code == 200, r.text
    assert "totals" in r.json()


def test_rbac_sales_forbidden(client):
    from app.auth.models import UserRole
    from app.auth.service import create_user, get_by_username
    from app.db.session import SessionLocal

    with SessionLocal() as db:
        if get_by_username(db, "sales_e2e") is None:
            create_user(db, "sales_e2e", "pass123", UserRole.sales)
    token = client.post(
        "/api/auth/login", json={"username": "sales_e2e", "password": "pass123"}
    ).json()["access_token"]
    # sales 不可访问计量看板（管理端点）
    assert client.get("/api/metering/dashboard", headers=_auth(token)).status_code == 403
    # sales 可开启陪练
    assert client.post(
        "/api/practice/sessions", headers=_auth(token), json={}
    ).status_code == 201
