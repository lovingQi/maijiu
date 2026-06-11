"""在线密钥管理 API（仅 admin）。"""
from fastapi import APIRouter, Depends

from app.admin_config import service
from app.admin_config.schemas import (
    CatalogRead,
    CatalogUpdate,
    KeyItem,
    KeysRead,
    KeysUpdate,
    TestRequest,
    TestResult,
)
from app.auth.deps import require_role

router = APIRouter(prefix="/admin", tags=["admin-config"])

_admin = require_role("admin")


@router.get("/keys", response_model=KeysRead, dependencies=[Depends(_admin)])
def get_keys():
    return KeysRead(items=[KeyItem(**it) for it in service.read_keys()])


@router.put("/keys", response_model=KeysRead, dependencies=[Depends(_admin)])
def put_keys(payload: KeysUpdate):
    service.write_keys([it.model_dump() for it in payload.items])
    return KeysRead(items=[KeyItem(**it) for it in service.read_keys()])


@router.post("/keys/test", response_model=TestResult, dependencies=[Depends(_admin)])
def test_key(payload: TestRequest):
    ok, detail = service.test_connection(
        payload.service, payload.key, payload.base_url, payload.model
    )
    return TestResult(ok=ok, detail=detail)


@router.get("/catalog", response_model=CatalogRead, dependencies=[Depends(_admin)])
def get_catalog():
    return CatalogRead(**service.read_catalog())


@router.put("/catalog", response_model=CatalogRead, dependencies=[Depends(_admin)])
def put_catalog(payload: CatalogUpdate):
    service.write_catalog([it.model_dump() for it in payload.items], payload.default)
    return CatalogRead(**service.read_catalog())
