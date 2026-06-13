"""模型网关数据结构 [S2 · Checklist #10]"""
from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: str  # system / user / assistant
    content: str


class ToolCall(BaseModel):
    """模型发起的工具调用（OpenAI 兼容 function calling）。"""

    id: str = ""
    name: str
    args: dict = Field(default_factory=dict)
    raw_args: str = ""  # 模型返回的原始 arguments 文本（诊断用：区分截断/空参/格式异常）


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
    tool_calls: list[ToolCall] = Field(default_factory=list)
    finish_reason: str = ""  # 模型停止原因（stop/length/tool_calls 等，诊断用）
