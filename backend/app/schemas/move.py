import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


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
    result: Literal["found", "not_found", "lost", "not_moved"]
    item_id: uuid.UUID | None = None
    new_space_id: uuid.UUID | None = None
    evidence: dict = Field(default_factory=dict)
    expected_version: int = Field(default=0, ge=0, strict=True)  # Item.version

    @model_validator(mode="after")
    def require_target(self):
        if self.result == "found" and self.new_space_id is None:
            raise ValueError("找到物品时必须指定新位置")
        return self


class ConfirmationsRequest(BaseModel):
    idempotency_key: uuid.UUID
    confirmations: list[ConfirmationItem] = Field(min_length=1, max_length=100)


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
