from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from board_contract import board_fingerprint, inspect_image, resolve_run_path
from common import safe_json_write


def main() -> int:
    parser = argparse.ArgumentParser(description="Bind an explicit user approval to the exact motion-board and director-plan revision.")
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--note", required=True)
    parser.add_argument("--approved-by", default="user")
    args = parser.parse_args()

    if not args.note.strip():
        raise ValueError("Approval note cannot be empty")
    plan_path = args.plan.expanduser().resolve()
    plan = json.loads(plan_path.read_text(encoding="utf-8-sig"))
    board = plan.get("motion_board")
    if not isinstance(board, dict) or board.get("status") not in {"ready-for-review", "changes-requested"}:
        raise ValueError("Motion board must be ready-for-review or changes-requested before approval")
    if not board.get("revision"):
        raise ValueError("Motion board has no revision; run build_motion_board.py first")
    sample = plan.get("representative_sample") or {}
    try:
        sample_length = float(sample["end"]) - float(sample["start"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("Select the representative 4–8 second sample before board approval") from error
    if sample.get("status") == "pending" or sample_length < 4.0 or sample_length > 8.0:
        raise ValueError("Representative sample must be selected and 4–8 seconds before board approval")

    sheet = inspect_image(resolve_run_path(plan_path, str(board.get("sheet") or "")))
    board["sheet_sha256"] = sheet["sha256"]
    for panel in board.get("panels") or []:
        image = inspect_image(resolve_run_path(plan_path, str(panel.get("image") or "")))
        panel["sha256"] = image["sha256"]
        panel["width"] = image["width"]
        panel["height"] = image["height"]
        panel["review_status"] = "approved"

    content_sha256, _ = board_fingerprint(plan_path, plan)
    approved_at = datetime.now(timezone.utc).isoformat()
    board["status"] = "approved"
    board["approval_note"] = args.note.strip()
    board["approval"] = {
        "approved_by": args.approved_by,
        "approved_at": approved_at,
        "note": args.note.strip(),
        "revision": board["revision"],
        "content_sha256": content_sha256,
    }
    safe_json_write(plan_path, plan)
    print(json.dumps({"status": "approved", "revision": board["revision"], "content_sha256": content_sha256, "approved_at": approved_at}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
