from fastapi import APIRouter, Depends
from ..config import settings
from ..deps import get_current_user
from ..services import ai_gateway, local_embeddings, vision

router = APIRouter(prefix="/ai-capabilities", tags=["ai"])


@router.get("")
def capabilities(user: dict = Depends(get_current_user)):
    return {
        "text_available": ai_gateway.text_available(), "vision_available": vision.available(),
        "semantic_available": not settings.mock_ai and local_embeddings.available(),
        "mock_mode": settings.mock_ai, "text_model": settings.llm_model if ai_gateway.text_available() else None,
        "vision_model": settings.vision_model if vision.available() else None,
        "daily_cloud_call_limit": settings.ai_daily_call_limit,
        "billing_note": "云端调用由后端 API Key 所属账号支付；费用按配置单价估算，以供应商账单为准",
    }
