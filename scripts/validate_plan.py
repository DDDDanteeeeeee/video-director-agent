from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from common import safe_json_write


VALID_MODES = {"aroll", "broll", "pip", "split", "motion-graphic", "mixed", "hold"}
VALID_ENGINES = {"none", "video-shotcraft", "hyperframes", "remotion"}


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


def validate(plan_path: Path, stage: str) -> dict[str, Any]:
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    errors: list[str] = []
    warnings: list[str] = []
    beats = plan.get("beats")
    composition = plan.get("composition") or {}
    fps = float(composition.get("fps") or 0)
    duration = float(composition.get("duration_seconds") or 0)
    if not fps or not duration:
        errors.append("composition.fps and composition.duration_seconds must be positive")
    if not isinstance(beats, list) or not beats:
        errors.append("beats must be a non-empty list")
        beats = []

    constraints = plan.get("global_constraints") or {}
    maximum_layers = int(constraints.get("maximum_support_layers", 2))
    caption_zone = constraints.get("caption_safe_zone")
    face_zones = constraints.get("face_safe_zones") or []
    forbidden = [str(value).casefold() for value in constraints.get("forbidden", [])]
    previous_end = 0.0
    transition_run: list[str] = []

    for index, beat in enumerate(beats):
        prefix = str(beat.get("id") or f"beat[{index}]")
        start = float(beat.get("start", -1))
        end = float(beat.get("end", -1))
        if start < 0 or end <= start:
            errors.append(f"{prefix}: invalid start/end")
            continue
        if index == 0 and start > 0.05:
            errors.append(f"{prefix}: plan begins late at {start:.3f}s")
        if start < previous_end - 0.001:
            errors.append(f"{prefix}: overlaps previous beat by {previous_end - start:.3f}s")
        elif start - previous_end > 0.25:
            errors.append(f"{prefix}: unexplained timeline gap of {start - previous_end:.3f}s")
        previous_end = end

        for field in ("script_text", "narrative_job"):
            if not str(beat.get(field, "")).strip():
                errors.append(f"{prefix}: missing {field}")

        anchor = beat.get("anchor") or {}
        visual = beat.get("visual") or {}
        mode = visual.get("mode")
        if mode not in VALID_MODES:
            errors.append(f"{prefix}: unsupported visual.mode {mode!r}")
        if not str(visual.get("reason", "")).strip():
            errors.append(f"{prefix}: visual mode decision needs a reason")
        anchor_start = float(anchor.get("start", start))
        visual_start = float(visual.get("start", start))
        if mode not in {"aroll", "hold"}:
            lead_frames = (anchor_start - visual_start) * fps if fps else 0.0
            if lead_frames < -0.5:
                errors.append(f"{prefix}: visual arrives {abs(lead_frames):.1f} frames after spoken anchor")
            elif lead_frames < 4:
                warnings.append(f"{prefix}: recognition lead is only {lead_frames:.1f} frames; preferred 4–8")
            elif lead_frames > 12:
                warnings.append(f"{prefix}: visual arrives {lead_frames:.1f} frames early; verify it does not pre-empt the claim")

        layers = int(visual.get("support_layers", 0))
        if layers > maximum_layers:
            errors.append(f"{prefix}: {layers} support layers exceed maximum {maximum_layers}")

        overlays = visual.get("overlays") or []
        for overlay_index, overlay in enumerate(overlays):
            try:
                if caption_zone and intersects(overlay, caption_zone) and not overlay.get("allow_overlap_reason"):
                    errors.append(f"{prefix}: overlay[{overlay_index}] intersects caption safe zone")
                for face_index, face in enumerate(face_zones):
                    if intersects(overlay, face) and not overlay.get("allow_overlap_reason"):
                        errors.append(f"{prefix}: overlay[{overlay_index}] intersects face safe zone {face_index}")
            except KeyError:
                errors.append(f"{prefix}: overlay[{overlay_index}] requires x/y/width/height")

        assets = visual.get("assets") or []
        if mode in {"broll", "pip", "split", "mixed"} and not assets:
            errors.append(f"{prefix}: {mode} requires at least one declared asset")
        for asset_index, asset in enumerate(assets):
            role = asset.get("source_role")
            if role == "evidence":
                if not asset.get("provenance"):
                    errors.append(f"{prefix}: evidence asset[{asset_index}] lacks provenance")
                if not asset.get("license"):
                    errors.append(f"{prefix}: evidence asset[{asset_index}] lacks license/ownership status")
            path_value = asset.get("path")
            if stage == "final" and path_value and path_value not in {"aroll", "designed", "generated"}:
                if not resolve_asset(plan_path, path_value).is_file():
                    errors.append(f"{prefix}: asset does not exist: {path_value}")

        template = beat.get("template") or {"engine": "none"}
        engine = template.get("engine", "none")
        if engine not in VALID_ENGINES:
            errors.append(f"{prefix}: unsupported template engine {engine!r}")
        if not str(template.get("reason", "")).strip():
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
        if transition_type not in {"cut", "none"} and not str(transition.get("motivation", "")).strip():
            errors.append(f"{prefix}: transition {transition_type!r} lacks motivation")
        transition_run.append(transition_type)
        if len(transition_run) >= 3 and len(set(transition_run[-3:])) == 1 and transition_type not in {"cut", "none"}:
            warnings.append(f"{prefix}: transition {transition_type!r} repeats three times consecutively")

        searchable = json.dumps(beat, ensure_ascii=False).casefold()
        for forbidden_term in forbidden:
            if forbidden_term and forbidden_term in searchable:
                errors.append(f"{prefix}: contains forbidden mechanism {forbidden_term!r}")

    if beats and abs(previous_end - duration) > 0.20:
        errors.append(f"plan ends at {previous_end:.3f}s but composition duration is {duration:.3f}s")
    if stage == "final" and not plan.get("captions"):
        errors.append("final stage requires caption cues or a caption file reference")

    return {
        "status": "pass" if not errors else "fail",
        "stage": stage,
        "plan": str(plan_path),
        "beats": len(beats),
        "errors": errors,
        "warnings": warnings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate the Video Director plan contract.")
    parser.add_argument("plan", type=Path)
    parser.add_argument("--stage", choices=("plan", "final"), default="plan")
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
