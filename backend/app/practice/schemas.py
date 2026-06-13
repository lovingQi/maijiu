"""陪练 API Schemas [S2 · Checklist #16]"""
from datetime import datetime

from pydantic import BaseModel, Field


class StartSessionRequest(BaseModel):
    scene_key: str | None = Field(default=None, description="门店接待 store_reception / 经销商谈判 dealer_negotiation；留空随机")
    user_id: str | None = None
    seed: int | None = Field(default=None, description="可选随机种子，便于复现")
    language: str = Field(default="zh", description="客户/培训交流语言：zh 中文 / es 西班牙语")
    personality_key: str | None = Field(
        default=None, description="指定客户性格 key（用于定向训练一键开练）；留空按权重随机"
    )


class SessionRead(BaseModel):
    id: int
    user_id: str | None = None
    seq: int = 0
    scene: str
    scene_name: str
    personality_name: str
    display_name: str
    gender: str | None = None
    language: str | None = None
    status: str
    outcome: str | None = None
    turn_count: int
    created_at: datetime


class SessionList(BaseModel):
    total: int
    items: list[SessionRead]


class SceneInfo(BaseModel):
    key: str
    name: str


class TurnRead(BaseModel):
    turn_no: int
    role: str
    content: str
    strategy: str | None = None
    hidden_state: dict | None = None
    created_at: datetime


class TurnList(BaseModel):
    session_id: int
    items: list[TurnRead]


class MessageRequest(BaseModel):
    content: str = Field(..., min_length=1, description="销售本轮发言")
    model: str | None = Field(default=None, description="本轮使用的模型 id；留空用默认主力")
    thinking: bool = Field(default=False, description="是否开启思考模式（仅支持思考的模型有效）")
    heuristic: bool = Field(default=False, description="启发式分析：开启则销售动作分析/摘要走本地、不调 LLM")


class MessageResponse(BaseModel):
    session_id: int
    turn_no: int
    reply: str
    strategy: str
    ended: bool
    outcome: str | None = None
    # 教学模式（reveal=true）下回传隐藏状态，用于实时显示/复盘
    hidden_state: dict | None = None
    blocked: bool = False


class SuggestRequest(BaseModel):
    model: str | None = Field(default=None, description="本次使用的模型 id；留空用默认主力")
    thinking: bool = Field(default=False, description="是否开启思考模式（仅支持思考的模型有效）")


class SuggestResponse(BaseModel):
    suggestions: list[str] = []
