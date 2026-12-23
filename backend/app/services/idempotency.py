import hashlib
import json
import uuid

from fastapi.encoders import jsonable_encoder
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..errors import fail
from ..models.core import Household, IdempotencyRecord


def lock_household(db: Session, household_id: uuid.UUID):
    """v1 以家庭行锁串行化写入，防止空间循环、删除竞态和幂等键争用。"""
    row = db.scalar(select(Household).where(Household.id == household_id).with_for_update())
    if row is None:
        fail(404, "NOT_FOUND", "家庭不存在")


def request_hash(payload) -> str:
    text = json.dumps(jsonable_encoder(payload), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def replay(db: Session, household_id: uuid.UUID, operation: str, key: uuid.UUID, payload):
    # 调用者先 lock_household，将业务修改和 remember 放在同一事务。
    record = db.scalar(select(IdempotencyRecord).where(
        IdempotencyRecord.household_id == household_id,
        IdempotencyRecord.operation == operation, IdempotencyRecord.key == key,
    ))
    if record is None:
        return None
    if record.request_hash != request_hash(payload):
        fail(409, "CONFLICT", "相同幂等键不能用于不同请求")
    return record.response


def remember(db: Session, household_id: uuid.UUID, operation: str, key: uuid.UUID, payload, response):
    db.add(IdempotencyRecord(household_id=household_id, operation=operation, key=key,
                            request_hash=request_hash(payload), response=jsonable_encoder(response)))
