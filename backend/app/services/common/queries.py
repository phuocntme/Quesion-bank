"""Shared SQLAlchemy query helpers."""

from __future__ import annotations


def escape_like(value: str) -> str:
    """Escape SQL LIKE wildcards (\\, %, _) before wrapping with %...%."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
