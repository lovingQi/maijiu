"""销售能力管理 API Schemas。"""
from datetime import datetime

from pydantic import BaseModel, Field


class DimensionStat(BaseModel):
    key: str
    name: str
    group: str  # process / soft
    score: float


class TrendPoint(BaseModel):
    seq: int
    process: float
    soft: float
    deal: float


class ProfileRead(BaseModel):
    username: str
    sessions: int          # 已生成战报的局数
    deals: int             # 成交局数
    deal_rate: float       # 成交率（0~1）
    process_avg: float
    soft_avg: float
    deal_avg: float
    dimensions: list[DimensionStat] = []
    trend: list[TrendPoint] = []


class TeamMemberStat(BaseModel):
    username: str
    sessions: int
    deals: int
    deal_rate: float
    process_avg: float
    soft_avg: float
    deal_avg: float
    overall: float


class DimDistribution(BaseModel):
    key: str
    name: str
    group: str
    min: float
    avg: float
    max: float


class TeamOverview(BaseModel):
    members: list[TeamMemberStat] = []
    distribution: list[DimDistribution] = []


class SalesList(BaseModel):
    items: list[str] = []


class AssignmentCreate(BaseModel):
    sales_username: str
    scene: str
    personality: str
    target_dims: list[str] = []
    required_count: int = Field(default=3, ge=1, le=50)
    language: str = "zh"
    note: str = ""


class AssignmentUpdate(BaseModel):
    status: str | None = Field(default=None, description="open / completed / cancelled")
    note: str | None = None
    required_count: int | None = Field(default=None, ge=1, le=50)


class AssignmentRead(BaseModel):
    id: int
    sales_username: str
    scene: str
    scene_name: str
    personality: str
    personality_name: str
    target_dims: list[str] = []
    required_count: int
    language: str
    note: str
    status: str
    created_by: str | None = None
    created_at: datetime
    completed_at: datetime | None = None
    progress: int = 0
    completed: bool = False
    target_dim_scores: list[DimensionStat] = []


class AssignmentList(BaseModel):
    total: int
    items: list[AssignmentRead] = []
