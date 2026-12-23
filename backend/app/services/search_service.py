import math
import time
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models.core import Item
from ..models.search_move import ItemEmbedding
from ..utils import build_path
from .ai import StructuredQuery, ai
from .usage import log_usage


def _filter_search(db: Session, household_id: uuid.UUID, req, parsed: StructuredQuery | None) -> dict:
    conditions = [Item.household_id == household_id]
    matched_fields: list[str] = []

    if req.name:
        conditions.append(Item.name.ilike(f"%{req.name}%"))
        matched_fields.append(f"名称含「{req.name}」")
    elif parsed and parsed.keywords:
        for kw in parsed.keywords[:3]:
            conditions.append(Item.name.ilike(f"%{kw}%"))
        matched_fields.append("名称/描述关键词命中")

    if req.category:
        conditions.append(Item.category == req.category)
        matched_fields.append(f"类别={req.category}")

    colors = req.colors or (parsed.colors if parsed else [])
    if colors:
        conditions.append(Item.colors.contains(colors))
        matched_fields.append(f"颜色={'、'.join(colors)}")

    shape = req.shape or (parsed.shape if parsed else None)
    if shape:
        conditions.append(Item.shape == shape)
        matched_fields.append(f"形状={shape}")

    if req.tags:
        conditions.append(Item.tags.contains(req.tags))
        matched_fields.append(f"标签={'、'.join(req.tags)}")

    total = db.scalar(select(func.count()).select_from(Item).where(*conditions)) or 0
    items = db.scalars(select(Item).where(*conditions).order_by(Item.name).limit(req.limit).offset(req.offset)).all()

    results = []
    for item in items:
        results.append(
            {
                "item_id": item.id,
                "name": item.name,
                "avatar_url": item.avatar_url,
                "space_id": item.current_space_id,
                "location_path": build_path(db, item.current_space_id),
                "last_confirmed_at": item.last_confirmed_at,
                "match_reasons": ai.explain_match(item.name, req.q, matched_fields),
                "score": round(min(1.0, 0.5 + len(matched_fields) * 0.1), 3),
            }
        )
    return {"results": results, "total": total, "search_mode": _mode(req, parsed), "took_ms": 0}


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(x * x for x in b)) or 1.0
    return dot / (na * nb)


def _semantic_search(db: Session, household_id: uuid.UUID, q: str, limit: int) -> dict:
    vec = ai.embed(q)
    rows = db.execute(
        select(Item, ItemEmbedding)
        .join(ItemEmbedding, ItemEmbedding.item_id == Item.id)
        .where(ItemEmbedding.household_id == household_id)
    ).all()

    scored = sorted(
        ((item, emb, _cosine(vec, emb.embedding)) for item, emb in rows),
        key=lambda x: -x[2],
    )[:limit]

    results = []
    for item, emb, sim in scored:
        score = max(0.0, round(sim, 3))  # 仅排序用，非概率
        results.append(
            {
                "item_id": item.id,
                "name": item.name,
                "avatar_url": item.avatar_url,
                "space_id": item.current_space_id,
                "location_path": build_path(db, item.current_space_id),
                "last_confirmed_at": item.last_confirmed_at,
                "match_reasons": ai.explain_match(item.name, q, [f"语义相似度 {score}"]),
                "score": score,
            }
        )
    return {"results": results, "total": len(results), "search_mode": "semantic", "took_ms": 0}


def _mode(req, parsed: StructuredQuery | None) -> str:
    if req.q and not (req.name or req.category or req.colors or req.shape or req.tags):
        return "semantic"
    if req.category or req.colors or req.shape or req.tags:
        return "attribute"
    return "keyword"


def search(db: Session, household_id: uuid.UUID, req) -> dict:
    t0 = time.time()
    has_explicit_filter = bool(req.name or req.category or req.colors or req.shape or req.tags)

    if req.q and not has_explicit_filter:
        result = _semantic_search(db, household_id, req.q, req.limit)
        log_usage(db, household_id=household_id, feature="search_semantic", tokens=len(req.q))
    else:
        parsed = ai.parse_query(req.q) if req.q else None
        result = _filter_search(db, household_id, req, parsed)
        if req.q:
            log_usage(db, household_id=household_id, feature="search_parse", tokens=len(req.q))

    result["took_ms"] = int((time.time() - t0) * 1000)
    db.commit()  # 持久化 AiUsageLog（否则随会话关闭回滚丢失）
    return result
