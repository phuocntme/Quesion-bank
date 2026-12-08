"""Question, versioning, and association ORM models (decoupled from CV 7991 rules)."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now


class Question(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "questions"
    __table_args__ = (
        Index(
            "ix_questions_search_text_trgm",
            "search_text",
            postgresql_using="gin",
            postgresql_ops={"search_text": "gin_trgm_ops"},
        ),
    )

    code: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    question_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    cognitive_level: Mapped[str] = mapped_column(
        String(16), default="th", nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False, index=True)
    stem_blocks: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    payload_json: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    solution_blocks: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    default_points: Mapped[float | None] = mapped_column(Float, nullable=True)
    shuffle_options_locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source_label: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_template_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("question_templates.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    ai_generated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    search_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    embedding_json: Mapped[list | None] = mapped_column(JSONB, nullable=True)


class QuestionVersion(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "question_versions"

    question_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    change_note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )


class QuestionTaxonomy(Base):
    __tablename__ = "question_taxonomy"

    question_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("questions.id", ondelete="CASCADE"),
        primary_key=True,
    )
    taxonomy_node_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("taxonomy_nodes.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    )


class QuestionTag(Base):
    __tablename__ = "question_tags"

    question_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("questions.id", ondelete="CASCADE"),
        primary_key=True,
    )
    tag_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tags.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    )
