import uuid
from typing import Literal

from pydantic import BaseModel, Field
from .inventory import InputModel


class LocationSuggestionRequest(InputModel):
    q: str = Field(min_length=1, max_length=1000)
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


class FeedbackRequest(InputModel):
    result: Literal["found", "not_found", "dismissed"]
