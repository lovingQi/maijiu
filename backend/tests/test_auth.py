"""鉴权单测：密码哈希 / JWT / RBAC [R6 · D9]"""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.auth.deps import _extract_token, require_role
from app.auth.models import UserRole
from app.auth.security import (
    create_access_token,
    decode_token,
    hash_password,
    verify_password,
)


def test_password_hash_verify():
    h = hash_password("Secret123!")
    assert h != "Secret123!"
    assert verify_password("Secret123!", h)
    assert not verify_password("wrong", h)


def test_password_long_truncation():
    # 超 72 字节也不应抛错
    h = hash_password("x" * 200)
    assert verify_password("x" * 200, h)


def test_jwt_roundtrip():
    token = create_access_token("admin", "admin")
    payload = decode_token(token)
    assert payload and payload["sub"] == "admin" and payload["role"] == "admin"


def test_decode_invalid_token():
    assert decode_token("not.a.jwt") is None


def test_extract_token():
    assert _extract_token("Bearer abc.def") == "abc.def"
    assert _extract_token("abc.def") == "abc.def"
    assert _extract_token(None) is None


def test_require_role_allows():
    dep = require_role("admin", "trainer")
    user = SimpleNamespace(role=UserRole.admin, username="a", active=True)
    assert dep(user=user) is user


def test_require_role_forbids():
    dep = require_role("admin")
    user = SimpleNamespace(role=UserRole.sales, username="s", active=True)
    with pytest.raises(HTTPException) as ei:
        dep(user=user)
    assert ei.value.status_code == 403
