"""DOCX import job and staging review item ORM models."""

from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ImportJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "import_jobs"

    job_record_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("job_records.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    mode: Mapped[str] = mapped_column(String(32), nullable=False)
    validation_profile_code: Mapped[str] = mapped_column(
        String(64), default="cv_7991_thpt", nullable=False
    )
    exam_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    exam_file_key: Mapped[str] = mapped_column(String(512), nullable=False)
    solution_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    solution_file_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="queued", nullable=False, index=True)
    total_items: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    clean_items: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    warning_items: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    approved_items: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    summary_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )


class ImportItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "import_items"

    import_job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("import_jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    item_index: Mapped[int] = mapped_column(Integer, nullable=False)
    exam_index: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    part_label: Mapped[str] = mapped_column(String(32), default="I", nullable=False)
    question_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    question_type: Mapped[str] = mapped_column(String(32), nullable=False)
    cognitive_level: Mapped[str] = mapped_column(String(16), default="th", nullable=False)
    stem_blocks: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    payload_json: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    solution_blocks: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    source_label: Mapped[str | None] = mapped_column(String(255), nullable=True)
    match_status: Mapped[str] = mapped_column(String(32), default="matched", nullable=False)
    warnings_json: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    duplicate_candidates_json: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    taxonomy_node_ids: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    tag_names: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    approved_question_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("questions.id", ondelete="SET NULL"),
        nullable=True,
    )
