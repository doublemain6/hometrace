import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.core import Item
from ..models.search_move import MoveItem, MoveSession
from ..utils import build_path
from ..errors import fail
from .ai import ai
from .idempotency import lock_household, remember, replay
from .item_service import move_item
from .usage import log_usage


def _now() -> datetime:
    return datetime.now(timezone.utc)


def create_session(db: Session, household_id: uuid.UUID, req, member_id: uuid.UUID) -> MoveSession:
    lock_household(db, household_id)
    session = MoveSession(household_id=household_id, name=req.name, status="open", created_by=member_id)
    db.add(session)
    db.flush()

    items = db.scalars(select(Item).where(Item.household_id == household_id)).all()
    for it in items:
        path = build_path(db, it.current_space_id)
        snapshot = {
            "name": it.name,
            "category": it.category,
            "colors": it.colors,
            "shape": it.shape,
            "avatar_url": it.avatar_url,
            "old_space_id": str(it.current_space_id) if it.current_space_id else None,
            "old_space_path": path,
            "quantity": it.quantity,
            "unit": it.unit,
        }
        db.add(MoveItem(move_session_id=session.id, item_id=it.id, snapshot=snapshot, verification_status="unverified"))
    db.commit()
    db.refresh(session)
    return session


def _summary(db: Session, session_id: uuid.UUID) -> dict:
    items = db.scalars(select(MoveItem).where(MoveItem.move_session_id == session_id)).all()
    s = {"total": len(items), "confirmed": 0, "suggested": 0, "unverified": 0, "not_moved": 0, "lost": 0}
    for it in items:
        s[it.verification_status] = s.get(it.verification_status, 0) + 1
    return s


def get_session_out(db: Session, session: MoveSession, with_items: bool) -> dict:
    summary = _summary(db, session.id)
    out = {
        "id": session.id,
        "name": session.name,
        "status": session.status,
        "created_at": session.created_at,
        "summary": summary,
    }
    if with_items:
        items = db.scalars(select(MoveItem).where(MoveItem.move_session_id == session.id)).all()
        out["items"] = [
            {
                "move_item_id": it.id,
                "item_id": it.item_id,
                "snapshot": it.snapshot,
                "verification_status": it.verification_status,
            }
            for it in items
        ]
    return out


def list_sessions(db: Session, household_id: uuid.UUID) -> list[dict]:
    sessions = db.scalars(select(MoveSession).where(MoveSession.household_id == household_id).order_by(MoveSession.created_at.desc())).all()
    return [get_session_out(db, s, with_items=False) for s in sessions]


def submit_observations(db: Session, household_id: uuid.UUID, session: MoveSession, req) -> dict:
    # TODO: 真实实现 —— 依赖 A 的识图候选（对接点 4）。当前为桩：仅把未核验项标记为 suggested。
    items = db.scalars(select(MoveItem).where(MoveItem.move_session_id == session.id, MoveItem.verification_status == "unverified")).all()
    matches = []
    for it in items:
        it.verification_status = "suggested"
        it.suggested_reason = "mock：未接入识图，待 A 提供候选"
        matches.append(
            {
                "move_item_id": it.id,
                "item_id": it.item_id,
                "suggested_space_id": None,
                "suggested_space_path": None,
                "reason": it.suggested_reason,
                "confidence": "low",
                "photo_id": req.photo_ids[0] if req.photo_ids else None,
            }
        )
    log_usage(db, household_id=household_id, feature="move_match", tokens=0)
    db.commit()
    task_id = uuid.uuid4()
    return {"task_id": task_id, "status": "ready", "matches": matches}


def confirm(db: Session, household_id: uuid.UUID, session: MoveSession, req, member_id: uuid.UUID) -> dict:
    lock_household(db, household_id)
    db.refresh(session)
    operation, payload = f"move-confirm:{session.id}", req.model_dump(mode="json")
    cached = replay(db, household_id, operation, req.idempotency_key, payload)
    if cached is not None:
        return cached
    if session.status in ("completed", "cancelled"):
        fail(409, "CONFLICT", "已结束的搬家任务不能继续确认")
    confirmed, conflicts, rejected = [], [], []
    for c in req.confirmations:
        mi = db.get(MoveItem, c.move_item_id)
        if mi is None or mi.move_session_id != session.id or mi.verification_status in ("confirmed", "not_moved", "lost"):
            rejected.append({"move_item_id": c.move_item_id, "reason": "INVALID_STATE"})
            continue

        if c.result == "found":
            target_item_id = c.item_id or mi.item_id
            if target_item_id != mi.item_id:
                rejected.append({"move_item_id": c.move_item_id, "reason": "ITEM_MISMATCH"})
                continue
            item, err = move_item(db, target_item_id, c.new_space_id, c.expected_version,
                                  household_id=household_id, member_id=member_id, evidence=c.evidence)
            if err == "VERSION_CONFLICT":
                current = db.get(Item, target_item_id)
                conflicts.append({"move_item_id": c.move_item_id, "reason": "VERSION_CONFLICT", "current_version": current.version if current else None})
                continue
            if err != "OK":
                rejected.append({"move_item_id": c.move_item_id, "reason": err})
                continue
            mi.confirmed_result = "found"
            mi.confirmed_space_id = c.new_space_id
            mi.verification_status = "confirmed"
            confirmed.append({"move_item_id": c.move_item_id, "item_id": target_item_id, "new_space_id": c.new_space_id, "new_version": item.version})
        else:
            mi.confirmed_result = c.result
            mi.verification_status = "unverified" if c.result == "not_found" else c.result
            confirmed.append({"move_item_id": c.move_item_id, "item_id": mi.item_id, "new_space_id": None, "new_version": None})

        mi.confirmed_at = _now()
        mi.confirmed_by = member_id
        mi.version += 1

    if confirmed and session.status == "open":
        session.status = "in_progress"
    result = {"confirmed": confirmed, "conflicts": conflicts, "rejected": rejected}
    remember(db, household_id, operation, req.idempotency_key, payload, result)
    db.commit()
    return result
