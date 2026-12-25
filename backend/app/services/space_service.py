import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..errors import fail
from ..models.core import Household, Item, Space
from ..schemas.inventory import SpaceCreate, SpacePatch
from ..utils import build_path
from .idempotency import lock_household
from .search_index import reindex
from .household_root import ensure_root


def get_space(db: Session, household_id: uuid.UUID, space_id: uuid.UUID) -> Space:
    space = db.get(Space, space_id)
    if space is None or space.household_id != household_id:
        fail(404, "NOT_FOUND", "空间不存在")
    return space


def as_dict(db: Session, space: Space) -> dict:
    count = db.scalar(select(func.count()).select_from(Item).where(
        Item.household_id == space.household_id, Item.current_space_id == space.id)) or 0
    return {"id": space.id, "name": space.name, "kind": space.kind, "parent_id": space.parent_id,
            "location_path": build_path(db, space.id), "item_count": count}


def _validate_parent(db, household_id, parent_id, child_id=None):
    current, seen = parent_id, set()
    while current is not None:
        if current == child_id or current in seen:
            fail(409, "CONFLICT", "空间不能放入自身或其后代中")
        seen.add(current)
        current = get_space(db, household_id, current).parent_id


def create_space(db: Session, household_id: uuid.UUID, req: SpaceCreate) -> dict:
    lock_household(db, household_id)
    root = ensure_root(db, household_id)
    values = req.model_dump()
    values["parent_id"] = req.parent_id or root.id
    values["kind"] = "room" if req.kind == "home" else req.kind
    _validate_parent(db, household_id, values["parent_id"])
    space = Space(household_id=household_id, **values)
    db.add(space)
    db.flush()
    result = as_dict(db, space)
    db.commit()
    return result


def update_space(db: Session, household_id: uuid.UUID, space_id: uuid.UUID, req: SpacePatch) -> dict:
    lock_household(db, household_id)
    root = ensure_root(db, household_id)
    space = get_space(db, household_id, space_id)
    changes = req.model_dump(exclude_unset=True, exclude={"expected_parent_id"})
    if "expected_parent_id" in req.model_fields_set and space.parent_id != req.expected_parent_id:
        fail(409, "CONFLICT", "空间已被移动，请刷新后重试")
    if space.id == root.id:
        if ("parent_id" in changes and changes["parent_id"] is not None) or changes.get("kind", "home") != "home":
            fail(400, "INVALID_REQUEST", "家的根位置不能移动或改变类型")
        if "name" in changes:
            db.get(Household, household_id).name = changes["name"]
    elif "parent_id" in changes and changes["parent_id"] is None:
        fail(400, "INVALID_REQUEST", "请选择上级位置，只有家的根位置可以没有上级")
    parent_id = changes.get("parent_id", space.parent_id)
    _validate_parent(db, household_id, parent_id, space.id)
    if space.id != root.id and changes.get("kind", space.kind) == "home":
        fail(400, "INVALID_REQUEST", "只有家的根位置使用家庭类型")
    for key, value in changes.items():
        setattr(space, key, value)
    db.flush()
    # v1 数据量小：空间改名/移动后刷新家庭索引，覆盖所有后代位置路径。
    for item_id in db.scalars(select(Item.id).where(Item.household_id == household_id)).all():
        reindex(db, item_id, household_id)
    result = as_dict(db, space)
    db.commit()
    return result


def delete_space(db: Session, household_id: uuid.UUID, space_id: uuid.UUID):
    lock_household(db, household_id)
    root = ensure_root(db, household_id)
    space = get_space(db, household_id, space_id)
    if space.id == root.id:
        fail(409, "CONFLICT", "家的根位置不能删除")
    child = db.scalar(select(Space.id).where(Space.parent_id == space_id).limit(1))
    item = db.scalar(select(Item.id).where(Item.current_space_id == space_id).limit(1))
    if child is not None or item is not None:
        fail(409, "CONFLICT", "请先移走子空间和物品，再删除此空间")
    db.delete(space)
    db.commit()


def list_spaces(db: Session, household_id: uuid.UUID, limit: int, offset: int):
    rows = db.scalars(select(Space).where(Space.household_id == household_id)
                      .order_by(Space.name, Space.id).limit(limit).offset(offset)).all()
    total = db.scalar(select(func.count()).select_from(Space).where(Space.household_id == household_id)) or 0
    return {"results": [as_dict(db, row) for row in rows], "total": total}


def tree(db: Session, household_id: uuid.UUID):
    lock_household(db, household_id)
    ensure_root(db, household_id)
    rows = db.scalars(select(Space).where(Space.household_id == household_id).order_by(Space.name, Space.id)).all()
    nodes = {row.id: {**as_dict(db, row), "children": []} for row in rows}
    roots = []
    for row in rows:
        if row.parent_id in nodes:
            nodes[row.parent_id]["children"].append(nodes[row.id])
        else:
            roots.append(nodes[row.id])
    db.commit()
    return roots
