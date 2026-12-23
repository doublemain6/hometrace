import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class MoveCreateRequest(BaseModel):
    name: str
    new_home_name: str | None = None


class MoveItemOut(BaseModel):
    move_item_id: uuid.UUID
    item_id: uuid.UUID
    snapshot: dict
    verification_status: str


class MoveSummary(BaseModel):
    total: int = 0
    confirmed: int = 0
    suggested: int = 0
    unverified: int = 0
    not_moved: int = 0
    lost: int = 0


class MoveSessionOut(BaseModel):
    id: uuid.UUID
    name: str
    status: str
    created_at: datetime
    summary: MoveSummary | None = None
    items: list[MoveItemOut] | None = None


class ObservationRequest(BaseModel):
    photo_ids: list[uuid.UUID] = Field(default_factory=list)
    note: str | None = None


class MatchSuggestion(BaseModel):
    move_item_id: uuid.UUID
    item_id: uuid.UUID
    suggested_space_id: uuid.UUID | None = None
    suggested_space_path: str | None = None
    reason: str | None = None
    confidence: str = "medium"
    photo_id: uuid.UUID | None = None


class ObservationResponse(BaseModel):
    task_id: uuid.UUID
    status: str
    matches: list[MatchSuggestion] = Field(default_factory=list)


class ConfirmationItem(BaseModel):
    move_item_id: uuid.UUID
    result: str  # found / not_found / lost / not_moved
    item_id: uuid.UUID | None = None
    new_space_id: uuid.UUID | None = None
    evidence: dict = Field(default_factory=dict)
    expected_version: int = 0


class ConfirmationsRequest(BaseModel):
    idempotency_key: uuid.UUID
    confirmations: list[ConfirmationItem]


class ConfirmedOut(BaseModel):
    move_item_id: uuid.UUID
    item_id: uuid.UUID | None = None
    new_space_id: uuid.UUID | None = None
    new_version: int | None = None


class ConflictOut(BaseModel):
    move_item_id: uuid.UUID
    reason: str
    current_version: int | None = None


class ConfirmationsResponse(BaseModel):
    confirmed: list[ConfirmedOut] = Field(default_factory=list)
    conflicts: list[ConflictOut] = Field(default_factory=list)
    rejected: list[ConflictOut] = Field(default_factory=list)
