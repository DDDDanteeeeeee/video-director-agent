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


def validate_resume(
    output: Path,
    script_text: str,
    ar_path: Path | None,
    master_audio_path: Path | None,
    references: list[Path],
    assets: list[Path],
) -> tuple[Path, Path]:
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
    requested = []
    if ar_path is not None or media.get("aroll") is not None:
        requested.append(("A-roll", ar_path, media.get("aroll")))
    if master_audio_path is not None or media.get("master_audio") is not None:
        requested.append(("master audio", master_audio_path, media.get("master_audio")))
    requested.extend((f"reference {index}", path, row) for index, (path, row) in enumerate(zip(references, media.get("references") or []), start=1))
    requested.extend((f"asset {index}", path, row) for index, (path, row) in enumerate(zip(assets, media.get("assets") or []), start=1))
    if len(references) != len(media.get("references") or []) or len(assets) != len(media.get("assets") or []):
        raise RuntimeError("Resume rejected: requested reference/asset counts do not match this run")
    for label, source, row in requested:
        if not isinstance(row, dict):
            raise RuntimeError(f"Resume rejected: manifest has no {label}")
        if source is None:
            raise RuntimeError(f"Resume rejected: {label} must be supplied because this run already contains it")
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


def plan_skeleton(project: dict, *, width: int, height: int, fps: float) -> dict:
    media = project["media"]
    ar = media.get("aroll")
    master_audio = media.get("master_audio")
    master = master_audio or ar
    video = ((ar or {}).get("media") or {}).get("video") or {}
    duration = ((master or {}).get("media") or {}).get("duration_seconds")
    master_clock = (master or {}).get("active_path")
    return {
        "schema_version": "1.0",
        "project_id": project["project_id"],
        "status": "draft",
        "workflow": {
            "input_mode": project["workflow"]["input_mode"],
            "phase": "timing-alignment",
            "avatar_request": "plan/avatar-requests.json" if project["workflow"]["input_mode"] == "selective-avatar" else None,
        },
        "composition": {
            "width": video.get("width") or width,
            "height": video.get("height") or height,
            "fps": video.get("fps") or fps,
            "duration_seconds": duration,
            "master_clock": master_clock,
        },
        "timing": {
            "status": "pending-word-level-alignment",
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


def avatar_request_skeleton(project: dict, *, width: int, height: int, fps: float) -> dict:
    master_audio = project["media"].get("master_audio")
    return {
        "schema_version": "1.0",
        "project_id": project["project_id"],
        "script_sha256": project["script"]["sha256"],
        "status": "draft",
        "master_audio": {
            "required": True,
            "status": "ready" if master_audio else "pending",
            "path": (master_audio or {}).get("active_path"),
            "rule": "The complete narration audio is the master clock; avatar clips are selective visual assets.",
        },
        "delivery_defaults": {
            "width": width,
            "height": height,
            "fps": fps,
            "head_handle_seconds": 0.5,
            "tail_handle_seconds": 0.5,
            "background": "match-approved-project-look",
        },
        "segments": [],
        "approval": None,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Create an immutable-input Video Director run.")
    script_group = parser.add_mutually_exclusive_group(required=True)
    script_group.add_argument("--script", type=Path)
    script_group.add_argument("--script-text")
    parser.add_argument("--aroll", type=Path)
    parser.add_argument("--master-audio", type=Path)
    parser.add_argument("--reference", type=Path, action="append", default=[])
    parser.add_argument("--asset", type=Path, action="append", default=[])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--name")
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--height", type=int, default=1080)
    parser.add_argument("--fps", type=float, default=30.0)
    parser.add_argument("--ingest-mode", choices=("copy", "reference"), default="copy")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    if not args.aroll and not args.master_audio:
        parser.error("Supply --master-audio for the selective-avatar workflow or --aroll for the compatible full-A-roll workflow")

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
        ar_path = args.aroll.expanduser().resolve() if args.aroll else None
        master_audio_path = args.master_audio.expanduser().resolve() if args.master_audio else None
        reference_paths = [path.expanduser().resolve() for path in args.reference]
        asset_paths = [path.expanduser().resolve() for path in args.asset]
        existing_manifest, existing_plan = validate_resume(
            output, script_text, ar_path, master_audio_path, reference_paths, asset_paths
        )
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
    if args.width <= 0 or args.height <= 0 or args.fps <= 0:
        raise ValueError("width, height, and fps must be positive")
    ar_path = ensure_file(args.aroll, "A-roll") if args.aroll else None
    master_audio_path = ensure_file(args.master_audio, "master audio") if args.master_audio else None
    reference_paths = [ensure_file(path, "reference video") for path in args.reference]
    asset_paths = [ensure_file(path, "video asset") for path in args.asset]
    sources = [path for path in (ar_path, master_audio_path) if path is not None]
    disk_budget = verify_disk_budget(output, [*sources, *reference_paths, *asset_paths], args.ingest_mode)
    output.mkdir(parents=True, exist_ok=True)
    for relative in RUN_DIRS:
        (output / relative).mkdir(parents=True, exist_ok=True)

    script_target = output / "input" / "script.txt"
    script_target.write_text(script_text, encoding="utf-8", newline="\n")

    ar = ingest(ar_path, output / "input", "aroll", 0, args.ingest_mode) if ar_path else None
    if ar and not ar["media"].get("video"):
        raise ValueError("A-roll must contain a video stream")
    master_audio = (
        ingest(master_audio_path, output / "input", "master-audio", 0, args.ingest_mode)
        if master_audio_path
        else None
    )
    if master_audio and not master_audio["media"].get("audio"):
        raise ValueError("Master audio must contain an audio stream")
    if ar and not master_audio and not ar["media"].get("audio"):
        raise ValueError("A-roll must contain audio when no separate master audio is supplied")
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
        "workflow": {"input_mode": "full-aroll" if ar else "selective-avatar"},
        "media": {
            "aroll": ar,
            "master_audio": master_audio,
            "avatar_clips": [],
            "references": references,
            "assets": assets,
        },
    }
    safe_json_write(output / "project.json", payload)
    plan_path = output / "plan" / "director-plan.json"
    if not plan_path.exists():
        safe_json_write(plan_path, plan_skeleton(payload, width=args.width, height=args.height, fps=args.fps))
    avatar_request_path = output / "plan" / "avatar-requests.json"
    if not ar and not avatar_request_path.exists():
        safe_json_write(
            avatar_request_path,
            avatar_request_skeleton(payload, width=args.width, height=args.height, fps=args.fps),
        )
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
    print(
        json.dumps(
            {
                "project": str(output),
                "manifest": str(output / "project.json"),
                "plan": str(plan_path),
                "avatar_requests": str(avatar_request_path) if avatar_request_path.exists() else None,
                "input_mode": payload["workflow"]["input_mode"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
