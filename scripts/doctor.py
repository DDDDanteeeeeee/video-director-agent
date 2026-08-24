from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import subprocess
import sys
from pathlib import Path

from common import command_path


CORE_COMMANDS = ("ffmpeg", "ffprobe", "node", "npm", "npx", "git")


def command_version(name: str) -> dict:
    path = command_path(name)
    if not path:
        return {"available": False, "path": None, "version": None}
    switches = ["-version", "--version"] if name in {"ffmpeg", "ffprobe"} else ["--version"]
    version = None
    for switch in switches:
        result = subprocess.run(
            [path, switch],
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
        )
        if result.returncode == 0:
            version = (result.stdout or result.stderr).splitlines()[0].strip()
            break
    return {"available": True, "path": path, "version": version}


def main() -> int:
    parser = argparse.ArgumentParser(description="Check Video Director Agent runtime dependencies.")
    parser.add_argument("--project-root", type=Path)
    parser.add_argument("--json-out", type=Path)
    args = parser.parse_args()

    commands = {name: command_version(name) for name in CORE_COMMANDS}
    modules = {
        "faster_whisper": importlib.util.find_spec("faster_whisper") is not None,
        "pyJianYingDraft": importlib.util.find_spec("pyJianYingDraft") is not None,
    }
    shotcraft = None
    if args.project_root:
        runtime = args.project_root.expanduser().resolve() / ".video-director"
        lock_path = runtime / "runtime-lock.json"
        candidate = runtime / "vendor" / "video-shotcraft"
        if lock_path.is_file():
            try:
                lock = json.loads(lock_path.read_text(encoding="utf-8-sig"))
                configured = lock.get("video_shotcraft", {}).get("root")
                if configured:
                    candidate = Path(configured).expanduser().resolve()
            except (json.JSONDecodeError, OSError):
                pass
        library = candidate / "gallery" / "api" / "library.json"
        shotcraft = {"root": str(candidate), "library_exists": library.is_file()}

    core_ok = all(commands[name]["available"] for name in CORE_COMMANDS)
    shotcraft_ready = shotcraft is None or bool(shotcraft["library_exists"])
    payload = {
        "ok": core_ok and shotcraft_ready,
        "core_ok": core_ok,
        "shotcraft_ready": shotcraft_ready,
        "platform": platform.platform(),
        "python": {"version": sys.version.split()[0], "executable": sys.executable},
        "commands": commands,
        "optional_modules": modules,
        "video_shotcraft": shotcraft,
    }
    rendered = json.dumps(payload, ensure_ascii=False, indent=2)
    print(rendered)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(rendered + "\n", encoding="utf-8")
    return 0 if core_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
