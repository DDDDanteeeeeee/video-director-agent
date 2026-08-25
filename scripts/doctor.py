from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path

from common import command_path, configured_value, runtime_config_path


CORE_COMMANDS = ("ffmpeg", "ffprobe", "node", "npm", "npx", "git")


def command_version(name: str) -> dict:
    path = command_path(name)
    if not path:
        return {"available": False, "path": None, "version": None}
    switches = ["-version", "--version"] if name in {"ffmpeg", "ffprobe"} else ["--version"]
    version = None
    for switch in switches:
        command = [path, switch]
        suffix = Path(path).suffix.casefold()
        if platform.system() == "Windows" and suffix in {".cmd", ".bat"}:
            command = [shutil.which("cmd.exe") or "cmd.exe", "/d", "/c", path, switch]
        elif platform.system() == "Windows" and suffix == ".ps1":
            command = [
                shutil.which("powershell.exe") or "powershell.exe",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                path,
                switch,
            ]
        try:
            result = subprocess.run(
                command,
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
            )
        except OSError:
            continue
        if result.returncode == 0:
            version = (result.stdout or result.stderr).splitlines()[0].strip()
            break
    return {"available": True, "path": path, "version": version}


def main() -> int:
    parser = argparse.ArgumentParser(description="Check Video Director Agent runtime dependencies.")
    parser.add_argument("--project-root", type=Path)
    parser.add_argument("--require-asr", action="store_true")
    parser.add_argument("--require-jianying", action="store_true")
    parser.add_argument("--require-shotcraft", action="store_true")
    parser.add_argument("--json-out", type=Path)
    args = parser.parse_args()

    commands = {name: command_version(name) for name in CORE_COMMANDS}
    modules = {
        "jsonschema": importlib.util.find_spec("jsonschema") is not None,
        "PIL": importlib.util.find_spec("PIL") is not None,
        "faster_whisper": importlib.util.find_spec("faster_whisper") is not None,
        "pyJianYingDraft": importlib.util.find_spec("pyJianYingDraft") is not None,
    }
    shotcraft = None
    hyperframes = None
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
        package_lock = candidate / "package-lock.json"
        installed_node_lock = candidate / "node_modules" / ".package-lock.json"
        locked_commit = None
        if lock_path.is_file():
            try:
                locked_commit = json.loads(lock_path.read_text(encoding="utf-8-sig")).get("video_shotcraft", {}).get("commit")
            except (json.JSONDecodeError, OSError):
                pass
        pins = json.loads((Path(__file__).resolve().parents[1] / "references" / "runtime-pins.json").read_text(encoding="utf-8"))
        expected_commit = pins["video_shotcraft"]["commit"]
        actual_commit = None
        git_path = commands.get("git", {}).get("path")
        if git_path and candidate.is_dir():
            result = subprocess.run(
                [git_path, "-c", f"safe.directory={candidate.as_posix()}", "-C", str(candidate), "rev-parse", "HEAD"],
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
            )
            if result.returncode == 0:
                actual_commit = result.stdout.strip()
        shotcraft = {
            "root": str(candidate),
            "library_exists": library.is_file(),
            "locked_commit": locked_commit,
            "actual_commit": actual_commit,
            "expected_commit": expected_commit,
            "revision_matches": locked_commit == expected_commit == actual_commit,
            "package_lock_exists": package_lock.is_file(),
            "node_dependencies_ready": installed_node_lock.is_file(),
        }
        hyperframes_pin = pins["hyperframes"]["version"]
        hyperframes_path = runtime / "node-runtime" / "node_modules" / ".bin" / ("hyperframes.cmd" if platform.system() == "Windows" else "hyperframes")
        locked_hyperframes = None
        if lock_path.is_file():
            try:
                locked_hyperframes = json.loads(lock_path.read_text(encoding="utf-8-sig")).get("hyperframes", {}).get("version")
            except (json.JSONDecodeError, OSError):
                pass
        hyperframes = {"executable": str(hyperframes_path), "available": hyperframes_path.is_file(), "expected_version": hyperframes_pin, "locked_version": locked_hyperframes, "version_matches": locked_hyperframes == hyperframes_pin}

    core_ok = all(commands[name]["available"] for name in CORE_COMMANDS)
    shotcraft_ready = bool(shotcraft and shotcraft["library_exists"] and shotcraft["revision_matches"] and shotcraft["package_lock_exists"] and shotcraft["node_dependencies_ready"])
    fixed_project_ready = bool(args.project_root and modules["jsonschema"] and modules["PIL"] and shotcraft_ready and hyperframes and hyperframes["available"] and hyperframes["version_matches"])
    jianying_root = configured_value("jianying", "draft_root")
    jianying_root_ready = bool(jianying_root and Path(jianying_root).is_dir())
    model_cache = configured_value("asr", "model_cache")
    requirements_ok = (
        (not args.require_asr or modules["faster_whisper"])
        and (not args.require_jianying or (modules["pyJianYingDraft"] and jianying_root_ready))
        and (not args.project_root or fixed_project_ready)
        and (not args.require_shotcraft or shotcraft_ready)
    )
    payload = {
        "ok": core_ok and requirements_ok,
        "core_ok": core_ok,
        "shotcraft_ready": shotcraft_ready,
        "fixed_project_ready": fixed_project_ready,
        "requirements_ok": requirements_ok,
        "platform": platform.platform(),
        "python": {"version": sys.version.split()[0], "executable": sys.executable},
        "runtime_config": str(runtime_config_path()),
        "commands": commands,
        "optional_modules": modules,
        "asr": {"model_cache": model_cache, "model_cache_ready": bool(model_cache and Path(model_cache).is_dir())},
        "jianying": {"draft_root": jianying_root, "draft_root_ready": jianying_root_ready},
        "video_shotcraft": shotcraft,
        "hyperframes": hyperframes,
    }
    rendered = json.dumps(payload, ensure_ascii=False, indent=2)
    print(rendered)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(rendered + "\n", encoding="utf-8")
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
