"""QuestionTemplate ORM model storing parameterized SymPy question templates."""

from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class QuestionTemplate(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Declarative parameterized template executed inside the SymPy AST sandbox."""

    __tablename__ = "question_templates"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    question_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    cognitive_level: Mapped[str] = mapped_column(
        String(16), default="th", nullable=False, index=True
    )
    taxonomy_node_ids: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    tag_names: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    params_schema_json: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    expressions_json: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    constraints_json: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    stem_template: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    payload_template: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    solution_template: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    figure_templates_json: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    validation_profile_code: Mapped[str] = mapped_column(
        String(64), default="cv_7991_thpt", nullable=False
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
