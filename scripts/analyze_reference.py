from __future__ import annotations

import argparse
import html
import json
import math
import os
import re
import statistics
from pathlib import Path

from common import command_path, ensure_file, ffprobe_media, run, safe_json_write, sha256_file, slugify


PTS_PATTERN = re.compile(r"pts_time:([0-9]+(?:\.[0-9]+)?)")


def percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    return ordered[lower] * (upper - position) + ordered[upper] * (position - lower)


def detect_cuts(video: Path, threshold: float, duration: float) -> list[float]:
    ffmpeg = command_path("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg was not found on PATH")
    result = run(
        [
            ffmpeg,
            "-hide_banner",
            "-nostats",
            "-i",
            str(video),
            "-an",
            "-vf",
            f"select='gt(scene,{threshold})',showinfo",
            "-f",
            "null",
            os.devnull,
        ],
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"Scene detection failed:\n{result.stderr}")
    cuts = sorted({round(float(match), 3) for match in PTS_PATTERN.findall(result.stderr)})
    return [value for value in cuts if 0.05 < value < max(duration - 0.05, 0.05)]


def extract_samples(video: Path, output: Path, duration: float, count: int) -> list[dict]:
    ffmpeg = command_path("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg was not found on PATH")
    frames_dir = output / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    if duration <= 0:
        timestamps = [0.0]
    else:
        count = max(4, count)
        timestamps = [duration * (index + 0.5) / count for index in range(count)]
    rows = []
    for index, timestamp in enumerate(timestamps, start=1):
        target = frames_dir / f"sample-{index:03d}-{timestamp:09.3f}s.jpg"
        run(
            [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-ss",
                f"{timestamp:.6f}",
                "-i",
                str(video),
                "-frames:v",
                "1",
                "-vf",
                "scale=640:-2",
                "-q:v",
                "2",
                str(target),
            ]
        )
        rows.append({"time": round(timestamp, 3), "file": str(target.relative_to(output)).replace("\\", "/")})
    return rows


def write_contact_sheet(output: Path, video: Path, samples: list[dict]) -> Path:
    cards = "\n".join(
        f'<figure><img src="{html.escape(row["file"])}"><figcaption>{row["time"]:.3f}s</figcaption></figure>'
        for row in samples
    )
    document = f"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><title>Reference contact sheet</title>
<style>body{{font:16px system-ui;background:#10141c;color:#eef3fb;margin:24px}}main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:16px}}figure{{margin:0;background:#18202d;padding:10px;border-radius:10px}}img{{width:100%;display:block}}figcaption{{margin-top:8px;font-variant-numeric:tabular-nums}}</style>
<h1>{html.escape(video.name)}</h1><main>{cards}</main></html>"""
    path = output / "contact-sheet.html"
    path.write_text(document, encoding="utf-8")
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze a reference video's mechanical editing profile.")
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--threshold", type=float, default=0.32)
    parser.add_argument("--samples", type=int, default=16)
    args = parser.parse_args()

    video = ensure_file(args.video, "reference video")
    output = args.output.expanduser().resolve() / slugify(video.stem)
    output.mkdir(parents=True, exist_ok=True)
    media = ffprobe_media(video)
    duration = float(media["duration_seconds"])
    cuts = detect_cuts(video, args.threshold, duration)
    boundaries = [0.0, *cuts, duration]
    shot_durations = [max(0.0, right - left) for left, right in zip(boundaries, boundaries[1:])]
    samples = extract_samples(video, output, duration, args.samples)
    contact_sheet = write_contact_sheet(output, video, samples)

    stats = {
        "cut_count": len(cuts),
        "shots": len(shot_durations),
        "cuts_per_minute": round(len(cuts) * 60 / duration, 3) if duration else 0.0,
        "mean_shot_seconds": round(statistics.mean(shot_durations), 3) if shot_durations else None,
        "median_shot_seconds": round(statistics.median(shot_durations), 3) if shot_durations else None,
        "p10_shot_seconds": round(percentile(shot_durations, 0.10) or 0.0, 3),
        "p90_shot_seconds": round(percentile(shot_durations, 0.90) or 0.0, 3),
    }
    payload = {
        "schema_version": "1.0",
        "source": str(video),
        "sha256": sha256_file(video),
        "scene_threshold": args.threshold,
        "media": media,
        "cuts_seconds": cuts,
        "shot_durations_seconds": [round(value, 3) for value in shot_durations],
        "statistics": stats,
        "samples": samples,
        "qualitative_review": {
            "status": "pending-agent-review",
            "required_fields": [
                "narrative_arc",
                "aroll_broll_pip_strategy",
                "composition_and_safe_zones",
                "motion_grammar",
                "transition_grammar",
                "typography_and_information_density",
                "sound_grammar",
                "transferable_rules",
                "do_not_copy",
            ],
        },
    }
    safe_json_write(output / "reference-analysis.json", payload)
    report = f"""# Reference analysis: {video.name}

Mechanical evidence only; this report is not a creative interpretation.

- Duration: {duration:.3f}s
- Detected cuts: {stats['cut_count']}
- Cuts/minute: {stats['cuts_per_minute']}
- Median shot: {stats['median_shot_seconds']}s
- P10/P90 shot: {stats['p10_shot_seconds']}s / {stats['p90_shot_seconds']}s
- Contact sheet: `{contact_sheet.name}`

Agent must now review the sampled frames and complete the qualitative fields listed in `reference-analysis.json`. Transfer pacing and visual grammar only; do not copy protected content.
"""
    (output / "reference-analysis.md").write_text(report, encoding="utf-8")
    print(json.dumps({"analysis": str(output / 'reference-analysis.json'), "contact_sheet": str(contact_sheet), **stats}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

