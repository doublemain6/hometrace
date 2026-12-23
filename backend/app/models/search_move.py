import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from ..db import Base


def _uuid() -> uuid.UUID:
    return uuid.uuid4()


def _now() -> datetime:
    return datetime.now(timezone.utc)


# —— 以下为组员 B 负责的对象 ——
class MoveSession(Base):
    __tablename__ = "move_sessions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    household_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), index=True)
    name: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(30), default="open")  # open / in_progress / completed / cancelled
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)


class MoveItem(Base):
    __tablename__ = "move_items"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    move_session_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("move_sessions.id"), index=True)
    item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("items.id"))
    snapshot: Mapped[dict] = mapped_column(JSONB, default=dict)  # 冻结快照，不随日常编辑变化
    verification_status: Mapped[str] = mapped_column(String(30), default="unverified")  # unverified / suggested / confirmed / not_moved / lost
    suggested_item_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    suggested_space_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    suggested_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    confirmed_result: Mapped[str | None] = mapped_column(String(30), nullable=True)  # found / not_found / lost / not_moved
    confirmed_space_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    confirmed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=0)


class LocationSuggestion(Base):
    __tablename__ = "location_suggestions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    household_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), index=True)
    query: Mapped[str] = mapped_column(Text)
    item_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    insufficient_evidence: Mapped[bool] = mapped_column(Boolean, default=False)
    candidates: Mapped[list] = mapped_column(JSONB, default=list)  # 生成态只读结果，非权威数据
    feedback: Mapped[str | None] = mapped_column(String(30), nullable=True)  # found / not_found / dismissed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class AiUsageLog(Base):
    __tablename__ = "ai_usage_logs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    household_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    feature: Mapped[str] = mapped_column(String(50))
    provider: Mapped[str] = mapped_column(String(50), default="mock")
    model: Mapped[str] = mapped_column(String(100), default="mock")
    request_tokens: Mapped[int] = mapped_column(Integer, default=0)
    response_tokens: Mapped[int] = mapped_column(Integer, default=0)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="success")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    estimated_cost: Mapped[float] = mapped_column(Numeric(10, 4), default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class ItemEmbedding(Base):
    __tablename__ = "item_embeddings"

    item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("items.id"), primary_key=True)
    household_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), index=True)
    # 语义检索：embedding 存 JSON 数组，v1 用 Python 算余弦相似度（数据量小，无需向量库）；
    # 部署到 Linux 服务器、数据量大时，可改用 pgvector 的 vector 类型。
    embedding: Mapped[list] = mapped_column(JSONB, default=list)
    embedding_text: Mapped[str] = mapped_column(Text)
    model: Mapped[str] = mapped_column(String(100), default="bge-m3-mock")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
