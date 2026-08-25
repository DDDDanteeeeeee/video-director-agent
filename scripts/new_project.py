from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from common import ensure_file, ffprobe_media, safe_json_write, sha256_file, slugify


RUN_DIRS = (
    "input",
    "analysis",
    "analysis/reference",
    "plan",
    "work",
    "renders",
    "renders/revisions",
    "review",
    "review/motion-board",
    "delivery",
    "delivery/revisions",
)


def normalized_script(text: str) -> str:
    return text.strip() + "\n"


def verify_disk_budget(output: Path, sources: list[Path], mode: str) -> dict:
    existing_parent = next((parent for parent in (output, *output.parents) if parent.exists()), output.anchor)
    usage = shutil.disk_usage(existing_parent)
    copy_bytes = sum(path.stat().st_size for path in sources) if mode == "copy" else 0
    render_reserve = max(2 * 1024**3, sum(path.stat().st_size for path in sources) * 2)
    required = copy_bytes + render_reserve
    if usage.free < required:
        raise RuntimeError(
            "Insufficient disk space for immutable ingest and render reserve: "
            f"need {required / 1024**3:.2f} GiB, available {usage.free / 1024**3:.2f} GiB at {existing_parent}"
        )
    return {"available_bytes": usage.free, "ingest_bytes": copy_bytes, "render_reserve_bytes": render_reserve}


def validate_resume(output: Path, script_text: str, ar_path: Path, references: list[Path], assets: list[Path]) -> tuple[Path, Path]:
    manifest_path = output / "project.json"
    plan_path = output / "plan" / "director-plan.json"
    if not manifest_path.is_file() or not plan_path.is_file():
        raise RuntimeError("Resume requires an existing project.json and plan/director-plan.json")
    project = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    expected_script = project.get("script") or {}
    script_path = Path(str(expected_script.get("active_path") or "")).expanduser()
    if not script_path.is_file() or sha256_file(script_path) != expected_script.get("sha256"):
        raise RuntimeError("Resume rejected: frozen script is missing or changed")
    if normalized_script(script_path.read_text(encoding="utf-8-sig")) != normalized_script(script_text):
        raise RuntimeError("Resume rejected: requested script does not match this run")

    media = project.get("media") or {}
    requested = [("A-roll", ar_path, media.get("aroll"))]
    requested.extend((f"reference {index}", path, row) for index, (path, row) in enumerate(zip(references, media.get("references") or []), start=1))
    requested.extend((f"asset {index}", path, row) for index, (path, row) in enumerate(zip(assets, media.get("assets") or []), start=1))
    if len(references) != len(media.get("references") or []) or len(assets) != len(media.get("assets") or []):
        raise RuntimeError("Resume rejected: requested reference/asset counts do not match this run")
    for label, source, row in requested:
        if not isinstance(row, dict):
            raise RuntimeError(f"Resume rejected: manifest has no {label}")
        active = Path(str(row.get("active_path") or "")).expanduser()
        if not active.is_file() or sha256_file(active) != row.get("sha256"):
            raise RuntimeError(f"Resume rejected: frozen {label} is missing or changed")
        if source.is_file():
            if sha256_file(source) != row.get("sha256"):
                raise RuntimeError(f"Resume rejected: requested {label} does not match this run")
        elif row.get("ingest_mode") != "copy" or source != Path(str(row.get("original_path") or "")).expanduser().resolve():
            raise RuntimeError(f"Resume rejected: requested {label} is missing or does not identify the copied source")
    return manifest_path, plan_path


def ingest(source: Path, target_dir: Path, role: str, index: int, mode: str) -> dict:
    suffix = source.suffix.lower()
    filename = f"{role}-{index:02d}{suffix}" if index else f"{role}{suffix}"
    target = target_dir / filename
    if mode == "copy":
        if target.exists() and sha256_file(target) != sha256_file(source):
            raise RuntimeError(f"Existing ingested file does not match source: {target}")
        if not target.exists():
            shutil.copy2(source, target)
        active = target
    else:
        active = source
    media = ffprobe_media(active)
    return {
        "role": role,
        "original_path": str(source),
        "active_path": str(active.resolve()),
        "ingest_mode": mode,
        "sha256": sha256_file(active),
        "media": media,
    }


def plan_skeleton(project: dict) -> dict:
    ar = project["media"]["aroll"]
    video = ar["media"].get("video") or {}
    duration = ar["media"]["duration_seconds"]
    return {
        "schema_version": "1.0",
        "project_id": project["project_id"],
        "status": "draft",
        "composition": {
            "width": video.get("width"),
            "height": video.get("height"),
            "fps": video.get("fps"),
            "duration_seconds": duration,
            "master_clock": ar["active_path"],
        },
        "timing": {
            "source": "pending-word-level-alignment",
            "recognition_lead_frames": {"minimum": 4, "preferred": 6, "maximum": 8},
        },
        "reference_profile": None,
        "motion_board": {
            "revision": 0,
            "status": "pending",
            "sheet": None,
            "sheet_sha256": None,
            "approval_note": "",
            "approval": None,
            "panels": [],
        },
        "representative_sample": {
            "status": "pending",
            "start": None,
            "end": None,
            "beat_ids": [],
            "reason": "",
            "risk_coverage": [],
            "artifact": None,
            "artifact_sha256": None,
        },
        "global_constraints": {
            "maximum_support_layers": 2,
            "caption_safe_zone": None,
            "face_safe_zones": [],
            "forbidden": [
                "sentence-triggered-camera-move",
                "decorative-glint-sweep",
                "unmotivated-full-frame-wipe",
                "unlicensed-or-unverified-broll",
            ],
        },
        "caption_style": {
            "size": 5.0,
            "bold": True,
            "color": [1.0, 1.0, 1.0],
            "align": 1,
            "max_line_width": 0.82,
            "transform_y": -0.72,
            "border": {"alpha": 0.95, "color": [0.02, 0.04, 0.08], "width": 8.0},
            "shadow": {"alpha": 0.5, "color": [0.0, 0.0, 0.0], "diffuse": 12.0, "distance": 3.0},
        },
        "delivery_profile": {
            "name": "web-standard",
            "video_codec": "h264",
            "pixel_format": "yuv420p",
            "audio_codec": "aac",
            "audio_sample_rate": 48000,
            "integrated_lufs": -16.0,
            "lufs_tolerance": 2.0,
            "max_true_peak_dbfs": -1.0,
            "color_space": "bt709",
        },
        "audio": {"bgm": []},
        "beats": [],
        "captions": [],
        "deliverables": {
            "final_video": "delivery/final.mp4",
            "clean_plate": "delivery/plate.mp4",
            "captions": "delivery/captions.srt",
            "jianying": None,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Create an immutable-input Video Director run.")
    script_group = parser.add_mutually_exclusive_group(required=True)
    script_group.add_argument("--script", type=Path)
    script_group.add_argument("--script-text")
    parser.add_argument("--aroll", type=Path, required=True)
    parser.add_argument("--reference", type=Path, action="append", default=[])
    parser.add_argument("--asset", type=Path, action="append", default=[])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--name")
    parser.add_argument("--ingest-mode", choices=("copy", "reference"), default="copy")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    output = args.output.expanduser().resolve()
    if output.exists() and any(output.iterdir()):
        if not args.resume:
            raise RuntimeError(f"Output directory is not empty: {output}. Use --resume only for this same run.")
        manifest_preview = json.loads((output / "project.json").read_text(encoding="utf-8-sig")) if (output / "project.json").is_file() else {}
        if args.script:
            requested_script = args.script.expanduser().resolve()
            if requested_script.is_file():
                script_text = requested_script.read_text(encoding="utf-8-sig")
            elif requested_script == Path(str((manifest_preview.get("script") or {}).get("origin") or "")).expanduser().resolve():
                frozen_script = Path(str((manifest_preview.get("script") or {}).get("active_path") or "")).expanduser()
                script_text = frozen_script.read_text(encoding="utf-8-sig") if frozen_script.is_file() else ""
            else:
                raise FileNotFoundError(f"Resume script not found and does not identify this run: {requested_script}")
        else:
            script_text = args.script_text or ""
        script_text = normalized_script(script_text)
        ar_path = args.aroll.expanduser().resolve()
        reference_paths = [path.expanduser().resolve() for path in args.reference]
        asset_paths = [path.expanduser().resolve() for path in args.asset]
        existing_manifest, existing_plan = validate_resume(output, script_text, ar_path, reference_paths, asset_paths)
        print(json.dumps({"project": str(output), "manifest": str(existing_manifest), "plan": str(existing_plan), "resumed": True}, ensure_ascii=False, indent=2))
        return 0

    if args.script:
        script_source = ensure_file(args.script, "script")
        script_text = script_source.read_text(encoding="utf-8-sig")
        script_origin = str(script_source)
    else:
        script_text = args.script_text or ""
        script_origin = "inline"
    if not script_text.strip():
        raise ValueError("Script is empty")
    script_text = normalized_script(script_text)
    ar_path = ensure_file(args.aroll, "A-roll")
    reference_paths = [ensure_file(path, "reference video") for path in args.reference]
    asset_paths = [ensure_file(path, "video asset") for path in args.asset]
    disk_budget = verify_disk_budget(output, [ar_path, *reference_paths, *asset_paths], args.ingest_mode)
    output.mkdir(parents=True, exist_ok=True)
    for relative in RUN_DIRS:
        (output / relative).mkdir(parents=True, exist_ok=True)

    script_target = output / "input" / "script.txt"
    script_target.write_text(script_text, encoding="utf-8", newline="\n")

    ar = ingest(ar_path, output / "input", "aroll", 0, args.ingest_mode)
    if not ar["media"].get("video"):
        raise ValueError("A-roll must contain a video stream")
    references = [
        ingest(path, output / "input", "reference", index, args.ingest_mode)
        for index, path in enumerate(reference_paths, start=1)
    ]
    assets = [
        ingest(path, output / "input", "asset", index, args.ingest_mode)
        for index, path in enumerate(asset_paths, start=1)
    ]

    project_id = slugify(args.name or output.name)
    payload = {
        "schema_version": "1.0",
        "project_id": project_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "run_root": str(output),
        "disk_budget": disk_budget,
        "script": {
            "origin": script_origin,
            "active_path": str(script_target),
            "sha256": sha256_file(script_target),
            "characters": len(script_text.strip()),
        },
        "media": {"aroll": ar, "references": references, "assets": assets},
    }
    safe_json_write(output / "project.json", payload)
    plan_path = output / "plan" / "director-plan.json"
    if not plan_path.exists():
        safe_json_write(plan_path, plan_skeleton(payload))
    safe_json_write(
        output / "run-state.json",
        {
            "schema_version": "1.0",
            "project_id": project_id,
            "input_manifest_sha256": sha256_file(output / "project.json"),
            "current_stage": "initialized",
            "history": [{"stage": "initialized", "recorded_at": datetime.now(timezone.utc).isoformat(), "artifacts": {"project.json": sha256_file(output / "project.json")}}],
        },
    )
    print(json.dumps({"project": str(output), "manifest": str(output / 'project.json'), "plan": str(plan_path)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
