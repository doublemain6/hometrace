import uuid
from datetime import datetime, timezone
from difflib import SequenceMatcher

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.core import IdempotencyRecord, Item, Space
from ..models.move_plan import MovePhotoJob, MovePlan
from ..models.registration import Observation, RegistrationJob
from ..models.search_move import MoveItem, MoveSession
from ..utils import build_path
from ..errors import fail
from .space_service import get_space
from .registration_service import get_job
from .photo_service import get_photo
from .idempotency import lock_household, remember, replay
from .item_service import move_item


def _now() -> datetime:
    return datetime.now(timezone.utc)


def create_session(db: Session, household_id: uuid.UUID, req, member_id: uuid.UUID) -> MoveSession:
    lock_household(db, household_id)
    session = MoveSession(household_id=household_id, name=req.name, status="open", created_by=member_id)
    db.add(session)
    db.flush()

    if req.source_space_id:
        get_space(db, household_id, req.source_space_id)
    target_id = req.target_space_id
    if target_id:
        get_space(db, household_id, target_id)
    elif req.new_home_name:
        from .household_root import ensure_root
        root = ensure_root(db, household_id)
        target = Space(household_id=household_id, parent_id=root.id, name=req.new_home_name, kind="room")
        db.add(target); db.flush(); target_id = target.id
    if req.source_space_id and target_id in descendant_ids(db, household_id, req.source_space_id):
        fail(400, "INVALID_REQUEST", "搬入位置不能在搬出位置里面")
    db.add(MovePlan(move_session_id=session.id, source_space_id=req.source_space_id, target_space_id=target_id))
    conditions = [Item.household_id == household_id]
    if req.source_space_id:
        conditions.append(Item.current_space_id.in_(descendant_ids(db, household_id, req.source_space_id)))
    items = db.scalars(select(Item).where(*conditions)).all()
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
    plan = db.get(MovePlan, session.id)
    out = {
        "id": session.id,
        "name": session.name,
        "status": session.status,
        "created_at": session.created_at,
        "summary": summary,
        "source_space_id": plan.source_space_id if plan else None,
        "target_space_id": plan.target_space_id if plan else None,
        "target_space_path": build_path(db, plan.target_space_id) if plan else None,
    }
    if with_items:
        items = db.scalars(select(MoveItem).where(MoveItem.move_session_id == session.id)).all()
        out["items"] = [
            {
                "move_item_id": it.id,
                "item_id": it.item_id,
                "snapshot": it.snapshot,
                "verification_status": it.verification_status,
                "item_version": db.get(Item, it.item_id).version,
                "current_quantity": db.get(Item, it.item_id).quantity,
                "current_unit": db.get(Item, it.item_id).unit,
                "current_space_id": db.get(Item, it.item_id).current_space_id,
                "current_space_path": build_path(db, db.get(Item, it.item_id).current_space_id),
                "suggested_space_id": it.suggested_space_id,
                "suggested_reason": it.suggested_reason,
            }
            for it in items
        ]
        latest = db.scalar(select(IdempotencyRecord).where(
            IdempotencyRecord.household_id == session.household_id,
            IdempotencyRecord.operation == f"move-observation:{session.id}"
        ).order_by(IdempotencyRecord.created_at.desc()).limit(1))
        out["latest_observation"] = latest.response if latest else None
    return out


def list_sessions(db: Session, household_id: uuid.UUID) -> list[dict]:
    sessions = db.scalars(select(MoveSession).where(MoveSession.household_id == household_id).order_by(MoveSession.created_at.desc())).all()
    return [get_session_out(db, s, with_items=False) for s in sessions]


def descendant_ids(db, household_id, root):
    rows = db.scalars(select(Space).where(Space.household_id == household_id)).all()
    ids = {root}
    while True:
        expanded = ids | {s.id for s in rows if s.parent_id in ids}
        if expanded == ids:
            return ids
        ids = expanded


def update_status(db, household_id, session, status):
    lock_household(db, household_id)
    db.refresh(session)
    if session.status == status:
        return get_session_out(db, session, True)
    if session.status in {"completed", "cancelled"}:
        fail(409, "CONFLICT", "已结束的搬家任务不能更改状态")
    summary = _summary(db, session.id)
    if status == "completed" and (summary["unverified"] or summary["suggested"]):
        fail(409, "CONFLICT", "仍有待核验物品，请先确认、标记未搬或明确遗失")
    session.status = status
    db.commit()
    return get_session_out(db, session, True)


def match_score(snapshot, fields):
    clean = lambda value: "".join(c for c in str(value or "").lower() if c.isalnum())
    old, new = clean(snapshot.get("name")), clean(fields.get("name"))
    if not old or not new:
        return 0
    score = 1.0 if old == new else SequenceMatcher(None, old, new).ratio() * .82
    if min(len(old), len(new)) >= 2 and (old in new or new in old):
        score = max(score, .86)
    for key, weight in (("category", .08), ("shape", .05)):
        if snapshot.get(key) and fields.get(key) and snapshot[key] == fields[key]:
            score += weight
    a, b = set(snapshot.get("colors") or []), set(fields.get("colors") or [])
    if a and b:
        score += .05 if a & b else -.25
    return max(0, min(1, score))


def submit_observations(db: Session, household_id: uuid.UUID, session: MoveSession, req) -> dict:
    lock_household(db, household_id)
    db.refresh(session)
    operation, payload = f"move-observation:{session.id}", req.model_dump(mode="json")
    cached = replay(db, household_id, operation, req.idempotency_key, payload)
    if cached is not None:
        return cached
    if session.status in {"completed", "cancelled"}:
        fail(409, "CONFLICT", "已结束的任务不能继续核验")
    for pid in req.photo_ids:
        get_photo(db, household_id, pid)
    if not req.registration_job_id:
        # 照片本身不能当成“已看到全部旧物”的证据。
        return {"task_id": uuid.uuid4(), "status": "manual_required", "matches": [],
                "message": "请先识别或手动框选照片中的物品，再提交候选核验"}
    job = get_job(db, household_id, req.registration_job_id)
    binding = db.get(MovePhotoJob, job.id)
    if binding and binding.move_session_id != session.id:
        fail(409, "CONFLICT", "这组照片已用于其他搬家任务")
    if binding is None:
        db.add(MovePhotoJob(registration_job_id=job.id, move_session_id=session.id))
    if job.status != "ready" or job.version != req.expected_job_version:
        fail(409, "CONFLICT", "照片候选已变化，请刷新后重新核验")
    if req.photo_ids and set(str(p) for p in req.photo_ids) != set(job.photo_ids):
        fail(400, "INVALID_REQUEST", "核验照片与候选任务不一致")
    plan = db.get(MovePlan, session.id)
    target_id = req.target_space_id or (plan.target_space_id if plan else None)
    if target_id:
        get_space(db, household_id, target_id)
    if plan and plan.target_space_id and target_id not in descendant_ids(db, household_id, plan.target_space_id):
        fail(400, "INVALID_REQUEST", "请选择新地点内的核验位置")
    chosen = set(str(i) for i in req.candidate_ids) if req.candidate_ids else {c["id"] for c in job.candidates}
    if chosen - {c["id"] for c in job.candidates}:
        fail(400, "INVALID_REQUEST", "候选不存在")
    entries = db.scalars(select(MoveItem).where(MoveItem.move_session_id == session.id,
        MoveItem.verification_status.in_(["unverified", "suggested"]))).all()
    matches, unmatched, used = [], [], set()
    for candidate in job.candidates:
        if candidate["id"] not in chosen:
            continue
        fields = candidate["fields"]
        ranked = sorted(((match_score(it.snapshot, fields), it) for it in entries if it.id not in used), key=lambda row: -row[0])
        if not ranked or ranked[0][0] < .65:
            unmatched.append({"candidate_id": candidate["id"], "name": fields["name"], "reason": "未找到足够相似的旧物，请人工核对"})
            continue
        score, entry = ranked[0]
        gap = score - (ranked[1][0] if len(ranked) > 1 else 0)
        confidence = "high" if score >= .9 and gap >= .12 else "medium" if score >= .8 and gap >= .08 else "low"
        reason = f"照片候选「{fields['name']}」与旧清单名称、颜色或类别相似；仍需人工确认"
        if gap < .08:
            reason += "；有相似条目，注意核对同款物品"
        quantity_warning = None
        if fields.get("quantity", 1) != entry.snapshot.get("quantity", 1):
            quantity_warning = f"照片候选数量 {fields.get('quantity', 1)}，旧清单数量 {entry.snapshot.get('quantity', 1)}，请逐件核对"
        evidence = {"source": "moving_photo", "registration_job_id": str(job.id),
                    "candidate_id": candidate["id"], "photo_id": candidate["photo_id"],
                    "bbox": candidate["bbox"]}
        entry.verification_status = "suggested"
        entry.suggested_space_id = target_id
        entry.suggested_reason = reason
        matches.append({"move_item_id": entry.id, "item_id": entry.item_id,
            "suggested_space_id": target_id, "suggested_space_path": build_path(db, target_id),
            "reason": reason, "confidence": confidence, "photo_id": candidate["photo_id"],
            "candidate_id": candidate["id"], "candidate_name": fields["name"],
            "quantity_warning": quantity_warning, "evidence": evidence})
        used.add(entry.id)
    if session.status == "open":
        session.status = "in_progress"
    db.flush()
    result = {"task_id": uuid.uuid4(), "status": "ready", "matches": matches,
              "unmatched_candidates": unmatched, "unverified_count": _summary(db, session.id)["unverified"],
              "message": "未匹配不代表遗失；确认前不会移动物品或创建重复档案"}
    remember(db, household_id, operation, req.idempotency_key, payload, result)
    db.commit()
    return result


def photo_evidence(db, household_id, move_session_id, evidence):
    if "registration_job_id" not in evidence:
        if "photo_id" in evidence:
            return None
        return evidence, None
    try:
        job = db.get(RegistrationJob, uuid.UUID(str(evidence["registration_job_id"])))
        if job is None or job.household_id != household_id:
            return None
        binding = db.get(MovePhotoJob, job.id)
        if binding is None or binding.move_session_id != move_session_id:
            return None
        candidate = next((c for c in job.candidates if c["id"] == str(evidence.get("candidate_id"))), None)
        if candidate is None:
            return None
        result = {"source": "moving_photo", "registration_job_id": str(job.id),
                  "candidate_id": candidate["id"], "photo_id": candidate["photo_id"], "bbox": candidate["bbox"],
                  "quantity_in_photo": candidate["fields"].get("quantity", 1)}
        return result, job
    except (ValueError, TypeError):
        return None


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
    plan = db.get(MovePlan, session.id)
    target_ids = descendant_ids(db, household_id, plan.target_space_id) if plan and plan.target_space_id else None
    for c in req.confirmations:
        mi = db.get(MoveItem, c.move_item_id)
        if mi is None or mi.move_session_id != session.id or mi.verification_status in ("confirmed", "not_moved", "lost"):
            rejected.append({"move_item_id": c.move_item_id, "reason": "INVALID_STATE"})
            continue

        if c.result == "found":
            if target_ids is not None and c.new_space_id not in target_ids:
                rejected.append({"move_item_id": c.move_item_id, "reason": "TARGET_OUTSIDE_MOVE"})
                continue
            checked = photo_evidence(db, household_id, session.id, c.evidence)
            if checked is None:
                rejected.append({"move_item_id": c.move_item_id, "reason": "INVALID_PHOTO_EVIDENCE"})
                continue
            evidence, photo_job = checked
            target_item_id = c.item_id or mi.item_id
            if target_item_id != mi.item_id:
                rejected.append({"move_item_id": c.move_item_id, "reason": "ITEM_MISMATCH"})
                continue
            current_item = db.get(Item, target_item_id)
            if photo_job and current_item.version == c.expected_version:
                if evidence["quantity_in_photo"] != current_item.quantity and not c.quantity_checked:
                    rejected.append({"move_item_id": c.move_item_id, "reason": "QUANTITY_REVIEW_REQUIRED"})
                    continue
                evidence = {**evidence, "quantity_checked": c.quantity_checked, "confirmed_quantity": current_item.quantity}
            item, err = move_item(db, target_item_id, c.new_space_id, c.expected_version,
                                  household_id=household_id, member_id=member_id, evidence=evidence)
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
            if photo_job:
                db.add(Observation(household_id=household_id, item_id=target_item_id,
                    photo_id=uuid.UUID(evidence["photo_id"]), registration_job_id=photo_job.id,
                    bbox=evidence["bbox"], source="moving_photo"))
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
