import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SpaceKind = Literal["home", "room", "furniture", "container", "drawer", "shelf"]
_COLORS = {"黑": "black", "黑色": "black", "红": "red", "红色": "red", "白": "white", "白色": "white",
           "蓝色": "blue", "绿色": "green", "黄色": "yellow", "灰色": "grey", "gray": "grey", "粉色": "pink"}


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class SpaceCreate(InputModel):
    name: str = Field(min_length=1, max_length=200)
    kind: SpaceKind = "room"
    parent_id: uuid.UUID | None = None


class SpacePatch(InputModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    kind: SpaceKind | None = None
    parent_id: uuid.UUID | None = None
    expected_parent_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def check_patch(self):
        if not self.model_fields_set:
            raise ValueError("至少提交一个要修改的字段")
        for field in ("name", "kind"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} 不能为 null")
        return self


class SpaceOut(BaseModel):
    id: uuid.UUID
    name: str
    kind: str
    parent_id: uuid.UUID | None
    location_path: str | None
    item_count: int = 0  # 直接放置的物品档案数，不是 quantity 合计


class SpaceNode(SpaceOut):
    children: list["SpaceNode"] = Field(default_factory=list)


class SpaceList(BaseModel):
    results: list[SpaceOut]
    total: int


class ItemFields(InputModel):
    name: str = Field(min_length=1, max_length=200)
    category: str | None = Field(default=None, max_length=100)
    colors: list[str] = Field(default_factory=list, max_length=20)
    shape: str | None = Field(default=None, max_length=100)
    tags: list[str] = Field(default_factory=list, max_length=50)
    description: str | None = Field(default=None, max_length=1000)
    quantity: int = Field(default=1, ge=1, le=2147483647, strict=True)
    unit: str = Field(default="个", min_length=1, max_length=50)
    avatar_url: str | None = Field(default=None, max_length=500)
    current_space_id: uuid.UUID | None = None

    @field_validator("colors")
    @classmethod
    def normalize_colors(cls, values):
        values = [_COLORS.get(v.strip().lower(), v.strip().lower()) for v in values]
        if any(not v or len(v) > 50 for v in values):
            raise ValueError("颜色必须为 1～50 字符")
        return list(dict.fromkeys(values))

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, values):
        values = [v.strip() for v in values]
        if any(not v or len(v) > 100 for v in values):
            raise ValueError("标签必须为 1～100 字符")
        return list(dict.fromkeys(values))


class ItemCreate(ItemFields):
    idempotency_key: uuid.UUID


class ItemPatch(InputModel):
    expected_version: int = Field(ge=0, strict=True)
    name: str | None = Field(default=None, min_length=1, max_length=200)
    category: str | None = Field(default=None, max_length=100)
    colors: list[str] | None = Field(default=None, max_length=20)
    shape: str | None = Field(default=None, max_length=100)
    tags: list[str] | None = Field(default=None, max_length=50)
    description: str | None = Field(default=None, max_length=1000)
    quantity: int | None = Field(default=None, ge=1, le=2147483647, strict=True)
    unit: str | None = Field(default=None, min_length=1, max_length=50)
    avatar_url: str | None = Field(default=None, max_length=500)
    current_space_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def validate_changes(self):
        changes = self.model_dump(exclude_unset=True, exclude={"expected_version"})
        if not changes:
            raise ValueError("至少提交一个要修改的字段")
        for field in ("name", "colors", "tags", "quantity", "unit"):
            if field in changes and changes[field] is None:
                raise ValueError(f"{field} 不能为 null")
        if "colors" in changes:
            self.colors = ItemFields.normalize_colors(self.colors)
        if "tags" in changes:
            self.tags = ItemFields.normalize_tags(self.tags)
        return self


class ItemMove(InputModel):
    new_space_id: uuid.UUID | None
    expected_version: int = Field(ge=0, strict=True)
    idempotency_key: uuid.UUID
    evidence: dict = Field(default_factory=dict)


class BatchMoveEntry(InputModel):
    item_id: uuid.UUID
    expected_version: int = Field(ge=0, strict=True)


class ItemBatchMove(InputModel):
    items: list[BatchMoveEntry] = Field(min_length=1, max_length=100)
    new_space_id: uuid.UUID
    idempotency_key: uuid.UUID

    @model_validator(mode="after")
    def unique_items(self):
        if len({entry.item_id for entry in self.items}) != len(self.items):
            raise ValueError("物品不能重复选择")
        return self


class ItemOut(ItemFields):
    id: uuid.UUID
    household_id: uuid.UUID
    last_confirmed_at: datetime | None
    version: int
    location_path: str | None


class ItemList(BaseModel):
    results: list[ItemOut]
    total: int


class HistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    item_id: uuid.UUID
    from_space_id: uuid.UUID | None
    to_space_id: uuid.UUID | None
    from_path: str | None
    to_path: str | None
    item_version: int
    member_id: uuid.UUID | None
    evidence: dict
    created_at: datetime
