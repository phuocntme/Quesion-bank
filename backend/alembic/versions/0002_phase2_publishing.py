"""Phase 2 publishing tables, SVG dedup index, and default branding profile seed.

Revision ID: 0002_phase2_publishing
Revises: 0001_initial_core
Create Date: 2026-12-05 22:25:00
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0002_phase2_publishing"
down_revision: str | Sequence[str] | None = "0001_initial_core"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEFAULT_OWNER_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")
DEFAULT_BRANDING_ID = uuid.UUID("00000000-0000-0000-0000-000000000101")


def upgrade() -> None:
    # Deduplicate any duplicate SVG rows before creating partial unique index
    op.execute(
        """
        DELETE FROM assets a
        USING assets b
        WHERE a.kind = 'svg'
          AND b.kind = 'svg'
          AND a.sha256 IS NOT NULL
          AND a.sha256 = b.sha256
          AND (
              a.created_at > b.created_at
              OR (a.created_at = b.created_at AND a.id::text > b.id::text)
          );
        """
    )
    op.create_index(
        "uq_assets_svg_sha256",
        "assets",
        ["sha256"],
        unique=True,
        postgresql_where=sa.text("kind = 'svg' AND sha256 IS NOT NULL"),
    )

    op.create_table(
        "branding_profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("org_name", sa.String(255), nullable=True),
        sa.Column("author_name", sa.String(255), nullable=True),
        sa.Column("contact_info", sa.String(255), nullable=True),
        sa.Column("website", sa.String(255), nullable=True),
        sa.Column("font_family", sa.String(64), nullable=False, server_default="tex_gyre_termes"),
        sa.Column("primary_color_hex", sa.String(16), nullable=False, server_default="#1E3A8A"),
        sa.Column("accent_color_hex", sa.String(16), nullable=False, server_default="#C62828"),
        sa.Column(
            "logo_asset_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("assets.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("watermark_text", sa.String(255), nullable=True),
        sa.Column(
            "watermark_logo_asset_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("assets.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("watermark_opacity", sa.Float(), nullable=False, server_default="0.06"),
        sa.Column("header_template", sa.Text(), nullable=True),
        sa.Column("footer_template", sa.Text(), nullable=True),
        sa.Column(
            "owner_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_branding_profiles_owner_id", "branding_profiles", ["owner_id"])

    op.create_table(
        "exams",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("code", sa.String(64), nullable=True),
        sa.Column("school_year", sa.String(64), nullable=True),
        sa.Column("subject_label", sa.String(100), nullable=False, server_default="Toán"),
        sa.Column("grade_label", sa.String(64), nullable=True),
        sa.Column("duration_minutes", sa.Integer(), nullable=False, server_default="90"),
        sa.Column("total_points", sa.Float(), nullable=False, server_default="10.0"),
        sa.Column(
            "blueprint_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("exam_blueprints.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "branding_profile_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("branding_profiles.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("status", sa.String(32), nullable=False, server_default="draft"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "owner_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_exams_code", "exams", ["code"])
    op.create_index("ix_exams_blueprint_id", "exams", ["blueprint_id"])
    op.create_index("ix_exams_branding_profile_id", "exams", ["branding_profile_id"])
    op.create_index("ix_exams_status", "exams", ["status"])
    op.create_index("ix_exams_owner_id", "exams", ["owner_id"])

    op.create_table(
        "exam_sections",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "exam_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("exams.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("order_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("part_label", sa.String(32), nullable=False, server_default="I"),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=True),
        sa.Column("question_type", sa.String(32), nullable=False),
        sa.Column("target_points", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_exam_sections_exam_id", "exam_sections", ["exam_id"])

    op.create_table(
        "exam_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "exam_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("exams.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "section_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("exam_sections.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "question_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("questions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("order_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("points_override", sa.Float(), nullable=True),
        sa.Column("lock_position", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "lock_inner_shuffle", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_exam_items_exam_id", "exam_items", ["exam_id"])
    op.create_index("ix_exam_items_section_id", "exam_items", ["section_id"])
    op.create_index("ix_exam_items_question_id", "exam_items", ["question_id"])

    op.create_table(
        "exam_collections",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("subtitle", sa.String(255), nullable=True),
        sa.Column("school_year", sa.String(64), nullable=True),
        sa.Column(
            "cover_config_json",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("foreword_markdown", sa.Text(), nullable=True),
        sa.Column("include_toc", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("solution_layout", sa.String(32), nullable=False, server_default="interleaved"),
        sa.Column(
            "branding_profile_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("branding_profiles.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "owner_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_exam_collections_branding_profile_id",
        "exam_collections",
        ["branding_profile_id"],
    )
    op.create_index("ix_exam_collections_owner_id", "exam_collections", ["owner_id"])

    op.create_table(
        "exam_collection_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "collection_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("exam_collections.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "exam_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("exams.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("order_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("display_title_override", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_exam_collection_items_collection_id", "exam_collection_items", ["collection_id"]
    )
    op.create_index("ix_exam_collection_items_exam_id", "exam_collection_items", ["exam_id"])

    op.create_table(
        "export_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "job_record_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("job_records.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("target_type", sa.String(32), nullable=False),
        sa.Column("target_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("format", sa.String(32), nullable=False),
        sa.Column("mode", sa.String(32), nullable=False),
        sa.Column(
            "options_json",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("status", sa.String(32), nullable=False, server_default="queued"),
        sa.Column("output_filename", sa.String(255), nullable=True),
        sa.Column("output_file_key", sa.String(512), nullable=True),
        sa.Column("output_mime_type", sa.String(120), nullable=True),
        sa.Column("output_byte_size", sa.Integer(), nullable=True),
        sa.Column("log_text", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "owner_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_export_jobs_job_record_id", "export_jobs", ["job_record_id"])
    op.create_index("ix_export_jobs_target_id", "export_jobs", ["target_id"])
    op.create_index("ix_export_jobs_status", "export_jobs", ["status"])
    op.create_index("ix_export_jobs_owner_id", "export_jobs", ["owner_id"])

    # Seed default BrandingProfile idempotently
    now = datetime.now(UTC)
    branding_table = sa.table(
        "branding_profiles",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("name", sa.String),
        sa.column("is_default", sa.Boolean),
        sa.column("font_family", sa.String),
        sa.column("primary_color_hex", sa.String),
        sa.column("accent_color_hex", sa.String),
        sa.column("watermark_opacity", sa.Float),
        sa.column("owner_id", postgresql.UUID(as_uuid=True)),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )
    op.execute(
        postgresql.insert(branding_table)
        .values(
            id=DEFAULT_BRANDING_ID,
            name="Mặc định — Toán THPT (CV 7991)",
            is_default=True,
            font_family="tex_gyre_termes",
            primary_color_hex="#1E3A8A",
            accent_color_hex="#C62828",
            watermark_opacity=0.06,
            owner_id=DEFAULT_OWNER_ID,
            created_at=now,
            updated_at=now,
        )
        .on_conflict_do_nothing(index_elements=["id"])
    )


def downgrade() -> None:
    op.drop_table("export_jobs")
    op.drop_table("exam_collection_items")
    op.drop_table("exam_collections")
    op.drop_table("exam_items")
    op.drop_table("exam_sections")
    op.drop_table("exams")
    op.drop_table("branding_profiles")
    op.drop_index("uq_assets_svg_sha256", table_name="assets")
