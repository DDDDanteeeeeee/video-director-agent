from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any


def runtime_config_path() -> Path:
    override = os.environ.get("VIDEO_DIRECTOR_CONFIG")
    if override:
        return Path(override).expanduser().resolve()
    if platform.system() == "Windows":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        return base / "VideoDirectorAgent" / "runtime.json"
    return Path.home() / ".config" / "video-director-agent" / "runtime.json"


def runtime_config() -> dict[str, Any]:
    path = runtime_config_path()
    if not path.is_file():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(f"Runtime config is unreadable: {path} ({error})") from error
    return payload if isinstance(payload, dict) else {}


def configured_value(section: str, name: str) -> str | None:
    value = runtime_config().get(section, {}).get(name)
    return str(value) if value else None


def command_path(name: str) -> str | None:
    override = os.environ.get(f"VIDEO_DIRECTOR_{name.upper()}")
    if override and Path(override).is_file():
        return str(Path(override).resolve())
    configured = configured_value("commands", name)
    if configured and Path(configured).is_file():
        return str(Path(configured).resolve())
    return shutil.which(name)


def run(command: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        command,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
    )
    if check and result.returncode != 0:
        joined = " ".join(command)
        raise RuntimeError(
            f"Command failed ({result.returncode}): {joined}\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )
    return result


def parse_fraction(value: str | int | float | None) -> float | None:
    if value in (None, "", "0/0"):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if "/" in value:
        left, right = value.split("/", 1)
        denominator = float(right)
        return float(left) / denominator if denominator else None
    return float(value)


def ffprobe_media(path: Path) -> dict[str, Any]:
    ffprobe = command_path("ffprobe")
    if not ffprobe:
        raise RuntimeError("ffprobe was not found on PATH")
    result = run(
        [
            ffprobe,
            "-v",
            "error",
            "-show_streams",
            "-show_format",
            "-of",
            "json",
            str(path),
        ]
    )
    payload = json.loads(result.stdout)
    video = next((s for s in payload.get("streams", []) if s.get("codec_type") == "video"), None)
    audio = next((s for s in payload.get("streams", []) if s.get("codec_type") == "audio"), None)
    duration = None
    if video and video.get("duration") not in (None, "N/A"):
        duration = float(video["duration"])
    elif payload.get("format", {}).get("duration") not in (None, "N/A"):
        duration = float(payload["format"]["duration"])
    avg_fps = parse_fraction(video.get("avg_frame_rate")) if video else None
    nominal_fps = parse_fraction(video.get("r_frame_rate")) if video else None
    rotation = None
    if video:
        rotation = (video.get("tags") or {}).get("rotate")
        for entry in video.get("side_data_list") or []:
            if entry.get("rotation") is not None:
                rotation = entry.get("rotation")
                break
    return {
        "path": str(path.resolve()),
        "duration_seconds": round(duration or 0.0, 6),
        "size_bytes": path.stat().st_size,
        "video": None
        if not video
        else {
            "codec": video.get("codec_name"),
            "width": video.get("width"),
            "height": video.get("height"),
            "fps": avg_fps or nominal_fps,
            "avg_fps": avg_fps,
            "nominal_fps": nominal_fps,
            "variable_frame_rate": bool(avg_fps and nominal_fps and abs(avg_fps - nominal_fps) > 0.01),
            "frames": int(video["nb_frames"]) if str(video.get("nb_frames", "")).isdigit() else None,
            "pix_fmt": video.get("pix_fmt"),
            "sample_aspect_ratio": video.get("sample_aspect_ratio"),
            "display_aspect_ratio": video.get("display_aspect_ratio"),
            "rotation_degrees": float(rotation) if rotation not in (None, "") else 0.0,
            "start_time": float(video["start_time"]) if video.get("start_time") not in (None, "N/A") else None,
            "time_base": video.get("time_base"),
            "color_range": video.get("color_range"),
            "color_space": video.get("color_space"),
            "color_transfer": video.get("color_transfer"),
            "color_primaries": video.get("color_primaries"),
        },
        "audio": None
        if not audio
        else {
            "codec": audio.get("codec_name"),
            "sample_rate": int(audio["sample_rate"]) if str(audio.get("sample_rate", "")).isdigit() else None,
            "channels": audio.get("channels"),
            "channel_layout": audio.get("channel_layout"),
            "sample_fmt": audio.get("sample_fmt"),
            "start_time": float(audio["start_time"]) if audio.get("start_time") not in (None, "N/A") else None,
            "duration_seconds": float(audio["duration"]) if audio.get("duration") not in (None, "N/A") else None,
        },
    }


def sha256_file(path: Path, chunk_size: int = 4 * 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest().upper()


def safe_json_write(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def slugify(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", value.strip()).strip("-.")
    return cleaned or "video-project"


def ensure_file(path: str | Path, label: str) -> Path:
    resolved = Path(path).expanduser().resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"{label} not found: {resolved}")
    return resolved
