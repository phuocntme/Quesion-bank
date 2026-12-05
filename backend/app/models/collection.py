"""ExamCollection and ExamCollectionItem ORM models for booklet publishing."""

from __future__ import annotations

import uuid

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ExamCollection(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "exam_collections"

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    subtitle: Mapped[str | None] = mapped_column(String(255), nullable=True)
    school_year: Mapped[str | None] = mapped_column(String(64), nullable=True)
    cover_config_json: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    foreword_markdown: Mapped[str | None] = mapped_column(Text, nullable=True)
    include_toc: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    solution_layout: Mapped[str] = mapped_column(String(32), default="interleaved", nullable=False)
    branding_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("branding_profiles.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )


class ExamCollectionItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "exam_collection_items"

    collection_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("exam_collections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    exam_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("exams.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    display_title_override: Mapped[str | None] = mapped_column(String(255), nullable=True)
