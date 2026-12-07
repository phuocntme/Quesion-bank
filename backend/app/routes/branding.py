"""BrandingProfile CRUD routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.branding import BrandingProfile
from app.routes.deps import get_db
from app.schemas.branding import (
    BrandingProfileCreate,
    BrandingProfileOut,
    BrandingProfileUpdate,
)
from app.services.branding.service import (
    create_branding_profile as create_branding_profile_svc,
)
from app.services.branding.service import (
    delete_branding_profile as delete_branding_profile_svc,
)
from app.services.branding.service import (
    list_branding_profiles as list_branding_profiles_svc,
)
from app.services.branding.service import (
    update_branding_profile as update_branding_profile_svc,
)

router = APIRouter(prefix="/api/branding", tags=["branding"])


@router.get("", response_model=list[BrandingProfileOut])
async def list_branding_profiles(
    db: AsyncSession = Depends(get_db),
) -> list[BrandingProfile]:
    return await list_branding_profiles_svc(db)


@router.post("", response_model=BrandingProfileOut, status_code=status.HTTP_201_CREATED)
async def create_branding_profile(
    payload: BrandingProfileCreate,
    db: AsyncSession = Depends(get_db),
) -> BrandingProfile:
    return await create_branding_profile_svc(db, payload)


@router.patch("/{profile_id}", response_model=BrandingProfileOut)
async def update_branding_profile(
    profile_id: uuid.UUID,
    payload: BrandingProfileUpdate,
    db: AsyncSession = Depends(get_db),
) -> BrandingProfile:
    return await update_branding_profile_svc(db, profile_id, payload)


@router.delete("/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_branding_profile(
    profile_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> None:
    await delete_branding_profile_svc(db, profile_id)
