"""Tests for APP_ACCESS_KEY middleware, cookies, Fernet encryption, SVG sanitizer, and storage."""

from __future__ import annotations

import base64
import uuid
from http.cookies import CookieError, SimpleCookie
from types import SimpleNamespace

import httpx
import pytest

from app.core.config import Settings
from app.core.security import (
    ACCESS_COOKIE_NAME,
    decrypt_secret,
    encrypt_secret,
    mask_secret,
)
from app.core.storage import LocalVolumeStorage, sanitize_svg
from app.main import create_app


class _FakeScalarResult:
    def scalar_one(self) -> int:
        return 0

    def scalar_one_or_none(self):
        return None

    def scalars(self):
        return self

    def all(self) -> list:
        return []


class _FakeSession:
    def __init__(self, job_record=None) -> None:
        self._job_record = job_record

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    async def execute(self, *args, **kwargs):
        return _FakeScalarResult()

    async def get(self, model, pk):
        if self._job_record is not None and pk == self._job_record.id:
            return self._job_record
        return None


def _make_test_app(tmp_path, *, access_key: str, serve_mode: str = "direct"):
    store = LocalVolumeStorage(tmp_path / "media")
    img_obj = store.put_bytes(b"fake-png-bytes", "png", "image/png")
    job_id = uuid.uuid4()
    fake_job = SimpleNamespace(
        id=job_id,
        job_type="docx_import",
        status="completed",
        progress_pct=100,
        stage_message="Done",
        result_json={"ok": True},
        error_message=None,
    )

    def sessionmaker():
        return _FakeSession(job_record=fake_job)

    settings = Settings(
        app_access_key=access_key,
        app_secret_key="unit-test-secret-key-32bytes-minimum",
        media_root=str(tmp_path / "media"),
        media_serve_mode=serve_mode,
        task_execution_mode="inline",
    )
    app = create_app(settings=settings, sessionmaker=sessionmaker, storage=store)
    return app, img_obj.key, job_id


async def test_access_gate_bypass_when_key_empty(tmp_path):
    app, media_key, _ = _make_test_app(tmp_path, access_key="")
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        r_status = await client.get("/api/access/status")
        assert r_status.status_code == 200
        assert r_status.json() == {"auth_required": False, "authenticated": True}

        r_q = await client.get("/api/questions")
        assert r_q.status_code == 200

        r_media = await client.get(f"/media/{media_key}")
        assert r_media.status_code == 200


async def test_access_gate_protects_api_and_media_with_header_basic_and_cookie(tmp_path):
    secret_key = "my-secret-teacher-key"
    app, media_key, job_id = _make_test_app(tmp_path, access_key=secret_key, serve_mode="direct")

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        # Whitelisted endpoints accessible without credentials
        assert (await client.get("/api/health")).status_code == 200
        st = await client.get("/api/access/status")
        assert st.status_code == 200
        assert st.json() == {"auth_required": True, "authenticated": False}

        # Protected reads and writes fail with 401
        assert (await client.get("/api/questions")).status_code == 401
        assert (await client.post("/api/taxonomy", json={"name": "X"})).status_code == 401
        assert (await client.get(f"/media/{media_key}")).status_code == 401
        assert (await client.get(f"/api/jobs/{job_id}/events")).status_code == 401

        # X-Access-Key header unlocks API & media
        r_hdr = await client.get("/api/questions", headers={"X-Access-Key": secret_key})
        assert r_hdr.status_code == 200
        assert (
            await client.get(f"/media/{media_key}", headers={"X-Access-Key": secret_key})
        ).status_code == 200

        # HTTP Basic Auth unlocks API
        basic_tok = base64.b64encode(f"teacher:{secret_key}".encode()).decode()
        assert (
            await client.get("/api/questions", headers={"Authorization": f"Basic {basic_tok}"})
        ).status_code == 200

        # Invalid verify returns 401
        bad_verify = await client.post("/api/access/verify", json={"access_key": "wrong"})
        assert bad_verify.status_code == 401

        # Valid verify issues HttpOnly cookie used automatically by <img> and EventSource
        ok_verify = await client.post("/api/access/verify", json={"access_key": secret_key})
        assert ok_verify.status_code == 200
        set_cookie = ok_verify.headers.get("set-cookie", "")
        assert ACCESS_COOKIE_NAME in set_cookie
        assert "HttpOnly" in set_cookie

        assert (await client.get(f"/media/{media_key}")).status_code == 200
        sse_resp = await client.get(f"/api/jobs/{job_id}/events")
        assert sse_resp.status_code == 200
        assert "text/event-stream" in sse_resp.headers["content-type"]
        assert "event: progress" in sse_resp.text

        # Logout clears cookie and locks endpoints again
        await client.post("/api/access/logout")
        assert (await client.get(f"/media/{media_key}")).status_code == 401


def test_fernet_helpers_and_masking():
    secret = "super-secret-app-key"
    api_key = "sk-proj-abcdef1234"
    enc = encrypt_secret(api_key, secret)
    assert api_key not in enc
    assert decrypt_secret(enc, secret) == api_key
    assert mask_secret(api_key) == "••••1234"


def test_svg_sanitizer_and_storage_traversal_guard(tmp_path):
    dirty = (
        b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)">'
        b"<script>evil()</script>"
        b"<foreignObject><body>bad</body></foreignObject>"
        b'<a href="javascript:alert(2)"><path d="M0 0 L10 10" onclick="xss()"/></a>'
        b"</svg>"
    )
    cleaned = sanitize_svg(dirty).decode("utf-8")
    assert "<script" not in cleaned
    assert "foreignObject" not in cleaned
    assert "onload" not in cleaned
    assert "onclick" not in cleaned
    assert "javascript:" not in cleaned
    assert "<path" in cleaned

    store = LocalVolumeStorage(tmp_path)
    obj1 = store.put_bytes(b"hello-world", "png", "image/png")
    obj2 = store.put_bytes(b"hello-world", "png", "image/png")
    assert obj1.key == obj2.key
    assert obj1.sha256 == obj2.sha256

    for bad_key in ("../etc/passwd", "/etc/passwd", "ab/../secret", "a\x00b"):
        with pytest.raises(ValueError):
            store.get_path(bad_key)


async def test_malformed_cookie_returns_401_not_500(tmp_path):
    malformed_cookie = "qbank_access=invalid; $badattr=2"
    with pytest.raises(CookieError):
        SimpleCookie().load(malformed_cookie)

    app, media_key, _ = _make_test_app(
        tmp_path, access_key="my-secret-teacher-key", serve_mode="direct"
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        r_api = await client.get("/api/questions", headers={"Cookie": malformed_cookie})
        assert r_api.status_code == 401
        r_media = await client.get(f"/media/{media_key}", headers={"Cookie": malformed_cookie})
        assert r_media.status_code == 401


async def test_media_extension_whitelist_nosniff_and_svg_csp(tmp_path):
    app_direct, png_key, _ = _make_test_app(tmp_path, access_key="", serve_mode="direct")
    store = LocalVolumeStorage(tmp_path / "media")
    docx_obj = store.put_bytes(
        b"PK\x03\x04fake-docx",
        "docx",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    svg_obj = store.put_bytes(
        b'<svg xmlns="http://www.w3.org/2000/svg"><circle r="4"/></svg>',
        "svg",
        "image/svg+xml",
    )

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app_direct), base_url="http://testserver"
    ) as client:
        r_docx = await client.get(f"/media/{docx_obj.key}")
        assert r_docx.status_code == 404

        r_png = await client.get(f"/media/{png_key}")
        assert r_png.status_code == 200
        assert r_png.headers.get("x-content-type-options") == "nosniff"
        assert "content-security-policy" not in r_png.headers

        r_svg = await client.get(f"/media/{svg_obj.key}")
        assert r_svg.status_code == 200
        assert r_svg.headers.get("x-content-type-options") == "nosniff"
        assert (
            r_svg.headers.get("content-security-policy")
            == "default-src 'none'; style-src 'unsafe-inline'; sandbox"
        )

    app_xaccel, _, _ = _make_test_app(tmp_path, access_key="", serve_mode="x_accel")
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app_xaccel), base_url="http://testserver"
    ) as client:
        r_x = await client.get(f"/media/{svg_obj.key}")
        assert r_x.status_code == 200
        assert r_x.headers.get("x-accel-redirect") == f"/_internal_media/{svg_obj.key}"
        assert r_x.headers.get("x-content-type-options") == "nosniff"
        assert (
            r_x.headers.get("content-security-policy")
            == "default-src 'none'; style-src 'unsafe-inline'; sandbox"
        )
