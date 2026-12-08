"""ExamVariant ORM model storing reproducible shuffled exam permutations."""

from __future__ import annotations

import uuid

from sqlalchemy import Boolean, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ExamVariant(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Stores a deterministically shuffled exam variant and resolved answer key."""

    __tablename__ = "exam_variants"
    __table_args__ = (
        UniqueConstraint("exam_id", "variant_code", name="uq_exam_variants_exam_code"),
    )

    exam_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("exams.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    variant_code: Mapped[str] = mapped_column(String(32), nullable=False)
    seed: Mapped[int] = mapped_column(Integer, nullable=False)
    shuffle_questions: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    shuffle_options: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    permutation_json: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    answer_key_json: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
