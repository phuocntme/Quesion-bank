"""Self-managed unlimited-depth taxonomy tree model."""

from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class TaxonomyNode(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "taxonomy_nodes"

    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("taxonomy_nodes.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    code: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    level_kind: Mapped[str] = mapped_column(String(50), default="topic", nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
