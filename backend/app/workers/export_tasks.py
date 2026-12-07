"""Thin ARQ worker wrapper for export jobs."""

from __future__ import annotations

import uuid
from typing import Any

from app.services.exports.runner import run_export_job


async def process_export_task(
    ctx: dict[str, Any],
    export_job_id_str: str,
    job_record_id_str: str,
) -> None:
    """ARQ worker entrypoint for export jobs."""
    await run_export_job(
        uuid.UUID(export_job_id_str),
        uuid.UUID(job_record_id_str),
    )
