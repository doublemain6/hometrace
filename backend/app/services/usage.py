import uuid

from sqlalchemy.orm import Session

from ..models.search_move import AiUsageLog


def log_usage(
    db: Session,
    *,
    household_id: uuid.UUID | None,
    feature: str,
    model: str = "mock",
    provider: str = "mock",
    tokens: int = 0,
    latency_ms: int = 0,
    status: str = "success",
    error: str | None = None,
    cost: float = 0.0,
) -> None:
    """统一记录 AI 调用，供 /ai-usage 统计与文档费用核算。"""
    db.add(
        AiUsageLog(
            household_id=household_id,
            feature=feature,
            provider=provider,
            model=model,
            request_tokens=0,
            response_tokens=tokens,
            total_tokens=tokens,
            latency_ms=latency_ms,
            status=status,
            error=error,
            estimated_cost=cost,
        )
    )
