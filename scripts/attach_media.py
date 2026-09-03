from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from common import ensure_file, safe_json_write, sha256_file
from new_project import ingest, verify_disk_budget
from validate_avatar_requests import validate


def parse_avatar(value: str) -> tuple[str, Path]:
    if "=" not in value:
        raise ValueError(f"Avatar mapping must be SEGMENT_ID=PATH: {value}")
    identifier, raw_path = value.split("=", 1)
    identifier = identifier.strip()
    if not identifier:
        raise ValueError(f"Avatar mapping has an empty segment id: {value}")
    return identifier, ensure_file(Path(raw_path.strip()), f"avatar clip {identifier}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Attach approved selective avatar clips to a master-audio-led run.")
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--avatar", action="append", default=[])
    parser.add_argument("--ingest-mode", choices=("copy", "reference"), default="copy")
    args = parser.parse_args()

    run = args.run.expanduser().resolve()
    manifest_path = run / "project.json"
    plan_path = run / "plan" / "director-plan.json"
    request_path = run / "plan" / "avatar-requests.json"
    state_path = run / "run-state.json"
    for path in (manifest_path, plan_path, request_path, state_path):
        if not path.is_file():
            raise FileNotFoundError(f"Selective-avatar run artifact is missing: {path}")

    project = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    state = json.loads(state_path.read_text(encoding="utf-8-sig"))
    if state.get("current_stage") != "avatar-plan-ready":
        raise RuntimeError(f"Selective media can only attach from avatar-plan-ready, got {state.get('current_stage')!r}")
    if sha256_file(manifest_path) != state.get("input_manifest_sha256"):
        raise RuntimeError("Input manifest changed before selective media attachment")
    if (project.get("workflow") or {}).get("input_mode") != "selective-avatar":
        raise RuntimeError("attach_media.py only accepts a selective-avatar run")
    media = project.get("media") or {}
    master_audio = media.get("master_audio")
    if not isinstance(master_audio, dict) or not (master_audio.get("media") or {}).get("audio"):
        raise RuntimeError("Selective-avatar runs must ingest complete master audio during project initialization")
    if media.get("avatar_clips"):
        raise RuntimeError("This run already has attached avatar clips; create a revision instead of overwriting")
    request_result = validate(request_path, "approved")
    if request_result["status"] != "pass":
        raise RuntimeError("Avatar request is not approved: " + "; ".join(request_result["errors"]))

    request = json.loads(request_path.read_text(encoding="utf-8-sig"))
    request_segments = {str(row["id"]): row for row in request.get("segments") or []}
    mappings = [parse_avatar(value) for value in args.avatar]
    supplied_ids = [identifier for identifier, _ in mappings]
    if len(supplied_ids) != len(set(supplied_ids)):
        raise ValueError("Duplicate --avatar segment id")
    unknown = sorted(set(supplied_ids) - set(request_segments))
    if unknown:
        raise ValueError(f"Avatar clips were supplied for unknown request ids: {', '.join(unknown)}")
    required_ids = {identifier for identifier, row in request_segments.items() if row.get("required")}
    missing = sorted(required_ids - set(supplied_ids))
    if missing:
        raise ValueError(f"Required avatar clips are missing: {', '.join(missing)}")

    sources = [path for _, path in mappings]
    verify_disk_budget(run, sources, args.ingest_mode)

    avatar_clips = []
    for index, (identifier, path) in enumerate(mappings, start=1):
        row = ingest(path, run / "input", f"avatar-{identifier.lower()}", index, args.ingest_mode)
        if not row["media"].get("video"):
            raise ValueError(f"Avatar clip {identifier} must contain a video stream")
        timing = request_segments[identifier].get("timing") or {}
        requested_duration = float(timing.get("end") or 0) - float(timing.get("start") or 0)
        if float(row["media"]["duration_seconds"]) + 0.15 < requested_duration:
            raise ValueError(
                f"Avatar clip {identifier} is shorter than its approved spoken interval "
                f"({row['media']['duration_seconds']:.3f}s < {requested_duration:.3f}s)"
            )
        row["segment_id"] = identifier
        avatar_clips.append(row)
        segment = request_segments[identifier]
        segment["status"] = "received"
        segment["media"] = {
            "active_path": row["active_path"],
            "sha256": row["sha256"],
            "duration_seconds": row["media"]["duration_seconds"],
            "has_audio": bool(row["media"].get("audio")),
        }

    request["status"] = "received"

    project["media"]["avatar_clips"] = avatar_clips
    plan = json.loads(plan_path.read_text(encoding="utf-8-sig"))
    plan.setdefault("workflow", {})["phase"] = "asset-lock"

    safe_json_write(request_path, request)
    final_request_result = validate(request_path, "received")
    if final_request_result["status"] != "pass":
        raise RuntimeError("Attached media failed request validation: " + "; ".join(final_request_result["errors"]))
    safe_json_write(manifest_path, project)
    safe_json_write(plan_path, plan)

    state["input_manifest_sha256"] = sha256_file(manifest_path)
    state["current_stage"] = "media-ready"
    state.setdefault("history", []).append(
        {
            "stage": "media-ready",
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "artifacts": {
                "project.json": sha256_file(manifest_path),
                "plan/avatar-requests.json": sha256_file(request_path),
                "plan/director-plan.json": sha256_file(plan_path),
            },
        }
    )
    safe_json_write(state_path, state)
    print(
        json.dumps(
            {
                "status": "media-ready",
                "master_audio": master_audio["active_path"],
                "avatar_segments": supplied_ids,
                "duration_seconds": master_audio["media"]["duration_seconds"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
