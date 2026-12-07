"""Thin ARQ worker wrapper for DOCX import jobs."""

from __future__ import annotations

import uuid
from typing import Any

from app.services.imports.runner import run_docx_import_job


async def process_docx_import_task(
    ctx: dict[str, Any],
    import_job_id_str: str,
    job_record_id_str: str,
) -> None:
    """ARQ worker entrypoint."""
    await run_docx_import_job(
        uuid.UUID(import_job_id_str),
        uuid.UUID(job_record_id_str),
    )
