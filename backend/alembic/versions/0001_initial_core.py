"""Initial core schema, pg_trgm index, default owner, and blueprint presets.

Revision ID: 0001_initial_core
Revises: None
Create Date: 2026-12-05 21:00:00
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0001_initial_core"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEFAULT_OWNER_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")
CV_7991_ID = uuid.UUID("00000000-0000-0000-0000-000000000101")
TN_2025_ID = uuid.UUID("00000000-0000-0000-0000-000000000102")


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm;")

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("role", sa.String(32), nullable=False, server_default="teacher"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "taxonomy_nodes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "parent_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("taxonomy_nodes.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("code", sa.String(100), nullable=True),
        sa.Column("level_kind", sa.String(50), nullable=False, server_default="topic"),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_taxonomy_nodes_parent_id", "taxonomy_nodes", ["parent_id"])
    op.create_index("ix_taxonomy_nodes_code", "taxonomy_nodes", ["code"])

    op.create_table(
        "tags",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False, unique=True),
        sa.Column("slug", sa.String(120), nullable=False, unique=True),
        sa.Column("color_hex", sa.String(16), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "assets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("spec_json", postgresql.JSONB(), nullable=True),
        sa.Column("source_code", sa.Text(), nullable=True),
        sa.Column("file_path", sa.String(512), nullable=True),
        sa.Column("rendered_svg_path", sa.String(512), nullable=True),
        sa.Column("sha256", sa.String(64), nullable=True),
        sa.Column("mime_type", sa.String(100), nullable=True),
        sa.Column("byte_size", sa.Integer(), nullable=True),
        sa.Column("width_px", sa.Integer(), nullable=True),
        sa.Column("height_px", sa.Integer(), nullable=True),
        sa.Column("width_cm", sa.Float(), nullable=True),
        sa.Column("caption", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_assets_kind", "assets", ["kind"])
    op.create_index("ix_assets_sha256", "assets", ["sha256"])
    op.create_index(
        "uq_assets_image_sha256",
        "assets",
        ["sha256"],
        unique=True,
        postgresql_where=sa.text("kind = 'image' AND sha256 IS NOT NULL"),
    )

    op.create_table(
        "exam_blueprints",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(64), nullable=False, unique=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("duration_minutes", sa.Integer(), nullable=False, server_default="90"),
        sa.Column("total_points", sa.Float(), nullable=False, server_default="10.0"),
        sa.Column(
            "sections_json",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "scoring_policy_json",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "validation_profile_json",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("is_system", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "questions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(64), nullable=True, unique=True),
        sa.Column("question_type", sa.String(32), nullable=False),
        sa.Column("cognitive_level", sa.String(16), nullable=False, server_default="th"),
        sa.Column("status", sa.String(32), nullable=False, server_default="draft"),
        sa.Column(
            "stem_blocks",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "payload_json",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "solution_blocks",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("default_points", sa.Float(), nullable=True),
        sa.Column(
            "shuffle_options_locked",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("source_label", sa.String(255), nullable=True),
        sa.Column("ai_generated", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "owner_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("search_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_questions_question_type", "questions", ["question_type"])
    op.create_index("ix_questions_cognitive_level", "questions", ["cognitive_level"])
    op.create_index("ix_questions_status", "questions", ["status"])
    op.create_index("ix_questions_owner_id", "questions", ["owner_id"])
    op.create_index(
        "ix_questions_search_text_trgm",
        "questions",
        ["search_text"],
        postgresql_using="gin",
        postgresql_ops={"search_text": "gin_trgm_ops"},
    )

    op.create_table(
        "question_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "question_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("questions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("snapshot_json", postgresql.JSONB(), nullable=False),
        sa.Column("change_note", sa.String(255), nullable=True),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_question_versions_question_id", "question_versions", ["question_id"])

    op.create_table(
        "question_taxonomy",
        sa.Column(
            "question_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("questions.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "taxonomy_node_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("taxonomy_nodes.id", ondelete="CASCADE"),
            primary_key=True,
        ),
    )
    op.create_index(
        "ix_question_taxonomy_taxonomy_node_id", "question_taxonomy", ["taxonomy_node_id"]
    )

    op.create_table(
        "question_tags",
        sa.Column(
            "question_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("questions.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "tag_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tags.id", ondelete="CASCADE"),
            primary_key=True,
        ),
    )
    op.create_index("ix_question_tags_tag_id", "question_tags", ["tag_id"])

    op.create_table(
        "job_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("job_type", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="queued"),
        sa.Column("progress_pct", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("stage_message", sa.String(255), nullable=False, server_default=""),
        sa.Column("result_json", postgresql.JSONB(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_job_records_job_type", "job_records", ["job_type"])
    op.create_index("ix_job_records_status", "job_records", ["status"])

    op.create_table(
        "import_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "job_record_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("job_records.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("mode", sa.String(32), nullable=False),
        sa.Column(
            "validation_profile_code",
            sa.String(64),
            nullable=False,
            server_default="cv_7991_thpt",
        ),
        sa.Column("exam_filename", sa.String(255), nullable=False),
        sa.Column("exam_file_key", sa.String(512), nullable=False),
        sa.Column("solution_filename", sa.String(255), nullable=True),
        sa.Column("solution_file_key", sa.String(512), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="queued"),
        sa.Column("total_items", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("clean_items", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("warning_items", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("approved_items", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("summary_json", postgresql.JSONB(), nullable=True),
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
    op.create_index("ix_import_jobs_job_record_id", "import_jobs", ["job_record_id"])
    op.create_index("ix_import_jobs_status", "import_jobs", ["status"])
    op.create_index("ix_import_jobs_owner_id", "import_jobs", ["owner_id"])

    op.create_table(
        "import_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "import_job_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("import_jobs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("item_index", sa.Integer(), nullable=False),
        sa.Column("exam_index", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("part_label", sa.String(32), nullable=False, server_default="I"),
        sa.Column("question_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("question_type", sa.String(32), nullable=False),
        sa.Column("cognitive_level", sa.String(16), nullable=False, server_default="th"),
        sa.Column(
            "stem_blocks",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "payload_json",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "solution_blocks",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("source_label", sa.String(255), nullable=True),
        sa.Column("match_status", sa.String(32), nullable=False, server_default="matched"),
        sa.Column(
            "warnings_json",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "taxonomy_node_ids",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "tag_names",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column(
            "approved_question_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("questions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_import_items_import_job_id", "import_items", ["import_job_id"])
    op.create_index("ix_import_items_status", "import_items", ["status"])

    # Seed default owner and two system blueprint presets (NEVER seed taxonomy_nodes)
    now = datetime.now(UTC)

    users_table = sa.table(
        "users",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("name", sa.String),
        sa.column("email", sa.String),
        sa.column("role", sa.String),
        sa.column("is_active", sa.Boolean),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )
    op.bulk_insert(
        users_table,
        [
            {
                "id": DEFAULT_OWNER_ID,
                "name": "Giáo viên mặc định",
                "email": "teacher@local",
                "role": "admin",
                "is_active": True,
                "created_at": now,
                "updated_at": now,
            }
        ],
    )

    blueprints_table = sa.table(
        "exam_blueprints",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("code", sa.String),
        sa.column("name", sa.String),
        sa.column("description", sa.Text),
        sa.column("duration_minutes", sa.Integer),
        sa.column("total_points", sa.Float),
        sa.column("sections_json", postgresql.JSONB),
        sa.column("scoring_policy_json", postgresql.JSONB),
        sa.column("validation_profile_json", postgresql.JSONB),
        sa.column("is_system", sa.Boolean),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )
    op.bulk_insert(
        blueprints_table,
        [
            {
                "id": CV_7991_ID,
                "code": "cv_7991_thpt",
                "name": "Chuẩn Công văn 7991 (Toán THPT 4 phần)",
                "description": (
                    "Cấu trúc đề 90 phút - 10 điểm theo Công văn 7991/BGDĐT-GDTrH: "
                    "12 MCQ (3,0đ), 2 Đúng/Sai (2,0đ), 4 Trả lời ngắn (2,0đ), 3 Tự luận (3,0đ)."
                ),
                "duration_minutes": 90,
                "total_points": 10.0,
                "sections_json": [
                    {
                        "part": "I",
                        "title": "Câu trắc nghiệm nhiều phương án lựa chọn",
                        "question_type": "mcq",
                        "count": 12,
                        "total_points": 3.0,
                    },
                    {
                        "part": "II",
                        "title": "Câu trắc nghiệm đúng sai",
                        "question_type": "true_false",
                        "count": 2,
                        "total_points": 2.0,
                    },
                    {
                        "part": "III",
                        "title": "Câu trắc nghiệm trả lời ngắn",
                        "question_type": "short_answer",
                        "count": 4,
                        "total_points": 2.0,
                    },
                    {
                        "part": "IV",
                        "title": "Tự luận",
                        "question_type": "essay",
                        "count": 3,
                        "total_points": 3.0,
                    },
                ],
                "scoring_policy_json": {
                    "mcq": {"points_per_question": 0.25},
                    "true_false": {
                        "max_points": 1.0,
                        "progressive_points": {"1": 0.1, "2": 0.25, "3": 0.5, "4": 1.0},
                    },
                    "short_answer": {"points_per_question": 0.5},
                    "essay": {"section_total_points": 3.0},
                },
                "validation_profile_json": {
                    "code": "cv_7991_thpt",
                    "mcq_options_count": 4,
                    "true_false_statements_count": 4,
                    "short_answer_max_cells": 4,
                    "short_answer_decimal_separator": ",",
                    "require_solution": True,
                    "check_essay_points_sum": True,
                },
                "is_system": True,
                "created_at": now,
                "updated_at": now,
            },
            {
                "id": TN_2025_ID,
                "code": "tn_thpt_2025",
                "name": "Chuẩn Tốt nghiệp THPT 2025 (3 phần trắc nghiệm)",
                "description": (
                    "Cấu trúc 90 phút - 10 điểm: 12 MCQ (3,0đ), "
                    "4 Đúng/Sai (4,0đ), 6 Trả lời ngắn (3,0đ)."
                ),
                "duration_minutes": 90,
                "total_points": 10.0,
                "sections_json": [
                    {
                        "part": "I",
                        "title": "Câu trắc nghiệm nhiều phương án lựa chọn",
                        "question_type": "mcq",
                        "count": 12,
                        "total_points": 3.0,
                    },
                    {
                        "part": "II",
                        "title": "Câu trắc nghiệm đúng sai",
                        "question_type": "true_false",
                        "count": 4,
                        "total_points": 4.0,
                    },
                    {
                        "part": "III",
                        "title": "Câu trắc nghiệm trả lời ngắn",
                        "question_type": "short_answer",
                        "count": 6,
                        "total_points": 3.0,
                    },
                ],
                "scoring_policy_json": {
                    "mcq": {"points_per_question": 0.25},
                    "true_false": {
                        "max_points": 1.0,
                        "progressive_points": {"1": 0.1, "2": 0.25, "3": 0.5, "4": 1.0},
                    },
                    "short_answer": {"points_per_question": 0.5},
                },
                "validation_profile_json": {
                    "code": "tn_thpt_2025",
                    "mcq_options_count": 4,
                    "true_false_statements_count": 4,
                    "short_answer_max_cells": 4,
                    "short_answer_decimal_separator": ",",
                    "require_solution": True,
                    "check_essay_points_sum": False,
                },
                "is_system": True,
                "created_at": now,
                "updated_at": now,
            },
        ],
    )


def downgrade() -> None:
    op.drop_table("import_items")
    op.drop_table("import_jobs")
    op.drop_table("job_records")
    op.drop_table("question_tags")
    op.drop_table("question_taxonomy")
    op.drop_table("question_versions")
    op.drop_table("questions")
    op.drop_table("exam_blueprints")
    op.drop_table("assets")
    op.drop_table("tags")
    op.drop_table("taxonomy_nodes")
    op.drop_table("users")
