import math
import uuid
from typing import Literal

from pydantic import Field, model_validator

from .inventory import InputModel, ItemFields


class Rectangle(InputModel):
    bbox: tuple[float, float, float, float] = (0, 0, 1, 1)

    @model_validator(mode="after")
    def valid_rectangle(self):
        l, t, r, b = self.bbox
        if any(not math.isfinite(v) or not 0 <= v <= 1 for v in self.bbox) or l >= r or t >= b:
            raise ValueError("框选范围须为 0～1，且左小于右、上小于下")
        return self


class CropCreate(Rectangle):
    idempotency_key: uuid.UUID


class JobCreate(InputModel):
    idempotency_key: uuid.UUID
    photo_ids: list[uuid.UUID] = Field(min_length=1, max_length=8)
    current_space_id: uuid.UUID | None = None
    mode: Literal["manual", "ai"] = "manual"
    move_session_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def unique_photos(self):
        if len(set(self.photo_ids)) != len(self.photo_ids):
            raise ValueError("照片不能重复")
        return self


class CandidateFields(ItemFields, Rectangle):
    photo_id: uuid.UUID

    @model_validator(mode="after")
    def own_avatar(self):
        if self.avatar_url is not None:
            raise ValueError("候选头像由照片框选生成")
        return self


class CandidateWrite(CandidateFields):
    expected_version: int = Field(ge=0, strict=True)


class JobVersion(InputModel):
    expected_version: int = Field(ge=0, strict=True)


class MergeRequest(JobVersion):
    keep_id: uuid.UUID
    source_ids: list[uuid.UUID] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def unique_sources(self):
        if self.keep_id in self.source_ids or len(set(self.source_ids)) != len(self.source_ids):
            raise ValueError("不能重复合并同一候选")
        return self


class ConfirmRequest(JobVersion):
    idempotency_key: uuid.UUID
    candidate_ids: list[uuid.UUID] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def unique_candidates(self):
        if len(set(self.candidate_ids)) != len(self.candidate_ids):
            raise ValueError("确认列表包含重复候选")
        return self
