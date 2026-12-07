"""MVP Access Key gate service."""

from __future__ import annotations

from collections.abc import Mapping

from app.core.config import Settings
from app.core.exceptions import UnauthorizedError
from app.core.security import (
    create_access_cookie_token,
    is_request_authenticated,
    verify_access_key,
)
from app.schemas.access import AccessStatusOut, AccessVerifyOut


def is_gate_enabled(settings: Settings) -> bool:
    """Return True if MVP access gate is enabled."""
    return bool(settings.app_access_key)


def get_access_status(
    headers: Mapping[str, str],
    cookies: Mapping[str, str],
    settings: Settings,
) -> AccessStatusOut:
    """Return current access gate requirement and authentication status."""
    required = is_gate_enabled(settings)
    authed = is_request_authenticated(headers, cookies, settings)
    return AccessStatusOut(auth_required=required, authenticated=authed)


def verify_and_issue_cookie_token(
    access_key: str,
    settings: Settings,
) -> tuple[str | None, AccessVerifyOut]:
    """Verify access_key and return (signed_cookie_token_or_None, AccessVerifyOut)."""
    if not settings.app_access_key:
        return None, AccessVerifyOut(authenticated=True, message="Access gate disabled")

    if not verify_access_key(access_key, settings.app_access_key):
        raise UnauthorizedError("Mã truy cập không đúng.")

    token = create_access_cookie_token(settings.app_access_key, settings.app_secret_key)
    return token, AccessVerifyOut(authenticated=True, message="Xác thực thành công")


def build_logout_status(settings: Settings) -> AccessVerifyOut:
    """Build logout response DTO."""
    return AccessVerifyOut(
        authenticated=not is_gate_enabled(settings),
        message="Đã đăng xuất phiên truy cập",
    )
