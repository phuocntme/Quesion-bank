"""Phase 3 & Phase 4 tables: exam_variants, question_templates, ai_provider_configs, dedup fields.

Revision ID: 0003_phase3_phase4_core
Revises: 0002_phase2_publishing
Create Date: 2026-12-08 01:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0003_phase3_phase4_core"
down_revision: str | Sequence[str] | None = "0002_phase2_publishing"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "question_templates",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("question_type", sa.String(32), nullable=False),
        sa.Column("cognitive_level", sa.String(16), nullable=False, server_default="th"),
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
        sa.Column(
            "params_schema_json",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "expressions_json",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "constraints_json",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "stem_template",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "payload_template",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "solution_template",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "figure_templates_json",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "validation_profile_code",
            sa.String(64),
            nullable=False,
            server_default="cv_7991_thpt",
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
    op.create_index("ix_question_templates_question_type", "question_templates", ["question_type"])
    op.create_index(
        "ix_question_templates_cognitive_level", "question_templates", ["cognitive_level"]
    )
    op.create_index("ix_question_templates_owner_id", "question_templates", ["owner_id"])

    op.create_table(
        "exam_variants",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "exam_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("exams.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("variant_code", sa.String(32), nullable=False),
        sa.Column("seed", sa.Integer(), nullable=False),
        sa.Column(
            "shuffle_questions",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "shuffle_options",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "permutation_json",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "answer_key_json",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("exam_id", "variant_code", name="uq_exam_variants_exam_code"),
    )
    op.create_index("ix_exam_variants_exam_id", "exam_variants", ["exam_id"])

    op.create_table(
        "ai_provider_configs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("display_name", sa.String(200), nullable=False),
        sa.Column("base_url", sa.String(512), nullable=True),
        sa.Column("model_name", sa.String(200), nullable=False),
        sa.Column("embedding_model", sa.String(200), nullable=True),
        sa.Column("api_key_encrypted", sa.Text(), nullable=True),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "owner_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ai_provider_configs_provider", "ai_provider_configs", ["provider"])
    op.create_index("ix_ai_provider_configs_owner_id", "ai_provider_configs", ["owner_id"])

    op.add_column(
        "questions",
        sa.Column(
            "source_template_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("question_templates.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index("ix_questions_source_template_id", "questions", ["source_template_id"])
    op.add_column(
        "questions",
        sa.Column("embedding_json", postgresql.JSONB(), nullable=True),
    )

    op.add_column(
        "import_items",
        sa.Column(
            "duplicate_candidates_json",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )


def downgrade() -> None:
    op.drop_column("import_items", "duplicate_candidates_json")
    op.drop_column("questions", "embedding_json")
    op.drop_index("ix_questions_source_template_id", table_name="questions")
    op.drop_column("questions", "source_template_id")
    op.drop_index("ix_ai_provider_configs_owner_id", table_name="ai_provider_configs")
    op.drop_index("ix_ai_provider_configs_provider", table_name="ai_provider_configs")
    op.drop_table("ai_provider_configs")
    op.drop_index("ix_exam_variants_exam_id", table_name="exam_variants")
    op.drop_table("exam_variants")
    op.drop_index("ix_question_templates_owner_id", table_name="question_templates")
    op.drop_index("ix_question_templates_cognitive_level", table_name="question_templates")
    op.drop_index("ix_question_templates_question_type", table_name="question_templates")
    op.drop_table("question_templates")
