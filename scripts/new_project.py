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
    "review",
    "delivery",
)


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
        existing_manifest = output / "project.json"
        if existing_manifest.is_file():
            existing_plan = output / "plan" / "director-plan.json"
            print(json.dumps({"project": str(output), "manifest": str(existing_manifest), "plan": str(existing_plan), "resumed": True}, ensure_ascii=False, indent=2))
            return 0
    output.mkdir(parents=True, exist_ok=True)
    for relative in RUN_DIRS:
        (output / relative).mkdir(parents=True, exist_ok=True)

    if args.script:
        script_source = ensure_file(args.script, "script")
        script_text = script_source.read_text(encoding="utf-8-sig")
        script_origin = str(script_source)
    else:
        script_text = args.script_text or ""
        script_origin = "inline"
    if not script_text.strip():
        raise ValueError("Script is empty")
    script_target = output / "input" / "script.txt"
    script_target.write_text(script_text.strip() + "\n", encoding="utf-8")

    ar = ingest(ensure_file(args.aroll, "A-roll"), output / "input", "aroll", 0, args.ingest_mode)
    references = [
        ingest(ensure_file(path, "reference video"), output / "input", "reference", index, args.ingest_mode)
        for index, path in enumerate(args.reference, start=1)
    ]
    assets = [
        ingest(ensure_file(path, "video asset"), output / "input", "asset", index, args.ingest_mode)
        for index, path in enumerate(args.asset, start=1)
    ]

    project_id = slugify(args.name or output.name)
    payload = {
        "schema_version": "1.0",
        "project_id": project_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "run_root": str(output),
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
    print(json.dumps({"project": str(output), "manifest": str(output / 'project.json'), "plan": str(plan_path)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
