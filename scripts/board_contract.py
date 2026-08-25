from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from PIL import Image, UnidentifiedImageError

from common import sha256_file


def resolve_run_path(plan_path: Path, value: str) -> Path:
    path = Path(value).expanduser()
    return path.resolve() if path.is_absolute() else (plan_path.parent.parent / path).resolve()


def relative_run_path(plan_path: Path, path: Path) -> str:
    run_root = plan_path.parent.parent.resolve()
    resolved = path.expanduser().resolve()
    try:
        return resolved.relative_to(run_root).as_posix()
    except ValueError:
        return str(resolved)


def inspect_image(path: Path) -> dict[str, Any]:
    resolved = path.expanduser().resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"Image does not exist: {resolved}")
    try:
        with Image.open(resolved) as image:
            image.verify()
        with Image.open(resolved) as image:
            width, height = image.size
            image_format = image.format
    except (UnidentifiedImageError, OSError) as error:
        raise ValueError(f"Image is not decodable: {resolved} ({error})") from error
    if width < 16 or height < 16:
        raise ValueError(f"Image is too small to review: {resolved} ({width}x{height})")
    return {
        "sha256": sha256_file(resolved),
        "width": width,
        "height": height,
        "format": image_format,
    }


def canonical_hash(payload: Any) -> str:
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest().upper()


def board_fingerprint(plan_path: Path, plan: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    board = plan.get("motion_board") or {}
    sheet_path = resolve_run_path(plan_path, str(board.get("sheet") or ""))
    sheet = inspect_image(sheet_path)
    panels = []
    for panel in board.get("panels") or []:
        image_path = resolve_run_path(plan_path, str(panel.get("image") or ""))
        image = inspect_image(image_path)
        panels.append(
            {
                "beat_id": panel.get("beat_id"),
                "state": panel.get("state"),
                "image": relative_run_path(plan_path, image_path),
                "image_sha256": image["sha256"],
                "note": panel.get("note"),
                "template_recipe": panel.get("template_recipe"),
                "asset_labels": panel.get("asset_labels") or [],
                "review_status": panel.get("review_status"),
            }
        )
    payload = {
        "schema_version": plan.get("schema_version"),
        "project_id": plan.get("project_id"),
        "composition": plan.get("composition"),
        "global_constraints": plan.get("global_constraints"),
        "representative_sample": plan.get("representative_sample"),
        "beats": plan.get("beats"),
        "board_revision": board.get("revision"),
        "sheet": {
            "path": relative_run_path(plan_path, sheet_path),
            "sha256": sheet["sha256"],
        },
        "panels": panels,
    }
    return canonical_hash(payload), {"sheet": sheet, "panels": panels}
