"""BrandingProfile ORM model for print/PDF/DOCX identity and fonts."""

from __future__ import annotations

import uuid

from sqlalchemy import Boolean, Float, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class BrandingProfile(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "branding_profiles"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    org_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    author_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    contact_info: Mapped[str | None] = mapped_column(String(255), nullable=True)
    website: Mapped[str | None] = mapped_column(String(255), nullable=True)
    font_family: Mapped[str] = mapped_column(String(64), default="tex_gyre_termes", nullable=False)
    primary_color_hex: Mapped[str] = mapped_column(String(16), default="#1E3A8A", nullable=False)
    accent_color_hex: Mapped[str] = mapped_column(String(16), default="#C62828", nullable=False)
    logo_asset_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("assets.id", ondelete="SET NULL"),
        nullable=True,
    )
    watermark_text: Mapped[str | None] = mapped_column(String(255), nullable=True)
    watermark_logo_asset_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("assets.id", ondelete="SET NULL"),
        nullable=True,
    )
    watermark_opacity: Mapped[float] = mapped_column(Float, default=0.06, nullable=False)
    header_template: Mapped[str | None] = mapped_column(Text, nullable=True)
    footer_template: Mapped[str | None] = mapped_column(Text, nullable=True)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
