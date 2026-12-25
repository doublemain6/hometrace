import uuid
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session
from fastapi.encoders import jsonable_encoder

from ..models.core import Item
from ..config import settings
from ..errors import fail
from ..models.search_move import LocationSuggestion
from ..utils import build_path
from .ai import ai
from .usage import log_usage
from .ai_gateway import metered
from .local_embeddings import encode, model_key
from .search_service import _cosine


def suggest(db: Session, household_id: uuid.UUID, req) -> dict:
    target = db.get(Item, req.item_id) if req.item_id else None
    if req.item_id and (target is None or target.household_id != household_id):
        fail(404, "NOT_FOUND", "物品不存在")
    with metered(db, household_id, "suggestion_parse"):
        parsed = ai.parse_query(req.q)
    target_cat = target.category if target else None

    items = db.scalars(select(Item).where(Item.household_id == household_id)).all()
    buckets: dict[uuid.UUID, list[Item]] = defaultdict(list)
    for it in items:
        if it.current_space_id:
            buckets[it.current_space_id].append(it)

    semantic = {}
    if not settings.mock_ai and buckets:
        ids = list(buckets)
        vectors = encode([req.q] + [" ".join(i.name + " " + (i.category or "") for i in buckets[sid]) for sid in ids])
        semantic = {sid: max(0, _cosine(vectors[0], vector)) for sid, vector in zip(ids, vectors[1:])}
    scored = []
    for sid, its in buckets.items():
        score = semantic.get(sid, 0)
        names = [i.name for i in its]
        if target_cat and any(i.category == target_cat for i in its):
            score += .2 if not settings.mock_ai else 2
        for kw in parsed.keywords:
            if any(kw and kw in n for n in names):
                score += .15 if not settings.mock_ai else 1
        if score >= (.4 if not settings.mock_ai else .01):
            scored.append((score, sid, names))

    scored.sort(key=lambda x: -x[0])
    candidates = []
    for score, sid, names in scored[:3]:
        path = build_path(db, sid)
        confidence = ("high" if score >= .8 else "medium" if score >= .6 else "low") if not settings.mock_ai else ("high" if score >= 3 else "medium" if score >= 2 else "low")
        candidates.append(
            {
                "space_id": sid,
                "location_path": path,
                "confidence": confidence,
                "reasons": ai.phrase_suggestion(req.q, path, names[:3]),
            }
        )

    insufficient = len(candidates) == 0
    rec = LocationSuggestion(
        household_id=household_id,
        query=req.q,
        item_id=req.item_id,
        insufficient_evidence=insufficient,
        candidates=jsonable_encoder(candidates),
    )
    db.add(rec)
    db.flush()
    log_usage(db, household_id=household_id, feature="location_suggest", tokens=0,
              provider="mock" if settings.mock_ai else "local", model="mock" if settings.mock_ai else model_key())
    db.commit()

    return {
        "suggestion_id": rec.id,
        "query": req.q,
        "insufficient_evidence": insufficient,
        "candidates": candidates,
    }


def set_feedback(db: Session, suggestion_id: uuid.UUID, result: str, household_id: uuid.UUID) -> bool:
    rec = db.get(LocationSuggestion, suggestion_id)
    if rec is None or rec.household_id != household_id:
        return False
    rec.feedback = result
    db.commit()
    return True
