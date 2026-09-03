from __future__ import annotations

import json
import py_compile
import re
import tempfile
from pathlib import Path


LINK_PATTERN = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
PRIVATE_PATTERNS = (
    re.compile(r"C:\\Users\\Admin", re.I),
    re.compile(r"D:\\codexproject", re.I),
    re.compile(r"video_runs[/\\]", re.I),
)


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    errors: list[str] = []
    skill = root / "SKILL.md"
    if not skill.is_file():
        errors.append("SKILL.md is missing")
        skill_text = ""
    else:
        skill_text = skill.read_text(encoding="utf-8")
        if not skill_text.startswith("---\n") or "name: video-director-agent" not in skill_text:
            errors.append("SKILL.md frontmatter is invalid")
        if "[TODO" in skill_text or "TODO:" in skill_text:
            errors.append("SKILL.md contains unfinished TODO text")

    readme = root / "README.md"
    if readme.is_file():
        readme_text = readme.read_text(encoding="utf-8")
        for heading in ("### 这是什么", "### 谁在用", "### 怎么用", "### 出问题找谁"):
            if heading not in readme_text:
                errors.append(f"README.md is missing delivery asset heading: {heading}")

    for match in LINK_PATTERN.findall(skill_text):
        if match.startswith(("http://", "https://", "#")):
            continue
        target = (root / match).resolve()
        if not target.exists():
            errors.append(f"SKILL.md link target is missing: {match}")

    required = [
        "agents/openai.yaml",
        "README.md",
        "LICENSE",
        "references/package-boundary.md",
        "references/delivery/README.md",
        "references/delivery/project-delivery.md",
        "references/runtime-pins.json",
        "references/input-contract.md",
        "references/avatar-requests.md",
        "references/avatar-requests.schema.json",
        "references/runtime-environment.md",
        "references/director-rules.md",
        "references/asset-ledger.md",
        "references/run-state.md",
        "references/director-plan.md",
        "references/qa.md",
        "requirements-core.txt",
        "scripts/new_project.py",
        "scripts/validate_avatar_requests.py",
        "scripts/approve_avatar_requests.py",
        "scripts/attach_media.py",
        "scripts/environment.ps1",
        "scripts/configure_runtime.ps1",
        "scripts/preflight.ps1",
        "scripts/analyze_reference.py",
        "scripts/validate_plan.py",
        "scripts/build_motion_board.py",
        "scripts/approve_motion_board.py",
        "scripts/run_state.py",
        "scripts/validate_delivery.py",
        "scripts/record_visual_review.py",
        "scripts/export_jianying.py",
    ]
    for relative in required:
        if not (root / relative).is_file():
            errors.append(f"required file is missing: {relative}")

    if (root / "scripts" / "install_environment.ps1").exists():
        errors.append("system environment installers must remain outside the skill package")

    with tempfile.TemporaryDirectory(prefix="video-director-validate-") as directory:
        compile_root = Path(directory)
        for script in (root / "scripts").glob("*.py"):
            try:
                py_compile.compile(str(script), cfile=str(compile_root / f"{script.stem}.pyc"), doraise=True)
            except py_compile.PyCompileError as error:
                errors.append(f"Python syntax error in {script.name}: {error.msg}")

    for path in root.rglob("*"):
        if not path.is_file() or path.suffix.lower() in {".pyc", ".zip"}:
            continue
        if any(part in {".git", "dist", "__pycache__"} for part in path.parts):
            continue
        if path.suffix.lower() in {".mp4", ".mov", ".mkv", ".wav", ".mp3", ".exe", ".dll", ".msi", ".dmg", ".pkg", ".deb", ".rpm", ".onnx"}:
            errors.append(f"runtime, installer, model, or media must not be bundled in the skill: {path.relative_to(root)}")
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for pattern in PRIVATE_PATTERNS:
            if pattern.search(text):
                errors.append(f"private/local path pattern found in {path.relative_to(root)}")

    result = {"status": "pass" if not errors else "fail", "root": str(root), "errors": errors}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not errors else 2


if __name__ == "__main__":
    raise SystemExit(main())
