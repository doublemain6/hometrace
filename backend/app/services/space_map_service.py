from sqlalchemy import select
from sqlalchemy.orm import Session

from ..errors import fail
from ..models.core import Item, Space, _now
from ..models.space_map import SpaceMap
from ..schemas.space_map import MapSave
from .idempotency import lock_household
from .space_service import get_space


def read_map(db: Session, household_id, space_id):
    get_space(db, household_id, space_id)
    layout = db.get(SpaceMap, space_id)
    children = set(str(id) for id in db.scalars(select(Space.id).where(
        Space.household_id == household_id, Space.parent_id == space_id)).all())
    items = set(str(id) for id in db.scalars(select(Item.id).where(
        Item.household_id == household_id, Item.current_space_id == space_id)).all())
    return {"space_id": space_id, "version": layout.version if layout else 0,
            "placements": [p for p in layout.placements if p["space_id"] in children] if layout else [],
            "item_placements": [p for p in layout.item_placements if p["item_id"] in items] if layout else []}


def save_map(db: Session, household_id, space_id, req: MapSave):
    lock_household(db, household_id)
    get_space(db, household_id, space_id)
    layout = db.get(SpaceMap, space_id)
    if req.expected_version != (layout.version if layout else 0):
        fail(409, "CONFLICT", "地图已在其他设备更新，请重新加载后再调整")
    children = set(db.scalars(select(Space.id).where(
        Space.household_id == household_id, Space.parent_id == space_id)).all())
    if any(p.space_id not in children for p in req.placements):
        fail(400, "INVALID_REQUEST", "地图只能放置当前位置的直接下级，请重新加载位置")
    items = set(db.scalars(select(Item.id).where(Item.household_id == household_id, Item.current_space_id == space_id)))
    if req.item_placements is not None and any(p.item_id not in items for p in req.item_placements):
        fail(400, "INVALID_REQUEST", "地图只能放置当前位置直接存放的物品")
    if layout is None:
        layout = SpaceMap(space_id=space_id, household_id=household_id, version=0)
        db.add(layout)
    layout.placements = [p.model_dump(mode="json") for p in req.placements]
    if req.item_placements is not None:
        layout.item_placements = [p.model_dump(mode="json") for p in req.item_placements]
    layout.version += 1
    layout.updated_at = _now()
    db.commit()
    return read_map(db, household_id, space_id)
