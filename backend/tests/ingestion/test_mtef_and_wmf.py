"""Unit & end-to-end tests for MathType MTEF v5 decoding, WMF->SVG, and inline-solution DOCX."""

from __future__ import annotations

import io
import struct
import zipfile

from app.core.storage import sanitize_svg
from app.services.imports.unified_service import _serialize_raw_docx_to_markdown
from app.services.ingestion.docx_reader import read_docx_bytes
from app.services.ingestion.matcher import parse_docx_combined
from app.services.ingestion.mtef_to_latex import extract_mtef_from_wmf, mtef_to_latex
from app.services.ingestion.wmf_to_svg import wmf_to_svg


def _wrap_wmf(records: list[tuple[int, bytes]]) -> bytes:
    """Wrap raw WMF GDI records inside an Aldus placeable + standard WMF envelope."""
    rec_bytes = bytearray()
    max_words = 3
    for func, params in records:
        rec_words = 3 + (len(params) + 1) // 2
        if rec_words > max_words:
            max_words = rec_words
        rec_bytes.extend(struct.pack("<IH", rec_words, func))
        rec_bytes.extend(params)
        if len(params) % 2:
            rec_bytes.append(0)
    rec_bytes.extend(struct.pack("<IH", 3, 0x0000))  # META_EOF

    total_words = 9 + len(rec_bytes) // 2
    std_hdr = struct.pack("<HHHIIHH", 1, 9, 0x0300, total_words, 2, max_words, 0)
    # Aldus header (22 bytes)
    aldus_body = struct.pack("<IHhhhhHIH", 0x9AC6CDD7, 0, 0, 0, 400, 200, 1440, 0, 0)
    checksum = 0
    for idx in range(0, 20, 2):
        checksum ^= struct.unpack_from("<H", aldus_body, idx)[0]
    aldus = aldus_body[:20] + struct.pack("<H", checksum)
    return aldus + std_hdr + bytes(rec_bytes)


def _wrap_mathtype_wmf(mtef_bytes: bytes) -> bytes:
    """Embed an MTEF payload inside a WMF AppsMFCC META_ESCAPE record."""
    sig = b"Design Science, Inc.\x00"
    payload = (
        b"AppsMFCC"
        + struct.pack("<HII", 0x0101, len(mtef_bytes), len(mtef_bytes))
        + sig
        + mtef_bytes
    )
    esc_params = struct.pack("<HH", 0x000F, len(payload)) + payload
    return _wrap_wmf([(0x0626, esc_params)])


def _build_mtef_v5_fraction(num_str: str, den_str: str) -> bytes:
    """Construct a valid MTEF v5 payload containing \\frac{num_str}{den_str}."""
    buf = bytearray([5, 1, 0, 7, 4]) + b"DSMT7\x00" + bytes([0])
    buf.extend([1, 0])  # LINE
    buf.extend([3, 0, 11, 0, 0])  # TMPL sel=11 (tmFRACT), var=0, opts=0
    for part in (num_str, den_str):
        buf.extend([1, 0])  # LINE
        for ch in part:
            buf.extend([2, 0, 1])  # CHAR opts=0, tf=1
            buf.extend(struct.pack("<H", ord(ch)))
        buf.append(0)  # END LINE
    buf.append(0)  # END TMPL
    buf.append(0)  # END outer LINE
    buf.append(0)  # END equation
    return bytes(buf)


def _build_minimal_ole_container(mtef_bytes: bytes) -> bytes:
    """Build a minimal valid CFBF OLE2 binary with an 'Equation Native' stream."""
    # EQNOLEFILEHDR (28 bytes) + MTEF
    stream = struct.pack("<HIH", 28, 0x00020000, 0x0003) + bytes(20) + mtef_bytes
    # Sector 0: FAT; Sector 1: Dir; Sector 2+: Equation Native stream (>=4096B)
    padded_stream = stream.ljust(4096, b"\x00")
    num_stream_secs = len(padded_stream) // 512

    hdr = bytearray(512)
    hdr[0:8] = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
    struct.pack_into("<HHHH", hdr, 0x18, 0x003E, 0x0003, 0xFFFE, 0x0009)
    struct.pack_into("<H", hdr, 0x20, 6)
    struct.pack_into("<I", hdr, 0x2C, 1)  # 1 FAT sector
    struct.pack_into("<I", hdr, 0x30, 1)  # First Dir sector = 1
    struct.pack_into("<I", hdr, 0x38, 4096)  # Mini stream cutoff
    struct.pack_into("<II", hdr, 0x3C, 0xFFFFFFFE, 0)
    struct.pack_into("<II", hdr, 0x44, 0xFFFFFFFE, 0)
    difat = [0] + [0xFFFFFFFF] * 108
    struct.pack_into("<109I", hdr, 0x4C, *difat)

    fat = [0xFFFFFFFF] * 128
    fat[0] = 0xFFFFFFFD  # FATSEC
    fat[1] = 0xFFFFFFFE  # DIR END
    for i in range(num_stream_secs):
        sec_id = 2 + i
        fat[sec_id] = sec_id + 1 if i + 1 < num_stream_secs else 0xFFFFFFFE
    fat_sec = struct.pack("<128I", *fat)

    dir_sec = bytearray(512)
    # Entry 0: Root Entry
    root_name = "Root Entry".encode("utf-16-le") + b"\x00\x00"
    dir_sec[0 : len(root_name)] = root_name
    struct.pack_into("<H", dir_sec, 64, len(root_name))
    dir_sec[66] = 5  # Root Storage
    struct.pack_into("<III", dir_sec, 68, 0xFFFFFFFF, 0xFFFFFFFF, 1)
    struct.pack_into("<I", dir_sec, 116, 0xFFFFFFFE)

    # Entry 1: Equation Native
    eq_name = "Equation Native".encode("utf-16-le") + b"\x00\x00"
    dir_sec[128 : 128 + len(eq_name)] = eq_name
    struct.pack_into("<H", dir_sec, 128 + 64, len(eq_name))
    dir_sec[128 + 66] = 2  # Stream
    struct.pack_into("<III", dir_sec, 128 + 68, 0xFFFFFFFF, 0xFFFFFFFF, 0xFFFFFFFF)
    struct.pack_into("<I", dir_sec, 128 + 116, 2)  # starts at sector 2
    struct.pack_into("<Q", dir_sec, 128 + 120, len(stream))

    return bytes(hdr) + fat_sec + bytes(dir_sec) + padded_stream


def test_mtef_v5_extract_from_wmf_and_render_latex():
    mtef = _build_mtef_v5_fraction("2x+1", "x-3")
    wmf = _wrap_mathtype_wmf(mtef)
    extracted = extract_mtef_from_wmf(wmf)
    assert extracted == mtef
    assert mtef_to_latex(extracted) == r"\frac{2x+1}{x-3}"


def test_wmf_to_svg_converts_basic_vector_drawing_safely():
    # Plain non-MathType WMF with a rectangle and a diagonal line
    wmf = _wrap_wmf(
        [
            (0x020B, struct.pack("<hh", 0, 0)),  # SETWINDOWORG
            (0x020C, struct.pack("<hh", 200, 400)),  # SETWINDOWEXT
            (0x041B, struct.pack("<hhhh", 180, 380, 20, 20)),  # RECTANGLE
            (0x0214, struct.pack("<hh", 20, 20)),  # MOVETO
            (0x0213, struct.pack("<hh", 180, 380)),  # LINETO
        ]
    )
    svg = wmf_to_svg(wmf)
    assert svg is not None
    text = svg.decode("utf-8")
    assert "<rect " in text and "<line " in text
    assert len(sanitize_svg(svg)) > 0


def test_docx_mathtype_wmf_and_toan_tu_tam_inline_solution():
    mtef_q1 = _build_mtef_v5_fraction("1", "x")
    wmf_q1 = _wrap_mathtype_wmf(mtef_q1)
    ole_q1 = _build_minimal_ole_container(mtef_q1)

    mtef_tf = _build_mtef_v5_fraction("1+sin x", "cos x")
    wmf_tf = _wrap_mathtype_wmf(mtef_tf)
    ole_tf = _build_minimal_ole_container(mtef_tf)

    plain_wmf = _wrap_wmf(
        [
            (0x020B, struct.pack("<hh", 0, 0)),
            (0x020C, struct.pack("<hh", 120, 200)),
            (0x0418, struct.pack("<hhhh", 100, 180, 20, 20)),  # ELLIPSE
        ]
    )

    doc_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
            xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
            xmlns:v="urn:schemas-microsoft-com:vml"
            xmlns:o="urn:schemas-microsoft-com:office:office">
  <w:body>
    <w:p><w:r><w:t>PHẦN LỜI GIẢI CHI TIẾT</w:t></w:r></w:p>
    <w:p><w:r><w:t>A. Câu hỏi – Trả lời trắc nghiệm</w:t></w:r></w:p>
    <w:p>
      <w:r><w:t>» Câu 1. Biểu thức </w:t></w:r>
      <w:r><w:object><v:shape><v:imagedata r:id="rId1"/></v:shape>
      <o:OLEObject r:id="rId2"/></w:object></w:r>
      <w:r><w:t> bằng gì?</w:t></w:r>
    </w:p>
    <w:p><w:r><w:t>A. 1   B. 2   C. 3   D. 4</w:t></w:r></w:p>
    <w:p><w:r><w:t>☞ Lời giải</w:t></w:r></w:p>
    <w:p><w:r><w:t>Chọn D</w:t></w:r></w:p>
    <w:p><w:r><w:t>Ta có ngay đáp án D.</w:t></w:r></w:p>

    <w:p><w:r><w:t>B. Câu hỏi – Trả lời đúng/sai</w:t></w:r></w:p>
    <w:p>
      <w:r><w:t>» Câu 2. Cho đồ thị dưới đây:</w:t></w:r>
      <w:r><w:pict><v:shape><v:imagedata r:id="rId5"/></v:shape></w:pict></w:r>
    </w:p>
    <w:tbl>
      <w:tr>
        <w:tc><w:p><w:r><w:t></w:t></w:r></w:p></w:tc>
        <w:tc><w:p><w:r><w:t>Mệnh đề</w:t></w:r></w:p></w:tc>
        <w:tc><w:p><w:r><w:t>Đúng</w:t></w:r></w:p></w:tc>
        <w:tc><w:p><w:r><w:t>Sai</w:t></w:r></w:p></w:tc>
      </w:tr>
      <w:tr>
        <w:tc><w:p><w:r><w:t>(a)</w:t></w:r></w:p></w:tc>
        <w:tc><w:p><w:r><w:object><v:shape><v:imagedata r:id="rId3"/></v:shape>
        <o:OLEObject r:id="rId4"/></w:object></w:r></w:p></w:tc>
        <w:tc><w:p><w:r><w:t></w:t></w:r></w:p></w:tc>
        <w:tc><w:p><w:r><w:t></w:t></w:r></w:p></w:tc>
      </w:tr>
      <w:tr>
        <w:tc><w:p><w:r><w:t>(b)</w:t></w:r></w:p></w:tc>
        <w:tc><w:p><w:r><w:t>Khẳng định sai.</w:t></w:r></w:p></w:tc>
        <w:tc><w:p><w:r><w:t></w:t></w:r></w:p></w:tc>
        <w:tc><w:p><w:r><w:t></w:t></w:r></w:p></w:tc>
      </w:tr>
    </w:tbl>
    <w:p><w:r><w:t>☞ Lời giải</w:t></w:r></w:p>
    <w:p><w:r><w:t>(a) Kiểm tra mệnh đề a.</w:t></w:r></w:p>
    <w:p><w:r><w:t>» Chọn ĐÚNG.</w:t></w:r></w:p>
    <w:p><w:r><w:t>(b) Kiểm tra mệnh đề b.</w:t></w:r></w:p>
    <w:p><w:r><w:t>» Chọn SAI.</w:t></w:r></w:p>

    <w:p><w:r><w:t>C. Câu hỏi – Trả lời ngắn</w:t></w:r></w:p>
    <w:p><w:r><w:t>» Câu 3. Tính thời gian tổng.</w:t></w:r></w:p>
    <w:p><w:r><w:t>☞ Lời giải</w:t></w:r></w:p>
    <w:p><w:r><w:t>✓ Trả lời: 1,43</w:t></w:r></w:p>
    <w:p><w:r><w:t>Tổng thời gian là 1,43 giờ.</w:t></w:r></w:p>
  </w:body>
</w:document>"""

    _REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    rels_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="{_REL_NS}/image" Target="media/image1.wmf"/>
  <Relationship Id="rId2" Type="{_REL_NS}/oleObject" Target="embeddings/oleObject1.bin"/>
  <Relationship Id="rId3" Type="{_REL_NS}/image" Target="media/image2.wmf"/>
  <Relationship Id="rId4" Type="{_REL_NS}/oleObject" Target="embeddings/oleObject2.bin"/>
  <Relationship Id="rId5" Type="{_REL_NS}/image" Target="media/image3.wmf"/>
</Relationships>"""

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("word/document.xml", doc_xml)
        zf.writestr("word/_rels/document.xml.rels", rels_xml)
        zf.writestr("word/media/image1.wmf", wmf_q1)
        zf.writestr("word/embeddings/oleObject1.bin", ole_q1)
        zf.writestr("word/media/image2.wmf", wmf_tf)
        zf.writestr("word/embeddings/oleObject2.bin", ole_tf)
        zf.writestr("word/media/image3.wmf", plain_wmf)

    parsed = parse_docx_combined(buf.getvalue())

    # 1. No .wmf preview images left! MathType objects became LaTeX, plain WMF became SVG!
    assert all(img.ext != "wmf" for img in parsed.images.values())
    assert len(parsed.images) == 1
    assert next(iter(parsed.images.values())).ext == "svg"

    assert len(parsed.items) == 3

    # Q1: MCQ with MathType LaTeX and Chọn D
    q1 = parsed.items[0]
    assert q1.question_type == "mcq"
    assert r"$\frac{1}{x}$" in q1.stem_blocks[0]["text"]
    assert not any(w["code"] == "OLE_OBJECT_PRESENT" for w in q1.warnings_json)
    opt_d = next(o for o in q1.payload_json["options"] if o["key"] == "D")
    assert opt_d["is_correct"] is True
    assert any("đáp án D" in b.get("text", "") for b in q1.solution_blocks)

    # Q2: True/False table + Converted SVG figure + ĐÚNG/SAI matched
    q2 = parsed.items[1]
    assert q2.question_type == "true_false"
    assert any(b.get("type") == "figure_ref" for b in q2.stem_blocks)
    stmts = {s["key"]: s for s in q2.payload_json["statements"]}
    assert r"\sin" in stmts["a"]["blocks"][0]["text"]
    assert stmts["a"]["is_true"] is True
    assert stmts["b"]["is_true"] is False

    # Q3: Short answer from ✓ Trả lời: 1,43
    q3 = parsed.items[2]
    assert q3.question_type == "short_answer"
    assert q3.payload_json["answer_display"] == "1,43"
    assert any("1,43 giờ" in b.get("text", "") for b in q3.solution_blocks)


def test_word_auto_numbering_banner_tables_mcq_grid_and_txbx_no_dup():
    styles_xml = """<?xml version="1.0" encoding="UTF-8"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:style w:type="paragraph" w:styleId="CauStyle">
    <w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr></w:pPr>
  </w:style>
</w:styles>"""

    numbering_xml = """<?xml version="1.0" encoding="UTF-8"?>
<w:numbering xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:abstractNum w:abstractNumId="10">
    <w:lvl w:ilvl="0">
      <w:start w:val="1"/>
      <w:numFmt w:val="decimal"/>
      <w:lvlText w:val="\uf0bb Câu %1."/>
    </w:lvl>
    <w:lvl w:ilvl="1">
      <w:start w:val="1"/>
      <w:numFmt w:val="lowerLetter"/>
      <w:lvlText w:val="(%2)"/>
    </w:lvl>
  </w:abstractNum>
  <w:num w:numId="1"><w:abstractNumId w:val="10"/></w:num>
  <w:num w:numId="2">
    <w:abstractNumId w:val="10"/>
    <w:lvlOverride w:ilvl="1"><w:startOverride w:val="1"/></w:lvlOverride>
  </w:num>
</w:numbering>"""

    doc_xml = """<?xml version="1.0" encoding="UTF-8"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
            xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"
            xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"
            xmlns:v="urn:schemas-microsoft-com:vml">
  <w:body>
    <w:tbl><w:tr><w:tc><w:p><w:r><w:t>PHẦN LỜI GIẢI CHI TIẾT</w:t></w:r></w:p></w:tc></w:tr></w:tbl>
    <w:tbl><w:tr><w:tc><w:p>
      <w:r><w:t>A. Câu hỏi – Trả lời trắc nghiệm</w:t></w:r>
    </w:p></w:tc></w:tr></w:tbl>
    <w:p>
      <w:pPr><w:pStyle w:val="CauStyle"/></w:pPr>
      <w:r><w:t>Tìm giá trị x thỏa x + 1 = 3.</w:t></w:r>
    </w:p>
    <w:tbl>
      <w:tr>
        <w:tc><w:p><w:r><w:t>A. 1</w:t></w:r></w:p></w:tc>
        <w:tc><w:p>
          <w:r><w:rPr><w:highlight w:val="yellow"/></w:rPr><w:t>B.</w:t></w:r>
          <w:r><w:t> 2</w:t></w:r>
        </w:p></w:tc>
      </w:tr>
      <w:tr>
        <w:tc><w:p><w:r><w:t>C. 3</w:t></w:r></w:p></w:tc>
        <w:tc><w:p><w:r><w:t>D. 4</w:t></w:r></w:p></w:tc>
      </w:tr>
    </w:tbl>
    <w:p><w:r><w:t>☞ Lời giải</w:t></w:r></w:p>
    <w:tbl><w:tr><w:tc><w:p><w:r><w:t>Chọn B</w:t></w:r></w:p></w:tc></w:tr></w:tbl>
    <w:p>
      <w:pPr><w:pStyle w:val="CauStyle"/><w:numPr><w:numId w:val="0"/></w:numPr></w:pPr>
      <w:r><w:t>Vì 2 + 1 = 3 nên chọn B.</w:t></w:r>
    </w:p>

    <w:tbl><w:tr><w:tc><w:p>
      <w:r><w:t>B. Câu hỏi – Trả lời đúng/sai</w:t></w:r>
    </w:p></w:tc></w:tr></w:tbl>
    <w:p>
      <w:pPr><w:pStyle w:val="CauStyle"/></w:pPr>
      <w:r>
        <mc:AlternateContent>
          <mc:Choice Requires="wps">
            <w:drawing><wps:txbx><w:txbxContent>
              <w:p><w:r><w:t>Xét các mệnh đề sau:</w:t></w:r></w:p>
            </w:txbxContent></wps:txbx></w:drawing>
          </mc:Choice>
          <mc:Fallback>
            <w:pict><v:textbox><w:txbxContent>
              <w:p><w:r><w:t>Xét các mệnh đề sau:</w:t></w:r></w:p>
            </w:txbxContent></v:textbox></w:pict>
          </mc:Fallback>
        </mc:AlternateContent>
      </w:r>
    </w:p>
    <w:p>
      <w:pPr><w:numPr><w:ilvl w:val="1"/><w:numId w:val="1"/></w:numPr></w:pPr>
      <w:r><w:t>1 + 1 = 2.</w:t></w:r>
    </w:p>
    <w:p><w:r><w:t>☞ Lời giải</w:t></w:r></w:p>
    <w:p>
      <w:pPr><w:numPr><w:ilvl w:val="1"/><w:numId w:val="2"/></w:numPr></w:pPr>
      <w:r><w:t>Đúng rõ ràng.</w:t></w:r>
    </w:p>
    <w:p><w:r><w:t>» Chọn ĐÚNG.</w:t></w:r></w:p>
  </w:body>
</w:document>"""

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("word/document.xml", doc_xml)
        zf.writestr("word/styles.xml", styles_xml)
        zf.writestr("word/numbering.xml", numbering_xml)

    docx_bytes = buf.getvalue()
    parsed = parse_docx_combined(docx_bytes)
    assert len(parsed.items) == 2

    q1, q2 = parsed.items
    assert q1.question_type == "mcq"
    assert q1.question_number == 1
    assert "Tìm giá trị x" in q1.stem_blocks[0]["text"]
    assert len(q1.payload_json["options"]) == 4
    assert next(o for o in q1.payload_json["options"] if o["key"] == "B")["is_correct"] is True
    assert any("2 + 1 = 3" in b.get("text", "") for b in q1.solution_blocks)

    assert q2.question_type == "true_false"
    assert q2.question_number == 2
    # AlternateContent textbox extracted once (no duplication)
    assert q2.stem_blocks[0]["text"].count("Xét các mệnh đề sau:") == 1
    stmts = {s["key"]: s for s in q2.payload_json["statements"]}
    assert "a" in stmts and "1 + 1 = 2." in stmts["a"]["blocks"][0]["text"]
    assert stmts["a"]["is_true"] is True


def test_raw_docx_fallback_serializer_never_returns_empty():
    doc_xml = """<?xml version="1.0" encoding="UTF-8"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body>
    <w:p><w:r><w:t>Đoạn văn bản không có đánh số Câu.</w:t></w:r></w:p>
  </w:body>
</w:document>"""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("word/document.xml", doc_xml)

    docx_bytes = buf.getvalue()
    parsed = parse_docx_combined(docx_bytes)
    assert len(parsed.items) == 0
    assert read_docx_bytes(docx_bytes).nodes
    raw_md = _serialize_raw_docx_to_markdown(docx_bytes, {})
    assert "Đoạn văn bản không có đánh số Câu." in raw_md


def test_adjacent_omml_runs_emit_spaced_inline_math_delimiters() -> None:
    doc_xml = """<?xml version="1.0" encoding="UTF-8"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
            xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">
  <w:body>
    <w:p>
      <w:pPr><w:jc w:val="right"/></w:pPr>
      <w:r><w:t>Ta có </w:t></w:r>
      <m:oMath><m:r><m:t>x=1</m:t></m:r></m:oMath>
      <m:oMath><m:r><m:t>y=2</m:t></m:r></m:oMath>
      <w:r><w:rPr><w:i/></w:rPr><w:t> xong.</w:t></w:r>
    </w:p>
  </w:body>
</w:document>"""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("word/document.xml", doc_xml)

    doc = read_docx_bytes(buf.getvalue())
    p0 = doc.nodes[0]
    assert p0.align == "right"
    assert "$x=1$ $y=2$" in p0.text
    assert "$$" not in p0.text
    assert any(s.kind == "text" and s.italic for s in p0.segments)
