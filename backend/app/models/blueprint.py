"""ExamBlueprint ORM model storing scoring policy and QA validation profiles."""

from __future__ import annotations

from sqlalchemy import Boolean, Float, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ExamBlueprint(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "exam_blueprints"

    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=90, nullable=False)
    total_points: Mapped[float] = mapped_column(Float, default=10.0, nullable=False)
    sections_json: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    scoring_policy_json: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    validation_profile_json: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    is_system: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
