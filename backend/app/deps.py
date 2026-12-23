from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import settings
from .constants import DEMO_HOUSEHOLD_ID, DEMO_MEMBER_ID
from .db import get_db
from .models.core import Member
from .services.auth_service import authenticate, user_out

# 默认仅接受真实 JWT；旧 token 必须由开发者显式启用。
bearer = HTTPBearer(auto_error=False)


def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
                     db: Session = Depends(get_db)) -> dict:
    token = credentials.credentials if credentials else ""
    if not token:
        raise HTTPException(status_code=401, detail={"code": "UNAUTHORIZED", "message": "无效 token"})
    if settings.allow_dev_token and token == settings.dev_token:
        member = db.get(Member, DEMO_MEMBER_ID)
        if member is not None and member.household_id == DEMO_HOUSEHOLD_ID:
            return user_out(db, member)
    return authenticate(db, token)
