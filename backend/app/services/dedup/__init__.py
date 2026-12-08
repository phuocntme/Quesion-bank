"""Near-duplicate question detection (Tier-1 offline + Tier-2 optional embedding)."""

from app.services.dedup.service import (
    build_import_duplicate_map,
    build_shingles,
    check_exam_duplicates,
    compute_similarity,
    find_duplicates_for_question,
    find_duplicates_for_text,
    find_duplicates_in_batch,
    normalize_math_for_dedup,
)

__all__ = [
    "build_import_duplicate_map",
    "build_shingles",
    "check_exam_duplicates",
    "compute_similarity",
    "find_duplicates_for_question",
    "find_duplicates_for_text",
    "find_duplicates_in_batch",
    "normalize_math_for_dedup",
]
