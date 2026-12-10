"""Order-preserving XML DOCX reader extracting text, OMML math, tables, images, and style hints."""

from __future__ import annotations

import hashlib
import io
import re
import zipfile
from dataclasses import dataclass, field

from lxml import etree
from PIL import Image

from app.core.storage import sanitize_svg
from app.services.ingestion.mtef_to_latex import (
    extract_mtef_from_emf,
    extract_mtef_from_ole,
    extract_mtef_from_wmf,
    mtef_to_latex,
)
from app.services.ingestion.omml_to_latex import M, W, omml_element_to_latex
from app.services.ingestion.wmf_to_svg import wmf_to_svg

R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
R_ATTR_ID = f"{{{R_NS}}}id"
R_ATTR_EMBED = f"{{{R_NS}}}embed"

_MIME_BY_EXT: dict[str, str] = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "gif": "image/gif",
    "webp": "image/webp",
    "bmp": "image/bmp",
    "svg": "image/svg+xml",
    "emf": "image/x-emf",
    "wmf": "image/x-wmf",
}


@dataclass(slots=True)
class ExtractedImage:
    sha256: str
    ext: str
    mime_type: str
    data: bytes
    byte_size: int
    width_px: int | None = None
    height_px: int | None = None


@dataclass(slots=True)
class RunSegment:
    kind: str  # "text" | "math" | "image" | "tab" | "ole"
    text: str = ""
    latex: str = ""
    is_display_math: bool = False
    image_sha256: str | None = None
    color: str | None = None
    shading: str | None = None
    highlight: str | None = None
    underline: str | None = None
    bold: bool = False
    italic: bool = False
    is_highlighted: bool = False
    unsupported_tags: list[str] = field(default_factory=list)


@dataclass(slots=True)
class ParagraphNode:
    segments: list[RunSegment] = field(default_factory=list)
    text: str = ""
    plain_text: str = ""
    image_sha256s: list[str] = field(default_factory=list)
    has_ole_object: bool = False
    unsupported_omml_tags: list[str] = field(default_factory=list)
    highlighted_texts: list[str] = field(default_factory=list)
    align: str = "left"
    page_break_before: bool = False


@dataclass(slots=True)
class TableCellNode:
    paragraphs: list[ParagraphNode] = field(default_factory=list)
    text: str = ""
    plain_text: str = ""
    image_sha256s: list[str] = field(default_factory=list)


@dataclass(slots=True)
class TableNode:
    rows: list[list[TableCellNode]] = field(default_factory=list)
    plain_text: str = ""


@dataclass(slots=True)
class DocxDocument:
    nodes: list[ParagraphNode | TableNode] = field(default_factory=list)
    images: dict[str, ExtractedImage] = field(default_factory=dict)
    has_embeddings: bool = False
    drawing_count: int = 0
    omath_count: int = 0


def _local_name(tag: object) -> str:
    if not isinstance(tag, str):
        return ""
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def _is_highlight_style(
    color: str | None,
    shading: str | None,
    highlight: str | None,
    underline: str | None,
) -> bool:
    if highlight and highlight.lower() not in ("none", ""):
        return True
    if shading and shading.lower() not in ("auto", "ffffff", "d9d9d9", "f2f2f2", ""):
        # e.g. C8102E (Iris Math red badge) or colored fill
        return True
    if color and color.upper() in ("C8102E", "FF0000", "E53935", "D32F2F", "DC2626"):
        return True
    if underline and underline.lower() not in ("none", ""):
        return True
    return False


def _image_dimensions(data: bytes) -> tuple[int | None, int | None]:
    try:
        with Image.open(io.BytesIO(data)) as img:
            return img.size
    except Exception:
        return None, None


def _load_relationships(zf: zipfile.ZipFile) -> dict[str, str]:
    rels: dict[str, str] = {}
    rels_path = "word/_rels/document.xml.rels"
    if rels_path not in zf.namelist():
        return rels
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    rels_root = etree.fromstring(zf.read(rels_path), parser=parser)
    for rel in rels_root:
        if _local_name(rel.tag) == "Relationship":
            rid = rel.get("Id")
            target = rel.get("Target")
            if rid and target:
                if target.startswith("/"):
                    normalized = target.lstrip("/")
                elif target.startswith("word/"):
                    normalized = target
                else:
                    normalized = f"word/{target.lstrip('./')}"
                rels[rid] = normalized
    return rels


_PUA_RE = re.compile(r"[\uf000-\uf8ff]")


def _to_roman(num: int, *, upper: bool) -> str:
    if num <= 0:
        return str(num)
    pairs = [
        (1000, "M"),
        (900, "CM"),
        (500, "D"),
        (400, "CD"),
        (100, "C"),
        (90, "XC"),
        (50, "L"),
        (40, "XL"),
        (10, "X"),
        (9, "IX"),
        (5, "V"),
        (4, "IV"),
        (1, "I"),
    ]
    out: list[str] = []
    rem = num
    for val, sym in pairs:
        while rem >= val:
            out.append(sym)
            rem -= val
    res = "".join(out)
    return res if upper else res.lower()


def _to_alpha(num: int, *, upper: bool) -> str:
    if num <= 0:
        return str(num)
    chars: list[str] = []
    n = num
    base = ord("A") if upper else ord("a")
    while n > 0:
        n -= 1
        chars.append(chr(base + (n % 26)))
        n //= 26
    return "".join(reversed(chars))


def _format_num(value: int, fmt: str) -> str:
    if fmt == "upperLetter":
        return _to_alpha(value, upper=True)
    if fmt == "lowerLetter":
        return _to_alpha(value, upper=False)
    if fmt == "upperRoman":
        return _to_roman(value, upper=True)
    if fmt == "lowerRoman":
        return _to_roman(value, upper=False)
    return str(value)


@dataclass(slots=True)
class _LevelSpec:
    start: int = 1
    num_fmt: str = "decimal"
    lvl_text: str = ""
    lvl_restart: int | None = None


class _NumberingResolver:
    """Resolve Word auto-numbering prefixes from word/numbering.xml + word/styles.xml."""

    def __init__(self, zf: zipfile.ZipFile) -> None:
        self.style_numpr: dict[str, tuple[str | None, int | None]] = {}
        self.abstract_levels: dict[str, dict[int, _LevelSpec]] = {}
        self.num_to_abstract: dict[str, str] = {}
        self.num_overrides: dict[str, dict[int, tuple[int | None, _LevelSpec | None]]] = {}
        self.counters: dict[tuple[str, int], int] = {}

        parser = etree.XMLParser(resolve_entities=False, no_network=True)
        names = set(zf.namelist())
        if "word/styles.xml" in names:
            self._load_styles(etree.fromstring(zf.read("word/styles.xml"), parser=parser))
        if "word/numbering.xml" in names:
            self._load_numbering(etree.fromstring(zf.read("word/numbering.xml"), parser=parser))

    @staticmethod
    def _parse_num_pr(ppr: etree._Element | None) -> tuple[str | None, int | None]:
        if ppr is None:
            return None, None
        num_pr = ppr.find(f"{W}numPr")
        if num_pr is None:
            return None, None
        nid_el = num_pr.find(f"{W}numId")
        ilvl_el = num_pr.find(f"{W}ilvl")
        nid = nid_el.get(f"{W}val") if nid_el is not None else None
        ilvl_raw = ilvl_el.get(f"{W}val") if ilvl_el is not None else None
        ilvl = int(ilvl_raw) if ilvl_raw is not None and ilvl_raw.isdigit() else None
        return nid, ilvl

    def _load_styles(self, root: etree._Element) -> None:
        raw_styles: dict[str, tuple[str | None, str | None, int | None]] = {}
        for st in root.findall(f"{W}style"):
            if st.get(f"{W}type") != "paragraph":
                continue
            sid = st.get(f"{W}styleId")
            if not sid:
                continue
            based_el = st.find(f"{W}basedOn")
            based_on = based_el.get(f"{W}val") if based_el is not None else None
            nid, ilvl = self._parse_num_pr(st.find(f"{W}pPr"))
            raw_styles[sid] = (based_on, nid, ilvl)

        def resolve(sid: str, seen: set[str]) -> tuple[str | None, int | None]:
            if sid in self.style_numpr:
                return self.style_numpr[sid]
            if sid in seen or sid not in raw_styles:
                return None, None
            seen.add(sid)
            based_on, nid, ilvl = raw_styles[sid]
            if nid is not None and ilvl is not None:
                res = (nid, ilvl)
            elif based_on:
                p_nid, p_ilvl = resolve(based_on, seen)
                res = (
                    nid if nid is not None else p_nid,
                    ilvl if ilvl is not None else p_ilvl,
                )
            else:
                res = (nid, ilvl)
            self.style_numpr[sid] = res
            return res

        for sid in raw_styles:
            resolve(sid, set())

    @staticmethod
    def _parse_lvl(lvl_el: etree._Element) -> _LevelSpec:
        start_el = lvl_el.find(f"{W}start")
        fmt_el = lvl_el.find(f"{W}numFmt")
        txt_el = lvl_el.find(f"{W}lvlText")
        rst_el = lvl_el.find(f"{W}lvlRestart")
        start = 1
        if start_el is not None:
            sval = start_el.get(f"{W}val", "1")
            if sval.lstrip("-").isdigit():
                start = int(sval)
        num_fmt = fmt_el.get(f"{W}val", "decimal") if fmt_el is not None else "decimal"
        lvl_text = txt_el.get(f"{W}val", "") if txt_el is not None else ""
        lvl_restart: int | None = None
        if rst_el is not None:
            rval = rst_el.get(f"{W}val", "")
            if rval.isdigit():
                lvl_restart = int(rval)
        return _LevelSpec(
            start=start,
            num_fmt=num_fmt,
            lvl_text=lvl_text,
            lvl_restart=lvl_restart,
        )

    def _load_numbering(self, root: etree._Element) -> None:
        for ab in root.findall(f"{W}abstractNum"):
            aid = ab.get(f"{W}abstractNumId")
            if not aid:
                continue
            lvls: dict[int, _LevelSpec] = {}
            for lvl_el in ab.findall(f"{W}lvl"):
                ilvl_raw = lvl_el.get(f"{W}ilvl", "0")
                if ilvl_raw.isdigit():
                    lvls[int(ilvl_raw)] = self._parse_lvl(lvl_el)
            self.abstract_levels[aid] = lvls

        for num_el in root.findall(f"{W}num"):
            nid = num_el.get(f"{W}numId")
            if not nid:
                continue
            aid_el = num_el.find(f"{W}abstractNumId")
            if aid_el is not None:
                aid = aid_el.get(f"{W}val")
                if aid:
                    self.num_to_abstract[nid] = aid
            ovr_map: dict[int, tuple[int | None, _LevelSpec | None]] = {}
            for ovr in num_el.findall(f"{W}lvlOverride"):
                ilvl_raw = ovr.get(f"{W}ilvl", "0")
                if not ilvl_raw.isdigit():
                    continue
                ilvl = int(ilvl_raw)
                st_ovr = ovr.find(f"{W}startOverride")
                start_val = (
                    int(st_ovr.get(f"{W}val", "1"))
                    if st_ovr is not None and st_ovr.get(f"{W}val", "").lstrip("-").isdigit()
                    else None
                )
                inline_lvl_el = ovr.find(f"{W}lvl")
                inline_spec = self._parse_lvl(inline_lvl_el) if inline_lvl_el is not None else None
                ovr_map[ilvl] = (start_val, inline_spec)
            if ovr_map:
                self.num_overrides[nid] = ovr_map

    def _get_level_spec(self, num_id: str, ilvl: int) -> tuple[_LevelSpec, int] | None:
        aid = self.num_to_abstract.get(num_id)
        if not aid:
            return None
        spec = self.abstract_levels.get(aid, {}).get(ilvl)
        ovr_start: int | None = None
        ovr_tuple = self.num_overrides.get(num_id, {}).get(ilvl)
        if ovr_tuple is not None:
            ovr_start, ovr_spec = ovr_tuple
            if ovr_spec is not None:
                spec = ovr_spec
        if spec is None:
            return None
        effective_start = ovr_start if ovr_start is not None else spec.start
        return spec, effective_start

    def resolve_paragraph_prefix(self, p_elem: etree._Element) -> str:
        ppr = p_elem.find(f"{W}pPr")
        num_id, ilvl = self._parse_num_pr(ppr)
        if num_id is None and ppr is not None:
            pstyle_el = ppr.find(f"{W}pStyle")
            if pstyle_el is not None:
                sval = pstyle_el.get(f"{W}val")
                if sval and sval in self.style_numpr:
                    s_nid, s_ilvl = self.style_numpr[sval]
                    num_id = s_nid
                    if ilvl is None:
                        ilvl = s_ilvl
        elif num_id is not None and ilvl is None and ppr is not None:
            pstyle_el = ppr.find(f"{W}pStyle")
            if pstyle_el is not None:
                sval = pstyle_el.get(f"{W}val")
                if sval and sval in self.style_numpr:
                    ilvl = self.style_numpr[sval][1]

        if not num_id or num_id == "0":
            return ""
        resolved_ilvl = ilvl if ilvl is not None else 0

        lvl_info = self._get_level_spec(num_id, resolved_ilvl)
        if lvl_info is None:
            return ""
        spec, start_val = lvl_info
        if spec.num_fmt == "none":
            return ""
        if spec.num_fmt == "bullet":
            clean_bullet = " ".join(_PUA_RE.sub("", spec.lvl_text).split())
            return clean_bullet if any(ch.isalnum() for ch in clean_bullet) else ""

        key = (num_id, resolved_ilvl)
        if key not in self.counters:
            self.counters[key] = start_val
        else:
            self.counters[key] += 1

        # Reset deeper levels under the same numId unless lvlRestart == 0
        for j in range(resolved_ilvl + 1, 9):
            sub_info = self._get_level_spec(num_id, j)
            if sub_info is not None and sub_info[0].lvl_restart == 0:
                continue
            self.counters.pop((num_id, j), None)

        def _sub_placeholder(match: re.Match[str]) -> str:
            lvl_idx = int(match.group(1)) - 1
            info = self._get_level_spec(num_id, lvl_idx)
            if info is None:
                return match.group(0)
            l_spec, l_start = info
            val = self.counters.get((num_id, lvl_idx), l_start)
            return _format_num(val, l_spec.num_fmt)

        raw_txt = re.sub(r"%([1-9])", _sub_placeholder, spec.lvl_text)
        clean_txt = " ".join(_PUA_RE.sub("", raw_txt).split())
        return clean_txt


def _extract_images_and_oles_from_zip(
    zf: zipfile.ZipFile,
    rels: dict[str, str],
) -> tuple[dict[str, str], dict[str, ExtractedImage], dict[str, bytes]]:
    rid_to_sha: dict[str, str] = {}
    images_by_sha: dict[str, ExtractedImage] = {}
    ole_by_rid: dict[str, bytes] = {}
    names = set(zf.namelist())

    for rid, target in rels.items():
        if target not in names:
            continue
        if target.startswith("word/embeddings/"):
            ole_bytes = zf.read(target)
            if ole_bytes:
                ole_by_rid[rid] = ole_bytes
            continue
        if not target.startswith("word/media/"):
            continue
        raw = zf.read(target)
        if not raw:
            continue
        sha = hashlib.sha256(raw).hexdigest()
        ext = target.rsplit(".", 1)[-1].lower() if "." in target else "png"
        mime = _MIME_BY_EXT.get(ext, "application/octet-stream")
        if sha not in images_by_sha:
            w_px, h_px = _image_dimensions(raw)
            images_by_sha[sha] = ExtractedImage(
                sha256=sha,
                ext=ext,
                mime_type=mime,
                data=raw,
                byte_size=len(raw),
                width_px=w_px,
                height_px=h_px,
            )
        rid_to_sha[rid] = sha
    return rid_to_sha, images_by_sha, ole_by_rid


def _detect_mathtype_latex(
    preview_img: ExtractedImage | None,
    ole_bytes: bytes | None,
) -> tuple[bool, str | None]:
    """Return (is_mathtype, latex) from WMF/EMF AppsMFCC or OLE2 Equation Native."""
    mtef: bytes | None = None
    if preview_img is not None:
        if preview_img.ext == "wmf":
            mtef = extract_mtef_from_wmf(preview_img.data)
        elif preview_img.ext == "emf":
            mtef = extract_mtef_from_emf(preview_img.data)
    if mtef is None and ole_bytes is not None:
        mtef = extract_mtef_from_ole(ole_bytes)
    if mtef is None:
        return False, None
    return True, mtef_to_latex(mtef)


def _rewrite_sha_in_nodes(
    nodes: list[ParagraphNode | TableNode],
    sha_remap: dict[str, str],
) -> None:
    if not sha_remap:
        return

    def _remap_para(p: ParagraphNode) -> None:
        for seg in p.segments:
            if seg.image_sha256 and seg.image_sha256 in sha_remap:
                seg.image_sha256 = sha_remap[seg.image_sha256]
        p.image_sha256s = [sha_remap.get(s, s) for s in p.image_sha256s]

    for node in nodes:
        if isinstance(node, ParagraphNode):
            _remap_para(node)
        elif isinstance(node, TableNode):
            for row in node.rows:
                for cell in row:
                    for p in cell.paragraphs:
                        _remap_para(p)
                    cell.image_sha256s = [sha_remap.get(s, s) for s in cell.image_sha256s]


class _DocxXmlWalker:
    def __init__(
        self,
        rid_to_sha: dict[str, str],
        images_by_sha: dict[str, ExtractedImage],
        ole_by_rid: dict[str, bytes],
        numbering: _NumberingResolver | None = None,
    ) -> None:
        self.rid_to_sha = rid_to_sha
        self.images_by_sha = images_by_sha
        self.ole_by_rid = ole_by_rid
        self.numbering = numbering
        self.converted_math_shas: set[str] = set()
        self.kept_image_shas: set[str] = set()
        self.has_unconverted_ole = False
        self.drawing_count = 0
        self.omath_count = 0

    def parse_paragraph(self, p_elem: etree._Element) -> ParagraphNode:
        ppr = p_elem.find(f"{W}pPr")
        align = "left"
        page_break_before = False
        if ppr is not None:
            jc_el = ppr.find(f"{W}jc")
            if jc_el is not None:
                jc_val = (jc_el.get(f"{W}val") or "").lower()
                if jc_val == "center":
                    align = "center"
                elif jc_val == "right":
                    align = "right"
                elif jc_val == "both":
                    align = "justify"
            pb_el = ppr.find(f"{W}pageBreakBefore")
            if pb_el is not None and pb_el.get(f"{W}val") not in ("0", "false"):
                page_break_before = True
        if not page_break_before:
            if p_elem.find(f".//{W}lastRenderedPageBreak") is not None:
                page_break_before = True
            else:
                for br_el in p_elem.iter(f"{W}br"):
                    if br_el.get(f"{W}type") == "page":
                        page_break_before = True
                        break

        segments: list[RunSegment] = []
        self._walk_paragraph_children(p_elem, segments)
        prefix = self.numbering.resolve_paragraph_prefix(p_elem) if self.numbering else ""
        if prefix:
            first_txt = next(
                (s.text.lstrip() for s in segments if s.kind == "text" and s.text.strip()), ""
            )
            if not first_txt.startswith(prefix):
                segments.insert(0, RunSegment(kind="text", text=f"{prefix} "))

        text_parts: list[str] = []
        plain_parts: list[str] = []
        image_shas: list[str] = []
        has_ole = False
        unsupported_tags: list[str] = []
        highlighted_texts: list[str] = []

        # Determine if paragraph is standalone display math (only one math block, no other text)
        non_empty_segs = [s for s in segments if s.kind != "text" or s.text.strip() != ""]
        solo_display_math = (
            len(non_empty_segs) == 1
            and non_empty_segs[0].kind == "math"
            and non_empty_segs[0].is_display_math
        )

        for seg in segments:
            if seg.kind == "text":
                text_parts.append(seg.text)
                plain_parts.append(seg.text)
                if seg.is_highlighted and seg.text.strip():
                    highlighted_texts.append(seg.text.strip())
            elif seg.kind == "tab":
                text_parts.append("\t")
                plain_parts.append("\t")
            elif seg.kind == "math":
                for tag in seg.unsupported_tags:
                    if tag not in unsupported_tags:
                        unsupported_tags.append(tag)
                if seg.latex:
                    delim = "$$" if solo_display_math else "$"
                    if (
                        text_parts
                        and text_parts[-1].endswith("$")
                        and not text_parts[-1].endswith("\\$")
                    ):
                        text_parts.append(" ")
                    text_parts.append(f"{delim}{seg.latex}{delim}")
                    plain_parts.append(seg.latex)
                    if seg.is_highlighted:
                        highlighted_texts.append(seg.latex)
            elif seg.kind == "image":
                if seg.image_sha256:
                    image_shas.append(seg.image_sha256)
            elif seg.kind == "ole":
                has_ole = True
                if seg.image_sha256:
                    image_shas.append(seg.image_sha256)

        rendered = "".join(text_parts)
        plain = "".join(plain_parts)
        return ParagraphNode(
            segments=segments,
            text=rendered,
            plain_text=plain,
            image_sha256s=image_shas,
            has_ole_object=has_ole,
            unsupported_omml_tags=unsupported_tags,
            highlighted_texts=highlighted_texts,
            align=align,
            page_break_before=page_break_before,
        )

    def _walk_paragraph_children(
        self,
        container: etree._Element,
        segments: list[RunSegment],
    ) -> None:
        for child in container:
            if not isinstance(child.tag, str):
                continue
            cname = _local_name(child.tag)
            if child.tag == f"{W}r":
                self._parse_w_run(child, segments)
            elif child.tag == f"{M}oMath":
                self.omath_count += 1
                latex, unsupported = omml_element_to_latex(child)
                segments.append(
                    RunSegment(
                        kind="math",
                        latex=latex,
                        is_display_math=False,
                        unsupported_tags=unsupported,
                    )
                )
            elif child.tag == f"{M}oMathPara":
                inner_omaths = child.findall(f"{M}oMath")
                for om in inner_omaths:
                    self.omath_count += 1
                    latex, unsupported = omml_element_to_latex(om)
                    segments.append(
                        RunSegment(
                            kind="math",
                            latex=latex,
                            is_display_math=True,
                            unsupported_tags=unsupported,
                        )
                    )
            elif cname in ("hyperlink", "smartTag", "ins", "sdt", "sdtContent"):
                self._walk_paragraph_children(child, segments)

    def _parse_w_run(self, r_elem: etree._Element, segments: list[RunSegment]) -> None:
        rpr = r_elem.find(f"{W}rPr")
        color: str | None = None
        shading: str | None = None
        highlight: str | None = None
        underline: str | None = None
        bold = False
        italic = False

        if rpr is not None:
            col_el = rpr.find(f"{W}color")
            if col_el is not None:
                color = col_el.get(f"{W}val")
            shd_el = rpr.find(f"{W}shd")
            if shd_el is not None:
                shading = shd_el.get(f"{W}fill")
            hl_el = rpr.find(f"{W}highlight")
            if hl_el is not None:
                highlight = hl_el.get(f"{W}val")
            u_el = rpr.find(f"{W}u")
            if u_el is not None:
                underline = u_el.get(f"{W}val")
            b_el = rpr.find(f"{W}b")
            if b_el is not None and b_el.get(f"{W}val") not in ("0", "false"):
                bold = True
            i_el = rpr.find(f"{W}i")
            if i_el is not None and i_el.get(f"{W}val") not in ("0", "false"):
                italic = True

        highlighted = _is_highlight_style(color, shading, highlight, underline)

        for node in r_elem:
            if not isinstance(node.tag, str):
                continue
            lname = _local_name(node.tag)
            if node.tag == f"{W}t" and node.text:
                segments.append(
                    RunSegment(
                        kind="text",
                        text=node.text,
                        color=color,
                        shading=shading,
                        highlight=highlight,
                        underline=underline,
                        bold=bold,
                        italic=italic,
                        is_highlighted=highlighted,
                    )
                )
            elif node.tag == f"{W}tab":
                segments.append(RunSegment(kind="tab", text="\t"))
            elif node.tag == f"{W}br":
                if node.get(f"{W}type") == "page":
                    continue
                segments.append(RunSegment(kind="text", text="\n"))
            elif node.tag == f"{W}drawing":
                self._walk_drawing_or_pict(
                    node, segments, highlighted=highlighted, count_drawing=True
                )
            elif node.tag == f"{W}object":
                # OLE / MathType object: decode MTEF v5 to LaTeX cleanly when available
                preview_sha: str | None = None
                ole_rid: str | None = None
                for sub_el in node.iter():
                    sub_name = _local_name(sub_el.tag)
                    if sub_name == "imagedata" and preview_sha is None:
                        rid = sub_el.get(R_ATTR_ID)
                        if rid and rid in self.rid_to_sha:
                            preview_sha = self.rid_to_sha[rid]
                    elif sub_name == "OLEObject" and ole_rid is None:
                        ole_rid = sub_el.get(R_ATTR_ID)

                preview_img = self.images_by_sha.get(preview_sha) if preview_sha else None
                ole_bytes = self.ole_by_rid.get(ole_rid) if ole_rid else None
                is_mt, mt_latex = _detect_mathtype_latex(preview_img, ole_bytes)
                if is_mt:
                    if preview_sha:
                        self.converted_math_shas.add(preview_sha)
                    if mt_latex:
                        self.omath_count += 1
                        segments.append(
                            RunSegment(
                                kind="math",
                                latex=mt_latex,
                                is_display_math=False,
                                is_highlighted=highlighted,
                            )
                        )
                else:
                    self.has_unconverted_ole = True
                    if preview_sha:
                        self.kept_image_shas.add(preview_sha)
                    segments.append(RunSegment(kind="ole", image_sha256=preview_sha))
            elif node.tag == f"{W}pict":
                self._walk_drawing_or_pict(
                    node, segments, highlighted=highlighted, count_drawing=False
                )
            elif lname == "AlternateContent":
                # Prefer mc:Choice; only use mc:Fallback if Choice produced nothing
                choice_el = None
                fallback_el = None
                for sub in node:
                    if not isinstance(sub.tag, str):
                        continue
                    sname = _local_name(sub.tag)
                    if sname == "Choice" and choice_el is None:
                        choice_el = sub
                    elif sname == "Fallback" and fallback_el is None:
                        fallback_el = sub
                before = len(segments)
                if choice_el is not None:
                    self._walk_drawing_or_pict(
                        choice_el, segments, highlighted=highlighted, count_drawing=True
                    )
                if len(segments) == before and fallback_el is not None:
                    self._walk_drawing_or_pict(
                        fallback_el, segments, highlighted=highlighted, count_drawing=True
                    )

    def _walk_drawing_or_pict(
        self,
        container: etree._Element,
        segments: list[RunSegment],
        *,
        highlighted: bool,
        count_drawing: bool,
    ) -> None:
        has_txbx = False
        for txbx in container.iter(f"{W}txbxContent"):
            has_txbx = True
            inner_ps = txbx.findall(f"{W}p")
            for idx_p, inner_p in enumerate(inner_ps):
                if idx_p > 0:
                    segments.append(RunSegment(kind="text", text="\n"))
                self._walk_paragraph_children(inner_p, segments)
        if has_txbx:
            return

        if count_drawing:
            self.drawing_count += 1

        seen_rids: set[str] = set()
        for el in container.iter():
            if not isinstance(el.tag, str):
                continue
            rid: str | None = None
            if el.tag == f"{{{A_NS}}}blip":
                rid = el.get(R_ATTR_EMBED)
            elif _local_name(el.tag) == "imagedata":
                rid = el.get(R_ATTR_ID)
            if not rid or rid in seen_rids or rid not in self.rid_to_sha:
                continue
            seen_rids.add(rid)
            sha = self.rid_to_sha[rid]
            img_obj = self.images_by_sha.get(sha)
            is_mt, mt_latex = (
                _detect_mathtype_latex(img_obj, None)
                if img_obj and img_obj.ext in ("wmf", "emf")
                else (False, None)
            )
            if is_mt:
                self.converted_math_shas.add(sha)
                if mt_latex:
                    self.omath_count += 1
                    segments.append(
                        RunSegment(
                            kind="math",
                            latex=mt_latex,
                            is_display_math=False,
                            is_highlighted=highlighted,
                        )
                    )
            else:
                self.kept_image_shas.add(sha)
                segments.append(RunSegment(kind="image", image_sha256=sha))

    def parse_table(self, tbl_elem: etree._Element) -> TableNode:
        rows: list[list[TableCellNode]] = []
        plain_row_strs: list[str] = []
        for tr in tbl_elem.findall(f"{W}tr"):
            row_cells: list[TableCellNode] = []
            cell_plains: list[str] = []
            for tc in tr.findall(f"{W}tc"):
                cell_paras: list[ParagraphNode] = []
                cell_shas: list[str] = []
                for p in tc.findall(f"{W}p"):
                    p_node = self.parse_paragraph(p)
                    cell_paras.append(p_node)
                    cell_shas.extend(p_node.image_sha256s)
                cell_text = "\n".join(p.text.strip() for p in cell_paras if p.text.strip())
                cell_plain = "\n".join(
                    p.plain_text.strip() for p in cell_paras if p.plain_text.strip()
                )
                row_cells.append(
                    TableCellNode(
                        paragraphs=cell_paras,
                        text=cell_text,
                        plain_text=cell_plain,
                        image_sha256s=cell_shas,
                    )
                )
                cell_plains.append(cell_plain)
            rows.append(row_cells)
            plain_row_strs.append("\t".join(cell_plains))
        return TableNode(rows=rows, plain_text="\n".join(plain_row_strs))


def read_docx_bytes(docx_bytes: bytes) -> DocxDocument:
    """Parse DOCX bytes in exact XML node order into paragraphs, tables, and deduplicated images."""
    with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
        rels = _load_relationships(zf)
        rid_to_sha, images_by_sha, ole_by_rid = _extract_images_and_oles_from_zip(zf, rels)
        has_embeddings = any(name.startswith("word/embeddings/") for name in zf.namelist())

        parser = etree.XMLParser(resolve_entities=False, no_network=True)
        doc_root = etree.fromstring(zf.read("word/document.xml"), parser=parser)
        body = doc_root.find(f"{W}body")
        if body is None:
            return DocxDocument(images=images_by_sha, has_embeddings=has_embeddings)

        numbering = _NumberingResolver(zf)
        walker = _DocxXmlWalker(rid_to_sha, images_by_sha, ole_by_rid, numbering=numbering)
        nodes: list[ParagraphNode | TableNode] = []
        for child in body:
            if child.tag == f"{W}p":
                nodes.append(walker.parse_paragraph(child))
            elif child.tag == f"{W}tbl":
                nodes.append(walker.parse_table(child))
            elif _local_name(child.tag) == "sdt":
                sdt_content = child.find(f"{W}sdtContent")
                if sdt_content is not None:
                    for sub in sdt_content:
                        if sub.tag == f"{W}p":
                            nodes.append(walker.parse_paragraph(sub))
                        elif sub.tag == f"{W}tbl":
                            nodes.append(walker.parse_table(sub))

        # Prune converted MathType WMF/EMF previews so they don't clutter media storage
        for msha in walker.converted_math_shas - walker.kept_image_shas:
            images_by_sha.pop(msha, None)

        # Convert remaining non-MathType WMF drawings to web-safe sanitized SVG
        sha_remap: dict[str, str] = {}
        for old_sha, img_obj in list(images_by_sha.items()):
            if img_obj.ext != "wmf":
                continue
            svg_raw = wmf_to_svg(img_obj.data)
            if not svg_raw:
                continue
            try:
                clean_svg = sanitize_svg(svg_raw)
            except ValueError:
                continue
            new_sha = hashlib.sha256(clean_svg).hexdigest()
            sha_remap[old_sha] = new_sha
            images_by_sha.pop(old_sha, None)
            images_by_sha[new_sha] = ExtractedImage(
                sha256=new_sha,
                ext="svg",
                mime_type="image/svg+xml",
                data=clean_svg,
                byte_size=len(clean_svg),
                width_px=img_obj.width_px,
                height_px=img_obj.height_px,
            )

        if sha_remap:
            _rewrite_sha_in_nodes(nodes, sha_remap)

        return DocxDocument(
            nodes=nodes,
            images=images_by_sha,
            has_embeddings=has_embeddings
            and (walker.has_unconverted_ole or not walker.converted_math_shas),
            drawing_count=walker.drawing_count,
            omath_count=walker.omath_count,
        )
