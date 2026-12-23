import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from ..models.core import Item

# —— 组长 A 负责实现：权限检查 + 位置更新 + 历史记录 ——
# B 的搬家模块只调用本方法，不直接改 Item。


def move_item(
    db: Session,
    item_id: uuid.UUID,
    new_space_id: uuid.UUID | None,
    expected_version: int,
) -> tuple[Item | None, str]:
    item = db.get(Item, item_id)
    if item is None:
        return None, "NOT_FOUND"
    if item.version != expected_version:
        return None, "VERSION_CONFLICT"
    item.current_space_id = new_space_id
    item.version = item.version + 1
    item.last_confirmed_at = datetime.now(timezone.utc)
    db.add(item)
    # TODO: A 补充位置变更历史记录（PositionHistory）
    return item, "OK"
