"""Route registration package preserving exact router inclusion order."""

from __future__ import annotations

from fastapi import FastAPI

from app.routes.access import router as access_router
from app.routes.ai import router as ai_router
from app.routes.assets import router as assets_router
from app.routes.blueprints import router as blueprints_router
from app.routes.branding import router as branding_router
from app.routes.collections import router as collections_router
from app.routes.dedup import router as dedup_router
from app.routes.exams import router as exams_router
from app.routes.exports import router as exports_router
from app.routes.health import router as health_router
from app.routes.imports import router as imports_router
from app.routes.jobs import router as jobs_router
from app.routes.media import router as media_router
from app.routes.ocr import router as ocr_router
from app.routes.questions import router as questions_router
from app.routes.tags import router as tags_router
from app.routes.taxonomy import router as taxonomy_router
from app.routes.templates import router as templates_router


def register_routes(app: FastAPI) -> None:
    """Register all API and media routers in deterministic priority order."""
    app.include_router(health_router)
    app.include_router(access_router)
    app.include_router(media_router)
    app.include_router(assets_router)
    app.include_router(branding_router)
    app.include_router(taxonomy_router)
    app.include_router(tags_router)
    app.include_router(blueprints_router)
    app.include_router(questions_router)
    app.include_router(imports_router)
    app.include_router(ocr_router)
    app.include_router(exams_router)
    app.include_router(dedup_router)
    app.include_router(collections_router)
    app.include_router(exports_router)
    app.include_router(templates_router)
    app.include_router(ai_router)
    app.include_router(jobs_router)
