from __future__ import annotations

import argparse
import json
import os
import shutil
from pathlib import Path

from common import configured_value, ensure_file, ffprobe_media, safe_json_write
from validate_plan import validate as validate_director_plan


def seconds_to_us(seconds: float) -> int:
    return round(seconds * 1_000_000)


def validate_draft_name(value: str) -> str:
    if not value.strip() or value in {".", ".."} or any(char in value for char in '<>:"/\\|?*'):
        raise ValueError(f"Invalid Jianying draft name: {value!r}")
    return value


def resolve_draft_root(argument: Path | None) -> Path | None:
    configured = (
        str(argument)
        if argument
        else os.environ.get("VIDEO_DIRECTOR_JIANYING_DRAFT_ROOT")
        or configured_value("jianying", "draft_root")
    )
    if not configured:
        return None
    root = Path(configured).expanduser().resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Jianying draft root does not exist: {root}")
    return root


def bundle_media(draft_dir: Path, installed_dir: Path) -> int:
    content_path = draft_dir / "draft_content.json"
    content = json.loads(content_path.read_text(encoding="utf-8"))
    resources = draft_dir / "Resources"
    resources.mkdir(exist_ok=True)
    copied = 0
    for kind in ("videos", "audios"):
        for material in content.get("materials", {}).get(kind, []):
            source = Path(str(material.get("path", ""))).expanduser()
            if not source.is_file():
                raise FileNotFoundError(f"Jianying material does not exist: {source}")
            material_id = str(material.get("id") or "material")[:12]
            destination = resources / f"{material_id}-{source.name}"
            if not destination.exists():
                shutil.copy2(source, destination)
                copied += 1
            material["path"] = str((installed_dir / "Resources" / destination.name).resolve())
    safe_json_write(content_path, content)
    return copied


def install_staged_draft(draft_dir: Path, draft_root: Path, draft_name: str, bundle: bool) -> tuple[Path, int]:
    target = (draft_root / draft_name).resolve()
    if target.parent != draft_root.resolve():
        raise ValueError(f"Draft target escapes configured root: {target}")
    if target.exists():
        raise FileExistsError(f"Jianying draft already exists; choose a new draft name: {target}")
    bundled = bundle_media(draft_dir, target) if bundle else 0
    shutil.copytree(draft_dir, target)
    if not (target / "draft_content.json").is_file():
        raise RuntimeError(f"Installed Jianying draft is incomplete: {target}")
    return target, bundled


def main() -> int:
    parser = argparse.ArgumentParser(description="Export a clean plate and director plan as an editable Jianying draft.")
    parser.add_argument("--plate", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--captions", type=Path, required=True)
    parser.add_argument("--staging-root", type=Path, required=True)
    parser.add_argument("--draft-root", type=Path, help="Confirmed Jianying draft root; persistent config is used when omitted")
    parser.add_argument("--draft-name", required=True)
    parser.add_argument(
        "--editable-assets-manifest",
        type=Path,
        help="Deprecated alias for --source-project-manifest; archived for code-driven rerendering and never registered as a Jianying material",
    )
    parser.add_argument("--source-project-manifest", type=Path, help="Optional source-scene/provenance manifest archived beside the draft")
    parser.add_argument("--install", action="store_true", help="Copy the validated staged draft into the configured Jianying draft root")
    parser.add_argument("--bundle", action="store_true", help="Copy media into the installed Jianying project")
    parser.add_argument("--shotcraft-root", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--json-out", type=Path)
    args = parser.parse_args()

    try:
        import pyJianYingDraft as draft
    except ImportError as error:
        raise RuntimeError(
            "pyJianYingDraft is not installed. Run scripts/bootstrap.ps1 -WithJianying in the active video project."
        ) from error

    draft_name = validate_draft_name(args.draft_name)
    if args.bundle and not args.install:
        raise ValueError("--bundle is only meaningful together with --install")
    draft_root = resolve_draft_root(args.draft_root)
    if args.install and not draft_root:
        raise RuntimeError(
            "Jianying draft root is not configured. Run configure_runtime.ps1 -JianyingDraftRoot <PATH> or pass --draft-root."
        )

    plate = ensure_file(args.plate, "clean plate")
    plan_path = ensure_file(args.plan, "director plan")
    captions_path = ensure_file(args.captions, "captions JSON")
    source_manifest = args.source_project_manifest or args.editable_assets_manifest
    source_manifest_payload = None
    source_manifest_path = None
    if source_manifest:
        source_manifest_path = ensure_file(source_manifest, "source project manifest")
        source_manifest_payload = json.loads(source_manifest_path.read_text(encoding="utf-8-sig"))
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    plan_validation = validate_director_plan(plan_path, "final")
    if plan_validation["status"] != "pass":
        raise ValueError("Director plan is not final-ready: " + "; ".join(plan_validation["errors"][:8]))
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
    script = folder.create_draft(draft_name, width, height, fps=fps, allow_replace=True)
    script.append_track(draft.TrackSpec(draft.TrackType.video, name="底片_可重排镜头"))
    script.append_track(draft.TrackSpec(draft.TrackType.text, name="字幕_可编辑"))

    sfx_rows = [cue for beat in beats for cue in (beat.get("sfx") or [])]
    bgm_rows = (plan.get("audio") or {}).get("bgm") or []
    for index in range(len(sfx_rows)):
        script.append_track(draft.TrackSpec(draft.TrackType.audio, name=f"SFX_{index + 1:02d}"))
    for index in range(len(bgm_rows)):
        script.append_track(draft.TrackSpec(draft.TrackType.audio, name=f"BGM_{index + 1:02d}"))

    video_material = draft.VideoMaterial(str(plate))
    for beat in beats:
        start = float(beat["start"])
        end = float(beat["end"])
        source_start = float(beat.get("plate_source_start", start))
        target = draft.Timerange(seconds_to_us(start), seconds_to_us(end - start))
        source = draft.Timerange(seconds_to_us(source_start), seconds_to_us(end - start))
        script.add_segment(draft.VideoSegment(video_material, target, source_timerange=source), "底片_可重排镜头")

    caption_style = plan.get("caption_style") or {}
    border = caption_style.get("border") or {}
    shadow = caption_style.get("shadow") or {}
    text_style = draft.TextStyle(
        size=float(caption_style.get("size", 5.0)),
        bold=bool(caption_style.get("bold", True)),
        color=tuple(caption_style.get("color", (1.0, 1.0, 1.0))),
        align=int(caption_style.get("align", 1)),
        auto_wrapping=True,
        max_line_width=float(caption_style.get("max_line_width", 0.82)),
    )
    text_border = draft.TextBorder(alpha=float(border.get("alpha", 0.95)), color=tuple(border.get("color", (0.02, 0.04, 0.08))), width=float(border.get("width", 8.0)))
    text_shadow = draft.TextShadow(alpha=float(shadow.get("alpha", 0.5)), color=tuple(shadow.get("color", (0.0, 0.0, 0.0))), diffuse=float(shadow.get("diffuse", 12.0)), distance=float(shadow.get("distance", 3.0)))
    text_position = draft.ClipSettings(transform_y=float(caption_style.get("transform_y", -0.72)))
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

    for index, cue in enumerate(bgm_rows, start=1):
        path_value = Path(cue["path"]).expanduser()
        path = ensure_file(path_value if path_value.is_absolute() else plan_path.parent.parent / path_value, f"BGM {index}")
        start = float(cue["start"])
        material = draft.AudioMaterial(str(path))
        requested_end = float(cue.get("end", total_duration))
        duration_us = min(material.duration, seconds_to_us(min(total_duration, requested_end) - start))
        script.add_segment(draft.AudioSegment(material, draft.Timerange(seconds_to_us(start), duration_us), volume=float(cue.get("volume", 0.25))), f"BGM_{index:02d}")

    script.save()
    draft_dir = staging / draft_name
    if source_manifest_payload is not None:
        safe_json_write(
            draft_dir / "source-project-manifest.json",
            {
                "schema_version": "1.0",
                "purpose": "code-driven-rerender-source; not a Jianying-native material set",
                "source": str(source_manifest_path),
                "manifest": source_manifest_payload,
            },
        )
    content = json.loads((draft_dir / "draft_content.json").read_text(encoding="utf-8"))
    tracks = content.get("tracks", [])
    segments = sum(len(track.get("segments", [])) for track in tracks)
    expected_segments = len(beats) + len(captions) + len(sfx_rows) + len(bgm_rows)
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
        "bgm_segments": len(bgm_rows),
        "installed": None,
        "bundled_media": 0,
        "shotcraft_dependency": False,
        "code_driven_source_manifest": str(draft_dir / "source-project-manifest.json") if source_manifest_payload is not None else None,
        "template_internal_layers_editable_in_jianying": False,
    }
    if args.install:
        installed, bundled = install_staged_draft(draft_dir, draft_root, draft_name, args.bundle)
        result["installed"] = str(installed)
        result["bundled_media"] = bundled
        result["installed_content_exists"] = (installed / "draft_content.json").is_file()
    if args.shotcraft_root:
        result["deprecated_argument_ignored"] = "--shotcraft-root"
    if args.json_out:
        safe_json_write(args.json_out.expanduser().resolve(), result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
