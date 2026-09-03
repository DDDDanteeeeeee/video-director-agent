from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from common import safe_json_write, sha256_file


STAGES = (
    "initialized",
    "timing-ready",
    "avatar-plan-ready",
    "media-ready",
    "plan-ready",
    "board-ready",
    "board-approved",
    "sample-rendered",
    "preview-rendered",
    "final-rendered",
    "delivery-validated",
    "jianying-exported",
)

ALLOWED_TRANSITIONS = {
    "initialized": {"timing-ready"},
    "timing-ready": {"avatar-plan-ready", "plan-ready"},
    "avatar-plan-ready": {"media-ready"},
    "media-ready": {"plan-ready"},
}


def resolve_artifact(run: Path, value: str) -> Path:
    path = Path(value).expanduser()
    return path.resolve() if path.is_absolute() else (run / path).resolve()


def main() -> int:
    parser = argparse.ArgumentParser(description="Advance a Video Director run through durable, hash-bound checkpoints.")
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--stage", choices=STAGES)
    parser.add_argument("--artifact", action="append", default=[])
    parser.add_argument("--show", action="store_true")
    args = parser.parse_args()

    run = args.run.expanduser().resolve()
    state_path = run / "run-state.json"
    if not state_path.is_file():
        raise FileNotFoundError(f"Run state does not exist: {state_path}")
    state = json.loads(state_path.read_text(encoding="utf-8-sig"))
    manifest = run / "project.json"
    if not manifest.is_file() or sha256_file(manifest) != state.get("input_manifest_sha256"):
        raise RuntimeError("Input manifest changed after run initialization")
    if args.show:
        print(json.dumps(state, ensure_ascii=False, indent=2))
        return 0
    if not args.stage:
        raise ValueError("--stage is required unless --show is used")
    current = str(state.get("current_stage") or "")
    if current not in STAGES:
        raise RuntimeError(f"Unknown current stage: {current!r}")
    current_index, target_index = STAGES.index(current), STAGES.index(args.stage)
    allowed = ALLOWED_TRANSITIONS.get(current, {STAGES[current_index + 1]} if current_index + 1 < len(STAGES) else set())
    if args.stage not in allowed:
        raise RuntimeError(f"Checkpoint transition must be sequential: {current} -> {args.stage}")
    artifacts = {}
    for value in args.artifact:
        artifact = resolve_artifact(run, value)
        if not artifact.is_file():
            raise FileNotFoundError(f"Checkpoint artifact does not exist: {artifact}")
        try:
            label = artifact.relative_to(run).as_posix()
        except ValueError:
            label = str(artifact)
        artifacts[label] = sha256_file(artifact)
    if not artifacts:
        raise ValueError("At least one --artifact is required for a checkpoint")
    row = {"stage": args.stage, "recorded_at": datetime.now(timezone.utc).isoformat(), "artifacts": artifacts}
    state["current_stage"] = args.stage
    state.setdefault("history", []).append(row)
    safe_json_write(state_path, state)
    print(json.dumps(row, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
