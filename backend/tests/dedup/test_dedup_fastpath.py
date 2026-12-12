"""Regression tests for dedup fast-path pruning equivalence and batched DB matching."""

from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import DEFAULT_OWNER_ID, Settings
from app.models.question import Question
from app.services.dedup.service import (
    _prepare_text,
    _score_prepared,
    build_import_duplicate_map,
    compute_similarity,
    find_duplicates_in_batch,
)


def test_score_prepared_pruning_matches_compute_similarity_exactly() -> None:
    """Upper-bound pruning never drops a pair whose unpruned score >= threshold."""
    stems = [
        "",
        "   ",
        "Ngắn",
        "Cho hàm số $y = x^3 - 3x + 1$ đồng biến trên khoảng nào sau đây?",
        "Cho hàm số $y = x^3 - 6x + 2$ đồng biến trên khoảng nào sau đây?",
        "Tìm giá trị lớn nhất của hàm số $f(x) = \\sin x + \\cos x$ trên đoạn $[0; \\pi]$.",
        "Tìm giá trị nhỏ nhất của hàm số $f(x) = 2\\sin x + 3\\cos x$ trên $[0; 2\\pi]$.",
        "Trong không gian $Oxyz$, viết phương trình mặt phẳng đi qua điểm $M(1;2;3)$.",
        "Trong không gian $Oxyz$, viết phương trình mặt cầu tâm $I(4;-1;2)$ bán kính $R=5$.",
        "Một chiếc máy bay bay lên với vận tốc $v = 600$ km/h từ $A$ sau $30$ phút.",
        "Một chiếc máy bay bay lên với vận tốc $v = 750$ km/h từ $A$ sau $45$ phút.",
        "Tính xác suất để chọn được $3$ học sinh nam trong một tổ gồm $6$ nam và $4$ nữ.",
        "Cho hình chóp $S.ABCD$ có đáy là hình vuông cạnh $a$, $SA \\perp (ABCD)$.",
        "Giải bất phương trình $\\log_2(x - 1) > 3$ và tìm tập nghiệm $S$.",
        "Cho cấp số cộng $(u_n)$ có $u_1 = 3$ và công sai $d = 4$. Tìm $u_{10}$.",
    ]
    # Build 15 x 15 = 225 pairs
    for threshold in (0.55, 0.60):
        for txt_a in stems:
            prep_a = _prepare_text(txt_a)
            for txt_b in stems:
                prep_b = _prepare_text(txt_b)
                pruned = _score_prepared(prep_a, prep_b, min_threshold=threshold)
                full_score, full_kind = compute_similarity(txt_a, txt_b)
                if pruned is None:
                    assert full_score < threshold, (
                        f"Pruned pair scored {full_score} >= {threshold}: {txt_a!r} vs {txt_b!r}"
                    )
                else:
                    assert pruned == (full_score, full_kind)


def test_find_duplicates_in_batch_detects_numeric_variants_only() -> None:
    items = [
        ("0", "Cho hàm số $y = x^3 - 3x^2 + 2$ đạt cực tiểu tại điểm $x = 2$."),
        ("1", "Cho hàm số $y = x^3 - 3x^2 + 7$ đạt cực tiểu tại điểm $x = 5$."),
        ("2", "Trong không gian $Oxyz$, tính khoảng cách từ điểm $M(1;2;3)$ tới $(P)$."),
    ]
    hits = find_duplicates_in_batch(items, threshold=0.60)
    assert [h["peer_label"] for h in hits["0"]] == ["1"]
    assert [h["peer_label"] for h in hits["1"]] == ["0"]
    assert "2" not in hits


async def test_build_import_duplicate_map_finds_bank_match_in_single_batch() -> None:
    settings = Settings()
    engine = create_async_engine(settings.database_url, poolclass=NullPool)
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
    except Exception as exc:
        await engine.dispose()
        pytest.skip(f"PostgreSQL 16 not reachable: {exc}")

    sm = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    q_id = uuid.uuid4()
    unique_stem = (
        "[AUDIT-TEST] Tính thể tích khối chóp đều $S.ABCD$ có cạnh đáy $a = 4$, chiều cao $h = 9$."
    )
    async with sm() as db:
        q = Question(
            id=q_id,
            owner_id=DEFAULT_OWNER_ID,
            question_type="mcq",
            cognitive_level="th",
            status="draft",
            stem_blocks=[{"type": "rich_text", "text": unique_stem}],
            payload_json={
                "options": [
                    {
                        "key": "A",
                        "blocks": [{"type": "rich_text", "text": "48"}],
                        "is_correct": True,
                    },
                    {
                        "key": "B",
                        "blocks": [{"type": "rich_text", "text": "16"}],
                        "is_correct": False,
                    },
                ]
            },
            solution_blocks=[],
            search_text=unique_stem,
        )
        db.add(q)
        await db.commit()

        try:
            draft = SimpleNamespace(
                item_index=0,
                exam_index=1,
                part_label="I",
                question_number=1,
                question_type="mcq",
                stem_blocks=[
                    {
                        "type": "rich_text",
                        "text": (
                            "[AUDIT-TEST] Tính thể tích khối chóp đều $S.ABCD$ "
                            "có cạnh đáy $a = 6$, chiều cao $h = 12$."
                        ),
                    }
                ],
            )
            dup_map = await build_import_duplicate_map(db, [draft], threshold=0.60)
            cands = dup_map.get(0, [])
            assert any(
                c.get("source") == "bank" and c.get("question_id") == str(q_id) for c in cands
            )
        finally:
            await db.delete(q)
            await db.commit()

    await engine.dispose()
