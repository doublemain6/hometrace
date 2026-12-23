import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    q: str | None = None
    name: str | None = None
    category: str | None = None
    colors: list[str] = Field(default_factory=list)
    shape: str | None = None
    tags: list[str] = Field(default_factory=list)
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class SearchResult(BaseModel):
    item_id: uuid.UUID
    name: str
    avatar_url: str | None = None
    space_id: uuid.UUID | None = None
    location_path: str | None = None
    last_confirmed_at: datetime | None = None
    match_reasons: list[str] = Field(default_factory=list)
    score: float = 0.0


class SearchResponse(BaseModel):
    results: list[SearchResult]
    total: int
    search_mode: str  # attribute / keyword / semantic / hybrid
    took_ms: int = 0
