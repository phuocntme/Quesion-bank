"""Storage backend abstraction, local SHA-256 content-addressed storage, and SVG sanitization."""

from __future__ import annotations

import hashlib
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from lxml import etree

_DANGEROUS_SVG_TAGS = frozenset(
    {
        "script",
        "foreignobject",
        "iframe",
        "object",
        "embed",
        "meta",
        "link",
        "base",
    }
)

_DANGEROUS_URI_RE = re.compile(
    r"^\s*(?:javascript|vbscript|data\s*:\s*text/html)\s*:",
    re.IGNORECASE,
)
_DANGEROUS_STYLE_RE = re.compile(r"(?:expression\s*\(|javascript\s*:|@import\b)", re.IGNORECASE)


def sanitize_svg(svg_bytes: bytes) -> bytes:
    """Sanitize uploaded SVG by removing active scripts, foreignObject, and event handlers."""
    parser = etree.XMLParser(resolve_entities=False, no_network=True, recover=False)
    try:
        root = etree.fromstring(svg_bytes, parser=parser)
    except etree.XMLSyntaxError as exc:
        raise ValueError(f"Invalid SVG XML: {exc}") from exc

    local_root_name = etree.QName(root).localname.lower()
    if local_root_name != "svg":
        raise ValueError("Uploaded file root element must be <svg>.")

    to_remove: list[etree._Element] = []
    for elem in root.iter():
        if not isinstance(elem.tag, str):
            continue
        local_name = etree.QName(elem).localname.lower()
        if local_name in _DANGEROUS_SVG_TAGS:
            to_remove.append(elem)
            continue

        if local_name == "style" and elem.text and _DANGEROUS_STYLE_RE.search(elem.text):
            to_remove.append(elem)
            continue

        attrs_to_delete: list[str] = []
        for attr_name, attr_val in elem.attrib.items():
            attr_local = etree.QName(attr_name).localname.lower()
            if attr_local.startswith("on"):
                attrs_to_delete.append(attr_name)
            elif attr_local in {"href", "src"} and _DANGEROUS_URI_RE.search(attr_val):
                attrs_to_delete.append(attr_name)
            elif attr_local == "style" and _DANGEROUS_STYLE_RE.search(attr_val):
                attrs_to_delete.append(attr_name)

        for attr_name in attrs_to_delete:
            del elem.attrib[attr_name]

    for elem in to_remove:
        parent = elem.getparent()
        if parent is not None:
            parent.remove(elem)

    return etree.tostring(root, xml_declaration=True, encoding="utf-8")


@dataclass(slots=True)
class StoredObject:
    key: str
    sha256: str
    byte_size: int
    mime_type: str


class StorageBackend(ABC):
    """Abstract media storage backend."""

    @abstractmethod
    def put_bytes(self, data: bytes, ext: str, mime_type: str) -> StoredObject:
        """Store bytes content-addressed by SHA-256."""

    @abstractmethod
    def put_raw_key(self, key: str, data: bytes, mime_type: str) -> StoredObject:
        """Store bytes at an explicit validated relative key."""

    @abstractmethod
    def get_bytes(self, key: str) -> bytes:
        """Read bytes for a stored key."""

    @abstractmethod
    def get_path(self, key: str) -> Path:
        """Resolve local filesystem path if supported."""

    @abstractmethod
    def delete(self, key: str) -> None:
        """Delete object by key if it exists."""

    @abstractmethod
    def exists(self, key: str) -> bool:
        """Check whether key exists."""

    @abstractmethod
    def url(self, key: str) -> str:
        """Return HTTP path for serving the key."""


class LocalVolumeStorage(StorageBackend):
    """Local filesystem storage under MEDIA_ROOT with SHA-256 prefix layout."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _safe_resolve(self, key: str) -> Path:
        if not key or "\x00" in key or key.startswith("/") or "\\" in key:
            raise ValueError("Invalid storage key.")
        parts = Path(key).parts
        if any(p in ("", ".", "..") for p in parts):
            raise ValueError("Invalid path traversal in storage key.")
        target = (self.root / key).resolve()
        if not target.is_relative_to(self.root) or target == self.root:
            raise ValueError("Storage key escapes root directory.")
        return target

    def put_bytes(self, data: bytes, ext: str, mime_type: str) -> StoredObject:
        clean_ext = ext.lstrip(".").lower() or "bin"
        if not re.fullmatch(r"[a-z0-9]+", clean_ext):
            raise ValueError("Invalid file extension.")
        digest = hashlib.sha256(data).hexdigest()
        key = f"{digest[:2]}/{digest[2:4]}/{digest}.{clean_ext}"
        target = self._safe_resolve(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            target.write_bytes(data)
        return StoredObject(key=key, sha256=digest, byte_size=len(data), mime_type=mime_type)

    def put_raw_key(self, key: str, data: bytes, mime_type: str) -> StoredObject:
        target = self._safe_resolve(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        digest = hashlib.sha256(data).hexdigest()
        return StoredObject(key=key, sha256=digest, byte_size=len(data), mime_type=mime_type)

    def get_bytes(self, key: str) -> bytes:
        target = self._safe_resolve(key)
        if not target.is_file():
            raise FileNotFoundError(key)
        return target.read_bytes()

    def get_path(self, key: str) -> Path:
        return self._safe_resolve(key)

    def delete(self, key: str) -> None:
        target = self._safe_resolve(key)
        if target.is_file():
            target.unlink()

    def exists(self, key: str) -> bool:
        try:
            return self._safe_resolve(key).is_file()
        except ValueError:
            return False

    def url(self, key: str) -> str:
        self._safe_resolve(key)
        return f"/media/{key}"
