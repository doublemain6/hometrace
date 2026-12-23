import os
import time
import uuid
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from secrets import token_urlsafe

import jwt
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import settings
from ..errors import fail
from ..models.auth import Account, AuthSession
from ..models.core import Household, Member, Space

passwords = PasswordHash.recommended()
_DUMMY_HASH = passwords.hash("not-a-user-password")
ISSUER = "hometrace"
AUDIENCE = "hometrace-client"


@lru_cache(maxsize=1)
def signing_key() -> str:
    """配置密钥优先；本地首次运行生成并持久化，重启后 JWT 仍可校验。"""
    if settings.jwt_secret_key is not None:
        key = settings.jwt_secret_key.get_secret_value()
    else:
        path = Path(settings.jwt_secret_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass
        else:
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                stream.write(token_urlsafe(48))
        # 并行 worker 首次启动时，等待创建者完成极短的写入。
        for attempt in range(10):
            key = path.read_text(encoding="utf-8").strip()
            if len(key.encode("utf-8")) >= 32:
                break
            time.sleep(0.05)
    if len(key.encode("utf-8")) < 32:
        raise RuntimeError("JWT_SECRET_KEY 必须至少 32 字节")
    return key


def user_out(db: Session, member: Member, account: Account | None = None) -> dict:
    household = db.get(Household, member.household_id)
    if household is None:
        fail(401, "UNAUTHORIZED", "账号所属家庭不存在")
    return {
        "account_id": account.id if account else None,
        "username": account.username if account else None,
        "member_id": member.id, "display_name": member.name,
        "household_id": member.household_id, "household_name": household.name,
        "is_owner": member.is_owner, "auth_mode": "jwt" if account else "dev",
    }


def issue_token(db: Session, account: Account) -> dict:
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=settings.access_token_minutes)
    session = AuthSession(account_id=account.id, expires_at=expires)
    db.add(session)
    db.flush()
    token = jwt.encode({"sub": str(account.id), "jti": str(session.id), "iat": now, "exp": expires,
                        "iss": ISSUER, "aud": AUDIENCE}, signing_key(), algorithm="HS256")
    member = db.get(Member, account.member_id)
    if member is None:
        fail(401, "UNAUTHORIZED", "账号所属成员不存在")
    return {"access_token": token, "token_type": "bearer",
            "expires_in": settings.access_token_minutes * 60, "user": user_out(db, member, account)}


def register(db: Session, req) -> dict:
    if db.scalar(select(Account.id).where(Account.username == req.username)) is not None:
        fail(409, "CONFLICT", "此用户名已被使用")
    password_hash = passwords.hash(req.password)
    try:
        household = Household(name=req.household_name)
        db.add(household)
        db.flush()
        member = Member(household_id=household.id, name=req.display_name or req.username, is_owner=True)
        db.add(member)
        db.flush()
        account = Account(username=req.username, password_hash=password_hash, member_id=member.id)
        db.add(account)
        db.add(Space(household_id=household.id, name=req.household_name, kind="home"))
        db.flush()
        result = issue_token(db, account)
        db.commit()
        return result
    except IntegrityError:
        db.rollback()
        fail(409, "CONFLICT", "此用户名已被使用")


def login(db: Session, req) -> dict:
    account = db.scalar(select(Account).where(Account.username == req.username))
    valid = passwords.verify(req.password, account.password_hash if account else _DUMMY_HASH)
    if not valid or account is None or not account.is_active:
        fail(401, "UNAUTHORIZED", "用户名或密码不正确")
    result = issue_token(db, account)
    db.commit()
    return result


def authenticate(db: Session, token: str) -> dict:
    try:
        claims = jwt.decode(token, signing_key(), algorithms=["HS256"], issuer=ISSUER, audience=AUDIENCE,
                            options={"require": ["sub", "jti", "iat", "exp", "iss", "aud"]})
        account_id, session_id = uuid.UUID(claims["sub"]), uuid.UUID(claims["jti"])
    except (jwt.InvalidTokenError, ValueError, TypeError, AttributeError):
        fail(401, "UNAUTHORIZED", "登录已失效，请重新登录")
    session = db.get(AuthSession, session_id)
    account = db.get(Account, account_id)
    if (session is None or session.account_id != account_id or session.revoked_at is not None
            or session.expires_at <= datetime.now(timezone.utc) or account is None or not account.is_active):
        fail(401, "UNAUTHORIZED", "登录已失效，请重新登录")
    member = db.get(Member, account.member_id)
    if member is None:
        fail(401, "UNAUTHORIZED", "账号所属成员不存在")
    return {**user_out(db, member, account), "session_id": session.id}


def logout(db: Session, user: dict):
    if user.get("session_id"):
        session = db.get(AuthSession, user["session_id"])
        if session is not None:
            session.revoked_at = datetime.now(timezone.utc)
            db.commit()
