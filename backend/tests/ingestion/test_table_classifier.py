"""Tests for DOCX table classifier (horizontal/vertical grouped stats, %, n=45, [a; b], keys)."""

from __future__ import annotations

from app.services.ingestion.docx_reader import TableCellNode, TableNode
from app.services.ingestion.table_classifier import classify_table


def _make_table(rows_text: list[list[str]]) -> TableNode:
    return TableNode(
        rows=[[TableCellNode(text=cell, plain_text=cell) for cell in row] for row in rows_text],
        plain_text="\n".join("\t".join(r) for r in rows_text),
    )


def test_classify_horizontal_with_summary_and_closed_interval():
    # Matches Đ5 P.III C3 style: OMML intervals + summary column n=45 + closed [8; 10]
    tbl = _make_table(
        [
            ["Điểm thi", "$[0;2)$", "$[2;4)$", "$[4;6)$", "$[6;8)$", "$[8;10]$", ""],
            ["Lớp 12A1", "3", "5", "17", "15", "5", "n=45"],
            ["Lớp 12A2", "2", "8", "15", "14", "6", "n=45"],
        ]
    )
    res = classify_table(tbl)
    assert res.kind == "grouped_stats_table"
    assert res.block is not None
    assert res.block["orientation"] == "horizontal"
    assert res.block["groups"][-1]["label"] == "[8; 10]"
    assert res.block["groups"][-1]["upper_closed"] is True
    assert res.block["series"][0]["summary_label"] == "n = 45"
    assert res.block["series"][1]["values"] == [2.0, 8.0, 15.0, 14.0, 6.0]


def test_classify_horizontal_with_midpoint_row_and_pct():
    tbl = _make_table(
        [
            ["Thời gian (giờ)", "[0;1)", "[1;2)", "[2;3)", "[3;4)", "[4;5]"],
            ["Giá trị đại diện", "0,5", "1,5", "2,5", "3,5", "4,5"],
            ["Tần số tương đối", "10%", "25%", "35%", "20%", "10%"],
        ]
    )
    res = classify_table(tbl)
    assert res.kind == "grouped_stats_table"
    assert res.block is not None
    assert res.block["value_kind"] == "relative_frequency_pct"
    assert res.block["unit_suffix"] == "%"
    assert res.block["show_midpoints"] is True
    assert res.block["midpoints"] == [0.5, 1.5, 2.5, 3.5, 4.5]
    assert res.block["series"][0]["values"] == [10.0, 25.0, 35.0, 20.0, 10.0]


def test_classify_vertical_grouped_stats_table():
    tbl = _make_table(
        [
            ["Thời gian ngủ (phút)", "Số ngày (Bệnh nhân A)", "Tần số tương đối (%)"],
            ["[180; 240)", "2", "6,7%"],
            ["[240; 300)", "9", "30%"],
            ["[300; 360)", "12", "40%"],
            ["[360; 420]", "7", "23,3%"],
            ["Tổng", "n = 30", "100%"],
        ]
    )
    res = classify_table(tbl)
    assert res.kind == "grouped_stats_table"
    assert res.block is not None
    assert res.block["orientation"] == "vertical"
    assert res.block["value_kind"] == "relative_frequency_pct"
    assert res.block["groups"][-1]["upper_closed"] is True
    assert res.block["series"][0]["summary_label"] == "n = 30"
    assert res.block["series"][1]["values"] == [6.7, 30.0, 40.0, 23.3]


def test_classify_answer_keys_and_exam_header():
    hdr = _make_table([["BỘ ĐỀ ÔN TẬP", "ĐỀ SỐ 3\nMôn: Toán 12"]])
    assert classify_table(hdr).kind == "exam_header"
    assert classify_table(hdr).exam_index == 3

    mcq = _make_table([["Câu", "1", "2", "3"], ["Chọn", "A", "D", "C"]])
    r_mcq = classify_table(mcq)
    assert r_mcq.kind == "answer_key_mcq"
    assert r_mcq.answers == {1: "A", 2: "D", 3: "C"}

    tf = _make_table(
        [
            ["Câu", "Ý a)", "Ý b)", "Ý c)", "Ý d)"],
            ["1", "Đúng", "Sai", "Đúng", "Sai"],
        ]
    )
    r_tf = classify_table(tf)
    assert r_tf.kind == "answer_key_tf"
    assert r_tf.answers == {1: {"a": True, "b": False, "c": True, "d": False}}

    sa = _make_table([["Câu", "1", "2"], ["Đáp án", "-0,2", "1200"]])
    r_sa = classify_table(sa)
    assert r_sa.kind == "answer_key_short"
    assert r_sa.answers == {1: "-0,2", 2: "1200"}
