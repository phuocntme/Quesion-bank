"""End-to-end pure-Python ingestion tests against the 5-exam sample DOCX (105 questions)."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from app.services.ingestion.matcher import parse_docx_combined

SAMPLE_DOCX = (
    Path(__file__).resolve().parents[3]
    / "example-data"
    / "Bo_de_on_tap_CK1_Toan12_ThS_Truong_Tran_Thu_Thuy.docx"
)


def test_sample_docx_parses_all_105_questions_and_catches_known_qa_bugs():
    assert SAMPLE_DOCX.is_file()
    res = parse_docx_combined(SAMPLE_DOCX.read_bytes())

    assert len(res.items) == 105
    assert res.omath_count == 2574
    assert res.drawing_count == 93
    assert len(res.images) <= 62

    by_type = Counter(it.question_type for it in res.items)
    assert by_type == {
        "mcq": 60,
        "true_false": 10,
        "short_answer": 20,
        "essay": 15,
    }

    # All 105 questions matched 3-way (exam + quick key + detailed solution)
    assert all(it.match_status == "matched" for it in res.items)

    # Verify TF statements (40) & Essay sub-questions (45)
    tf_stmts = sum(
        len(it.payload_json.get("statements", []))
        for it in res.items
        if it.question_type == "true_false"
    )
    essay_subs = sum(
        len(it.payload_json.get("sub_questions", []))
        for it in res.items
        if it.question_type == "essay"
    )
    assert tf_stmts == 40
    assert essay_subs == 45

    # Verify MCQ options all have 4 choices and exactly 1 correct answer
    for it in res.items:
        if it.question_type == "mcq":
            opts = it.payload_json["options"]
            assert len(opts) == 4, it.source_label
            assert sum(1 for o in opts if o["is_correct"]) == 1, it.source_label
        elif it.question_type == "true_false":
            stmts = it.payload_json["statements"]
            assert all(s["is_true"] is not None for s in stmts), it.source_label
        elif it.question_type == "short_answer":
            assert it.payload_json["answer_display"], it.source_label

    # Verify grouped_stats_table variants detected (horizontal, %, n=45, [a; b])
    stats_blocks = [
        b
        for it in res.items
        for b in it.stem_blocks + it.solution_blocks
        if b.get("type") == "grouped_stats_table"
    ]
    assert len(stats_blocks) >= 15
    assert any(b.get("value_kind") == "relative_frequency_pct" for b in stats_blocks)
    assert any(
        any(s.get("summary_label") == "n = 45" for s in b.get("series", [])) for b in stats_blocks
    )
    assert any(
        any(g.get("upper_closed") is True for g in b.get("groups", [])) for b in stats_blocks
    )

    # Verify QA Validator flags the two real defects documented in SPEC.md
    by_label = {it.source_label: it for it in res.items}
    d1_p1_c2 = by_label["Đề 1 - Phần I - Câu 2"]
    d2_p1_c12 = by_label["Đề 2 - Phần I - Câu 12"]
    assert any(w["code"] == "LATEX_SUSPECT_TOKEN" for w in d1_p1_c2.warnings_json)
    assert any(w["code"] == "LATEX_SUSPECT_TOKEN" for w in d2_p1_c12.warnings_json)
