"""模型网关数据结构 [S2 · Checklist #10]"""
from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: str  # system / user / assistant
    content: str


class Usage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class ChatResult(BaseModel):
    content: str
    model: str = ""
    provider: str = ""
    usage: Usage = Field(default_factory=Usage)
    is_placeholder: bool = False
