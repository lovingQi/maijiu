"""评测 API Schemas [S3 · Checklist #18-20]"""
from pydantic import BaseModel, ConfigDict, Field


class EvidenceItem(BaseModel):
    turn_no: int
    round_no: int | None = None
    snippet: str


class ScoreResultRead(BaseModel):
    group: str
    dimension_key: str
    dimension_name: str
    score: float
    evidence: list[EvidenceItem] = []
    explanation: str = ""
    extra: dict = Field(default_factory=dict)


class ReportResponse(BaseModel):
    session_id: int
    outcome: str | None = None
    process_score: float
    soft_score: float
    deal_score: float
    summary: str
    coach_review: dict | None = None
    dimensions: list[ScoreResultRead] = []
    attributions: list[dict] = []
    curve: dict = Field(default_factory=dict)


class DimensionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    group: str
    key: str
    name: str
    rule: dict
    weight: float
    scene_weight: dict
    personality_weight: dict
    active: bool


class DimensionUpdate(BaseModel):
    name: str | None = None
    weight: float | None = None
    active: bool | None = None
    rule: dict | None = None
    scene_weight: dict | None = None
    personality_weight: dict | None = None


class DealConfigRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    weights: dict
    thresholds: dict = Field(default_factory=dict)
    scene_weight: dict
    personality_weight: dict
    active: bool


class DealConfigUpdate(BaseModel):
    weights: dict | None = None
    thresholds: dict | None = None
    scene_weight: dict | None = None
    personality_weight: dict | None = None
