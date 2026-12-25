"""One household-named root; preserve all legacy space IDs when adopting old trees."""
from sqlalchemy import select
from ..models.core import Household, Space, Item
from ..errors import fail


def ensure_root(db, household_id):
    household = db.get(Household, household_id)
    if household is None:
        fail(404, "NOT_FOUND", "家庭不存在")
    roots = db.scalars(select(Space).where(Space.household_id == household_id,
        Space.parent_id.is_(None)).order_by(Space.id)).all()
    root = next((s for s in roots if s.kind == "home" and s.name == household.name), None)
    changed = False
    if root is None:
        root = Space(household_id=household_id, name=household.name, kind="home")
        db.add(root); db.flush(); changed = True
    for space in roots:
        if space.id != root.id:
            space.parent_id = root.id
            if space.kind == "home":
                space.kind = "room"
            changed = True
    db.flush()
    if changed:
        from .search_index import reindex
        for item_id in db.scalars(select(Item.id).where(Item.household_id == household_id)):
            reindex(db, item_id, household_id)
    return root
