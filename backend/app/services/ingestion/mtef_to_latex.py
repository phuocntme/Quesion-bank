"""Pure-Python MathType MTEF v5/v3 binary AST decoder and LaTeX renderer.

Extracts MathType equations directly from:
1. WMF previews containing ``AppsMFCC`` ``META_ESCAPE`` / ``MFCOMMENT`` records.
2. EMF previews containing ``AppsMFCC`` ``EMR_GDICOMMENT`` records.
3. Embedded OLE2 Compound Binary (CFBF) ``Equation Native`` streams (``word/embeddings/*.bin``).
"""

from __future__ import annotations

import re
import struct
from dataclasses import dataclass, field
from typing import Any

# Exact MTCode -> LaTeX symbol mapping
_MTCODE_TO_LATEX: dict[int, str] = {
    0x00A0: " ",
    0x00B0: r"^{\circ}",
    0x00B1: r"\pm ",
    0x00B7: r"\cdot ",
    0x00D7: r"\times ",
    0x00F7: r"\div ",
    0x0393: r"\Gamma ",
    0x0394: r"\Delta ",
    0x0398: r"\Theta ",
    0x039B: r"\Lambda ",
    0x039E: r"\Xi ",
    0x03A0: r"\Pi ",
    0x03A3: r"\Sigma ",
    0x03A6: r"\Phi ",
    0x03A8: r"\Psi ",
    0x03A9: r"\Omega ",
    0x03B1: r"\alpha ",
    0x03B2: r"\beta ",
    0x03B3: r"\gamma ",
    0x03B4: r"\delta ",
    0x03B5: r"\varepsilon ",
    0x03B6: r"\zeta ",
    0x03B7: r"\eta ",
    0x03B8: r"\theta ",
    0x03B9: r"\iota ",
    0x03BA: r"\kappa ",
    0x03BB: r"\lambda ",
    0x03BC: r"\mu ",
    0x03BD: r"\nu ",
    0x03BE: r"\xi ",
    0x03C0: r"\pi ",
    0x03C1: r"\rho ",
    0x03C3: r"\sigma ",
    0x03C4: r"\tau ",
    0x03C5: r"\upsilon ",
    0x03C6: r"\varphi ",
    0x03C7: r"\chi ",
    0x03C8: r"\psi ",
    0x03C9: r"\omega ",
    0x03D5: r"\phi ",
    0x2026: r"\dots ",
    0x2032: "'",
    0x2033: "''",
    0x20D7: "",  # Combining arrow inside TMPL 31
    0x0302: "",  # Combining circumflex inside TMPL 33
    0x2190: r"\leftarrow ",
    0x2192: r"\to ",
    0x2194: r"\leftrightarrow ",
    0x21D0: r"\Leftarrow ",
    0x21D2: r"\Rightarrow ",
    0x21D4: r"\Leftrightarrow ",
    0x2200: r"\forall ",
    0x2203: r"\exists ",
    0x2204: r"\nexists ",
    0x2205: r"\emptyset ",
    0x2206: r"\Delta ",
    0x2208: r"\in ",
    0x2209: r"\notin ",
    0x220B: r"\ni ",
    0x2212: "-",
    0x2213: r"\mp ",
    0x2217: "*",
    0x221D: r"\propto ",
    0x221E: r"\infty ",
    0x2220: r"\angle ",
    0x2225: r"\parallel ",
    0x2227: r"\wedge ",
    0x2228: r"\vee ",
    0x2229: r"\cap ",
    0x222A: r"\cup ",
    0x2234: r"\therefore ",
    0x2235: r"\because ",
    0x223C: r"\sim ",
    0x2243: r"\simeq ",
    0x2245: r"\cong ",
    0x2248: r"\approx ",
    0x2260: r"\ne ",
    0x2261: r"\equiv ",
    0x2264: r"\le ",
    0x2265: r"\ge ",
    0x226A: r"\ll ",
    0x226B: r"\gg ",
    0x2282: r"\subset ",
    0x2283: r"\supset ",
    0x2284: r"\not\subset ",
    0x2286: r"\subseteq ",
    0x2287: r"\supseteq ",
    0x22A5: r"\perp ",
    0x22C5: r"\cdot ",
    0x22EE: r"\vdots ",
    0x22EF: r"\cdots ",
    0x25B3: r"\Delta ",
    # MathType PUA characters
    0xEC07: "|",
    0xEC08: "|",
    0xEE00: r"\sum ",
    0xEE01: r"\prod ",
    0xEE02: r"\int ",
    0xEF00: "",
    0xEF01: " ",
    0xEF02: " ",
    0xEF03: r"\,",
    0xEF04: r"\;",
    0xEF05: r"\quad ",
    0xEF06: "",
    0xEF07: " ",
    0xEF08: " ",
}

_FUNC_NAMES_RE = re.compile(
    r"(?<!\\)(?<![a-zA-Z])"
    r"(arcsin|arccos|arctan|sinh|cosh|tanh|sin|cos|tan|cot|sec|csc|log|ln|lg|lim|max|min|sup|inf|mod|deg|det)"
    r"(?![a-z])"
)

_EMBELL_MAP: dict[int, tuple[str, str]] = {
    2: (r"\dot{", "}"),
    3: (r"\ddot{", "}"),
    4: (r"\dddot{", "}"),
    5: ("", "'"),
    6: ("", "''"),
    8: (r"\tilde{", "}"),
    9: (r"\hat{", "}"),
    11: (r"\vec{", "}"),
    12: (r"\overleftarrow{", "}"),
    13: (r"\overrightarrow{", "}"),
    14: (r"\overleftrightarrow{", "}"),
    17: (r"\bar{", "}"),
    18: ("", "'''"),
    25: (r"\underline{", "}"),
}

# Symbol font byte -> Unicode codepoint fallback when ENC_NO_MTCODE is set
_SYMBOL_BYTE_TO_UNI: dict[int, int] = {
    0x22: 0x2200,
    0x24: 0x2203,
    0x27: 0x220B,
    0x2A: 0x2217,
    0x2D: 0x2212,
    0x40: 0x2245,
    0x44: 0x0394,
    0x47: 0x0393,
    0x4C: 0x039B,
    0x50: 0x03A0,
    0x51: 0x0398,
    0x53: 0x03A3,
    0x56: 0x03A6,
    0x57: 0x03A9,
    0x61: 0x03B1,
    0x62: 0x03B2,
    0x63: 0x03C7,
    0x64: 0x03B4,
    0x65: 0x03B5,
    0x66: 0x03C6,
    0x67: 0x03B3,
    0x68: 0x03B7,
    0x69: 0x03B9,
    0x6B: 0x03BA,
    0x6C: 0x03BB,
    0x6D: 0x03BC,
    0x6E: 0x03BD,
    0x70: 0x03C0,
    0x71: 0x03B8,
    0x72: 0x03C1,
    0x73: 0x03C3,
    0x74: 0x03C4,
    0x75: 0x03C5,
    0x77: 0x03C9,
    0x78: 0x03BE,
    0x79: 0x03C8,
    0x7A: 0x03B6,
    0xA2: 0x2032,
    0xA3: 0x2264,
    0xA5: 0x221E,
    0xB0: 0x00B0,
    0xB1: 0x00B1,
    0xB2: 0x2033,
    0xB3: 0x2265,
    0xB4: 0x00D7,
    0xB5: 0x221D,
    0xB7: 0x00B7,
    0xB8: 0x00F7,
    0xB9: 0x2260,
    0xBA: 0x2261,
    0xBB: 0x2248,
    0xBC: 0x2026,
    0xC6: 0x2205,
    0xC7: 0x2229,
    0xC8: 0x222A,
    0xC9: 0x2283,
    0xCA: 0x2287,
    0xCB: 0x2284,
    0xCC: 0x2282,
    0xCD: 0x2286,
    0xCE: 0x2208,
    0xCF: 0x2209,
    0xD0: 0x2220,
    0xD6: 0x221A,
    0xD7: 0x22C5,
    0xDA: 0x2228,
    0xD9: 0x2227,
    0xDB: 0x21D4,
    0xDC: 0x21D0,
    0xDE: 0x21D2,
    0xDF: 0x21D2,
    0xE5: 0x2211,
    0xF2: 0x222B,
}


def _collect_appsmfcc_payloads(raw_chunks: list[bytes]) -> bytes | None:
    if not raw_chunks:
        return None
    out: list[bytes] = []
    for pl in raw_chunks:
        if not pl.startswith(b"AppsMFCC"):
            continue
        # AppsMFCC (8B) + ver (2B) + total_len (4B) + chunk_len (4B) + sig cstr
        if len(pl) < 19:
            continue
        clen = struct.unpack_from("<I", pl, 14)[0]
        z = pl.find(b"\x00", 18)
        if z == -1:
            continue
        out.append(pl[z + 1 : z + 1 + clen])
    joined = b"".join(out)
    return joined if joined else None


def extract_mtef_from_wmf(data: bytes) -> bytes | None:
    """Extract embedded MathType MTEF stream from WMF ``AppsMFCC`` comments."""
    if len(data) < 22:
        return None
    pos = 22 if data[:4] == b"\xd7\xcd\xc6\x9a" else 0
    if pos + 18 > len(data):
        return None
    hdr_words = struct.unpack_from("<H", data, pos + 2)[0]
    pos += hdr_words * 2

    chunks: list[bytes] = []
    while pos + 6 <= len(data):
        rec_words, rec_func = struct.unpack_from("<IH", data, pos)
        if rec_words < 3 or rec_func == 0:
            break
        rec_bytes = rec_words * 2
        if pos + rec_bytes > len(data):
            break
        # META_ESCAPE = 0x0626, MFCOMMENT = 0x000F
        if rec_func == 0x0626 and pos + 10 <= len(data):
            esc_func, esc_bytes = struct.unpack_from("<HH", data, pos + 6)
            if esc_func == 0x000F and pos + 10 + esc_bytes <= len(data):
                pl = data[pos + 10 : pos + 10 + esc_bytes]
                if pl.startswith(b"AppsMFCC"):
                    chunks.append(pl)
        pos += rec_bytes

    return _collect_appsmfcc_payloads(chunks)


def extract_mtef_from_emf(data: bytes) -> bytes | None:
    """Extract embedded MathType MTEF stream from EMF ``AppsMFCC`` ``EMR_GDICOMMENT`` records."""
    if len(data) < 88 or data[:4] != b"\x01\x00\x00\x00" or data[40:44] != b" EMF":
        return None
    pos = 0
    chunks: list[bytes] = []
    while pos + 8 <= len(data):
        rec_type, rec_size = struct.unpack_from("<II", data, pos)
        if rec_size < 8 or pos + rec_size > len(data):
            break
        if rec_type == 14:  # EMR_EOF
            break
        if rec_type == 0x46 and pos + 12 <= len(data):  # EMR_GDICOMMENT
            data_size = struct.unpack_from("<I", data, pos + 8)[0]
            if pos + 12 + data_size <= pos + rec_size:
                pl = data[pos + 12 : pos + 12 + data_size]
                if pl.startswith(b"AppsMFCC"):
                    chunks.append(pl)
        pos += rec_size
    return _collect_appsmfcc_payloads(chunks)


def extract_mtef_from_ole(data: bytes) -> bytes | None:
    """Extract MTEF bytes from an OLE2 Compound Binary File's ``Equation Native`` stream."""
    if len(data) < 512 or data[:8] != b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        return None

    sector_shift = struct.unpack_from("<H", data, 0x1E)[0]
    mini_sector_shift = struct.unpack_from("<H", data, 0x20)[0]
    sector_size = 1 << sector_shift
    mini_sector_size = 1 << mini_sector_shift
    first_dir_sec = struct.unpack_from("<I", data, 0x30)[0]
    mini_cutoff = struct.unpack_from("<I", data, 0x38)[0]
    first_minifat_sec = struct.unpack_from("<I", data, 0x3C)[0]
    difat_arr = list(struct.unpack_from("<109I", data, 0x4C))

    def read_sector(sec_idx: int) -> bytes:
        off = (sec_idx + 1) * sector_size
        return data[off : off + sector_size]

    fat: list[int] = []
    for fsec in difat_arr:
        if fsec >= 0xFFFFFFFC:
            break
        sec_bytes = read_sector(fsec)
        if len(sec_bytes) < sector_size:
            break
        fat.extend(struct.unpack_from(f"<{sector_size // 4}I", sec_bytes, 0))

    def read_chain(start_sec: int, limit_len: int | None = None) -> bytes:
        buf = bytearray()
        cur = start_sec
        seen: set[int] = set()
        while cur < 0xFFFFFFFA and cur < len(fat) and cur not in seen:
            seen.add(cur)
            buf.extend(read_sector(cur))
            if limit_len is not None and len(buf) >= limit_len:
                return bytes(buf[:limit_len])
            cur = fat[cur]
        return bytes(buf[:limit_len]) if limit_len is not None else bytes(buf)

    dir_bytes = read_chain(first_dir_sec)
    root_start = 0xFFFFFFFE
    root_size = 0
    eqn_entry: tuple[int, int] | None = None

    for off in range(0, len(dir_bytes) - 127, 128):
        entry = dir_bytes[off : off + 128]
        name_len = struct.unpack_from("<H", entry, 64)[0]
        obj_type = entry[66]
        if obj_type == 0 or name_len < 2 or name_len > 64:
            continue
        name = entry[: name_len - 2].decode("utf-16-le", errors="ignore")
        start_sec = struct.unpack_from("<I", entry, 116)[0]
        stream_size = struct.unpack_from("<Q", entry, 120)[0] & 0xFFFFFFFF
        if obj_type == 5:  # Root Entry
            root_start = start_sec
            root_size = stream_size
        elif name == "Equation Native":
            eqn_entry = (start_sec, stream_size)

    if eqn_entry is None:
        return None
    eqn_start, eqn_size = eqn_entry
    if eqn_size < 32:
        return None

    if eqn_size >= mini_cutoff:
        stream = read_chain(eqn_start, eqn_size)
    else:
        ministream = read_chain(root_start, root_size)
        minifat_bytes = read_chain(first_minifat_sec)
        minifat = list(struct.unpack_from(f"<{len(minifat_bytes) // 4}I", minifat_bytes, 0))
        out = bytearray()
        cur = eqn_start
        seen: set[int] = set()
        while cur < 0xFFFFFFFA and cur < len(minifat) and cur not in seen:
            seen.add(cur)
            moff = cur * mini_sector_size
            out.extend(ministream[moff : moff + mini_sector_size])
            if len(out) >= eqn_size:
                break
            cur = minifat[cur]
        stream = bytes(out[:eqn_size])

    if len(stream) < 28:
        return None
    cb_hdr = struct.unpack_from("<H", stream, 0)[0]
    if cb_hdr < 4 or cb_hdr >= len(stream):
        return None
    return stream[cb_hdr:]


@dataclass(slots=True)
class _MtefChar:
    char: str
    embells: list[int] = field(default_factory=list)
    func_start: bool = False


@dataclass(slots=True)
class _MtefLine:
    items: list[Any] = field(default_factory=list)
    is_null: bool = False


@dataclass(slots=True)
class _MtefPile:
    halign: int = 0
    valign: int = 0
    lines: list[_MtefLine] = field(default_factory=list)


@dataclass(slots=True)
class _MtefMatrix:
    rows: int = 0
    cols: int = 0
    cells: list[_MtefLine] = field(default_factory=list)


@dataclass(slots=True)
class _MtefTmpl:
    sel: int
    var: int
    opts: int
    children: list[Any] = field(default_factory=list)


class _MtefV5Parser:
    def __init__(self, buf: bytes) -> None:
        self.buf = buf
        self.pos = 0
        self.fonts: list[tuple[int, str]] = []

    def _read_u8(self) -> int:
        if self.pos >= len(self.buf):
            raise EOFError
        v = self.buf[self.pos]
        self.pos += 1
        return v

    def _read_u16(self) -> int:
        if self.pos + 2 > len(self.buf):
            raise EOFError
        v = struct.unpack_from("<H", self.buf, self.pos)[0]
        self.pos += 2
        return v

    def _read_uint(self) -> int:
        b = self._read_u8()
        if b == 255:
            return self._read_u16()
        return b

    def _read_nudge(self) -> None:
        dx = self._read_u8()
        dy = self._read_u8()
        if dx == 128 and dy == 128:
            self.pos += 4

    def _read_cstr(self) -> str:
        z = self.buf.find(b"\x00", self.pos)
        if z == -1:
            s = self.buf[self.pos :].decode("latin-1", errors="replace")
            self.pos = len(self.buf)
            return s
        s = self.buf[self.pos : z].decode("latin-1", errors="replace")
        self.pos = z + 1
        return s

    def _skip_nibbles(self, count: int) -> None:
        hi = True
        done = 0
        while done < count and self.pos < len(self.buf):
            b = self.buf[self.pos]
            nib = (b >> 4) if hi else (b & 0x0F)
            if not hi:
                self.pos += 1
            hi = not hi
            if nib == 0x0F:
                done += 1
        if not hi:
            self.pos += 1

    def parse(self) -> list[Any]:
        if len(self.buf) < 7:
            return []
        self.pos = 5  # mtef ver, platform, product, prod ver, prod subver
        _app_id = self._read_cstr()
        _eq_opts = self._read_u8()
        return self._parse_list()

    def _parse_list(self) -> list[Any]:
        items: list[Any] = []
        while self.pos < len(self.buf):
            tag = self._read_u8()
            if tag == 0:  # END
                break
            if tag == 1:  # LINE
                opts = self._read_u8()
                if opts & 0x08:
                    self._read_nudge()
                if opts & 0x04:
                    self.pos += 2  # line spacing
                if opts & 0x02:
                    n_stops = self._read_u8()
                    self.pos += n_stops * 3
                if opts & 0x01:
                    items.append(_MtefLine(items=[], is_null=True))
                else:
                    items.append(_MtefLine(items=self._parse_list(), is_null=False))
            elif tag == 2:  # CHAR
                opts = self._read_u8()
                if opts & 0x08:
                    self._read_nudge()
                tf = self._read_uint()
                mtcode: int | None = None
                enc_char: int | None = None
                if not (opts & 0x20):  # ENC_NO_MTCODE
                    mtcode = self._read_u16()
                if opts & 0x04:  # ENC_CHAR_8
                    enc_char = self._read_u8()
                if opts & 0x10:  # ENC_CHAR_16
                    enc_char = self._read_u16()
                embells: list[int] = []
                if opts & 0x01:
                    for sub in self._parse_list():
                        if isinstance(sub, int):
                            embells.append(sub)
                ch = self._decode_char(tf, mtcode, enc_char)
                items.append(_MtefChar(char=ch, embells=embells, func_start=bool(opts & 0x02)))
            elif tag == 3:  # TMPL
                opts = self._read_u8()
                if opts & 0x08:
                    self._read_nudge()
                sel = self._read_u8()
                var = self._read_u8()
                if var & 0x80:
                    var2 = self._read_u8()
                    var = (var & 0x7F) | (var2 << 8)
                topts = self._read_u8()
                children = self._parse_list()
                items.append(_MtefTmpl(sel=sel, var=var, opts=topts, children=children))
            elif tag == 4:  # PILE
                opts = self._read_u8()
                if opts & 0x08:
                    self._read_nudge()
                halign = self._read_u8()
                valign = self._read_u8()
                if opts & 0x02:
                    n_stops = self._read_u8()
                    self.pos += n_stops * 3
                sub_items = self._parse_list()
                lines = [x for x in sub_items if isinstance(x, _MtefLine)]
                items.append(_MtefPile(halign=halign, valign=valign, lines=lines))
            elif tag == 5:  # MATRIX
                opts = self._read_u8()
                if opts & 0x08:
                    self._read_nudge()
                _valign = self._read_u8()
                _h_just = self._read_u8()
                _v_just = self._read_u8()
                rows = self._read_u8()
                cols = self._read_u8()
                self.pos += ((rows + 1) * 2 + 7) // 8
                self.pos += ((cols + 1) * 2 + 7) // 8
                sub_items = self._parse_list()
                cells = [x for x in sub_items if isinstance(x, _MtefLine)]
                items.append(_MtefMatrix(rows=rows, cols=cols, cells=cells))
            elif tag == 6:  # EMBELL
                opts = self._read_u8()
                if opts & 0x08:
                    self._read_nudge()
                emb = self._read_u8()
                items.append(emb)
            elif tag == 7:  # RULER
                n_stops = self._read_u8()
                self.pos += n_stops * 3
            elif tag == 8:  # FONT_STYLE_DEF
                self.pos += 2
            elif tag == 9:  # SIZE
                lsize = self._read_u8()
                self.pos += 2 if lsize in (100, 101) else 1
            elif tag in (10, 11, 12, 13, 14):  # FULL, SUB, SUB2, SYM, SUBSYM
                continue
            elif tag == 15:  # COLOR
                _ = self._read_uint()
            elif tag == 16:  # COLOR_DEF
                opts = self._read_u8()
                self.pos += (4 if (opts & 0x01) else 3) * 2
                if opts & 0x02:
                    self._read_cstr()
            elif tag == 17:  # FONT_DEF
                enc = self._read_u8()
                fname = self._read_cstr()
                self.fonts.append((enc, fname))
            elif tag == 18:  # EQN_PREFS
                _opts = self._read_u8()
                nsizes = self._read_u8()
                self._skip_nibbles(nsizes)
                nspaces = self._read_u8()
                self._skip_nibbles(nspaces)
                nstyles = self._read_u8()
                for _ in range(nstyles):
                    fd = self._read_u8()
                    if fd != 0:
                        self._read_u8()
            elif tag == 19:  # ENCODING_DEF
                _ = self._read_cstr()
            elif tag >= 100:  # FUTURE record
                break
            else:
                break
        return items

    def _decode_char(self, typeface: int, mtcode: int | None, enc_char: int | None) -> str:
        code = mtcode
        if (code is None or code == 0) and enc_char is not None:
            # Check if typeface points to Symbol encoding
            if 1 <= typeface <= len(self.fonts) and "symbol" in self.fonts[typeface - 1][1].lower():
                code = _SYMBOL_BYTE_TO_UNI.get(enc_char, enc_char)
            else:
                code = enc_char
        if code is None or code == 0:
            return ""
        if code in _MTCODE_TO_LATEX:
            return _MTCODE_TO_LATEX[code]
        if code == 0x007B:
            return r"\{"
        if code == 0x007D:
            return r"\}"
        if code == 0x0025:
            return r"\%"
        if code == 0x005C:
            return r"\setminus "
        if 0x20 <= code <= 0x7E:
            return chr(code)
        if 0xE000 <= code <= 0xF8FF:
            return ""
        if code < 0xD800:
            return chr(code)
        return ""


def _render_char(node: _MtefChar) -> str:
    txt = node.char
    if not txt:
        return ""
    for emb in node.embells:
        if emb in _EMBELL_MAP:
            pre, post = _EMBELL_MAP[emb]
            core = txt.strip()
            txt = f"{pre}{core}{post}"
    if node.func_start and txt and not txt.startswith(" "):
        txt = " " + txt
    return txt


def _render_slot(node: Any) -> str:
    if isinstance(node, _MtefLine):
        if node.is_null:
            return ""
        return _render_nodes(node.items)
    if isinstance(node, _MtefPile):
        rows = [_render_slot(ln) for ln in node.lines if not ln.is_null]
        rows = [r for r in rows if r != ""]
        return r" \\ ".join(rows)
    if isinstance(node, _MtefMatrix):
        cell_strs = [_render_slot(c) for c in node.cells]
        rows: list[str] = []
        cols = max(1, node.cols)
        for r in range(node.rows):
            row_cells = cell_strs[r * cols : (r + 1) * cols]
            rows.append(" & ".join(row_cells))
        return r"\begin{matrix} " + r" \\ ".join(rows) + r" \end{matrix}"
    return ""


def _render_tmpl(t: _MtefTmpl) -> str:
    slots = [c for c in t.children if isinstance(c, (_MtefLine, _MtefPile, _MtefMatrix))]
    slot_strs = [_render_slot(s) for s in slots]

    def get(i: int) -> str:
        return slot_strs[i] if i < len(slot_strs) else ""

    def has_pile(i: int) -> bool:
        return i < len(slots) and isinstance(slots[i], _MtefPile)

    sel, var = t.sel, t.var
    inner = get(0)

    # Fences / delimiters (0..9)
    if sel == 0:  # tmANGLE
        left = r"\left\langle " if (var & 0x01 or var == 0) else r"\left. "
        right = r"\right\rangle" if (var & 0x02 or var == 0) else r"\right."
        return f"{left}{inner}{right}"
    if sel == 1:  # tmPAREN
        if not has_pile(0):
            l_ch = "(" if (var & 0x01 or var == 0) else ""
            r_ch = ")" if (var & 0x02 or var == 0) else ""
            return f"{l_ch}{inner}{r_ch}"
        left = r"\left(" if (var & 0x01 or var == 0) else r"\left."
        right = r"\right)" if (var & 0x02 or var == 0) else r"\right."
        return f"{left}\\begin{{array}}{{l}} {inner} \\end{{array}}{right}"
    if sel == 2:  # tmBRACE
        if has_pile(0) and var == 1:
            return r"\begin{cases} " + inner + r" \end{cases}"
        if not has_pile(0):
            l_ch = r"\{" if (var & 0x01 or var == 0) else ""
            r_ch = r"\}" if (var & 0x02 or var == 0) else ""
            return f"{l_ch}{inner}{r_ch}"
        left = r"\left\{" if (var & 0x01 or var == 0) else r"\left."
        right = r"\right\}" if (var & 0x02 or var == 0) else r"\right."
        return f"{left}\\begin{{array}}{{l}} {inner} \\end{{array}}{right}"
    if sel == 3:  # tmBRACK
        if has_pile(0) and var == 1:
            return r"\left[\begin{array}{l} " + inner + r" \end{array}\right."
        left = r"\left[" if (var & 0x01 or var == 0) else r"\left."
        right = r"\right]" if (var & 0x02 or var == 0) else r"\right."
        if has_pile(0):
            return f"{left}\\begin{{array}}{{l}} {inner} \\end{{array}}{right}"
        return f"{left}{inner}{right}"
    if sel == 4:  # tmBAR
        left = r"\left|" if (var & 0x01 or var == 0) else ""
        right = r"\right|" if (var & 0x02 or var == 0) else ""
        if left and right:
            return f"{left}{inner}{right}"
        return f"|{inner}" if left else f"{inner}|"
    if sel == 5:  # tmDBAR
        return rf"\left\|{inner}\right\|"
    if sel == 6:  # tmFLOOR
        return rf"\left\lfloor {inner}\right\rfloor"
    if sel == 7:  # tmCEILING
        return rf"\left\lceil {inner}\right\rceil"
    if sel == 8:  # tmLBLB
        return rf"\left[{inner}\right["
    if sel == 9:  # tmRBRB
        return rf"\left]{inner}\right]"

    # Radicals & Fractions
    if sel == 10:  # tmROOT
        rad = get(0)
        idx = get(1)
        if idx:
            return rf"\sqrt[{idx}]{{{rad}}}"
        return rf"\sqrt{{{rad}}}"
    if sel == 11:  # tmFRACT
        num = get(0)
        den = get(1)
        return rf"\frac{{{num}}}{{{den}}}"

    # Underbar / Overbar
    if sel == 12:  # tmUBAR
        return rf"\underline{{{inner}}}"
    if sel == 13:  # tmOBAR
        return rf"\overline{{{inner}}}"

    # Arrows with top/bottom annotation
    if sel == 14:  # tmARROW
        top = get(0)
        bot = get(1)
        if var == 1:
            cmd = "xleftarrow"
        elif var == 2:
            cmd = "xrightarrow"
        else:
            cmd = "xleftrightarrow"
        if bot:
            return rf"\{cmd}[{bot}]{{{top}}}"
        return rf"\{cmd}{{{top}}}"

    # Big operators: integral, sum, prod, coprod, union, inter, intop, sumop
    big_ops = {
        15: r"\int",
        16: r"\sum",
        17: r"\prod",
        18: r"\coprod",
        19: r"\bigcup",
        20: r"\bigcap",
        21: r"\int",
        22: r"\sum",
    }
    if sel in big_ops:
        op = big_ops[sel]
        body = get(0)
        lower = get(1)
        upper = get(2)
        res = op
        if lower:
            res += f"_{{{lower}}}"
        if upper:
            res += f"^{{{upper}}}"
        if body:
            res += f" {body}"
        return res

    if sel == 23:  # tmLIM
        main = get(0)
        lower = get(1)
        upper = get(2)
        res = main or r"\lim"
        if lower:
            res += f"_{{{lower}}}"
        if upper:
            res += f"^{{{upper}}}"
        return res

    if sel == 24:  # tmHBRACE
        main, note = get(0), get(1)
        is_top = bool(var & 0x01)
        if is_top:
            return rf"\overbrace{{{main}}}^{{{note}}}" if note else rf"\overbrace{{{main}}}"
        return rf"\underbrace{{{main}}}_{{{note}}}" if note else rf"\underbrace{{{main}}}"

    if sel == 25:  # tmHBRACK
        return inner

    if sel == 26:  # tmLDIV
        dividend, divisor = get(0), get(1)
        return f"{divisor} \\overline{{\\left){dividend}\\right.}}" if divisor else dividend

    # Subscripts & Superscripts
    if sel == 27:  # tmSUB
        sub = get(0) or get(1)
        return f"_{{{sub}}}" if sub else ""
    if sel == 28:  # tmSUP
        sup = get(1) or get(0)
        return f"^{{{sup}}}" if sup else ""
    if sel == 29:  # tmSUBSUP
        sub, sup = get(0), get(1)
        out = ""
        if sub:
            out += f"_{{{sub}}}"
        if sup:
            out += f"^{{{sup}}}"
        return out

    if sel == 30:  # tmDIRAC
        left_slot, right_slot = get(0), get(1)
        return rf"\langle {left_slot} \mid {right_slot} \rangle"
    if sel == 31:  # tmVEC
        if var == 1:
            return rf"\overleftarrow{{{inner}}}"
        if var == 3:
            return rf"\overleftrightarrow{{{inner}}}"
        if len(inner.strip()) == 1:
            return rf"\vec{{{inner}}}"
        return rf"\overrightarrow{{{inner}}}"
    if sel == 32:  # tmTILDE
        return rf"\widetilde{{{inner}}}"
    if sel == 33:  # tmHAT
        return rf"\widehat{{{inner}}}"
    if sel == 34:  # tmARC
        return rf"\overset{{\frown}}{{{inner}}}"
    if sel == 35:  # tmJSTATUS
        return inner
    if sel == 36:  # tmSTRIKE
        return rf"\cancel{{{inner}}}"
    if sel == 37:  # tmBOX
        return rf"\boxed{{{inner}}}"

    return "".join(slot_strs)


def _render_nodes(items: list[Any]) -> str:
    parts: list[str] = []
    for it in items:
        if isinstance(it, _MtefChar):
            parts.append(_render_char(it))
        elif isinstance(it, _MtefTmpl):
            parts.append(_render_tmpl(it))
        elif isinstance(it, (_MtefLine, _MtefPile, _MtefMatrix)):
            parts.append(_render_slot(it))
    return "".join(parts)


def mtef_to_latex(mtef_bytes: bytes | None) -> str | None:
    """Decode MathType MTEF v5 (or v3 best-effort) bytes into clean LaTeX."""
    if not mtef_bytes or len(mtef_bytes) < 6:
        return None
    ver = mtef_bytes[0]
    if ver == 5:
        parser = _MtefV5Parser(mtef_bytes)
        try:
            ast = parser.parse()
        except EOFError:
            return None
        raw_latex = _render_nodes(ast)
    elif ver in (2, 3):
        # Legacy MTEF v2/v3 equations rarely appear in modern Word; skip safely if undecodable
        return None
    else:
        return None

    cleaned = _FUNC_NAMES_RE.sub(r"\\\1", raw_latex)
    cleaned = re.sub(
        r"(\\(?:arcsin|arccos|arctan|sinh|cosh|tanh|sin|cos|tan|cot|sec|csc|log|ln|lg|lim|max|min|sup|inf|mod|deg|det))([A-Za-z0-9])",
        r"\1 \2",
        cleaned,
    )
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned).strip()
    if not cleaned:
        return None
    return cleaned
