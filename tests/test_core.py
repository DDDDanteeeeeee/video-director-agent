from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

from common import command_path, ffprobe_media  # noqa: E402
from validate_plan import validate  # noqa: E402


class VideoDirectorCoreTests(unittest.TestCase):
    def test_example_plan_passes(self) -> None:
        result = validate(ROOT / "references" / "example-director-plan.json", "plan")
        self.assertEqual(result["status"], "pass", result)

    def test_visual_mode_requires_a_director_reason(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            plan = json.loads((ROOT / "references" / "example-director-plan.json").read_text(encoding="utf-8"))
            plan["beats"][0]["visual"].pop("reason")
            path = Path(directory) / "plan.json"
            path.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
            result = validate(path, "plan")
            self.assertEqual(result["status"], "fail")
            self.assertTrue(any("visual mode decision needs a reason" in error for error in result["errors"]))

    def test_persistent_runtime_config_supplies_command_path(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "runtime.json"
            config.write_text(
                json.dumps({"schema_version": "1.0", "commands": {"python": sys.executable}}),
                encoding="utf-8",
            )
            with patch.dict(
                os.environ,
                {"VIDEO_DIRECTOR_CONFIG": str(config), "VIDEO_DIRECTOR_PYTHON": ""},
            ):
                self.assertEqual(Path(command_path("python") or "").resolve(), Path(sys.executable).resolve())

    def test_align_script_uses_real_word_times(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            script = root / "script.txt"
            transcript = root / "transcript.json"
            json_out = root / "captions.json"
            srt_out = root / "captions.srt"
            script.write_text("今天介绍产品。它运行很稳定！", encoding="utf-8")
            words = []
            time = 0.1
            for char in "今天介绍产品它运行很稳定":
                words.append({"word": char, "start": time, "end": time + 0.12, "probability": 0.99})
                time += 0.13
            transcript.write_text(json.dumps({"word_timestamps": words}, ensure_ascii=False), encoding="utf-8")
            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS / "align_script.py"),
                    "--script",
                    str(script),
                    "--transcript",
                    str(transcript),
                    "--json-out",
                    str(json_out),
                    "--srt-out",
                    str(srt_out),
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            payload = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertGreaterEqual(payload["coverage"], 0.95)
            self.assertTrue(srt_out.is_file())

    def test_align_script_rejects_unrelated_transcript(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            script = root / "script.txt"
            transcript = root / "transcript.json"
            script.write_text("这是需要真实对齐的脚本。", encoding="utf-8")
            transcript.write_text(
                json.dumps(
                    {
                        "word_timestamps": [
                            {"word": char, "start": index * 0.1, "end": index * 0.1 + 0.08, "probability": 0.99}
                            for index, char in enumerate("abcdefghijk")
                        ]
                    }
                ),
                encoding="utf-8",
            )
            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS / "align_script.py"),
                    "--script",
                    str(script),
                    "--transcript",
                    str(transcript),
                    "--json-out",
                    str(root / "captions.json"),
                    "--srt-out",
                    str(root / "captions.srt"),
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
            )
            self.assertEqual(result.returncode, 2, result.stderr)

    def test_shotcraft_cards_format_is_supported(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "gallery" / "api").mkdir(parents=True)
            (root / "references" / "shots").mkdir(parents=True)
            card = root / "references" / "shots" / "reveal.md"
            card.write_text("## 参考实现\ndemos/opening/reveal/\n（Reveal.tsx）", encoding="utf-8")
            (root / "demos" / "opening" / "reveal").mkdir(parents=True)
            (root / "demos" / "opening" / "reveal" / "Reveal.tsx").write_text("export const Reveal = () => null;", encoding="utf-8")
            (root / "gallery" / "api" / "library.json").write_text(
                json.dumps(
                    {
                        "cards": [
                            {
                                "name": "reveal",
                                "category": "opening",
                                "summary": "product reveal",
                                "use": "opening",
                                "source": "references/shots/reveal.md",
                                "styles": [{"key": "clean", "label": "clean"}],
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            result = subprocess.run(
                [sys.executable, str(SCRIPTS / "shotcraft_catalog.py"), "--root", str(root), "--name", "reveal"],
                text=True,
                encoding="utf-8",
                capture_output=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Reveal.tsx", result.stdout)
            audit = subprocess.run(
                [sys.executable, str(SCRIPTS / "shotcraft_catalog.py"), "--root", str(root), "--audit"],
                text=True,
                encoding="utf-8",
                capture_output=True,
            )
            self.assertEqual(audit.returncode, 0, audit.stderr or audit.stdout)

    def test_media_and_reference_dry_run(self) -> None:
        self.assertIsNotNone(command_path("ffmpeg"), "ffmpeg is required; run scripts/preflight.ps1")
        self.assertIsNotNone(command_path("ffprobe"), "ffprobe is required; run scripts/preflight.ps1")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            video = root / "synthetic.mp4"
            create = subprocess.run(
                [
                    command_path("ffmpeg") or "ffmpeg",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    "color=c=0x102040:s=640x360:d=2:r=30",
                    "-f",
                    "lavfi",
                    "-i",
                    "sine=frequency=440:duration=2",
                    "-c:v",
                    "libx264",
                    "-pix_fmt",
                    "yuv420p",
                    "-c:a",
                    "aac",
                    "-shortest",
                    str(video),
                ],
                capture_output=True,
            )
            self.assertEqual(create.returncode, 0, create.stderr.decode(errors="replace"))
            metadata = ffprobe_media(video)
            self.assertEqual(metadata["video"]["width"], 640)
            analysis_root = root / "analysis"
            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS / "analyze_reference.py"),
                    "--video",
                    str(video),
                    "--output",
                    str(analysis_root),
                    "--samples",
                    "4",
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(next(analysis_root.rglob("reference-analysis.json"), None))


if __name__ == "__main__":
    unittest.main()
