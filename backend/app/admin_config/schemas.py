"""在线密钥管理 API Schemas（仅 admin）。"""
from pydantic import BaseModel


class KeyItem(BaseModel):
    service: str
    key: str = ""
    base_url: str = ""
    model: str = ""


class KeysRead(BaseModel):
    items: list[KeyItem]


class KeysUpdate(BaseModel):
    items: list[KeyItem]


class TestRequest(BaseModel):
    service: str
    key: str = ""
    base_url: str = ""
    model: str = ""


class TestResult(BaseModel):
    ok: bool
    detail: str = ""


class CatalogModel(BaseModel):
    id: str
    think: bool = False


class CatalogRead(BaseModel):
    items: list[CatalogModel]
    default: str = ""


class CatalogUpdate(BaseModel):
    items: list[CatalogModel]
    default: str | None = None
