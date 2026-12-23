from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import settings
from .constants import DEMO_HOUSEHOLD_ID, DEMO_MEMBER_ID

# 开发认证桩。HTTPBearer 让 /docs 提供 Authorize 入口；真实账号/JWT 尚未接入。
bearer = HTTPBearer(auto_error=False)


def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> dict:
    token = credentials.credentials if credentials else ""
    if not token or token != settings.dev_token:
        raise HTTPException(status_code=401, detail={"code": "UNAUTHORIZED", "message": "无效 token"})
    return {"household_id": DEMO_HOUSEHOLD_ID, "member_id": DEMO_MEMBER_ID}
