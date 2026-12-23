import uuid

from pydantic import BaseModel, Field


class LocationSuggestionRequest(BaseModel):
    q: str
    item_id: uuid.UUID | None = None


class Candidate(BaseModel):
    space_id: uuid.UUID | None = None
    location_path: str | None = None
    confidence: str  # high / medium / low
    reasons: list[str] = Field(default_factory=list)


class LocationSuggestionResponse(BaseModel):
    suggestion_id: uuid.UUID
    query: str
    insufficient_evidence: bool = False
    candidates: list[Candidate] = Field(default_factory=list)


class FeedbackRequest(BaseModel):
    result: str  # found / not_found / dismissed
