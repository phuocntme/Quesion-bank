"""BYOK multi-provider AI adapter and workflows package."""

from app.services.ai.service import (
    ai_draft_template,
    ai_embed_questions,
    ai_generate_from_slot,
    ai_generate_variant,
    ai_solve_question,
    ai_suggest_tags,
    create_ai_provider,
    delete_ai_provider,
    get_ai_status,
    list_ai_providers,
    test_ai_provider,
    update_ai_provider,
)

__all__ = [
    "ai_draft_template",
    "ai_embed_questions",
    "ai_generate_from_slot",
    "ai_generate_variant",
    "ai_solve_question",
    "ai_suggest_tags",
    "create_ai_provider",
    "delete_ai_provider",
    "get_ai_status",
    "list_ai_providers",
    "test_ai_provider",
    "update_ai_provider",
]
