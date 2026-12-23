import uuid

from sqlalchemy.orm import Session

from .models.core import Space


def build_path(db: Session, space_id: uuid.UUID | None) -> str | None:
    """从底层空间往上拼出完整位置路径，如 我的家 / 书房 / 书桌 / 左侧抽屉。"""
    if space_id is None:
        return None
    parts: list[str] = []
    current: uuid.UUID | None = space_id
    seen: set[uuid.UUID] = set()
    while current is not None and current not in seen:
        seen.add(current)
        space = db.get(Space, current)
        if space is None:
            break
        parts.append(space.name)
        current = space.parent_id
    return " / ".join(reversed(parts))
