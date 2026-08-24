from __future__ import annotations

import argparse
import html
import json
import os
import re
from pathlib import Path

from common import command_path, ensure_file, ffprobe_media, run, safe_json_write, sha256_file


BLACK_PATTERN = re.compile(r"black_start:([0-9.]+)\s+black_end:([0-9.]+)\s+black_duration:([0-9.]+)")
LOUDNESS_I_PATTERN = re.compile(r"\bI:\s*(-?[0-9.]+)\s+LUFS")
LOUDNESS_PEAK_PATTERN = re.compile(r"\bPeak:\s*(-?[0-9.]+)\s+dBFS")


def extract_frame(video: Path, output: Path, timestamp: float) -> None:
    ffmpeg = command_path("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg was not found on PATH")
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
            "scale=960:-2",
            "-q:v",
            "2",
            str(output),
        ]
    )


def review_times(plan: dict | None, windows: list[str], duration: float) -> list[tuple[float, str]]:
    rows: list[tuple[float, str]] = []
    if plan:
        for beat in plan.get("beats", []):
            beat_id = str(beat.get("id", "beat"))
            visual = beat.get("visual") or {}
            anchor = beat.get("anchor") or {}
            candidates = [
                (float(visual.get("start", beat.get("start", 0))), f"{beat_id}-visual"),
                (float(anchor.get("start", beat.get("start", 0))), f"{beat_id}-anchor"),
                (max(float(beat.get("start", 0)), float(beat.get("end", 0)) - 0.10), f"{beat_id}-end"),
            ]
            rows.extend(candidates)
    for window in windows:
        start_text, end_text = window.split(":", 1)
        start, end = float(start_text), float(end_text)
        for index in range(5):
            value = start + (end - start) * index / 4
            rows.append((value, f"window-{start_text}-{end_text}-{index + 1}"))
    unique = []
    seen = set()
    for timestamp, label in rows:
        timestamp = max(0.0, min(duration - 0.001, timestamp))
        key = round(timestamp, 3)
        if key not in seen:
            seen.add(key)
            unique.append((timestamp, label))
    return unique[:120]


def write_gallery(output: Path, frames: list[dict]) -> Path:
    figures = "\n".join(
        f'<figure><img src="{html.escape(row["file"])}"><figcaption>{html.escape(row["label"])} · {row["time"]:.3f}s</figcaption></figure>'
        for row in frames
    )
    page = f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>Delivery QA</title>
<style>body{{font:15px system-ui;background:#0d1118;color:#eef3fb;margin:20px}}main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(360px,1fr));gap:14px}}figure{{margin:0;padding:8px;background:#18202b;border-radius:8px}}img{{width:100%;display:block}}figcaption{{padding-top:7px}}</style><main>{figures}</main></html>"""
    path = output / "review-frames.html"
    path.write_text(page, encoding="utf-8")
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description="Mechanical and targeted-frame QA for a rendered video.")
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--window", action="append", default=[], help="Targeted interval in START:END seconds")
    parser.add_argument("--fast", action="store_true", help="Skip full decode and loudness pass")
    args = parser.parse_args()

    video = ensure_file(args.video, "rendered video")
    output = args.output.expanduser().resolve()
    output.mkdir(parents=True, exist_ok=True)
    plan = json.loads(args.plan.read_text(encoding="utf-8")) if args.plan else None
    media = ffprobe_media(video)
    errors: list[str] = []
    warnings: list[str] = []
    ffmpeg = command_path("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg was not found on PATH")

    composition = (plan or {}).get("composition") or {}
    video_stream = media.get("video") or {}
    for field in ("width", "height"):
        expected = composition.get(field)
        if expected and int(video_stream.get(field) or 0) != int(expected):
            errors.append(f"{field} mismatch: expected {expected}, got {video_stream.get(field)}")
    expected_fps = composition.get("fps")
    if expected_fps and abs(float(video_stream.get("fps") or 0) - float(expected_fps)) > 0.02:
        errors.append(f"fps mismatch: expected {expected_fps}, got {video_stream.get('fps')}")
    expected_duration = composition.get("duration_seconds")
    if expected_duration and abs(float(media["duration_seconds"]) - float(expected_duration)) > max(0.10, 2 / float(expected_fps or 30)):
        errors.append(f"duration mismatch: expected {expected_duration}, got {media['duration_seconds']}")

    black = run(
        [ffmpeg, "-hide_banner", "-nostats", "-i", str(video), "-vf", "blackdetect=d=0.10:pix_th=0.10", "-an", "-f", "null", os.devnull],
        check=False,
    )
    black_segments = [
        {"start": float(a), "end": float(b), "duration": float(c)}
        for a, b, c in BLACK_PATTERN.findall(black.stderr)
    ]
    for segment in black_segments:
        if segment["duration"] >= 0.10:
            warnings.append(f"black segment {segment['start']:.3f}–{segment['end']:.3f}s requires visual review")

    decode = {"skipped": args.fast, "returncode": None, "stderr": ""}
    loudness = None
    if not args.fast:
        decoded = run([ffmpeg, "-v", "error", "-i", str(video), "-f", "null", os.devnull], check=False)
        decode = {"skipped": False, "returncode": decoded.returncode, "stderr": decoded.stderr.strip()}
        if decoded.returncode != 0:
            errors.append("full decode failed")
        audio = run(
            [ffmpeg, "-hide_banner", "-nostats", "-i", str(video), "-filter_complex", "ebur128=peak=true", "-f", "null", os.devnull],
            check=False,
        )
        integrated = LOUDNESS_I_PATTERN.findall(audio.stderr)
        peaks = LOUDNESS_PEAK_PATTERN.findall(audio.stderr)
        loudness = {
            "integrated_lufs": float(integrated[-1]) if integrated else None,
            "true_peak_dbfs": float(peaks[-1]) if peaks else None,
        }

    frames_dir = output / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    frames = []
    for index, (timestamp, label) in enumerate(review_times(plan, args.window, float(media["duration_seconds"])), start=1):
        filename = f"{index:03d}-{timestamp:09.3f}s.jpg"
        target = frames_dir / filename
        extract_frame(video, target, timestamp)
        frames.append({"time": round(timestamp, 3), "label": label, "file": f"frames/{filename}"})
    gallery = write_gallery(output, frames)

    result = {
        "status": "pass" if not errors else "fail",
        "video": str(video),
        "sha256": sha256_file(video),
        "media": media,
        "decode": decode,
        "black_segments": black_segments,
        "loudness": loudness,
        "review_frames": frames,
        "gallery": str(gallery),
        "errors": errors,
        "warnings": warnings,
        "visual_review_status": "pending-agent-review" if frames else "not-requested",
    }
    safe_json_write(output / "qa-report.json", result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "pass" else 2


if __name__ == "__main__":
    raise SystemExit(main())

