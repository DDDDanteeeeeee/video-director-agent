from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import sys
from pathlib import Path

from common import ensure_file, ffprobe_media, safe_json_write


def load_platform_exporter(shotcraft_root: Path):
    system = platform.system().lower()
    filename = "windows_draft.py" if system == "windows" else "mac_draft.py" if system == "darwin" else None
    if not filename:
        raise RuntimeError(f"Jianying installation is not supported on {platform.system()}")
    module_path = shotcraft_root / "jianying-export" / filename
    if not module_path.is_file():
        raise FileNotFoundError(f"Video Shotcraft Jianying exporter not found: {module_path}")
    spec = importlib.util.spec_from_file_location("video_shotcraft_jianying_export", module_path)
    if not spec or not spec.loader:
        raise RuntimeError(f"Cannot load exporter: {module_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def seconds_to_us(seconds: float) -> int:
    return round(seconds * 1_000_000)


def main() -> int:
    parser = argparse.ArgumentParser(description="Export a clean plate and director plan as an editable Jianying draft.")
    parser.add_argument("--plate", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--captions", type=Path, required=True)
    parser.add_argument("--shotcraft-root", type=Path, required=True)
    parser.add_argument("--staging-root", type=Path, required=True)
    parser.add_argument("--draft-name", required=True)
    parser.add_argument("--install", action="store_true")
    parser.add_argument("--bundle", action="store_true", help="Copy media into the Jianying project instead of referencing it")
    parser.add_argument("--json-out", type=Path)
    args = parser.parse_args()

    try:
        import pyJianYingDraft as draft
    except ImportError as error:
        raise RuntimeError(
            "pyJianYingDraft is not installed. Run scripts/bootstrap.ps1 -WithJianying in the active video project."
        ) from error

    plate = ensure_file(args.plate, "clean plate")
    plan_path = ensure_file(args.plan, "director plan")
    captions_path = ensure_file(args.captions, "captions JSON")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    captions_payload = json.loads(captions_path.read_text(encoding="utf-8"))
    captions = (
        captions_payload.get("cues") or captions_payload.get("captions")
        if isinstance(captions_payload, dict)
        else captions_payload
    )
    if not isinstance(captions, list):
        raise ValueError("Captions JSON must contain a cues list")
    beats = plan.get("beats") or []
    if not beats:
        raise ValueError("Director plan has no beats")

    media = ffprobe_media(plate)
    stream = media.get("video") or {}
    width = int(stream.get("width") or plan.get("composition", {}).get("width") or 1920)
    height = int(stream.get("height") or plan.get("composition", {}).get("height") or 1080)
    fps = float(stream.get("fps") or plan.get("composition", {}).get("fps") or 30)
    total_duration = float(media["duration_seconds"])

    staging = args.staging_root.expanduser().resolve()
    staging.mkdir(parents=True, exist_ok=True)
    folder = draft.DraftFolder(str(staging))
    script = folder.create_draft(args.draft_name, width, height, fps=fps, allow_replace=True)
    script.append_track(draft.TrackSpec(draft.TrackType.video, name="底片_可重排镜头"))
    script.append_track(draft.TrackSpec(draft.TrackType.text, name="字幕_可编辑"))

    sfx_rows = [cue for beat in beats for cue in (beat.get("sfx") or [])]
    for index in range(len(sfx_rows)):
        script.append_track(draft.TrackSpec(draft.TrackType.audio, name=f"SFX_{index + 1:02d}"))

    video_material = draft.VideoMaterial(str(plate))
    for beat in beats:
        start = float(beat["start"])
        end = float(beat["end"])
        source_start = float(beat.get("plate_source_start", start))
        target = draft.Timerange(seconds_to_us(start), seconds_to_us(end - start))
        source = draft.Timerange(seconds_to_us(source_start), seconds_to_us(end - start))
        script.add_segment(draft.VideoSegment(video_material, target, source_timerange=source), "底片_可重排镜头")

    text_style = draft.TextStyle(size=5.0, bold=True, color=(1.0, 1.0, 1.0), align=1, auto_wrapping=True, max_line_width=0.82)
    text_border = draft.TextBorder(alpha=0.95, color=(0.02, 0.04, 0.08), width=8.0)
    text_shadow = draft.TextShadow(alpha=0.5, color=(0.0, 0.0, 0.0), diffuse=12.0, distance=3.0)
    text_position = draft.ClipSettings(transform_y=-0.72)
    for cue in captions:
        start = float(cue["start"])
        end = float(cue["end"])
        script.add_segment(
            draft.TextSegment(
                str(cue["text"]),
                draft.Timerange(seconds_to_us(start), seconds_to_us(end - start)),
                style=text_style,
                clip_settings=text_position,
                border=text_border,
                shadow=text_shadow,
            ),
            "字幕_可编辑",
        )

    for index, cue in enumerate(sfx_rows, start=1):
        path_value = Path(cue["path"]).expanduser()
        path = ensure_file(path_value if path_value.is_absolute() else plan_path.parent.parent / path_value, f"SFX {index}")
        start = float(cue["start"])
        material = draft.AudioMaterial(str(path))
        duration_us = min(material.duration, seconds_to_us(total_duration - start))
        script.add_segment(
            draft.AudioSegment(
                material,
                draft.Timerange(seconds_to_us(start), duration_us),
                volume=float(cue.get("volume", 0.5)),
            ),
            f"SFX_{index:02d}",
        )

    script.save()
    draft_dir = staging / args.draft_name
    content = json.loads((draft_dir / "draft_content.json").read_text(encoding="utf-8"))
    tracks = content.get("tracks", [])
    segments = sum(len(track.get("segments", [])) for track in tracks)
    expected_segments = len(beats) + len(captions) + len(sfx_rows)
    if segments != expected_segments:
        raise RuntimeError(f"Unexpected Jianying segment count: expected {expected_segments}, got {segments}")

    result = {
        "status": "pass",
        "draft": str(draft_dir),
        "tracks": len(tracks),
        "segments": segments,
        "video_segments": len(beats),
        "caption_segments": len(captions),
        "sfx_segments": len(sfx_rows),
        "installed": None,
    }
    if args.install:
        exporter = load_platform_exporter(args.shotcraft_root.expanduser().resolve())
        installed = exporter.install(str(draft_dir), args.draft_name, bundle=args.bundle)
        result["installed"] = str(installed)
        result["installed_content_exists"] = (Path(installed) / "draft_content.json").is_file()
    if args.json_out:
        safe_json_write(args.json_out.expanduser().resolve(), result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
