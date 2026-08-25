from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from common import safe_json_write, sha256_file


def main() -> int:
    parser = argparse.ArgumentParser(description="Record an agent/human visual review against exact QA, video, and plan hashes.")
    parser.add_argument("--qa-report", type=Path, required=True)
    parser.add_argument("--status", choices=("approved", "needs-fix"), required=True)
    parser.add_argument("--note", required=True)
    parser.add_argument("--reviewer", default="agent")
    parser.add_argument("--issue", action="append", default=[], help="Timecode and concise issue description")
    args = parser.parse_args()
    if not args.note.strip():
        raise ValueError("Visual review note cannot be empty")
    qa_path = args.qa_report.expanduser().resolve()
    qa = json.loads(qa_path.read_text(encoding="utf-8-sig"))
    video = Path(str(qa.get("video") or "")).expanduser()
    if not video.is_file() or sha256_file(video) != qa.get("sha256"):
        raise RuntimeError("QA report no longer matches the rendered video")
    if args.status == "approved" and qa.get("status") != "pass":
        raise RuntimeError("Mechanical QA must pass before visual approval")
    plan_sha = qa.get("plan_sha256")
    if plan_sha:
        plan_candidates = list(qa_path.parent.parent.parent.glob("plan/director-plan.json"))
        if not plan_candidates:
            raise RuntimeError("Director plan referenced by QA report cannot be located from the run root")
        if sha256_file(plan_candidates[0]) != plan_sha:
            raise RuntimeError("QA report no longer matches the director plan")
    review = {
        "status": args.status,
        "reviewer": args.reviewer,
        "reviewed_at": datetime.now(timezone.utc).isoformat(),
        "note": args.note.strip(),
        "issues": args.issue,
        "video_sha256": qa["sha256"],
        "plan_sha256": plan_sha,
        "review_frames": len(qa.get("review_frames") or []),
    }
    qa["visual_review_status"] = args.status
    qa["visual_review"] = review
    safe_json_write(qa_path, qa)
    print(json.dumps(review, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
