"""BrandingProfile CRUD endpoints for PDF/DOCX publishing identity and fonts."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DEFAULT_OWNER_ID, get_db
from app.models.asset import Asset
from app.models.branding import BrandingProfile
from app.schemas.branding import (
    BrandingProfileCreate,
    BrandingProfileOut,
    BrandingProfileUpdate,
)

router = APIRouter(prefix="/api/branding", tags=["branding"])

_NON_NULLABLE_FIELDS = {
    "name",
    "is_default",
    "font_family",
    "primary_color_hex",
    "accent_color_hex",
    "watermark_opacity",
}


async def _verify_optional_asset(
    db: AsyncSession,
    asset_id: uuid.UUID | None,
    label: str,
) -> None:
    if asset_id is None:
        return
    asset = await db.get(Asset, asset_id)
    if asset is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Không tìm thấy {label} ({asset_id}).",
        )


@router.get("", response_model=list[BrandingProfileOut])
async def list_branding_profiles(
    db: AsyncSession = Depends(get_db),
) -> list[BrandingProfile]:
    res = await db.execute(
        select(BrandingProfile).order_by(
            BrandingProfile.is_default.desc(),
            BrandingProfile.created_at.asc(),
        )
    )
    return list(res.scalars().all())


@router.post("", response_model=BrandingProfileOut, status_code=status.HTTP_201_CREATED)
async def create_branding_profile(
    payload: BrandingProfileCreate,
    db: AsyncSession = Depends(get_db),
) -> BrandingProfile:
    await _verify_optional_asset(db, payload.logo_asset_id, "logo")
    await _verify_optional_asset(db, payload.watermark_logo_asset_id, "logo watermark")

    if payload.is_default:
        await db.execute(
            update(BrandingProfile)
            .where(BrandingProfile.is_default.is_(True))
            .values(is_default=False)
        )

    profile = BrandingProfile(
        owner_id=DEFAULT_OWNER_ID,
        **payload.model_dump(),
    )
    db.add(profile)
    await db.commit()
    await db.refresh(profile)
    return profile


@router.patch("/{profile_id}", response_model=BrandingProfileOut)
async def update_branding_profile(
    profile_id: uuid.UUID,
    payload: BrandingProfileUpdate,
    db: AsyncSession = Depends(get_db),
) -> BrandingProfile:
    profile = await db.get(BrandingProfile, profile_id)
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy hồ sơ thương hiệu.",
        )

    updates = payload.model_dump(exclude_unset=True)
    for key in _NON_NULLABLE_FIELDS:
        if key in updates and updates[key] is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Trường '{key}' không được để rỗng.",
            )

    if "logo_asset_id" in updates:
        await _verify_optional_asset(db, updates["logo_asset_id"], "logo")
    if "watermark_logo_asset_id" in updates:
        await _verify_optional_asset(db, updates["watermark_logo_asset_id"], "logo watermark")

    if updates.get("is_default") is True:
        await db.execute(
            update(BrandingProfile)
            .where(
                BrandingProfile.id != profile_id,
                BrandingProfile.is_default.is_(True),
            )
            .values(is_default=False)
        )
    elif updates.get("is_default") is False and profile.is_default:
        other_res = await db.execute(
            select(func.count(BrandingProfile.id)).where(
                BrandingProfile.id != profile_id,
                BrandingProfile.is_default.is_(True),
            )
        )
        if int(other_res.scalar_one()) == 0:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Phải có ít nhất một hồ sơ thương hiệu mặc định.",
            )

    for key, value in updates.items():
        setattr(profile, key, value)

    await db.commit()
    await db.refresh(profile)
    return profile


@router.delete("/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_branding_profile(
    profile_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> None:
    profile = await db.get(BrandingProfile, profile_id)
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy hồ sơ thương hiệu.",
        )

    total = int((await db.execute(select(func.count(BrandingProfile.id)))).scalar_one())
    if total <= 1 or profile.is_default:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Không thể xóa hồ sơ thương hiệu mặc định duy nhất.",
        )

    await db.delete(profile)
    await db.commit()
