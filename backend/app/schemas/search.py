import uuid
from datetime import datetime

from pydantic import BaseModel, Field
from .inventory import InputModel


class SearchRequest(InputModel):
    q: str | None = Field(default=None, max_length=1000)
    name: str | None = Field(default=None, max_length=200)
    category: str | None = Field(default=None, max_length=100)
    colors: list[str] = Field(default_factory=list, max_length=20)
    shape: str | None = Field(default=None, max_length=100)
    tags: list[str] = Field(default_factory=list, max_length=50)
    space_id: uuid.UUID | None = None
    include_descendants: bool = True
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
