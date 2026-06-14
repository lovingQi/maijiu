"""鉴权 API Schemas [R6 · D9]"""
from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    username: str
    onboarded: bool = False
    avatar: str | None = None


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    role: str
    active: bool
    onboarded: bool = False
    ai_coach: bool = False
    avatar: str | None = None


class AvatarUpdate(BaseModel):
    avatar: str | None = None


class UserCreate(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=6, max_length=128)
    role: str = Field(default="sales", description="admin / trainer / sales")


class PasswordReset(BaseModel):
    password: str = Field(..., min_length=6, max_length=128)


class RoleUpdate(BaseModel):
    role: str = Field(..., description="admin / trainer / sales")


class ActiveUpdate(BaseModel):
    active: bool


class FeatureUpdate(BaseModel):
    feature: str = Field(..., description="功能键，如 ai_coach")
    enabled: bool


class UserList(BaseModel):
    total: int
    items: list[UserRead]
