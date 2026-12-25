import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator
from .inventory import InputModel


class MoveCreateRequest(InputModel):
    name: str = Field(min_length=1, max_length=200)
    new_home_name: str | None = Field(default=None, min_length=1, max_length=200)
    source_space_id: uuid.UUID | None = None
    target_space_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def unique_target(self):
        if self.new_home_name and self.target_space_id:
            raise ValueError("请选择已有新位置或创建新地点")
        if self.source_space_id and self.source_space_id == self.target_space_id:
            raise ValueError("搬出和搬入位置不能相同")
        return self


class MovePatch(InputModel):
    status: Literal["in_progress", "completed", "cancelled"]


class MoveItemOut(BaseModel):
    move_item_id: uuid.UUID
    item_id: uuid.UUID
    snapshot: dict
    verification_status: str
    item_version: int = 0
    current_quantity: int = 1
    current_unit: str = "个"
    current_space_id: uuid.UUID | None = None
    current_space_path: str | None = None
    suggested_space_id: uuid.UUID | None = None
    suggested_reason: str | None = None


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
    source_space_id: uuid.UUID | None = None
    target_space_id: uuid.UUID | None = None
    target_space_path: str | None = None
    latest_observation: dict | None = None


class ObservationRequest(InputModel):
    photo_ids: list[uuid.UUID] = Field(default_factory=list, max_length=8)
    note: str | None = Field(default=None, max_length=1000)
    registration_job_id: uuid.UUID | None = None
    expected_job_version: int | None = Field(default=None, ge=0, strict=True)
    target_space_id: uuid.UUID | None = None
    candidate_ids: list[uuid.UUID] | None = Field(default=None, min_length=1, max_length=100)
    idempotency_key: uuid.UUID = Field(default_factory=uuid.uuid4)


class MatchSuggestion(BaseModel):
    move_item_id: uuid.UUID
    item_id: uuid.UUID
    suggested_space_id: uuid.UUID | None = None
    suggested_space_path: str | None = None
    reason: str | None = None
    confidence: str = "medium"
    photo_id: uuid.UUID | None = None
    candidate_id: uuid.UUID | None = None
    candidate_name: str | None = None
    quantity_warning: str | None = None
    evidence: dict = Field(default_factory=dict)


class ObservationResponse(BaseModel):
    task_id: uuid.UUID
    status: str
    matches: list[MatchSuggestion] = Field(default_factory=list)
    unmatched_candidates: list[dict] = Field(default_factory=list)
    unverified_count: int = 0
    message: str | None = None


class ConfirmationItem(BaseModel):
    move_item_id: uuid.UUID
    result: Literal["found", "not_found", "lost", "not_moved"]
    item_id: uuid.UUID | None = None
    new_space_id: uuid.UUID | None = None
    evidence: dict = Field(default_factory=dict)
    expected_version: int = Field(default=0, ge=0, strict=True)  # Item.version
    quantity_checked: bool = False

    @model_validator(mode="after")
    def require_target(self):
        if self.result == "found" and self.new_space_id is None:
            raise ValueError("找到物品时必须指定新位置")
        return self


class ConfirmationsRequest(BaseModel):
    idempotency_key: uuid.UUID
    confirmations: list[ConfirmationItem] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def unique_items(self):
        if len({c.move_item_id for c in self.confirmations}) != len(self.confirmations):
            raise ValueError("同一核验条目不能重复提交")
        return self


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
