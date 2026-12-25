from collections import defaultdict

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models.search_move import AiUsageLog
from ..schemas.ai_usage import AiUsageResponse

router = APIRouter(prefix="/ai-usage", tags=["ai-usage"])


@router.get("", response_model=AiUsageResponse)
def ai_usage(
    feature: str | None = None,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    q = select(AiUsageLog).where(AiUsageLog.household_id == user["household_id"])
    if feature:
        q = q.where(AiUsageLog.feature == feature)
    rows = db.scalars(q).all()

    total_calls = len(rows)
    total_tokens = sum(r.total_tokens for r in rows)
    total_cost = round(float(sum(r.estimated_cost or 0 for r in rows)), 4)
    unpriced_calls = sum(r.provider not in {"mock", "local"} and r.status in {"unpriced", "failed", "pending"} for r in rows)

    by_model: dict[str, list] = defaultdict(lambda: [0, 0, 0.0])
    by_feature: dict[str, list] = defaultdict(lambda: [0, 0, 0.0])
    for r in rows:
        by_model[r.model][0] += 1
        by_model[r.model][1] += r.total_tokens
        by_model[r.model][2] += float(r.estimated_cost or 0)
        by_feature[r.feature][0] += 1
        by_feature[r.feature][1] += r.total_tokens
        by_feature[r.feature][2] += float(r.estimated_cost or 0)

    return {
        "total_calls": total_calls,
        "total_tokens": total_tokens,
        "total_cost": total_cost,
        "unpriced_calls": unpriced_calls,
        "cost_is_complete": unpriced_calls == 0,
        "by_model": [
            {"model": k, "calls": v[0], "tokens": v[1], "cost": round(v[2], 4)}
            for k, v in by_model.items()
        ],
        "by_feature": [
            {"feature": k, "calls": v[0], "tokens": v[1], "cost": round(v[2], 4)}
            for k, v in by_feature.items()
        ],
        "series": [
            {"date": day, "calls": len(group), "tokens": sum(r.total_tokens for r in group),
             "cost": round(sum(float(r.estimated_cost or 0) for r in group), 4)}
            for day, group in sorted({day: [r for r in rows if r.created_at.date().isoformat() == day]
                                     for day in {r.created_at.date().isoformat() for r in rows}}.items())
        ],
    }
