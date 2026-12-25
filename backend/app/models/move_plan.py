import uuid
from sqlalchemy import ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from ..db import Base


class MovePlan(Base):
    __tablename__ = "move_plans"
    move_session_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("move_sessions.id", ondelete="CASCADE"), primary_key=True)
    source_space_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("spaces.id", ondelete="SET NULL"), nullable=True)
    target_space_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("spaces.id", ondelete="SET NULL"), nullable=True)


class MovePhotoJob(Base):
    __tablename__ = "move_photo_jobs"
    registration_job_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("registration_jobs.id", ondelete="CASCADE"), primary_key=True)
    move_session_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("move_sessions.id", ondelete="CASCADE"), index=True)
