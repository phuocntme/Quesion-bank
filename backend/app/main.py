"""FastAPI application factory and ASGI entrypoint."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.routers import (
    access,
    assets,
    blueprints,
    branding,
    collections,
    exams,
    exports,
    health,
    imports,
    jobs,
    media,
    questions,
    tags,
    taxonomy,
)
from app.core.config import Settings, get_settings
from app.core.security import AccessKeyMiddleware
from app.core.storage import LocalVolumeStorage, StorageBackend
from app.db.session import get_engine, get_sessionmaker


def create_app(
    *,
    settings: Settings | None = None,
    sessionmaker: async_sessionmaker[AsyncSession] | None = None,
    storage: StorageBackend | None = None,
) -> FastAPI:
    cfg = settings or get_settings()
    sm = sessionmaker or get_sessionmaker()
    store = storage or LocalVolumeStorage(cfg.media_root)
    owns_engine = sessionmaker is None

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        if owns_engine:
            await get_engine().dispose()

    fastapi_app = FastAPI(
        title=cfg.app_name,
        version="0.1.0",
        lifespan=lifespan,
    )
    fastapi_app.state.settings = cfg
    fastapi_app.state.sessionmaker = sm
    fastapi_app.state.storage = store

    fastapi_app.include_router(health.router)
    fastapi_app.include_router(access.router)
    fastapi_app.include_router(media.router)
    fastapi_app.include_router(assets.router)
    fastapi_app.include_router(branding.router)
    fastapi_app.include_router(taxonomy.router)
    fastapi_app.include_router(tags.router)
    fastapi_app.include_router(blueprints.router)
    fastapi_app.include_router(questions.router)
    fastapi_app.include_router(imports.router)
    fastapi_app.include_router(exams.router)
    fastapi_app.include_router(collections.router)
    fastapi_app.include_router(exports.router)
    fastapi_app.include_router(jobs.router)

    # Wrap with pure ASGI AccessKeyMiddleware (avoids buffering SSE responses)
    fastapi_app.add_middleware(
        AccessKeyMiddleware,
        settings_getter=lambda: fastapi_app.state.settings,
    )
    return fastapi_app


app = create_app()
