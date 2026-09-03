from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from common import safe_json_write, sha256_file
from validate_avatar_requests import approval_fingerprint, validate


def main() -> int:
    parser = argparse.ArgumentParser(description="Bind explicit user approval to an avatar generation request.")
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--note", required=True)
    args = parser.parse_args()
    request_path = args.request.expanduser().resolve()
    run = request_path.parents[1]
    state_path = run / "run-state.json"
    manifest_path = run / "project.json"
    if not state_path.is_file() or not manifest_path.is_file():
        raise FileNotFoundError("Avatar approval requires run-state.json and project.json")
    state = json.loads(state_path.read_text(encoding="utf-8-sig"))
    if state.get("current_stage") != "timing-ready":
        raise RuntimeError(f"Avatar requests can only be approved after timing-ready, got {state.get('current_stage')!r}")
    if state.get("input_manifest_sha256") != sha256_file(manifest_path):
        raise RuntimeError("Input manifest changed before avatar request approval")
    if not args.note.strip():
        raise ValueError("--note must record the user's explicit approval")
    request = json.loads(request_path.read_text(encoding="utf-8-sig"))
    request["status"] = "ready-for-review"
    result = validate(request_path, "draft")
    if result["status"] != "pass":
        raise RuntimeError("Avatar request is invalid: " + "; ".join(result["errors"]))
    for segment in request.get("segments") or []:
        segment["status"] = "approved-for-generation"
    request["status"] = "approved"
    request["approval"] = {
        "approved_by": "user",
        "approved_at": datetime.now(timezone.utc).isoformat(),
        "note": args.note.strip(),
        "content_sha256": approval_fingerprint(request),
    }
    safe_json_write(request_path, request)
    result = validate(request_path, "approved")
    if result["status"] != "pass":
        raise RuntimeError("Approved avatar request failed validation: " + "; ".join(result["errors"]))
    state["current_stage"] = "avatar-plan-ready"
    state.setdefault("history", []).append(
        {
            "stage": "avatar-plan-ready",
            "recorded_at": request["approval"]["approved_at"],
            "artifacts": {"plan/avatar-requests.json": sha256_file(request_path)},
        }
    )
    safe_json_write(state_path, state)
    print(json.dumps(request["approval"], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
