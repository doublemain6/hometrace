import math
import time
import uuid
import re

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..models.core import Item, Space
from ..models.search_move import ItemEmbedding
from ..utils import build_path
from .ai import StructuredQuery, ai
from .usage import log_usage
from .ai_gateway import metered
from .local_embeddings import encode, model_key


def _filter_search(db: Session, household_id: uuid.UUID, req, parsed: StructuredQuery | None, scope_ids=None, direct_ids=()) -> dict:
    conditions = [Item.household_id == household_id]
    if scope_ids is not None:
        conditions.append(Item.current_space_id.in_(scope_ids))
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
    items = db.scalars(select(Item).where(*conditions).order_by(
        case((Item.current_space_id.in_(direct_ids), 0), else_=1), Item.name, Item.id).limit(req.limit).offset(req.offset)).all()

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


def _semantic_search(db: Session, household_id: uuid.UUID, req, parsed, scope_ids=None) -> dict:
    conditions = [Item.household_id == household_id]
    if scope_ids is not None:
        conditions.append(Item.current_space_id.in_(scope_ids))
    rows = db.execute(select(Item, ItemEmbedding).join(ItemEmbedding, ItemEmbedding.item_id == Item.id)
        .where(*conditions, ItemEmbedding.household_id == household_id)).all()
    if settings.mock_ai:
        vec = ai.embed(req.q)
    else:
        key = model_key()
        stale = [(item, emb) for item, emb in rows if emb.model != key or len(emb.embedding) != settings.embedding_dim]
        vectors = encode([req.q] + [emb.embedding_text for item, emb in stale])
        vec = vectors[0]
        for (_, emb), vector in zip(stale, vectors[1:]):
            emb.embedding, emb.model = vector, key
    scored = []
    for item, emb in rows:
        score = _cosine(vec, emb.embedding)
        if item.name in req.q:
            score += .2
        # 自然语言推断的属性用于排序；只有用户显式筛选才作为硬条件。
        if parsed and parsed.colors:
            score += .08 if set(parsed.colors) <= set(item.colors) else -.12 if item.colors else 0
        if parsed and parsed.shape and item.shape:
            similar_shape = parsed.shape == item.shape or any(char in parsed.shape and char in item.shape for char in ("圆", "方"))
            score += .04 if similar_shape else -.06
        scored.append((item, emb, min(1, score)))
    scored.sort(key=lambda row: -row[2])
    if not settings.mock_ai:
        scored = [row for row in scored if row[2] >= .35]
    total = len(scored)
    results = []
    for item, emb, sim in scored[req.offset:req.offset + req.limit]:
        score = max(0, round(sim, 3))
        results.append({"item_id": item.id, "name": item.name, "avatar_url": item.avatar_url,
            "space_id": item.current_space_id, "location_path": build_path(db, item.current_space_id),
            "last_confirmed_at": item.last_confirmed_at, "score": score,
            "match_reasons": ai.explain_match(item.name, req.q,
                ["本地语义相似度 " + str(score) + "（用于排序，不是概率）"] if not settings.mock_ai else ["演示向量结果，尚未启用真实语义模型"])})
    return {"results": results, "total": total, "search_mode": "hybrid" if parsed and (parsed.colors or parsed.shape) else "semantic", "took_ms": 0}


def _mode(req, parsed: StructuredQuery | None) -> str:
    if req.q and not (req.name or req.category or req.colors or req.shape or req.tags):
        return "semantic"
    if req.category or req.colors or req.shape or req.tags:
        return "attribute"
    return "keyword"


def _location_scope(db, household_id, req):
    """Exact known location names are deterministic scope, never a vector guess."""
    from .space_service import get_space
    spaces = db.scalars(select(Space).where(Space.household_id == household_id)).all()
    q = (req.q or "").strip()
    matched = [get_space(db, household_id, req.space_id)] if req.space_id else []
    remainder = q
    if not matched and q:
        candidates = [s for s in spaces if len(s.name) >= 2 and s.name in q]
        if candidates:
            length = max(len(s.name) for s in candidates)
            matched = [s for s in candidates if len(s.name) == length]
            remainder = q.replace(matched[0].name, "", 1)
            remainder = re.sub(r"^(请|帮我|找找|找|查看|看看|在|我|想找)+", "", remainder)
            remainder = re.sub(r"^(里面的|里边的|中的|里的|里面|里|中的|中|的)+", "", remainder)
            if remainder.strip(" ，。?!？！/") in {"", "有什么", "有哪些物品", "有哪些东西", "所有物品", "物品", "东西"}:
                remainder = ""
    if not matched:
        return None, [], q
    ids = {s.id for s in matched}
    if req.include_descendants:
        while True:
            extra = {s.id for s in spaces if s.parent_id in ids} - ids
            if not extra:
                break
            ids.update(extra)
    return ids, matched, remainder.strip()


def search(db: Session, household_id: uuid.UUID, req) -> dict:
    t0 = time.time()
    scope_ids, locations, remainder = _location_scope(db, household_id, req)
    working = req.model_copy(update={"q": remainder or None})
    explicit = bool(req.name or req.category or req.colors or req.shape or req.tags)
    with metered(db, household_id, "search_parse"):
        parsed = ai.parse_query(working.q) if working.q else None
        result = _filter_search(db, household_id, working, parsed, scope_ids, [s.id for s in locations]) if explicit or not working.q else _semantic_search(db, household_id, working, parsed, scope_ids)
    if locations:
        label = "、".join(s.name for s in locations)
        for row in result["results"]:
            row["match_reasons"].insert(0, f"位置命中：{label}" + ("及其下级" if req.include_descendants else "（直接存放）"))
        if not working.q:
            result["search_mode"] = "location"
    if working.q:
        log_usage(db, household_id=household_id, feature="search_embedding",
                  provider="mock" if settings.mock_ai else "local",
                  model="bge-m3-mock" if settings.mock_ai else model_key(), tokens=0)
    result["took_ms"] = int((time.time() - t0) * 1000)
    db.commit()
    return result
