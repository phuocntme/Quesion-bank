"""Access gate schemas."""

from __future__ import annotations

from pydantic import BaseModel


class AccessStatusOut(BaseModel):
    auth_required: bool
    authenticated: bool


class AccessVerifyIn(BaseModel):
    access_key: str


class AccessVerifyOut(BaseModel):
    authenticated: bool
    message: str = "OK"
