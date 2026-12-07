"""MVP Access Key gate routes (cookie issuance & status check)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response

from app.core.config import Settings
from app.core.security import ACCESS_COOKIE_NAME, ACCESS_COOKIE_TTL_SECONDS
from app.routes.deps import get_app_settings
from app.schemas.access import AccessStatusOut, AccessVerifyIn, AccessVerifyOut
from app.services.access.service import (
    build_logout_status,
    get_access_status,
    verify_and_issue_cookie_token,
)

router = APIRouter(prefix="/api/access", tags=["access"])


@router.get("/status", response_model=AccessStatusOut)
async def access_status(
    request: Request,
    settings: Settings = Depends(get_app_settings),
) -> AccessStatusOut:
    return get_access_status(request.headers, request.cookies, settings)


@router.post("/verify", response_model=AccessVerifyOut)
async def access_verify(
    payload: AccessVerifyIn,
    response: Response,
    settings: Settings = Depends(get_app_settings),
) -> AccessVerifyOut:
    token, result = verify_and_issue_cookie_token(payload.access_key, settings)
    if token is not None:
        response.set_cookie(
            key=ACCESS_COOKIE_NAME,
            value=token,
            max_age=ACCESS_COOKIE_TTL_SECONDS,
            httponly=True,
            samesite="lax",
            secure=settings.cookie_secure,
            path="/",
        )
    return result


@router.post("/logout", response_model=AccessVerifyOut)
async def access_logout(
    response: Response,
    settings: Settings = Depends(get_app_settings),
) -> AccessVerifyOut:
    response.delete_cookie(key=ACCESS_COOKIE_NAME, path="/")
    return build_logout_status(settings)
