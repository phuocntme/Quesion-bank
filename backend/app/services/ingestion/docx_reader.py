"""Order-preserving XML DOCX reader extracting text, OMML math, tables, images, and style hints."""

from __future__ import annotations

import hashlib
import io
import zipfile
from dataclasses import dataclass, field

from lxml import etree
from PIL import Image

from app.services.ingestion.omml_to_latex import M, W, omml_element_to_latex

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


def _extract_images_from_zip(
    zf: zipfile.ZipFile,
    rels: dict[str, str],
) -> tuple[dict[str, str], dict[str, ExtractedImage]]:
    rid_to_sha: dict[str, str] = {}
    images_by_sha: dict[str, ExtractedImage] = {}
    names = set(zf.namelist())

    for rid, target in rels.items():
        if not target.startswith("word/media/") or target not in names:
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
    return rid_to_sha, images_by_sha


class _DocxXmlWalker:
    def __init__(self, rid_to_sha: dict[str, str]) -> None:
        self.rid_to_sha = rid_to_sha
        self.drawing_count = 0
        self.omath_count = 0

    def parse_paragraph(self, p_elem: etree._Element) -> ParagraphNode:
        segments: list[RunSegment] = []
        self._walk_paragraph_children(p_elem, segments)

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
                        is_highlighted=highlighted,
                    )
                )
            elif node.tag == f"{W}tab":
                segments.append(RunSegment(kind="tab", text="\t"))
            elif node.tag == f"{W}br":
                segments.append(RunSegment(kind="text", text="\n"))
            elif node.tag == f"{W}drawing":
                self.drawing_count += 1
                for blip in node.iter(f"{{{A_NS}}}blip"):
                    rid = blip.get(R_ATTR_EMBED)
                    if rid and rid in self.rid_to_sha:
                        segments.append(RunSegment(kind="image", image_sha256=self.rid_to_sha[rid]))
            elif node.tag == f"{W}object":
                # Legacy OLE / MathType object; preserve preview imagedata if present
                preview_sha: str | None = None
                for imdata in node.iter():
                    if _local_name(imdata.tag) == "imagedata":
                        rid = imdata.get(R_ATTR_ID)
                        if rid and rid in self.rid_to_sha:
                            preview_sha = self.rid_to_sha[rid]
                            break
                segments.append(RunSegment(kind="ole", image_sha256=preview_sha))
            elif node.tag == f"{W}pict":
                for imdata in node.iter():
                    if _local_name(imdata.tag) == "imagedata":
                        rid = imdata.get(R_ATTR_ID)
                        if rid and rid in self.rid_to_sha:
                            segments.append(
                                RunSegment(kind="image", image_sha256=self.rid_to_sha[rid])
                            )
            elif lname == "AlternateContent":
                # Fallback drawing inside mc:AlternateContent
                for blip in node.iter(f"{{{A_NS}}}blip"):
                    rid = blip.get(R_ATTR_EMBED)
                    if rid and rid in self.rid_to_sha:
                        self.drawing_count += 1
                        segments.append(RunSegment(kind="image", image_sha256=self.rid_to_sha[rid]))
                        break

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
        rid_to_sha, images_by_sha = _extract_images_from_zip(zf, rels)
        has_embeddings = any(name.startswith("word/embeddings/") for name in zf.namelist())

        parser = etree.XMLParser(resolve_entities=False, no_network=True)
        doc_root = etree.fromstring(zf.read("word/document.xml"), parser=parser)
        body = doc_root.find(f"{W}body")
        if body is None:
            return DocxDocument(images=images_by_sha, has_embeddings=has_embeddings)

        walker = _DocxXmlWalker(rid_to_sha)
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

        return DocxDocument(
            nodes=nodes,
            images=images_by_sha,
            has_embeddings=has_embeddings,
            drawing_count=walker.drawing_count,
            omath_count=walker.omath_count,
        )
