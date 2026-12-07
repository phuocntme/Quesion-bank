"""BrandingProfile CRUD service with atomic default switching."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import DEFAULT_OWNER_ID
from app.core.exceptions import ConflictError, NotFoundError, UnprocessableError
from app.models.asset import Asset
from app.models.branding import BrandingProfile
from app.schemas.branding import BrandingProfileCreate, BrandingProfileUpdate

_NON_NULLABLE_FIELDS = {
    "name",
    "is_default",
    "font_family",
    "primary_color_hex",
    "accent_color_hex",
    "watermark_opacity",
}


async def verify_optional_asset(
    db: AsyncSession,
    asset_id: uuid.UUID | None,
    label: str,
) -> None:
    """Ensure referenced asset_id exists when provided."""
    if asset_id is None:
        return
    asset = await db.get(Asset, asset_id)
    if asset is None:
        raise UnprocessableError(f"Không tìm thấy {label} ({asset_id}).")


async def list_branding_profiles(db: AsyncSession) -> list[BrandingProfile]:
    """List branding profiles with default profile first."""
    res = await db.execute(
        select(BrandingProfile).order_by(
            BrandingProfile.is_default.desc(),
            BrandingProfile.created_at.asc(),
        )
    )
    return list(res.scalars().all())


async def create_branding_profile(
    db: AsyncSession,
    payload: BrandingProfileCreate,
    *,
    owner_id: uuid.UUID = DEFAULT_OWNER_ID,
) -> BrandingProfile:
    """Create a branding profile, atomically unsetting prior defaults if is_default=True."""
    await verify_optional_asset(db, payload.logo_asset_id, "logo")
    await verify_optional_asset(db, payload.watermark_logo_asset_id, "logo watermark")

    if payload.is_default:
        await db.execute(
            update(BrandingProfile)
            .where(BrandingProfile.is_default.is_(True))
            .values(is_default=False)
        )

    profile = BrandingProfile(
        owner_id=owner_id,
        **payload.model_dump(),
    )
    db.add(profile)
    await db.commit()
    await db.refresh(profile)
    return profile


async def update_branding_profile(
    db: AsyncSession,
    profile_id: uuid.UUID,
    payload: BrandingProfileUpdate,
) -> BrandingProfile:
    """Update a branding profile while preserving at least one default profile."""
    profile = await db.get(BrandingProfile, profile_id)
    if profile is None:
        raise NotFoundError("Không tìm thấy hồ sơ thương hiệu.")

    updates = payload.model_dump(exclude_unset=True)
    for key in _NON_NULLABLE_FIELDS:
        if key in updates and updates[key] is None:
            raise UnprocessableError(f"Trường '{key}' không được để rỗng.")

    if "logo_asset_id" in updates:
        await verify_optional_asset(db, updates["logo_asset_id"], "logo")
    if "watermark_logo_asset_id" in updates:
        await verify_optional_asset(db, updates["watermark_logo_asset_id"], "logo watermark")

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
            raise ConflictError("Phải có ít nhất một hồ sơ thương hiệu mặc định.")

    for key, value in updates.items():
        setattr(profile, key, value)

    await db.commit()
    await db.refresh(profile)
    return profile


async def delete_branding_profile(db: AsyncSession, profile_id: uuid.UUID) -> None:
    """Delete a non-default branding profile when more than one exists."""
    profile = await db.get(BrandingProfile, profile_id)
    if profile is None:
        raise NotFoundError("Không tìm thấy hồ sơ thương hiệu.")

    total = int((await db.execute(select(func.count(BrandingProfile.id)))).scalar_one())
    if total <= 1 or profile.is_default:
        raise ConflictError("Không thể xóa hồ sơ thương hiệu mặc định duy nhất.")

    await db.delete(profile)
    await db.commit()
