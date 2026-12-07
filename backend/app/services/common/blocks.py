"""Shared ContentBlock & Question payload helpers for figure_ref scanning and rewriting."""

from __future__ import annotations

import uuid
from collections.abc import Callable, Iterator
from typing import Any

from app.models.asset import Asset


def has_substantive_blocks(blocks: list[dict[str, Any]]) -> bool:
    """Return True if a ContentBlock list has non-empty text, figure, or table content."""
    for b in blocks:
        btype = b.get("type")
        if btype == "rich_text" and str(b.get("text", "")).strip():
            return True
        if btype == "figure_ref" and (b.get("asset_id") or b.get("asset_sha256") or b.get("url")):
            return True
        if btype == "grouped_stats_table" and (b.get("groups") or b.get("series")):
            return True
        if btype == "generic_table" and (b.get("headers") or b.get("rows")):
            return True
    return False


def _iter_payload_block_lists(
    payload_json: dict[str, Any] | None,
) -> Iterator[list[dict[str, Any]]]:
    payload = payload_json or {}
    for opt in payload.get("options") or []:
        if isinstance(opt, dict):
            yield opt.get("blocks") or []
    for stmt in payload.get("statements") or []:
        if isinstance(stmt, dict):
            yield stmt.get("blocks") or []
            yield stmt.get("explanation_blocks") or []
    for sub in payload.get("sub_questions") or []:
        if isinstance(sub, dict):
            yield sub.get("prompt_blocks") or []
            yield sub.get("solution_blocks") or []


def _map_payload_block_lists(
    payload: dict[str, Any],
    transform: Callable[[list[dict[str, Any]]], list[dict[str, Any]]],
) -> dict[str, Any]:
    out = dict(payload)
    if "options" in out:
        out["options"] = [
            {**opt, "blocks": transform(opt.get("blocks", []))} for opt in out["options"]
        ]
    if "statements" in out:
        out["statements"] = [
            {
                **stmt,
                "blocks": transform(stmt.get("blocks", [])),
                "explanation_blocks": transform(stmt.get("explanation_blocks", [])),
            }
            for stmt in out["statements"]
        ]
    if "sub_questions" in out:
        out["sub_questions"] = [
            {
                **sub,
                "prompt_blocks": transform(sub.get("prompt_blocks", [])),
                "solution_blocks": transform(sub.get("solution_blocks", [])),
            }
            for sub in out["sub_questions"]
        ]
    return out


def collect_asset_refs_from_blocks(
    blocks: list[dict[str, Any]],
    asset_ids: set[uuid.UUID],
    asset_shas: set[str],
) -> None:
    """Collect valid UUID asset_ids and non-empty asset_sha256 strings from figure_ref blocks."""
    for block in blocks:
        if block.get("type") != "figure_ref":
            continue
        raw_id = block.get("asset_id")
        if raw_id:
            try:
                asset_ids.add(uuid.UUID(str(raw_id)))
            except ValueError:
                pass
        sha = block.get("asset_sha256")
        if isinstance(sha, str) and sha.strip():
            asset_shas.add(sha.strip())


def collect_asset_ids(
    stem_blocks: list[dict[str, Any]],
    payload_json: dict[str, Any],
    solution_blocks: list[dict[str, Any]],
) -> set[uuid.UUID]:
    """Collect all valid asset UUIDs referenced across stem, payload, and solution blocks."""
    ids: set[uuid.UUID] = set()
    shas: set[str] = set()
    collect_asset_refs_from_blocks(stem_blocks, ids, shas)
    for block_list in _iter_payload_block_lists(payload_json):
        collect_asset_refs_from_blocks(block_list, ids, shas)
    collect_asset_refs_from_blocks(solution_blocks, ids, shas)
    return ids


def collect_question_asset_refs(
    q: Any,
    asset_ids: set[uuid.UUID],
    asset_shas: set[str],
) -> None:
    """Collect all asset UUIDs and SHA-256 refs from a Question or draft object."""
    collect_asset_refs_from_blocks(q.stem_blocks or [], asset_ids, asset_shas)
    collect_asset_refs_from_blocks(q.solution_blocks or [], asset_ids, asset_shas)
    for block_list in _iter_payload_block_lists(q.payload_json):
        collect_asset_refs_from_blocks(block_list, asset_ids, asset_shas)


def blocks_reference_shas(blocks: list[dict[str, Any]], target_shas: set[str]) -> bool:
    """Return True if any figure_ref block references a SHA-256 in target_shas."""
    for block in blocks:
        if block.get("type") == "figure_ref":
            sha = block.get("asset_sha256")
            if isinstance(sha, str) and sha in target_shas:
                return True
    return False


def question_references_shas(q: Any, target_shas: set[str]) -> bool:
    """Return True if any block in stem, solution, or payload references target_shas."""
    if blocks_reference_shas(q.stem_blocks or [], target_shas):
        return True
    if blocks_reference_shas(q.solution_blocks or [], target_shas):
        return True
    for block_list in _iter_payload_block_lists(q.payload_json):
        if blocks_reference_shas(block_list, target_shas):
            return True
    return False


def rewrite_blocks_assets(
    blocks: list[dict[str, Any]],
    asset_map: dict[str, Asset],
) -> list[dict[str, Any]]:
    """Populate figure_ref asset_id and /media/ url from SHA-256 asset map."""
    updated: list[dict[str, Any]] = []
    for block in blocks:
        b = dict(block)
        if b.get("type") == "figure_ref":
            sha = b.get("asset_sha256")
            if sha and sha in asset_map:
                asset = asset_map[sha]
                b["asset_id"] = str(asset.id)
                if asset.file_path:
                    b["url"] = f"/media/{asset.file_path}"
        updated.append(b)
    return updated


def rewrite_payload_assets(
    payload: dict[str, Any],
    asset_map: dict[str, Asset],
) -> dict[str, Any]:
    """Rewrite figure_ref blocks across all nested payload block lists."""
    return _map_payload_block_lists(payload, lambda blks: rewrite_blocks_assets(blks, asset_map))


def inject_asset_urls_in_blocks(
    blocks: list[dict[str, Any]],
    assets_by_id: dict[str, Asset],
) -> list[dict[str, Any]]:
    """Inject media URLs, asset_kind, spec_json, and rendered_svg_url onto figure_ref blocks."""
    out: list[dict[str, Any]] = []
    for b in blocks:
        nb = dict(b)
        if nb.get("type") == "figure_ref" and nb.get("asset_id"):
            asset = assets_by_id.get(str(nb["asset_id"]))
            if asset is not None:
                if not nb.get("url") and asset.file_path:
                    nb["url"] = f"/media/{asset.file_path}"
                nb["asset_kind"] = asset.kind
                if (
                    asset.kind in ("variation_table", "function_plot_2d")
                    and asset.spec_json is not None
                ):
                    nb["spec_json"] = asset.spec_json
                if asset.rendered_svg_path:
                    nb["rendered_svg_url"] = f"/media/{asset.rendered_svg_path}"
        out.append(nb)
    return out


def inject_asset_urls_in_payload(
    payload: dict[str, Any],
    assets_by_id: dict[str, Asset],
) -> dict[str, Any]:
    """Inject asset URLs and figure specs across all nested payload block lists."""
    return _map_payload_block_lists(
        payload, lambda blks: inject_asset_urls_in_blocks(blks, assets_by_id)
    )
