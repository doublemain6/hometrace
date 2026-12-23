import uuid
from datetime import datetime, timezone

from .constants import DEMO_HOUSEHOLD_ID, DEMO_MEMBER_ID
from .db import SessionLocal
from .models.core import Household, Item, Member, Space
from .models.search_move import ItemEmbedding
from .services.ai import ai


def _now() -> datetime:
    return datetime.now(timezone.utc)


def ensure_seed() -> None:
    """幂等：首次启动灌入演示数据（一个家庭、几个空间、若干物品及其 embedding）。"""
    db = SessionLocal()
    try:
        if db.get(Household, DEMO_HOUSEHOLD_ID):
            return

        db.add(Household(id=DEMO_HOUSEHOLD_ID, name="我的家"))
        db.add(Member(id=DEMO_MEMBER_ID, household_id=DEMO_HOUSEHOLD_ID, name="组员B", is_owner=True))

        study = Space(id=uuid.uuid4(), household_id=DEMO_HOUSEHOLD_ID, name="书房", kind="room")
        desk = Space(id=uuid.uuid4(), household_id=DEMO_HOUSEHOLD_ID, parent_id=study.id, name="书桌", kind="furniture")
        drawer = Space(id=uuid.uuid4(), household_id=DEMO_HOUSEHOLD_ID, parent_id=desk.id, name="左侧抽屉", kind="drawer")
        living = Space(id=uuid.uuid4(), household_id=DEMO_HOUSEHOLD_ID, name="客厅", kind="room")
        tv = Space(id=uuid.uuid4(), household_id=DEMO_HOUSEHOLD_ID, parent_id=living.id, name="电视柜", kind="furniture")
        db.add_all([study, desk, drawer, living, tv])
        db.flush()

        items_data = [
            ("黑色转接头", "数码", ["black"], "细长", ["电脑", "转接"], drawer.id),
            ("胶带", "文具", ["white"], None, [], drawer.id),
            ("剪刀", "文具", ["grey"], None, [], drawer.id),
            ("回形针", "文具", ["grey"], "细长", [], drawer.id),
            ("红色圆形盒子", "收纳", ["red"], "圆形", ["盒子"], tv.id),
            ("充电器", "数码", ["white"], "细长", ["充电"], desk.id),
        ]
        items: list[Item] = []
        for name, cat, colors, shape, tags, sid in items_data:
            it = Item(
                household_id=DEMO_HOUSEHOLD_ID,
                name=name,
                category=cat,
                colors=colors,
                shape=shape,
                tags=tags,
                current_space_id=sid,
                last_confirmed_at=_now(),
                version=0,
            )
            db.add(it)
            items.append(it)
        db.flush()

        for it in items:
            text = f"{it.name} {it.category or ''} {' '.join(it.colors)} {it.shape or ''} {' '.join(it.tags)}"
            db.add(
                ItemEmbedding(
                    item_id=it.id,
                    household_id=DEMO_HOUSEHOLD_ID,
                    embedding=ai.embed(text),
                    embedding_text=text,
                    model="bge-m3-mock",
                )
            )

        db.commit()
    finally:
        db.close()
