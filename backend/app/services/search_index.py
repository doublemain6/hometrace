import uuid

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..config import settings
from ..models.core import Item
from ..models.search_move import ItemEmbedding
from ..utils import build_path
from .ai import ai


def reindex(db: Session, item_id: uuid.UUID, household_id: uuid.UUID) -> None:
    """调用者事务内维护 B 的索引，删除也走此入口，不独立 commit。"""
    db.flush()
    item = db.scalar(select(Item).where(Item.id == item_id, Item.household_id == household_id))
    if item is None:
        remove(db, item_id, household_id)
        return
    text = " ".join(filter(None, [item.name, item.category, " ".join(item.colors), item.shape,
                                " ".join(item.tags), item.description, build_path(db, item.current_space_id)]))
    # 日常登记不依赖远程 AI 或模型首次加载；真实索引在搜索时按需刷新。
    vector = ai.embed(text) if settings.mock_ai else []
    record = db.scalar(select(ItemEmbedding).where(
        ItemEmbedding.item_id == item_id, ItemEmbedding.household_id == household_id))
    if record is None:
        record = ItemEmbedding(item_id=item_id, household_id=household_id)
    record.embedding, record.embedding_text = vector, text
    record.model = "bge-m3-mock" if settings.mock_ai else "pending"
    db.add(record)


def remove(db: Session, item_id: uuid.UUID, household_id: uuid.UUID) -> None:
    db.execute(delete(ItemEmbedding).where(
        ItemEmbedding.item_id == item_id, ItemEmbedding.household_id == household_id))
