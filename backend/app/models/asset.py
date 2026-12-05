"""Media and vector asset ORM model."""

from __future__ import annotations

from sqlalchemy import Float, Index, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Asset(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "assets"
    __table_args__ = (
        Index(
            "uq_assets_image_sha256",
            "sha256",
            unique=True,
            postgresql_where=text("kind = 'image' AND sha256 IS NOT NULL"),
        ),
        Index(
            "uq_assets_svg_sha256",
            "sha256",
            unique=True,
            postgresql_where=text("kind = 'svg' AND sha256 IS NOT NULL"),
        ),
    )

    kind: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    spec_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    source_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    file_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    rendered_svg_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    mime_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    byte_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    width_px: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height_px: Mapped[int | None] = mapped_column(Integer, nullable=True)
    width_cm: Mapped[float | None] = mapped_column(Float, nullable=True)
    caption: Mapped[str | None] = mapped_column(Text, nullable=True)
