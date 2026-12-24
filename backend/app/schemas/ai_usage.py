from pydantic import BaseModel, Field


class ModelRow(BaseModel):
    model: str
    calls: int
    tokens: int
    cost: float


class FeatureRow(BaseModel):
    feature: str
    calls: int
    tokens: int
    cost: float


class AiUsageSeries(BaseModel):
    date: str
    calls: int
    tokens: int
    cost: float


class AiUsageResponse(BaseModel):
    total_calls: int
    total_tokens: int
    total_cost: float
    unpriced_calls: int = 0
    cost_is_complete: bool = True
    by_model: list[ModelRow] = Field(default_factory=list)
    by_feature: list[FeatureRow] = Field(default_factory=list)
    series: list[AiUsageSeries] = Field(default_factory=list)
