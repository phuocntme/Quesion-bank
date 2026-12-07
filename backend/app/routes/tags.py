"""Tags CRUD routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tag import Tag
from app.routes.deps import get_db
from app.schemas.taxonomy import TagCreate, TagOut
from app.services.tags.service import get_or_create_tag
from app.services.tags.service import list_tags as list_tags_svc

router = APIRouter(prefix="/api/tags", tags=["tags"])


@router.get("", response_model=list[TagOut])
async def list_tags(db: AsyncSession = Depends(get_db)) -> list[Tag]:
    return await list_tags_svc(db)


@router.post("", response_model=TagOut, status_code=status.HTTP_201_CREATED)
async def create_tag(
    payload: TagCreate,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> Tag:
    tag, created = await get_or_create_tag(db, payload)
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return tag
