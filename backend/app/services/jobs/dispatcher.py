"""Unified task dispatcher supporting ARQ (Redis) and inline asyncio modes."""

from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import Callable

from arq import create_pool
from arq.connections import RedisSettings
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.storage import StorageBackend
from app.services.exports.runner import run_export_job
from app.services.imports.runner import run_docx_import_job

logger = logging.getLogger(__name__)

_INLINE_TASKS: set[asyncio.Task[None]] = set()


def _track_inline_task(task: asyncio.Task[None]) -> None:
    _INLINE_TASKS.add(task)

    def _done(t: asyncio.Task[None]) -> None:
        _INLINE_TASKS.discard(t)
        if not t.cancelled():
            exc = t.exception()
            if exc is not None:
                logger.exception("Inline background task failed", exc_info=exc)

    task.add_done_callback(_done)


async def enqueue_docx_import(
    import_job_id: uuid.UUID,
    job_record_id: uuid.UUID,
    *,
    settings: Settings | None = None,
    session_factory: Callable[[], AsyncSession] | None = None,
    storage: StorageBackend | None = None,
) -> None:
    """Enqueue DOCX import job to ARQ Redis worker or run inline in local dev/tests."""
    cfg = settings or get_settings()
    if cfg.task_execution_mode == "inline":
        task = asyncio.create_task(
            run_docx_import_job(
                import_job_id,
                job_record_id,
                session_factory=session_factory,
                storage=storage,
                settings=cfg,
            )
        )
        _track_inline_task(task)
        return

    pool = await create_pool(RedisSettings.from_dsn(cfg.redis_url))
    try:
        await pool.enqueue_job(
            "process_docx_import_task",
            str(import_job_id),
            str(job_record_id),
        )
    finally:
        await pool.close()


async def enqueue_export_job(
    export_job_id: uuid.UUID,
    job_record_id: uuid.UUID,
    *,
    settings: Settings | None = None,
    session_factory: Callable[[], AsyncSession] | None = None,
    storage: StorageBackend | None = None,
) -> None:
    """Enqueue export job to ARQ Redis worker or run inline in local dev/tests."""
    cfg = settings or get_settings()
    if cfg.task_execution_mode == "inline":
        task = asyncio.create_task(
            run_export_job(
                export_job_id,
                job_record_id,
                session_factory=session_factory,
                storage=storage,
                settings=cfg,
            )
        )
        _track_inline_task(task)
        return

    pool = await create_pool(RedisSettings.from_dsn(cfg.redis_url))
    try:
        await pool.enqueue_job(
            "process_export_task",
            str(export_job_id),
            str(job_record_id),
        )
    finally:
        await pool.close()
