from __future__ import annotations

import argparse
import zipfile
from pathlib import Path


EXCLUDED_PARTS = {".git", ".video-director", "dist", "__pycache__", ".pytest_cache"}
EXCLUDED_SUFFIXES = {
    ".pyc", ".zip", ".mp4", ".mov", ".mkv", ".wav", ".mp3",
    ".exe", ".dll", ".msi", ".dmg", ".pkg", ".deb", ".rpm", ".onnx",
}
INCLUDED_TOP_LEVEL = {
    ".github", "agents", "references", "scripts", "tests",
    "LICENSE", "README.md", "SKILL.md", "THIRD_PARTY_NOTICES.md", "VERSION",
    "requirements-core.txt", "requirements-asr.txt", "requirements-jianying.txt", "install.ps1",
}


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a GitHub/download-ready Video Director Agent zip.")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    version = (root / "VERSION").read_text(encoding="utf-8").strip()
    output = args.output.expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(f"Package already exists; choose a new output path: {output}")

    count = 0
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            relative = path.relative_to(root)
            if relative.parts[0] not in INCLUDED_TOP_LEVEL:
                continue
            if any(part in EXCLUDED_PARTS for part in relative.parts) or path.suffix.lower() in EXCLUDED_SUFFIXES:
                continue
            archive.write(path, Path(f"video-director-agent-{version}") / relative)
            count += 1
    print(f"Created {output} with {count} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
