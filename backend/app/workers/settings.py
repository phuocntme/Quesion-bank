"""ARQ worker configuration."""

from __future__ import annotations

from typing import Any

from arq.connections import RedisSettings

from app.core.config import get_settings
from app.db.session import get_engine
from app.workers.export_tasks import process_export_task
from app.workers.import_tasks import process_docx_import_task


async def on_shutdown(ctx: dict[str, Any]) -> None:
    await get_engine().dispose()


class WorkerSettings:
    functions = [process_docx_import_task, process_export_task]
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
    on_shutdown = on_shutdown
    max_jobs = 4
    job_timeout = 600
