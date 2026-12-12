"""Offline pg_trgm + #NUM normalized LaTeX shingle + optional Tier-2 embedding dedup engine."""

from __future__ import annotations

import difflib
import math
import re
import unicodedata
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.exam import Exam, ExamItem, ExamSection
from app.models.question import Question
from app.schemas.blocks import extract_blocks_text
from app.schemas.dedup import DuplicateCandidateOut, ExamDuplicatePairOut, MatchKind

_LATEX_STYLE_RE = re.compile(
    r"\\(?:mathrm|mathbf|mathit|textbf|textit|text|left|right|displaystyle|limits)\b"
)
_LATEX_BRACES_RE = re.compile(r"[\\{}()\[\]^_]")
_NUMBER_RE = re.compile(r"\b\d+(?:[.,:/]\d+)?\b")
_WORD_RE = re.compile(r"#[a-z]+|[a-zà-ỹ0-9]+", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class _PreparedText:
    """Precomputed normalized form, shingles, and word set for fast similarity checks."""

    raw_lower: str
    norm: str
    norm_len: int
    shingles: frozenset[str]
    words: frozenset[str]
    preview: str


def normalize_math_for_dedup(text: str) -> str:
    """Normalize Vietnamese prose & LaTeX, replacing concrete numbers with #NUM placeholders."""
    s = unicodedata.normalize("NFC", text or "").lower()
    s = s.replace(r"\dfrac", r"\frac").replace(r"\cfrac", r"\frac")
    s = s.replace("$$", " ").replace("$", " ")
    s = _LATEX_STYLE_RE.sub(" ", s)
    s = _LATEX_BRACES_RE.sub(" ", s)
    s = _NUMBER_RE.sub(" #NUM ", s)
    tokens = _WORD_RE.findall(s)
    return " ".join(tokens)


def build_shingles(norm_text: str, k: int = 3) -> set[str]:
    """Build overlapping word k-shingles (and character 5-gram fallback for short inputs)."""
    words = norm_text.split()
    if len(words) >= k:
        return {" ".join(words[i : i + k]) for i in range(len(words) - k + 1)}
    compact = norm_text.replace(" ", "")
    if len(compact) >= 5:
        return {compact[i : i + 5] for i in range(len(compact) - 4)}
    return set(words)


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b, strict=False))
    na = math.sqrt(sum(a * a for a in vec_a))
    nb = math.sqrt(sum(b * b for b in vec_b))
    if na <= 1e-12 or nb <= 1e-12:
        return 0.0
    return max(0.0, min(1.0, dot / (na * nb)))


def _prepare_text(text: str, *, preview_limit: int = 140) -> _PreparedText:
    raw = text or ""
    norm = normalize_math_for_dedup(raw)
    shingles = frozenset(build_shingles(norm, k=3)) if norm else frozenset()
    words = frozenset(norm.split()) if norm else frozenset()
    preview = " ".join(raw.splitlines()[:2])[:preview_limit]
    return _PreparedText(
        raw_lower=raw.strip().lower(),
        norm=norm,
        norm_len=len(norm),
        shingles=shingles,
        words=words,
        preview=preview,
    )


def _score_prepared(
    a: _PreparedText,
    b: _PreparedText,
    *,
    min_threshold: float | None = None,
    emb_a: list[float] | None = None,
    emb_b: list[float] | None = None,
) -> tuple[float, MatchKind] | None:
    """Compare two prepared texts, skipping expensive SequenceMatcher when provably below cutoff."""
    if not a.norm or not b.norm:
        if min_threshold is not None and 0.0 < min_threshold:
            return None
        return (0.0, "near_duplicate")
    if a.raw_lower == b.raw_lower:
        return 1.0, "exact"
    if a.norm == b.norm:
        return 0.96, "near_duplicate"

    len_sa, len_sb = len(a.shingles), len(b.shingles)
    if len_sa or len_sb:
        inter_s = len(a.shingles & b.shingles)
        shingle_jacc = inter_s / float(max(1, len_sa + len_sb - inter_s))
    else:
        shingle_jacc = 0.0

    len_wa, len_wb = len(a.words), len(b.words)
    if len_wa or len_wb:
        inter_w = len(a.words & b.words)
        bag_jacc = inter_w / float(max(1, len_wa + len_wb - inter_w))
    else:
        bag_jacc = 0.0

    # Exact mathematical upper bound on SequenceMatcher.ratio() skips ~99% of non-matches safely.
    if min_threshold is not None and not (emb_a and emb_b):
        denom = a.norm_len + b.norm_len
        max_seq = (2.0 * min(a.norm_len, b.norm_len) / denom) if denom else 0.0
        upper = max(
            0.55 * shingle_jacc + 0.45 * max_seq,
            0.40 * shingle_jacc + 0.35 * bag_jacc + 0.25 * max_seq,
        )
        if upper < min_threshold - 1e-4:
            return None

    seq_ratio = difflib.SequenceMatcher(None, a.norm, b.norm, autojunk=False).ratio()
    structural_score = max(
        0.55 * shingle_jacc + 0.45 * seq_ratio,
        0.40 * shingle_jacc + 0.35 * bag_jacc + 0.25 * seq_ratio,
    )

    if emb_a and emb_b:
        cos = _cosine_similarity(emb_a, emb_b)
        if cos > structural_score + 0.08:
            return round(cos, 4), "semantic"

    return round(structural_score, 4), "near_duplicate"


def compute_similarity(
    text_a: str,
    text_b: str,
    *,
    emb_a: list[float] | None = None,
    emb_b: list[float] | None = None,
) -> tuple[float, MatchKind]:
    """Compute structural + textual similarity score [0..1] and match kind."""
    res = _score_prepared(
        _prepare_text(text_a),
        _prepare_text(text_b),
        min_threshold=None,
        emb_a=emb_a,
        emb_b=emb_b,
    )
    return res if res is not None else (0.0, "near_duplicate")


async def find_duplicates_for_text(
    db: AsyncSession,
    text: str,
    *,
    question_type: str | None = None,
    exclude_ids: set[uuid.UUID] | None = None,
    threshold: float = 0.55,
    limit: int = 5,
    query_embedding: list[float] | None = None,
) -> list[DuplicateCandidateOut]:
    """Query PostgreSQL candidates via pg_trgm/same-type pre-filter and rank near-duplicates."""
    raw = (text or "").strip()
    if len(raw) < 6:
        return []

    stmt = select(Question).where(Question.status != "archived")
    if exclude_ids:
        stmt = stmt.where(~Question.id.in_(exclude_ids))
    if question_type:
        stmt = stmt.where(
            or_(
                Question.question_type == question_type,
                func.similarity(Question.search_text, raw) >= 0.15,
            )
        )

    stmt = stmt.order_by(func.similarity(Question.search_text, raw).desc()).limit(300)
    rows = list((await db.execute(stmt)).scalars().all())

    prep_q = _prepare_text(raw, preview_limit=180)
    candidates: list[DuplicateCandidateOut] = []
    for row in rows:
        emb_b = row.embedding_json if isinstance(row.embedding_json, list) else None
        prep_row = _prepare_text(row.search_text, preview_limit=180)
        scored = _score_prepared(
            prep_q,
            prep_row,
            min_threshold=threshold,
            emb_a=query_embedding,
            emb_b=emb_b,
        )
        if scored is None:
            continue
        score, kind = scored
        if score >= threshold:
            candidates.append(
                DuplicateCandidateOut(
                    question_id=row.id,
                    code=row.code,
                    question_type=row.question_type,
                    similarity=score,
                    match_kind=kind,
                    stem_preview=prep_row.preview,
                )
            )

    candidates.sort(key=lambda c: c.similarity, reverse=True)
    return candidates[:limit]


async def find_duplicates_for_question(
    db: AsyncSession,
    question_id: uuid.UUID,
    *,
    threshold: float = 0.55,
    limit: int = 8,
) -> list[DuplicateCandidateOut]:
    """Find near-duplicate questions in bank for an existing Question."""
    q = await db.get(Question, question_id)
    if q is None:
        raise NotFoundError("Không tìm thấy câu hỏi.")
    emb = q.embedding_json if isinstance(q.embedding_json, list) else None
    return await find_duplicates_for_text(
        db,
        q.search_text,
        question_type=q.question_type,
        exclude_ids={q.id},
        threshold=threshold,
        limit=limit,
        query_embedding=emb,
    )


def find_duplicates_in_batch(
    items: list[tuple[str, str]],
    *,
    threshold: float = 0.60,
) -> dict[str, list[dict[str, Any]]]:
    """Find pairwise near-duplicates within a single batch [(key, text), ...]."""
    hits: dict[str, list[dict[str, Any]]] = {}
    prepared = [(key, _prepare_text(txt, preview_limit=140)) for key, txt in items]
    n = len(prepared)
    for i in range(n):
        key_a, prep_a = prepared[i]
        for j in range(i + 1, n):
            key_b, prep_b = prepared[j]
            scored = _score_prepared(prep_a, prep_b, min_threshold=threshold)
            if scored is None:
                continue
            score, kind = scored
            if score >= threshold:
                hits.setdefault(key_a, []).append(
                    {
                        "peer_label": key_b,
                        "similarity": score,
                        "match_kind": kind,
                        "source": "batch",
                        "stem_preview": prep_b.preview,
                    }
                )
                hits.setdefault(key_b, []).append(
                    {
                        "peer_label": key_a,
                        "similarity": score,
                        "match_kind": kind,
                        "source": "batch",
                        "stem_preview": prep_a.preview,
                    }
                )
    for vals in hits.values():
        vals.sort(key=lambda x: x["similarity"], reverse=True)
    return hits


async def check_exam_duplicates(
    db: AsyncSession,
    exam_id: uuid.UUID,
    *,
    threshold: float = 0.58,
) -> list[ExamDuplicatePairOut]:
    """Check all question pairs inside an Exam for exact or near-duplicate overlap."""
    exam = await db.get(Exam, exam_id)
    if exam is None:
        raise NotFoundError("Không tìm thấy đề thi.")

    sec_res = await db.execute(
        select(ExamSection)
        .where(ExamSection.exam_id == exam_id)
        .order_by(ExamSection.order_index.asc())
    )
    sec_map = {s.id: s for s in sec_res.scalars().all()}

    item_res = await db.execute(
        select(ExamItem).where(ExamItem.exam_id == exam_id).order_by(ExamItem.order_index.asc())
    )
    items = list(item_res.scalars().all())
    if len(items) < 2:
        return []

    q_ids = {it.question_id for it in items}
    q_res = await db.execute(select(Question).where(Question.id.in_(q_ids)))
    q_map = {q.id: q for q in q_res.scalars().all()}

    ordered: list[tuple[str, Question]] = []
    sec_counters: dict[uuid.UUID, int] = {}
    items.sort(
        key=lambda it: (
            sec_map.get(it.section_id).order_index if it.section_id in sec_map else 0,
            it.order_index,
        )
    )
    for it in items:
        q = q_map.get(it.question_id)
        if q is None:
            continue
        sec_counters[it.section_id] = sec_counters.get(it.section_id, 0) + 1
        part = sec_map[it.section_id].part_label if it.section_id in sec_map else "?"
        label = f"Phần {part} - Câu {sec_counters[it.section_id]}"
        ordered.append((label, q))

    pairs: list[ExamDuplicatePairOut] = []
    for i in range(len(ordered)):
        lbl_a, qa = ordered[i]
        emb_a = qa.embedding_json if isinstance(qa.embedding_json, list) else None
        for j in range(i + 1, len(ordered)):
            lbl_b, qb = ordered[j]
            emb_b = qb.embedding_json if isinstance(qb.embedding_json, list) else None
            score, kind = compute_similarity(
                qa.search_text,
                qb.search_text,
                emb_a=emb_a,
                emb_b=emb_b,
            )
            if score >= threshold:
                pairs.append(
                    ExamDuplicatePairOut(
                        question_a_id=qa.id,
                        question_b_id=qb.id,
                        question_a_label=lbl_a,
                        question_b_label=lbl_b,
                        similarity=score,
                        match_kind=kind,
                        preview_a=" ".join(qa.search_text.splitlines()[:2])[:140],
                        preview_b=" ".join(qb.search_text.splitlines()[:2])[:140],
                    )
                )

    pairs.sort(key=lambda p: p.similarity, reverse=True)
    return pairs


async def build_import_duplicate_map(
    db: AsyncSession,
    drafts: list[Any],
    *,
    threshold: float = 0.60,
) -> dict[int, list[dict[str, Any]]]:
    """Scan imported drafts against both each other and existing Questions in PostgreSQL."""
    if not drafts:
        return {}

    batch_inputs: list[tuple[str, str]] = []
    texts_by_idx: dict[int, str] = {}
    prep_by_idx: dict[int, _PreparedText] = {}
    label_by_idx: dict[int, str] = {}
    for d in drafts:
        stem_txt = extract_blocks_text(getattr(d, "stem_blocks", []) or [])
        texts_by_idx[d.item_index] = stem_txt
        prep_by_idx[d.item_index] = _prepare_text(stem_txt, preview_limit=180)
        lbl = f"Đề {d.exam_index} · P.{d.part_label} · Câu {d.question_number}"
        label_by_idx[d.item_index] = lbl
        batch_inputs.append((str(d.item_index), stem_txt))

    batch_hits = find_duplicates_in_batch(batch_inputs, threshold=threshold)
    out: dict[int, list[dict[str, Any]]] = {}

    # Load compact bank index in a single query when bank size is bounded (avoids N SQL round-trips)
    bank_count = int(
        (
            await db.execute(select(func.count(Question.id)).where(Question.status != "archived"))
        ).scalar_one()
    )
    bank_prepared: list[tuple[uuid.UUID, str | None, str, _PreparedText]] | None = None
    if 0 < bank_count <= 3000:
        bank_rows = (
            await db.execute(
                select(
                    Question.id,
                    Question.code,
                    Question.question_type,
                    Question.search_text,
                ).where(Question.status != "archived")
            )
        ).all()
        bank_prepared = [
            (rid, rcode, rqtype, _prepare_text(rtext, preview_limit=180))
            for rid, rcode, rqtype, rtext in bank_rows
            if rtext
        ]

    for d in drafts:
        cands: list[dict[str, Any]] = []
        for bh in batch_hits.get(str(d.item_index), []):
            peer_idx = int(bh["peer_label"])
            cands.append(
                {
                    "question_id": None,
                    "peer_label": label_by_idx.get(peer_idx, bh["peer_label"]),
                    "similarity": bh["similarity"],
                    "match_kind": bh["match_kind"],
                    "source": "batch",
                    "stem_preview": bh["stem_preview"],
                }
            )
        prep_d = prep_by_idx[d.item_index]
        if bank_count > 0 and len(prep_d.raw_lower) >= 6:
            if bank_prepared is not None:
                db_hits: list[DuplicateCandidateOut] = []
                for rid, rcode, rqtype, prep_r in bank_prepared:
                    # Superset of the old SQL candidate filter (removes top-300 limit and admits
                    # any cross-type pair sharing >= 1 normalized word instead of pg_trgm >= 0.15),
                    # while enforcing the exact same final `score >= threshold` cutoff below.
                    if rqtype != d.question_type and not (prep_d.words & prep_r.words):
                        continue
                    scored = _score_prepared(prep_d, prep_r, min_threshold=threshold)
                    if scored is None:
                        continue
                    score, kind = scored
                    if score >= threshold:
                        db_hits.append(
                            DuplicateCandidateOut(
                                question_id=rid,
                                code=rcode,
                                question_type=rqtype,
                                similarity=score,
                                match_kind=kind,
                                stem_preview=prep_r.preview,
                            )
                        )
                db_hits.sort(key=lambda c: c.similarity, reverse=True)
                db_hits = db_hits[:3]
            else:
                db_hits = await find_duplicates_for_text(
                    db,
                    texts_by_idx[d.item_index],
                    question_type=d.question_type,
                    threshold=threshold,
                    limit=3,
                )
            for hit in db_hits:
                cands.append(
                    {
                        "question_id": str(hit.question_id),
                        "code": hit.code,
                        "peer_label": hit.code or str(hit.question_id)[:8],
                        "similarity": hit.similarity,
                        "match_kind": hit.match_kind,
                        "source": "bank",
                        "stem_preview": hit.stem_preview,
                    }
                )
        if cands:
            cands.sort(key=lambda x: x["similarity"], reverse=True)
            out[d.item_index] = cands[:5]
    return out
