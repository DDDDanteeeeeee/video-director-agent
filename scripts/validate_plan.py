from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from board_contract import board_fingerprint, inspect_image
from common import safe_json_write, sha256_file


VALID_MODES = {"aroll", "broll", "pip", "split", "motion-graphic", "mixed", "hold"}
VALID_ENGINES = {"none", "video-shotcraft", "hyperframes", "remotion"}
VALID_BOARD_STATES = {"entry", "hero", "hold", "exit"}
DESIGNED_ASSETS = {"aroll", "designed", "generated"}


def intersects(left: dict, right: dict) -> bool:
    return not (
        left["x"] + left["width"] <= right["x"]
        or right["x"] + right["width"] <= left["x"]
        or left["y"] + left["height"] <= right["y"]
        or right["y"] + right["height"] <= left["y"]
    )


def resolve_asset(plan_path: Path, value: str) -> Path:
    path = Path(value).expanduser()
    return path.resolve() if path.is_absolute() else (plan_path.parent.parent / path).resolve()


def schema_errors(plan: dict[str, Any]) -> list[str]:
    try:
        from jsonschema import Draft202012Validator
    except ImportError as error:
        raise RuntimeError("jsonschema is missing; run scripts/bootstrap.ps1 for this video project") from error
    schema_path = Path(__file__).resolve().parents[1] / "references" / "director-plan.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8-sig"))
    validator = Draft202012Validator(schema)
    rows = []
    for error in sorted(validator.iter_errors(plan), key=lambda item: list(item.absolute_path)):
        location = ".".join(str(part) for part in error.absolute_path) or "$"
        rows.append(f"schema {location}: {error.message}")
    return rows


def load_captions(plan_path: Path, value: Any, errors: list[str]) -> list[dict]:
    if isinstance(value, list):
        return value
    if not isinstance(value, str) or not value.strip():
        return []
    path = resolve_asset(plan_path, value)
    if not path.is_file():
        errors.append(f"caption file does not exist: {value}")
        return []
    if path.suffix.lower() != ".json":
        errors.append("director-plan captions must be inline cues or a JSON cue file; SRT remains a delivery artifact")
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as error:
        errors.append(f"caption JSON is unreadable: {value} ({error})")
        return []
    cues = payload.get("cues") or payload.get("captions") if isinstance(payload, dict) else payload
    if not isinstance(cues, list):
        errors.append("caption JSON must contain a cues/captions list")
        return []
    return cues


def validate_captions(plan_path: Path, value: Any, duration: float, errors: list[str], warnings: list[str]) -> set[str]:
    cues = load_captions(plan_path, value, errors)
    if not cues:
        errors.append("final stage requires non-empty caption cues")
        return set()
    identifiers: set[str] = set()
    previous_end = 0.0
    for index, cue in enumerate(cues):
        prefix = f"captions[{index}]"
        if not isinstance(cue, dict):
            errors.append(f"{prefix} must be an object")
            continue
        identifier = str(cue.get("id") or "").strip()
        if not identifier:
            errors.append(f"{prefix} requires id")
        elif identifier in identifiers:
            errors.append(f"{prefix} duplicates caption id {identifier!r}")
        else:
            identifiers.add(identifier)
        if not str(cue.get("text") or "").strip():
            errors.append(f"{prefix} has empty text")
        try:
            start, end = float(cue["start"]), float(cue["end"])
        except (KeyError, TypeError, ValueError):
            errors.append(f"{prefix} requires numeric start/end")
            continue
        if start < 0 or end <= start or end > duration + 0.05:
            errors.append(f"{prefix} has invalid timing {start:.3f}-{end:.3f}s")
        if start < previous_end - 0.01:
            errors.append(f"{prefix} overlaps the previous caption by {previous_end - start:.3f}s")
        previous_end = max(previous_end, end)
        coverage = cue.get("alignment_coverage")
        if coverage is not None and float(coverage) < 0.85 and cue.get("reviewed") is not True:
            errors.append(f"{prefix} alignment coverage is below 0.85 and has no explicit review")
        elif coverage is not None and float(coverage) < 0.95:
            warnings.append(f"{prefix} alignment coverage is {float(coverage):.2f}; inspect the spoken boundary")
    return identifiers


def validate_representative_sample(plan: dict, beats: list[dict], duration: float, errors: list[str]) -> None:
    sample = plan.get("representative_sample")
    if not isinstance(sample, dict) or sample.get("status") == "pending":
        errors.append("representative_sample must be selected before motion-board approval")
        return
    try:
        start, end = float(sample["start"]), float(sample["end"])
    except (KeyError, TypeError, ValueError):
        errors.append("representative_sample requires numeric start/end")
        return
    length = end - start
    if start < 0 or end > duration + 0.05 or length < 4.0 or length > 8.0:
        errors.append(f"representative_sample must be 4–8 seconds inside the timeline; got {start:.3f}-{end:.3f}s")
    beat_map = {str(beat.get("id")): beat for beat in beats}
    selected = sample.get("beat_ids") or []
    if not selected:
        errors.append("representative_sample.beat_ids must identify the covered beats")
    for beat_id in selected:
        beat = beat_map.get(str(beat_id))
        if not beat:
            errors.append(f"representative_sample references unknown beat {beat_id!r}")
        elif float(beat["end"]) <= start or float(beat["start"]) >= end:
            errors.append(f"representative_sample beat {beat_id!r} does not intersect the sample interval")
    if not str(sample.get("reason") or "").strip():
        errors.append("representative_sample requires a selection reason")
    if not sample.get("risk_coverage"):
        errors.append("representative_sample must cover at least one production risk")


def validate_motion_board(plan_path: Path, plan: dict, beats: list[dict], errors: list[str]) -> int:
    board = plan.get("motion_board")
    if not isinstance(board, dict):
        errors.append("motion_board is required before representative video rendering")
        return 0
    if board.get("status") != "approved":
        errors.append("motion_board.status must be 'approved' after explicit user review")
    if not str(board.get("approval_note") or "").strip():
        errors.append("motion_board.approval_note must record the user's decision")
    approval = board.get("approval")
    if not isinstance(approval, dict):
        errors.append("motion_board.approval must bind the explicit approval to this revision")
    elif approval.get("revision") != board.get("revision"):
        errors.append("motion_board approval revision does not match the current board")

    sheet = str(board.get("sheet") or "").strip()
    if not sheet:
        errors.append("motion_board.sheet is required")
    else:
        try:
            evidence = inspect_image(resolve_asset(plan_path, sheet))
            if evidence["sha256"] != board.get("sheet_sha256"):
                errors.append("motion_board sheet hash does not match the approved artifact")
        except (FileNotFoundError, ValueError) as error:
            errors.append(str(error))

    panels = board.get("panels")
    if not isinstance(panels, list) or not panels:
        errors.append("motion_board.panels must be a non-empty list")
        return 0
    beat_map = {str(beat.get("id") or ""): beat for beat in beats}
    states_by_beat: dict[str, set[str]] = {beat_id: set() for beat_id in beat_map}
    for index, panel in enumerate(panels):
        prefix = f"motion_board.panels[{index}]"
        if not isinstance(panel, dict):
            errors.append(f"{prefix} must be an object")
            continue
        beat_id = str(panel.get("beat_id") or "")
        if beat_id not in beat_map:
            errors.append(f"{prefix} references unknown beat_id {beat_id!r}")
            continue
        state = str(panel.get("state") or "")
        if state not in VALID_BOARD_STATES:
            errors.append(f"{prefix} has unsupported state {state!r}")
        else:
            states_by_beat[beat_id].add(state)
        try:
            evidence = inspect_image(resolve_asset(plan_path, str(panel.get("image") or "")))
            if panel.get("sha256") != evidence["sha256"] or panel.get("width") != evidence["width"] or panel.get("height") != evidence["height"]:
                errors.append(f"{prefix} image evidence changed after board build")
        except (FileNotFoundError, ValueError) as error:
            errors.append(f"{prefix}: {error}")
        if panel.get("review_status") != "approved":
            errors.append(f"{prefix} is not approved")
        if not str(panel.get("note") or "").strip():
            errors.append(f"{prefix} requires a composition/effect note")

    for beat_id, beat in beat_map.items():
        visual = beat.get("visual") or {}
        template = beat.get("template") or {"engine": "none"}
        transition = beat.get("transition_in") or {"type": "cut"}
        required_states = {"hero"}
        if template.get("engine", "none") != "none" or visual.get("mode") in {"pip", "split", "motion-graphic", "mixed"} or transition.get("type", "cut") not in {"cut", "none"}:
            required_states = VALID_BOARD_STATES
        missing = sorted(required_states - states_by_beat.get(beat_id, set()))
        if missing:
            errors.append(f"motion_board beat {beat_id} missing states: {', '.join(missing)}")
    if isinstance(approval, dict):
        try:
            fingerprint, _ = board_fingerprint(plan_path, plan)
            if fingerprint != approval.get("content_sha256"):
                errors.append("motion_board approval hash is stale; plan, sample, panels, or board sheet changed")
        except (FileNotFoundError, ValueError) as error:
            errors.append(f"motion_board fingerprint failed: {error}")
    return len(panels)


def validate(plan_path: Path, stage: str) -> dict[str, Any]:
    plan = json.loads(plan_path.read_text(encoding="utf-8-sig"))
    errors = schema_errors(plan)
    warnings: list[str] = []
    beats = plan.get("beats") if isinstance(plan.get("beats"), list) else []
    composition = plan.get("composition") or {}
    fps = float(composition.get("fps") or 0)
    duration = float(composition.get("duration_seconds") or 0)
    if not composition.get("master_clock"):
        errors.append("timed plan requires composition.master_clock")
    if duration <= 0:
        errors.append("timed plan requires a positive composition.duration_seconds")
    if not beats:
        errors.append("beats must be a non-empty list")
    constraints = plan.get("global_constraints") or {}
    maximum_layers = int(constraints.get("maximum_support_layers", 2))
    caption_zone = constraints.get("caption_safe_zone")
    face_zones = constraints.get("face_safe_zones") or []
    forbidden = [str(value).casefold() for value in constraints.get("forbidden", [])]
    previous_end = 0.0
    transition_run: list[str] = []
    beat_ids: set[str] = set()

    for index, beat in enumerate(beats):
        prefix = str(beat.get("id") or f"beat[{index}]")
        if prefix in beat_ids:
            errors.append(f"duplicate beat id {prefix!r}")
        beat_ids.add(prefix)
        try:
            start, end = float(beat.get("start", -1)), float(beat.get("end", -1))
        except (TypeError, ValueError):
            errors.append(f"{prefix}: invalid start/end")
            continue
        if start < 0 or end <= start or end > duration + 0.05:
            errors.append(f"{prefix}: invalid start/end")
            continue
        if index == 0 and start > 0.05:
            errors.append(f"{prefix}: plan begins late at {start:.3f}s")
        if start < previous_end - 0.001:
            errors.append(f"{prefix}: overlaps previous beat by {previous_end - start:.3f}s")
        elif start - previous_end > 0.25:
            errors.append(f"{prefix}: unexplained timeline gap of {start - previous_end:.3f}s")
        previous_end = end

        anchor, visual = beat.get("anchor") or {}, beat.get("visual") or {}
        try:
            anchor_start, anchor_end = float(anchor["start"]), float(anchor["end"])
            visual_start, visual_end = float(visual["start"]), float(visual["end"])
        except (KeyError, TypeError, ValueError):
            errors.append(f"{prefix}: anchor and visual require numeric start/end")
            continue
        if anchor_start < start or anchor_end > end or anchor_end <= anchor_start:
            errors.append(f"{prefix}: spoken anchor must stay inside its beat")
        if visual_start < start or visual_end > end or visual_end <= visual_start:
            errors.append(f"{prefix}: visual interval must stay inside its beat")
        mode = visual.get("mode")
        if mode not in VALID_MODES:
            errors.append(f"{prefix}: unsupported visual.mode {mode!r}")
        if not str(visual.get("reason") or "").strip():
            errors.append(f"{prefix}: visual mode decision needs a reason")
        if mode not in {"aroll", "hold"}:
            lead_frames = (anchor_start - visual_start) * fps if fps else 0.0
            if lead_frames < -0.5:
                errors.append(f"{prefix}: visual arrives {abs(lead_frames):.1f} frames after spoken anchor")
            elif lead_frames < 4:
                warnings.append(f"{prefix}: recognition lead is only {lead_frames:.1f} frames; preferred 4–8")
            elif lead_frames > 12:
                warnings.append(f"{prefix}: visual arrives {lead_frames:.1f} frames early")
        if int(visual.get("support_layers", 0)) > maximum_layers:
            errors.append(f"{prefix}: support layers exceed maximum {maximum_layers}")

        for overlay_index, overlay in enumerate(visual.get("overlays") or []):
            try:
                if overlay["x"] + overlay["width"] > float(composition.get("width") or 0) or overlay["y"] + overlay["height"] > float(composition.get("height") or 0):
                    errors.append(f"{prefix}: overlay[{overlay_index}] leaves the composition")
                if caption_zone and intersects(overlay, caption_zone) and not overlay.get("allow_overlap_reason"):
                    errors.append(f"{prefix}: overlay[{overlay_index}] intersects caption safe zone")
                for face_index, face in enumerate(face_zones):
                    if intersects(overlay, face) and not overlay.get("allow_overlap_reason"):
                        errors.append(f"{prefix}: overlay[{overlay_index}] intersects face safe zone {face_index}")
            except (KeyError, TypeError):
                errors.append(f"{prefix}: overlay[{overlay_index}] requires numeric x/y/width/height")

        assets = visual.get("assets") or []
        if mode in {"broll", "pip", "split", "mixed"} and not assets:
            errors.append(f"{prefix}: {mode} requires at least one declared asset")
        for asset_index, asset in enumerate(assets):
            asset_prefix = f"{prefix}: asset[{asset_index}]"
            if mode in {"broll", "pip", "split", "mixed"}:
                for field in ("provenance", "license"):
                    if not str(asset.get(field) or "").strip():
                        errors.append(f"{asset_prefix} lacks {field}")
                if asset.get("quality_review") != "approved":
                    errors.append(f"{asset_prefix} quality_review must be approved")
                if asset.get("watermark_review") != "clear":
                    errors.append(f"{asset_prefix} watermark_review must be clear")
            path_value = str(asset.get("path") or "")
            if stage == "final" and path_value and path_value not in DESIGNED_ASSETS:
                resolved = resolve_asset(plan_path, path_value)
                if not resolved.is_file():
                    errors.append(f"{asset_prefix} does not exist: {path_value}")
                elif not asset.get("sha256"):
                    errors.append(f"{asset_prefix} requires sha256 at final stage")
                elif sha256_file(resolved) != asset.get("sha256"):
                    errors.append(f"{asset_prefix} hash changed after selection")

        template = beat.get("template") or {"engine": "none"}
        engine = template.get("engine", "none")
        if engine not in VALID_ENGINES:
            errors.append(f"{prefix}: unsupported template engine {engine!r}")
        if not str(template.get("reason") or "").strip():
            errors.append(f"{prefix}: template decision needs a reason, including engine=none")
        if engine == "video-shotcraft":
            for field in ("recipe", "style", "recipe_source", "demo_source", "preserved_invariants"):
                if not template.get(field):
                    errors.append(f"{prefix}: Video Shotcraft template missing {field}")
            if stage == "final":
                for field in ("recipe_source", "demo_source"):
                    value = template.get(field)
                    if value and not resolve_asset(plan_path, value).is_file():
                        errors.append(f"{prefix}: {field} does not exist: {value}")

        transition = beat.get("transition_in") or {}
        transition_type = str(transition.get("type", "cut"))
        if transition_type not in {"cut", "none"} and not str(transition.get("motivation") or "").strip():
            errors.append(f"{prefix}: transition {transition_type!r} lacks motivation")
        transition_run.append(transition_type)
        if len(transition_run) >= 3 and len(set(transition_run[-3:])) == 1 and transition_type not in {"cut", "none"}:
            warnings.append(f"{prefix}: transition {transition_type!r} repeats three times consecutively")
        searchable = json.dumps(beat, ensure_ascii=False).casefold()
        for term in forbidden:
            if term and term in searchable:
                errors.append(f"{prefix}: contains forbidden mechanism {term!r}")

    if beats and abs(previous_end - duration) > 0.20:
        errors.append(f"plan ends at {previous_end:.3f}s but composition duration is {duration:.3f}s")
    board_panels = 0
    if stage in {"board", "final"}:
        validate_representative_sample(plan, beats, duration, errors)
        board_panels = validate_motion_board(plan_path, plan, beats, errors)
    if stage == "final":
        caption_ids = validate_captions(plan_path, plan.get("captions"), duration, errors, warnings)
        for beat in beats:
            for identifier in beat.get("caption_ids") or []:
                if identifier not in caption_ids:
                    errors.append(f"{beat.get('id')}: references unknown caption id {identifier!r}")

    return {"status": "pass" if not errors else "fail", "stage": stage, "plan": str(plan_path), "beats": len(beats), "board_panels": board_panels, "errors": errors, "warnings": warnings}


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate the Video Director plan contract.")
    parser.add_argument("plan", type=Path)
    parser.add_argument("--stage", choices=("plan", "board", "final"), default="plan")
    parser.add_argument("--json-out", type=Path)
    args = parser.parse_args()
    plan_path = args.plan.expanduser().resolve()
    result = validate(plan_path, args.stage)
    if args.json_out:
        safe_json_write(args.json_out.expanduser().resolve(), result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "pass" else 2


if __name__ == "__main__":
    raise SystemExit(main())
