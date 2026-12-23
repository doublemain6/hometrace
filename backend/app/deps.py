from fastapi import Header, HTTPException

from .config import settings
from .constants import DEMO_HOUSEHOLD_ID, DEMO_MEMBER_ID

# —— 认证桩：A 接入真实登录（/auth）后替换本函数 ——
def get_current_user(authorization: str = Header(default="")) -> dict:
    token = authorization.removeprefix("Bearer ").strip()
    if not token or token != settings.dev_token:
        raise HTTPException(status_code=401, detail={"code": "UNAUTHORIZED", "message": "无效 token"})
    return {"household_id": DEMO_HOUSEHOLD_ID, "member_id": DEMO_MEMBER_ID}
