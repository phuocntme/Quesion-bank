"""MVP Access Key gate endpoints (cookie issuance & status check)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from app.api.deps import get_app_settings
from app.core.config import Settings
from app.core.security import (
    ACCESS_COOKIE_NAME,
    ACCESS_COOKIE_TTL_SECONDS,
    create_access_cookie_token,
    is_request_authenticated,
    verify_access_key,
)
from app.schemas.access import AccessStatusOut, AccessVerifyIn, AccessVerifyOut

router = APIRouter(prefix="/api/access", tags=["access"])


@router.get("/status", response_model=AccessStatusOut)
async def access_status(
    request: Request,
    settings: Settings = Depends(get_app_settings),
) -> AccessStatusOut:
    required = bool(settings.app_access_key)
    authed = is_request_authenticated(request.headers, request.cookies, settings)
    return AccessStatusOut(auth_required=required, authenticated=authed)


@router.post("/verify", response_model=AccessVerifyOut)
async def access_verify(
    payload: AccessVerifyIn,
    response: Response,
    settings: Settings = Depends(get_app_settings),
) -> AccessVerifyOut:
    if not settings.app_access_key:
        return AccessVerifyOut(authenticated=True, message="Access gate disabled")

    if not verify_access_key(payload.access_key, settings.app_access_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Mã truy cập không đúng.",
        )

    token = create_access_cookie_token(settings.app_access_key, settings.app_secret_key)
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=token,
        max_age=ACCESS_COOKIE_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )
    return AccessVerifyOut(authenticated=True, message="Xác thực thành công")


@router.post("/logout", response_model=AccessVerifyOut)
async def access_logout(
    response: Response,
    settings: Settings = Depends(get_app_settings),
) -> AccessVerifyOut:
    response.delete_cookie(key=ACCESS_COOKIE_NAME, path="/")
    return AccessVerifyOut(
        authenticated=not bool(settings.app_access_key),
        message="Đã đăng xuất phiên truy cập",
    )
