import uuid
from typing import Literal

from pydantic import BaseModel, Field, model_validator
from .inventory import InputModel

FurnitureIcon = Literal["cabinet", "desk", "bed", "sofa", "box", "shelf", "room"]


class MapPlacement(InputModel):
    space_id: uuid.UUID
    x: float = Field(ge=0, le=100, allow_inf_nan=False)
    y: float = Field(ge=0, le=100, allow_inf_nan=False)
    icon: FurnitureIcon


class MapSave(InputModel):
    expected_version: int = Field(ge=0, strict=True)
    placements: list[MapPlacement] = Field(max_length=500)

    @model_validator(mode="after")
    def unique_spaces(self):
        ids = [p.space_id for p in self.placements]
        if len(ids) != len(set(ids)):
            raise ValueError("同一位置只能出现一次")
        return self


class MapOut(BaseModel):
    space_id: uuid.UUID
    version: int
    placements: list[MapPlacement]
