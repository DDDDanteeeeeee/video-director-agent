from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from common import safe_json_write, sha256_file


ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "references" / "avatar-requests.schema.json").read_text(encoding="utf-8"))


def approval_payload(request: dict[str, Any]) -> dict[str, Any]:
    master_audio = request.get("master_audio") or {}
    segments = []
    for segment in request.get("segments") or []:
        segments.append(
            {
                key: value
                for key, value in segment.items()
                if key not in {"status", "media"}
            }
        )
    return {
        "schema_version": request.get("schema_version"),
        "project_id": request.get("project_id"),
        "script_sha256": request.get("script_sha256"),
        "master_audio": {
            "required": master_audio.get("required"),
            "rule": master_audio.get("rule"),
        },
        "delivery_defaults": request.get("delivery_defaults"),
        "segments": segments,
    }


def approval_fingerprint(request: dict[str, Any]) -> str:
    encoded = json.dumps(approval_payload(request), ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest().upper()


def validate(request_path: Path, stage: str) -> dict[str, Any]:
    request_path = request_path.expanduser().resolve()
    request = json.loads(request_path.read_text(encoding="utf-8-sig"))
    errors = [f"schema: {error.message}" for error in Draft202012Validator(SCHEMA).iter_errors(request)]
    run = request_path.parents[1]
    manifest_path = run / "project.json"
    script_path = run / "input" / "script.txt"
    if not manifest_path.is_file():
        errors.append("project.json is missing")
        manifest: dict[str, Any] = {}
    else:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    if request.get("project_id") != manifest.get("project_id"):
        errors.append("project_id does not match project.json")
    project_master_audio = (manifest.get("media") or {}).get("master_audio") or {}
    duration = float((project_master_audio.get("media") or {}).get("duration_seconds") or 0)
    if not script_path.is_file():
        errors.append("frozen input/script.txt is missing")
        script = ""
    else:
        script = script_path.read_text(encoding="utf-8-sig")
        if request.get("script_sha256") != sha256_file(script_path):
            errors.append("script_sha256 does not match frozen input/script.txt")

    cursor = 0
    identifiers: set[str] = set()
    for index, segment in enumerate(request.get("segments") or []):
        prefix = f"segments[{index}]"
        identifier = str(segment.get("id") or "")
        if identifier in identifiers:
            errors.append(f"{prefix}: duplicate id {identifier!r}")
        identifiers.add(identifier)
        excerpt = str(segment.get("script_text") or "")
        found = script.find(excerpt, cursor) if excerpt else -1
        if found < 0:
            errors.append(f"{prefix}: script_text is not an ordered exact excerpt of the frozen script")
        else:
            cursor = found + len(excerpt)
        if segment.get("priority") == "required" and segment.get("required") is not True:
            errors.append(f"{prefix}: priority=required must set required=true")
        timing = segment.get("timing")
        if isinstance(timing, dict):
            start, end = float(timing.get("start") or 0), float(timing.get("end") or 0)
            if end <= start:
                errors.append(f"{prefix}: timing.end must be after timing.start")
            if start < 0 or (duration and end > duration + 0.05):
                errors.append(f"{prefix}: timing must stay inside the complete master audio")

    if stage in {"plan", "approved", "received"} and request.get("status") not in {
        "ready-for-review", "approved", "received"
    }:
        errors.append("status must be ready-for-review or later")
    if stage in {"plan", "approved", "received"}:
        master_audio = request.get("master_audio") or {}
        if master_audio.get("status") != "ready" or not master_audio.get("path"):
            errors.append("avatar planning requires the complete master audio before segment selection")
    if stage in {"approved", "received"}:
        approval = request.get("approval")
        if not isinstance(approval, dict):
            errors.append("approved stage requires explicit user approval")
        elif approval.get("content_sha256") != approval_fingerprint(request):
            errors.append("avatar request approval hash is stale")
        if request.get("status") not in {"approved", "received"}:
            errors.append("status must be approved or received")
    if stage == "received":
        master_audio = request.get("master_audio") or {}
        if master_audio.get("status") != "ready" or not master_audio.get("path"):
            errors.append("received stage requires the complete master audio")
        for index, segment in enumerate(request.get("segments") or []):
            if segment.get("required") and segment.get("status") != "received":
                errors.append(f"segments[{index}]: required avatar clip was not received")
            media = segment.get("media")
            if segment.get("status") == "received" and not isinstance(media, dict):
                errors.append(f"segments[{index}]: received clip lacks media metadata")

    return {
        "status": "pass" if not errors else "fail",
        "stage": stage,
        "request": str(request_path),
        "segments": len(request.get("segments") or []),
        "errors": errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a selective avatar generation request.")
    parser.add_argument("request", type=Path)
    parser.add_argument("--stage", choices=("draft", "plan", "approved", "received"), default="plan")
    parser.add_argument("--json-out", type=Path)
    args = parser.parse_args()
    result = validate(args.request, args.stage)
    if args.json_out:
        safe_json_write(args.json_out.expanduser().resolve(), result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "pass" else 2


if __name__ == "__main__":
    raise SystemExit(main())
