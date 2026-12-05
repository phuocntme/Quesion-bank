"""Security utilities: MVP access key gate (cookie/header/basic) and Fernet helpers."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from collections.abc import Callable, Mapping
from http.cookies import CookieError, SimpleCookie

from cryptography.fernet import Fernet

from app.core.config import Settings

ACCESS_COOKIE_NAME = "qbank_access"
ACCESS_COOKIE_TTL_SECONDS = 7 * 24 * 3600

_WHITELIST_ROUTES: frozenset[tuple[str, str]] = frozenset(
    {
        ("GET", "/api/health"),
        ("GET", "/api/access/status"),
        ("POST", "/api/access/verify"),
        ("POST", "/api/access/logout"),
    }
)


def _key_digest(access_key: str) -> str:
    return hashlib.sha256(access_key.encode("utf-8")).hexdigest()


def create_access_cookie_token(
    access_key: str,
    secret_key: str,
    ttl_seconds: int = ACCESS_COOKIE_TTL_SECONDS,
) -> str:
    """Create an HMAC-SHA256 signed token bound to access_key and expiration timestamp."""
    exp = int(time.time()) + ttl_seconds
    payload = f"{exp}:{_key_digest(access_key)}"
    sig = hmac.new(
        secret_key.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"{exp}.{sig}"


def verify_access_cookie_token(token: str, access_key: str, secret_key: str) -> bool:
    """Verify HMAC-SHA256 signature and expiration of the access cookie token."""
    if not token or "." not in token:
        return False
    parts = token.split(".", 1)
    if len(parts) != 2:
        return False
    exp_str, sig = parts
    try:
        exp = int(exp_str)
    except ValueError:
        return False
    if exp < int(time.time()):
        return False

    expected_payload = f"{exp}:{_key_digest(access_key)}"
    expected_sig = hmac.new(
        secret_key.encode("utf-8"),
        expected_payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(sig, expected_sig)


def verify_access_key(candidate: str | None, expected: str) -> bool:
    """Constant-time comparison for access keys."""
    if not expected:
        return True
    if candidate is None:
        return False
    return hmac.compare_digest(candidate.encode("utf-8"), expected.encode("utf-8"))


def _verify_basic_auth_header(auth_header: str, expected_key: str) -> bool:
    if not auth_header.lower().startswith("basic "):
        return False
    encoded = auth_header[6:].strip()
    try:
        decoded = base64.b64decode(encoded, validate=True).decode("utf-8")
    except Exception:
        return False
    if ":" in decoded:
        _, password = decoded.split(":", 1)
        if verify_access_key(password, expected_key):
            return True
    return verify_access_key(decoded, expected_key)


def is_request_authenticated(
    headers: Mapping[str, str],
    cookies: Mapping[str, str],
    settings: Settings,
) -> bool:
    """Check X-Access-Key header, HTTP Basic Auth, or signed HttpOnly cookie."""
    expected = settings.app_access_key
    if not expected:
        return True

    lowered = {k.lower(): v for k, v in headers.items()}

    if verify_access_key(lowered.get("x-access-key"), expected):
        return True

    auth_header = lowered.get("authorization")
    if auth_header and _verify_basic_auth_header(auth_header, expected):
        return True

    cookie_token = cookies.get(ACCESS_COOKIE_NAME)
    if cookie_token and verify_access_cookie_token(cookie_token, expected, settings.app_secret_key):
        return True

    return False


class AccessKeyMiddleware:
    """Pure ASGI middleware enforcing APP_ACCESS_KEY on /api/* and /media/* cleanly."""

    def __init__(self, app: Callable, settings_getter: Callable[[], Settings]) -> None:
        self.app = app
        self.settings_getter = settings_getter

    async def __call__(self, scope: dict, receive: Callable, send: Callable) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        settings = self.settings_getter()
        if not settings.app_access_key:
            await self.app(scope, receive, send)
            return

        path: str = scope.get("path", "")
        method: str = scope.get("method", "GET").upper()

        protected = (
            path == "/api"
            or path.startswith("/api/")
            or path == "/media"
            or path.startswith("/media/")
        )
        if not protected or (method, path) in _WHITELIST_ROUTES:
            await self.app(scope, receive, send)
            return

        headers: dict[str, str] = {}
        for raw_key, raw_val in scope.get("headers", []):
            key = raw_key.decode("latin-1").lower()
            val = raw_val.decode("latin-1")
            headers[key] = val

        cookies: dict[str, str] = {}
        if "cookie" in headers:
            parsed = SimpleCookie()
            try:
                parsed.load(headers["cookie"])
            except CookieError:
                cookies = {}
            else:
                cookies = {k: m.value for k, m in parsed.items()}

        if is_request_authenticated(headers, cookies, settings):
            await self.app(scope, receive, send)
            return

        body = json.dumps({"detail": "Unauthorized"}).encode("utf-8")
        await send(
            {
                "type": "http.response.start",
                "status": 401,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode("ascii")),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})


def _fernet_from_secret(secret_key: str) -> Fernet:
    digest = hashlib.sha256(secret_key.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(plaintext: str, secret_key: str) -> str:
    """Encrypt sensitive string (e.g. BYOK AI API key) using Fernet."""
    return _fernet_from_secret(secret_key).encrypt(plaintext.encode("utf-8")).decode("ascii")


def decrypt_secret(ciphertext: str, secret_key: str) -> str:
    """Decrypt Fernet ciphertext."""
    return _fernet_from_secret(secret_key).decrypt(ciphertext.encode("ascii")).decode("utf-8")


def mask_secret(plaintext: str) -> str:
    """Return masked preview showing only the last 4 characters."""
    if not plaintext:
        return ""
    if len(plaintext) <= 4:
        return "••••"
    return f"••••{plaintext[-4:]}"
