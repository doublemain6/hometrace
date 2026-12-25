import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..errors import fail
from ..models.core import Item, PositionHistory, Space
from ..models.search_move import MoveItem
from ..schemas.inventory import ItemCreate, ItemMove, ItemPatch
from ..utils import build_path
from .idempotency import lock_household, remember, replay
from .search_index import reindex, remove
from .space_service import get_space
from .photo_service import validate_avatar


def get_item(db: Session, household_id: uuid.UUID, item_id: uuid.UUID, *, lock=False) -> Item:
    query = select(Item).where(Item.id == item_id, Item.household_id == household_id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    item = db.scalar(query)
    if item is None:
        fail(404, "NOT_FOUND", "物品不存在")
    return item


def as_dict(db: Session, item: Item) -> dict:
    fields = ("id", "household_id", "name", "category", "colors", "shape", "tags", "description",
              "quantity", "unit", "avatar_url", "current_space_id", "last_confirmed_at", "version")
    return {**{key: getattr(item, key) for key in fields}, "location_path": build_path(db, item.current_space_id)}


def _history(db, item, old_space_id, old_path, member_id, evidence):
    db.add(PositionHistory(household_id=item.household_id, item_id=item.id,
                           from_space_id=old_space_id, to_space_id=item.current_space_id,
                           from_path=old_path, to_path=build_path(db, item.current_space_id),
                           item_version=item.version, member_id=member_id, evidence=evidence or {}))


def _check_version(item, expected_version):
    if item.version != expected_version:
        fail(409, "CONFLICT", "物品已被修改，请刷新后重试", current_version=item.version)


def create_item(db: Session, household_id: uuid.UUID, member_id: uuid.UUID, req: ItemCreate):
    lock_household(db, household_id)
    payload = req.model_dump(mode="json")
    cached = replay(db, household_id, "item-create", req.idempotency_key, payload)
    if cached is not None:
        return cached
    values = req.model_dump(exclude={"idempotency_key"})
    item = create_record(db, household_id, member_id, values, {"source": "manual_registration"})
    result = as_dict(db, item)
    remember(db, household_id, "item-create", req.idempotency_key, payload, result)
    db.commit()
    return result


def create_record(db: Session, household_id: uuid.UUID, member_id: uuid.UUID, values: dict, evidence: dict):
    """登记共同入口；不提交事务，供批量照片确认原子使用。"""
    if values.get("current_space_id") is not None:
        get_space(db, household_id, values["current_space_id"])
    validate_avatar(db, household_id, values.get("avatar_url"))
    item = Item(household_id=household_id, **values, version=0, last_confirmed_at=datetime.now(timezone.utc))
    db.add(item)
    db.flush()
    _history(db, item, None, None, member_id, evidence)
    reindex(db, item.id, household_id)
    return item


def update_item(db: Session, household_id: uuid.UUID, member_id: uuid.UUID, item_id: uuid.UUID, req: ItemPatch):
    lock_household(db, household_id)
    item = get_item(db, household_id, item_id, lock=True)
    _check_version(item, req.expected_version)
    changes = req.model_dump(exclude_unset=True, exclude={"expected_version"})
    validate_avatar(db, household_id, changes.get("avatar_url"))
    if changes.get("current_space_id") is not None:
        get_space(db, household_id, changes["current_space_id"])
    old_space_id, old_path = item.current_space_id, build_path(db, item.current_space_id)
    for key, value in changes.items():
        setattr(item, key, value)
    item.version += 1
    if "current_space_id" in changes:
        item.last_confirmed_at = datetime.now(timezone.utc)
        _history(db, item, old_space_id, old_path, member_id, {"source": "item_edit"})
    reindex(db, item.id, household_id)
    result = as_dict(db, item)
    db.commit()
    return result


def move_item(
    db: Session,
    item_id: uuid.UUID,
    new_space_id: uuid.UUID | None,
    expected_version: int,
    *, household_id: uuid.UUID | None = None, member_id: uuid.UUID | None = None, evidence: dict | None = None,
) -> tuple[Item | None, str]:
    """B 的位置更新入口：不 commit，与搬家清单状态一起提交。"""
    if household_id is None:
        return None, "FORBIDDEN"
    lock_household(db, household_id)
    item = db.scalar(select(Item).where(Item.id == item_id, Item.household_id == household_id)
                     .with_for_update().execution_options(populate_existing=True))
    if item is None:
        return None, "NOT_FOUND"
    if item.version != expected_version:
        return None, "VERSION_CONFLICT"
    if new_space_id is not None:
        target = db.get(Space, new_space_id)
        if target is None or target.household_id != household_id:
            return None, "SPACE_NOT_FOUND"
    old_space_id, old_path = item.current_space_id, build_path(db, item.current_space_id)
    item.current_space_id = new_space_id
    item.version = item.version + 1
    item.last_confirmed_at = datetime.now(timezone.utc)
    _history(db, item, old_space_id, old_path, member_id, evidence)
    reindex(db, item.id, household_id)
    return item, "OK"


def relocate(db: Session, household_id: uuid.UUID, member_id: uuid.UUID, item_id: uuid.UUID, req: ItemMove):
    lock_household(db, household_id)
    operation, payload = f"item-move:{item_id}", req.model_dump(mode="json")
    cached = replay(db, household_id, operation, req.idempotency_key, payload)
    if cached is not None:
        return cached
    item, code = move_item(db, item_id, req.new_space_id, req.expected_version,
                           household_id=household_id, member_id=member_id, evidence=req.evidence)
    if code == "VERSION_CONFLICT":
        _check_version(get_item(db, household_id, item_id), req.expected_version)
    if code != "OK":
        fail(404, "NOT_FOUND", "物品或目标空间不存在")
    result = as_dict(db, item)
    remember(db, household_id, operation, req.idempotency_key, payload, result)
    db.commit()
    return result


def delete_item(db: Session, household_id: uuid.UUID, item_id: uuid.UUID, expected_version: int):
    lock_household(db, household_id)
    item = get_item(db, household_id, item_id, lock=True)
    _check_version(item, expected_version)
    if db.scalar(select(MoveItem.id).where(MoveItem.item_id == item_id).limit(1)) is not None:
        fail(409, "CONFLICT", "此物品已被搬家清单引用，不能删除")
    remove(db, item.id, household_id)
    db.delete(item)
    # 历史独立保留，删除物品不抹除记录。
    db.commit()


def batch_relocate(db, household_id, member_id, req):
    lock_household(db, household_id)
    payload = req.model_dump(mode="json")
    cached = replay(db, household_id, "items-batch-move", req.idempotency_key, payload)
    if cached is not None:
        return cached
    get_space(db, household_id, req.new_space_id)
    records = []
    # Validate every row before changing any; a stale selection fails the entire batch.
    for entry in sorted(req.items, key=lambda row: str(row.item_id)):
        item = get_item(db, household_id, entry.item_id, lock=True)
        _check_version(item, entry.expected_version)
        records.append(item)
    for item in records:
        if item.current_space_id != req.new_space_id:
            move_item(db, item.id, req.new_space_id, item.version, household_id=household_id,
                member_id=member_id, evidence={"source": "batch_move"})
    result = {"results": [as_dict(db, item) for item in records], "total": len(records)}
    remember(db, household_id, "items-batch-move", req.idempotency_key, payload, result)
    db.commit()
    return result


def list_items(db: Session, household_id: uuid.UUID, limit: int, offset: int, space_id=None, q=None):
    conditions = [Item.household_id == household_id]
    if space_id is not None:
        get_space(db, household_id, space_id)
        conditions.append(Item.current_space_id == space_id)
    if q:
        conditions.append(Item.name.ilike(f"%{q}%"))
    total = db.scalar(select(func.count()).select_from(Item).where(*conditions)) or 0
    rows = db.scalars(select(Item).where(*conditions).order_by(Item.name, Item.id).limit(limit).offset(offset)).all()
    return {"results": [as_dict(db, item) for item in rows], "total": total}


def history(db: Session, household_id: uuid.UUID, item_id: uuid.UUID, limit: int, offset: int):
    get_item(db, household_id, item_id)
    return db.scalars(select(PositionHistory).where(
        PositionHistory.household_id == household_id, PositionHistory.item_id == item_id,
    ).order_by(PositionHistory.created_at.desc(), PositionHistory.id).limit(limit).offset(offset)).all()
