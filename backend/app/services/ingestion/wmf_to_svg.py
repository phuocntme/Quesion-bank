"""Lightweight pure-Python non-MathType WMF-to-SVG fallback converter."""

from __future__ import annotations

import html
import struct
from dataclasses import dataclass


def _colorref_to_hex(colorref: int) -> str:
    r = colorref & 0xFF
    g = (colorref >> 8) & 0xFF
    b = (colorref >> 16) & 0xFF
    return f"#{r:02x}{g:02x}{b:02x}"


@dataclass(slots=True)
class _Pen:
    style: int = 0
    width: int = 1
    color: str = "#000000"


@dataclass(slots=True)
class _Brush:
    style: int = 0  # 0=solid, 1=null/hollow
    color: str = "#ffffff"


def wmf_to_svg(data: bytes) -> bytes | None:
    """Convert basic GDI vector WMF drawings into a self-contained SVG image."""
    if len(data) < 22:
        return None

    pos = 0
    bbox: tuple[int, int, int, int] | None = None
    if data[:4] == b"\xd7\xcd\xc6\x9a":
        left, top, right, bottom = struct.unpack_from("<hhhh", data, 6)
        bbox = (left, top, right, bottom)
        pos = 22

    if pos + 18 > len(data):
        return None
    hdr_words = struct.unpack_from("<H", data, pos + 2)[0]
    pos += hdr_words * 2

    win_org_x, win_org_y = (bbox[0], bbox[1]) if bbox else (0, 0)
    win_ext_x = (bbox[2] - bbox[0]) if bbox and bbox[2] != bbox[0] else 800
    win_ext_y = (bbox[3] - bbox[1]) if bbox and bbox[3] != bbox[1] else 600

    gdi_objects: dict[int, object] = {}

    def alloc_obj(obj: object) -> None:
        idx = 0
        while idx in gdi_objects:
            idx += 1
        gdi_objects[idx] = obj

    cur_pen = _Pen()
    cur_brush = _Brush(style=1, color="none")
    cur_x, cur_y = 0, 0
    elements: list[str] = []

    def stroke_attrs() -> str:
        if cur_pen.style == 5:  # PS_NULL
            return 'stroke="none"'
        sw = max(1, cur_pen.width)
        dash = ' stroke-dasharray="6,4"' if cur_pen.style in (1, 2, 3, 4) else ""
        return f'stroke="{cur_pen.color}" stroke-width="{sw}"{dash}'

    def fill_attrs() -> str:
        if cur_brush.style == 1:
            return 'fill="none"'
        return f'fill="{cur_brush.color}"'

    while pos + 6 <= len(data):
        rec_words, rec_func = struct.unpack_from("<IH", data, pos)
        if rec_words < 3 or rec_func == 0:
            break
        rec_bytes = rec_words * 2
        if pos + rec_bytes > len(data):
            break
        params = data[pos + 6 : pos + rec_bytes]

        if rec_func == 0x020B and len(params) >= 4:  # SETWINDOWORG
            win_org_y, win_org_x = struct.unpack_from("<hh", params, 0)
        elif rec_func == 0x020C and len(params) >= 4:  # SETWINDOWEXT
            win_ext_y, win_ext_x = struct.unpack_from("<hh", params, 0)
        elif rec_func == 0x02FA and len(params) >= 10:  # CREATEPENINDIRECT
            p_style, p_w, _p_h = struct.unpack_from("<hhh", params, 0)
            p_col = struct.unpack_from("<I", params, 6)[0]
            alloc_obj(_Pen(style=p_style, width=max(1, abs(p_w)), color=_colorref_to_hex(p_col)))
        elif rec_func == 0x02FC and len(params) >= 8:  # CREATEBRUSHINDIRECT
            b_style = struct.unpack_from("<H", params, 0)[0]
            b_col = struct.unpack_from("<I", params, 2)[0]
            alloc_obj(_Brush(style=b_style, color=_colorref_to_hex(b_col)))
        elif rec_func == 0x012D and len(params) >= 2:  # SELECTOBJECT
            obj_idx = struct.unpack_from("<H", params, 0)[0]
            obj = gdi_objects.get(obj_idx)
            if isinstance(obj, _Pen):
                cur_pen = obj
            elif isinstance(obj, _Brush):
                cur_brush = obj
        elif rec_func == 0x01F0 and len(params) >= 2:  # DELETEOBJECT
            obj_idx = struct.unpack_from("<H", params, 0)[0]
            gdi_objects.pop(obj_idx, None)
        elif rec_func == 0x0214 and len(params) >= 4:  # MOVETO
            cur_y, cur_x = struct.unpack_from("<hh", params, 0)
        elif rec_func == 0x0213 and len(params) >= 4:  # LINETO
            ny, nx = struct.unpack_from("<hh", params, 0)
            elements.append(
                f'<line x1="{cur_x}" y1="{cur_y}" x2="{nx}" y2="{ny}" {stroke_attrs()} />'
            )
            cur_x, cur_y = nx, ny
        elif rec_func in (0x0325, 0x0324) and len(params) >= 2:  # POLYLINE / POLYGON
            cnt = struct.unpack_from("<H", params, 0)[0]
            if cnt >= 2 and len(params) >= 2 + cnt * 4:
                pts = []
                for idx in range(cnt):
                    px, py = struct.unpack_from("<hh", params, 2 + idx * 4)
                    pts.append(f"{px},{py}")
                pts_str = " ".join(pts)
                if rec_func == 0x0325:
                    elements.append(f'<polyline points="{pts_str}" fill="none" {stroke_attrs()} />')
                else:
                    elements.append(
                        f'<polygon points="{pts_str}" {fill_attrs()} {stroke_attrs()} />'
                    )
        elif rec_func == 0x041B and len(params) >= 8:  # RECTANGLE
            bot, right, top, left = struct.unpack_from("<hhhh", params, 0)
            rx, ry = min(left, right), min(top, bot)
            rw, rh = abs(right - left), abs(bot - top)
            elements.append(
                f'<rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" '
                f"{fill_attrs()} {stroke_attrs()} />"
            )
        elif rec_func == 0x0418 and len(params) >= 8:  # ELLIPSE
            bot, right, top, left = struct.unpack_from("<hhhh", params, 0)
            cx = (left + right) / 2.0
            cy = (top + bot) / 2.0
            rx = abs(right - left) / 2.0
            ry = abs(bot - top) / 2.0
            elements.append(
                f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" '
                f"{fill_attrs()} {stroke_attrs()} />"
            )
        elif rec_func == 0x0521 and len(params) >= 6:  # TEXTOUT
            slen = struct.unpack_from("<H", params, 0)[0]
            if len(params) >= 2 + slen + (slen % 2) + 4:
                txt = params[2 : 2 + slen].decode("latin-1", errors="replace").strip()
                off_xy = 2 + slen + (slen % 2)
                ty, tx = struct.unpack_from("<hh", params, off_xy)
                if txt:
                    esc_txt = html.escape(txt)
                    elements.append(
                        f'<text x="{tx}" y="{ty}" font-size="14" fill="#111827">{esc_txt}</text>'
                    )

        pos += rec_bytes

    if not elements:
        return None

    vw = abs(win_ext_x) or 800
    vh = abs(win_ext_y) or 600
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="{win_org_x} {win_org_y} {vw} {vh}" '
        f'width="{min(1200, max(120, vw))}" height="{min(1200, max(60, vh))}">\n'
        + "\n".join(elements)
        + "\n</svg>\n"
    )
    return svg.encode("utf-8")
