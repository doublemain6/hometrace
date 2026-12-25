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


class ItemPlacement(InputModel):
    item_id: uuid.UUID
    x: float = Field(ge=0, le=100, allow_inf_nan=False)
    y: float = Field(ge=0, le=100, allow_inf_nan=False)


class MapSave(InputModel):
    expected_version: int = Field(ge=0, strict=True)
    placements: list[MapPlacement] = Field(max_length=500)
    item_placements: list[ItemPlacement] | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def unique_spaces(self):
        ids = [p.space_id for p in self.placements]
        if len(ids) != len(set(ids)):
            raise ValueError("同一位置只能出现一次")
        items = [p.item_id for p in (self.item_placements or [])]
        if len(items) != len(set(items)):
            raise ValueError("同一物品只能出现一次")
        return self


class MapOut(BaseModel):
    space_id: uuid.UUID
    version: int
    placements: list[MapPlacement]
    item_placements: list[ItemPlacement] = Field(default_factory=list)
