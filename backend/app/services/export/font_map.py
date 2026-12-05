"""OpenType font key mapping for XeLaTeX fontspec (verified on Debian Trixie)."""

from __future__ import annotations

DEFAULT_FONT_KEY = "tex_gyre_termes"

FONT_MAP: dict[str, str] = {
    "tex_gyre_termes": "TeX Gyre Termes",
    "stix_two": "STIX Two Text",
    "libertine": "Linux Libertine O",
    "new_cm": "NewComputerModern10",
}


def validate_font_key(font_key: str) -> str:
    """Validate that font_key is a supported BrandingProfile font identifier."""
    if font_key not in FONT_MAP:
        allowed = ", ".join(sorted(FONT_MAP))
        raise ValueError(f"Font key '{font_key}' không hợp lệ. Hỗ trợ: {allowed}.")
    return font_key


def resolve_font_family(font_key: str | None) -> str:
    """Resolve BrandingProfile.font_family key to OpenType font name with safe fallback."""
    if not font_key:
        return FONT_MAP[DEFAULT_FONT_KEY]
    return FONT_MAP.get(font_key, FONT_MAP[DEFAULT_FONT_KEY])
