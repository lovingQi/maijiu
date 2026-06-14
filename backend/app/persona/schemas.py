"""场景/角色 CRUD Schemas。"""
from pydantic import BaseModel, ConfigDict, Field


class SceneRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    key: str
    name: str
    context: str
    sort_order: int
    active: bool


class SceneCreate(BaseModel):
    key: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    context: str = ""
    sort_order: int = 0
    active: bool = True


class SceneUpdate(BaseModel):
    name: str | None = None
    context: str | None = None
    sort_order: int | None = None
    active: bool | None = None


class PersonalityRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    key: str
    name: str
    description: str
    style: str
    sample_weight: float
    init_trust: int
    init_emotion: int
    init_purchase_intent: int
    dynamics: dict
    sort_order: int
    active: bool


class PersonalityCreate(BaseModel):
    key: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    description: str = ""
    style: str = ""
    sample_weight: float = 1.0
    init_trust: int = 30
    init_emotion: int = 50
    init_purchase_intent: int = 25
    dynamics: dict = Field(default_factory=dict)
    sort_order: int = 0
    active: bool = True


class PersonalityUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    style: str | None = None
    sample_weight: float | None = None
    init_trust: int | None = None
    init_emotion: int | None = None
    init_purchase_intent: int | None = None
    dynamics: dict | None = None
    sort_order: int | None = None
    active: bool | None = None
