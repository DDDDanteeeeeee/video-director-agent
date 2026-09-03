from __future__ import annotations

import json
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

from common import command_path, ffprobe_media, sha256_file  # noqa: E402
from validate_avatar_requests import validate as validate_avatar_requests  # noqa: E402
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

    def test_motion_board_stage_requires_approved_image_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            plan_dir = root / "plan"
            plan_dir.mkdir()
            plan = json.loads((ROOT / "references" / "example-director-plan.json").read_text(encoding="utf-8"))
            plan["motion_board"] = {
                "revision": 0,
                "status": "pending",
                "sheet": "review/motion-board/overview.png",
                "sheet_sha256": None,
                "approval_note": "",
                "approval": None,
                "panels": [],
            }
            path = plan_dir / "director-plan.json"
            path.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
            result = validate(path, "board")
            self.assertEqual(result["status"], "fail")
            self.assertTrue(any("motion_board.status must be 'approved'" in error for error in result["errors"]))

    def test_motion_board_stage_passes_with_hero_and_effect_states(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            plan_dir = root / "plan"
            board_dir = root / "review" / "motion-board"
            plan_dir.mkdir()
            board_dir.mkdir(parents=True)
            panels = []
            for beat_id, states in (("B01", ("hero",)), ("B02", ("entry", "hero", "hold", "exit"))):
                for state in states:
                    image = board_dir / f"{beat_id}-{state}.png"
                    Image.new("RGB", (320, 180), (12, 36, 72)).save(image)
                    panels.append(
                        {
                            "beat_id": beat_id,
                            "state": state,
                            "image": f"review/motion-board/{image.name}",
                            "note": f"{beat_id} {state} composition",
                        }
                    )
            plan = json.loads((ROOT / "references" / "example-director-plan.json").read_text(encoding="utf-8"))
            plan["motion_board"] = {
                "revision": 0,
                "status": "pending",
                "sheet": None,
                "sheet_sha256": None,
                "approval_note": "",
                "approval": None,
                "panels": panels,
            }
            plan["representative_sample"] = {
                "status": "selected",
                "start": 0.0,
                "end": 4.0,
                "beat_ids": ["B01", "B02"],
                "reason": "Covers the A-roll to motion-graphic transition and caption timing.",
                "risk_coverage": ["timing", "template", "transition", "caption"],
                "artifact": None,
                "artifact_sha256": None,
            }
            path = plan_dir / "director-plan.json"
            path.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
            build = subprocess.run([sys.executable, str(SCRIPTS / "build_motion_board.py"), "--plan", str(path)], text=True, encoding="utf-8", errors="replace", capture_output=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            approve = subprocess.run([sys.executable, str(SCRIPTS / "approve_motion_board.py"), "--plan", str(path), "--note", "User approved the exact board."], text=True, encoding="utf-8", capture_output=True)
            self.assertEqual(approve.returncode, 0, approve.stderr)
            result = validate(path, "board")
            self.assertEqual(result["status"], "pass", result)

            plan = json.loads(path.read_text(encoding="utf-8"))
            plan["beats"][1]["visual"]["reason"] = "Changed after approval"
            path.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
            stale = validate(path, "board")
            self.assertEqual(stale["status"], "fail")
            self.assertTrue(any("approval hash is stale" in error for error in stale["errors"]))

    def test_motion_board_rejects_fake_png(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            plan_dir = root / "plan"
            board_dir = root / "review" / "motion-board"
            plan_dir.mkdir()
            board_dir.mkdir(parents=True)
            fake = board_dir / "B01-hero.png"
            fake.write_text("not an image", encoding="utf-8")
            plan = json.loads((ROOT / "references" / "example-director-plan.json").read_text(encoding="utf-8"))
            plan["motion_board"]["panels"] = [{"beat_id": "B01", "state": "hero", "image": "review/motion-board/B01-hero.png", "note": "fake"}]
            path = plan_dir / "director-plan.json"
            path.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
            build = subprocess.run([sys.executable, str(SCRIPTS / "build_motion_board.py"), "--plan", str(path)], text=True, encoding="utf-8", errors="replace", capture_output=True)
            self.assertNotEqual(build.returncode, 0)
            self.assertIn("not decodable", build.stderr)

    def test_final_stage_rejects_missing_caption_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            plan_dir = root / "plan"
            plan_dir.mkdir()
            plan = json.loads((ROOT / "references" / "example-director-plan.json").read_text(encoding="utf-8"))
            plan["captions"] = "analysis/missing-captions.json"
            path = plan_dir / "director-plan.json"
            path.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
            result = validate(path, "final")
            self.assertEqual(result["status"], "fail")
            self.assertTrue(any("caption file does not exist" in error for error in result["errors"]))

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

    def test_master_audio_run_plans_and_attaches_selective_avatar_media(self) -> None:
        self.assertIsNotNone(command_path("ffmpeg"), "ffmpeg is required; run scripts/preflight.ps1")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            run_root = root / "run"
            audio = root / "narration.wav"
            avatar = root / "avatar.mp4"
            ffmpeg = command_path("ffmpeg") or "ffmpeg"
            make_audio = subprocess.run(
                [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=2", str(audio)],
                capture_output=True,
            )
            self.assertEqual(make_audio.returncode, 0, make_audio.stderr.decode(errors="replace"))
            created = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS / "new_project.py"),
                    "--script-text",
                    "开场建立信任。中段解释系统。结尾人物收束。",
                    "--master-audio",
                    str(audio),
                    "--output",
                    str(run_root),
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
            )
            self.assertEqual(created.returncode, 0, created.stderr)
            plan_path = run_root / "plan" / "director-plan.json"
            plan = json.loads(plan_path.read_text(encoding="utf-8"))
            self.assertGreater(plan["composition"]["duration_seconds"], 0)
            self.assertTrue(plan["composition"]["master_clock"])

            timing = run_root / "analysis" / "captions.json"
            timing.write_text("{}", encoding="utf-8")
            timing_ready = subprocess.run(
                [sys.executable, str(SCRIPTS / "run_state.py"), "--run", str(run_root), "--stage", "timing-ready", "--artifact", "analysis/captions.json"],
                text=True,
                encoding="utf-8",
                capture_output=True,
            )
            self.assertEqual(timing_ready.returncode, 0, timing_ready.stderr)

            request_path = run_root / "plan" / "avatar-requests.json"
            request = json.loads(request_path.read_text(encoding="utf-8"))
            request["status"] = "ready-for-review"
            request["segments"] = [
                {
                    "id": "AV01",
                    "script_text": "开场建立信任。",
                    "narrative_job": "用人物建立课程可信度",
                    "use_reason": "开场的人格锚点比替代素材更有说服力",
                    "visual_mode": "aroll-full",
                    "priority": "required",
                    "framing": "medium-close",
                    "direction": {
                        "expression": "稳定、自信",
                        "gaze": "看镜头",
                        "gesture": "克制手势",
                        "negative_space": "右侧保留标题区",
                    },
                    "estimated_duration_seconds": 1.0,
                    "required": True,
                    "status": "planned",
                    "timing": {"start": 0.0, "end": 1.0},
                    "media": None,
                }
            ]
            request_path.write_text(json.dumps(request, ensure_ascii=False), encoding="utf-8")
            request_validation = validate_avatar_requests(request_path, "plan")
            self.assertEqual(request_validation["status"], "pass", request_validation)
            approved = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS / "approve_avatar_requests.py"),
                    "--request",
                    str(request_path),
                    "--note",
                    "User approved the selective avatar request.",
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
            )
            self.assertEqual(approved.returncode, 0, approved.stderr)
            approved_state = json.loads((run_root / "run-state.json").read_text(encoding="utf-8"))
            self.assertEqual(approved_state["current_stage"], "avatar-plan-ready")

            make_avatar = subprocess.run(
                [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=blue:s=320x180:d=1:r=30", "-f", "lavfi", "-i", "sine=frequency=440:duration=1", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(avatar)],
                capture_output=True,
            )
            self.assertEqual(make_avatar.returncode, 0, make_avatar.stderr.decode(errors="replace"))
            attached = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS / "attach_media.py"),
                    "--run",
                    str(run_root),
                    "--avatar",
                    f"AV01={avatar}",
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
            )
            self.assertEqual(attached.returncode, 0, attached.stderr)
            project = json.loads((run_root / "project.json").read_text(encoding="utf-8"))
            self.assertEqual(project["media"]["avatar_clips"][0]["segment_id"], "AV01")
            plan = json.loads(plan_path.read_text(encoding="utf-8"))
            self.assertGreater(plan["composition"]["duration_seconds"], 0)
            self.assertTrue(plan["composition"]["master_clock"])
            state = json.loads((run_root / "run-state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["current_stage"], "media-ready")
            received = validate_avatar_requests(request_path, "received")
            self.assertEqual(received["status"], "pass", received)

    def test_resume_rejects_different_inputs(self) -> None:
        self.assertIsNotNone(command_path("ffmpeg"), "ffmpeg is required; run scripts/preflight.ps1")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            video = root / "aroll.mp4"
            create = subprocess.run(
                [command_path("ffmpeg") or "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=blue:s=320x180:d=1:r=30", "-f", "lavfi", "-i", "sine=frequency=440:duration=1", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(video)],
                capture_output=True,
            )
            self.assertEqual(create.returncode, 0, create.stderr.decode(errors="replace"))
            run_root = root / "run"
            base = [sys.executable, str(SCRIPTS / "new_project.py"), "--script-text", "same script", "--aroll", str(video), "--output", str(run_root)]
            created = subprocess.run(base, text=True, encoding="utf-8", capture_output=True)
            self.assertEqual(created.returncode, 0, created.stderr)
            resumed = subprocess.run([*base, "--resume"], text=True, encoding="utf-8", capture_output=True)
            self.assertEqual(resumed.returncode, 0, resumed.stderr)
            video.unlink()
            copied_resume = subprocess.run([*base, "--resume"], text=True, encoding="utf-8", capture_output=True)
            self.assertEqual(copied_resume.returncode, 0, copied_resume.stderr)
            changed = subprocess.run([sys.executable, str(SCRIPTS / "new_project.py"), "--script-text", "different script", "--aroll", str(video), "--output", str(run_root), "--resume"], text=True, encoding="utf-8", capture_output=True)
            self.assertNotEqual(changed.returncode, 0)
            self.assertIn("requested script does not match", changed.stderr)

    def test_run_state_requires_sequential_hash_bound_checkpoints(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            manifest = run / "project.json"
            manifest.write_text("{}", encoding="utf-8")
            artifact = run / "analysis" / "timing.json"
            artifact.parent.mkdir()
            artifact.write_text("{}", encoding="utf-8")
            (run / "run-state.json").write_text(
                json.dumps({"schema_version": "1.0", "project_id": "test", "input_manifest_sha256": sha256_file(manifest), "current_stage": "initialized", "history": []}),
                encoding="utf-8",
            )
            advanced = subprocess.run([sys.executable, str(SCRIPTS / "run_state.py"), "--run", str(run), "--stage", "timing-ready", "--artifact", "analysis/timing.json"], text=True, encoding="utf-8", capture_output=True)
            self.assertEqual(advanced.returncode, 0, advanced.stderr)
            skipped = subprocess.run([sys.executable, str(SCRIPTS / "run_state.py"), "--run", str(run), "--stage", "board-ready", "--artifact", "analysis/timing.json"], text=True, encoding="utf-8", capture_output=True)
            self.assertNotEqual(skipped.returncode, 0)
            self.assertIn("must be sequential", skipped.stderr)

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

    def test_delivery_enforces_loudness_profile(self) -> None:
        self.assertIsNotNone(command_path("ffmpeg"), "ffmpeg is required; run scripts/preflight.ps1")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            video = root / "quiet.mp4"
            create = subprocess.run(
                [command_path("ffmpeg") or "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=0x102040:s=320x180:d=1:r=30", "-f", "lavfi", "-i", "sine=frequency=440:duration=1", "-filter:a", "volume=0.05", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "48000", "-shortest", str(video)],
                capture_output=True,
            )
            self.assertEqual(create.returncode, 0, create.stderr.decode(errors="replace"))
            plan = {
                "composition": {"width": 320, "height": 180, "fps": 30, "duration_seconds": 1.0},
                "delivery_profile": {"pixel_format": "yuv420p", "audio_codec": "aac", "integrated_lufs": -5.0, "lufs_tolerance": 0.5, "max_true_peak_dbfs": -1.0},
                "beats": [],
            }
            plan_path = root / "plan.json"
            plan_path.write_text(json.dumps(plan), encoding="utf-8")
            result = subprocess.run([sys.executable, str(SCRIPTS / "validate_delivery.py"), "--video", str(video), "--plan", str(plan_path), "--output", str(root / "qa")], text=True, encoding="utf-8", errors="replace", capture_output=True)
            self.assertEqual(result.returncode, 2, result.stderr or result.stdout)
            report = json.loads((root / "qa" / "qa-report.json").read_text(encoding="utf-8"))
            self.assertTrue(any("integrated loudness outside profile" in error for error in report["errors"]))

    @unittest.skipUnless(importlib.util.find_spec("pyJianYingDraft"), "Jianying project dependency is not enabled")
    def test_jianying_export_keeps_code_scene_sources_out_of_material_bin(self) -> None:
        self.assertIsNotNone(command_path("ffmpeg"), "ffmpeg is required; run scripts/preflight.ps1")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            video = root / "plate.mp4"
            create = subprocess.run(
                [command_path("ffmpeg") or "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=0x102040:s=320x180:d=4:r=30", "-f", "lavfi", "-i", "sine=frequency=440:duration=4", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "48000", "-shortest", str(video)],
                capture_output=True,
            )
            self.assertEqual(create.returncode, 0, create.stderr.decode(errors="replace"))
            run_root = root / "run"
            created = subprocess.run([sys.executable, str(SCRIPTS / "new_project.py"), "--script-text", "四秒剪映验证", "--aroll", str(video), "--output", str(run_root), "--ingest-mode", "reference"], text=True, encoding="utf-8", capture_output=True)
            self.assertEqual(created.returncode, 0, created.stderr)
            plan_path = run_root / "plan" / "director-plan.json"
            plan = json.loads(plan_path.read_text(encoding="utf-8"))
            duration = float(plan["composition"]["duration_seconds"])
            plan["beats"] = [{
                "id": "B01", "start": 0.0, "end": duration, "script_text": "四秒剪映验证", "narrative_job": "验证原生字幕与可重排底片", "energy": "hold",
                "anchor": {"label": "剪映验证", "start": 0.2, "end": min(2.0, duration)},
                "visual": {"mode": "aroll", "reason": "人物底片就是当前验证证据", "start": 0.0, "end": duration, "support_layers": 0, "assets": [], "overlays": []},
                "template": {"engine": "none", "reason": "本测试不需要代码模板"},
                "transition_in": {"type": "none", "duration": 0.0, "motivation": "开场"}, "sfx": [], "caption_ids": ["cap-001"], "review_points": [0.2, duration - 0.1]
            }]
            plan["captions"] = [{"id": "cap-001", "text": "四秒剪映验证", "start": 0.1, "end": min(3.5, duration), "alignment_coverage": 1.0, "reviewed": True}]
            plan["representative_sample"] = {"status": "selected", "start": 0.0, "end": duration, "beat_ids": ["B01"], "reason": "覆盖字幕与底片轨", "risk_coverage": ["caption", "timing"], "artifact": None, "artifact_sha256": None}
            board_image = run_root / "review" / "motion-board" / "B01-hero.png"
            board_image.parent.mkdir(parents=True, exist_ok=True)
            Image.new("RGB", (320, 180), (12, 36, 72)).save(board_image)
            plan["motion_board"]["panels"] = [{"beat_id": "B01", "state": "hero", "image": "review/motion-board/B01-hero.png", "note": "A-roll hero"}]
            plan_path.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
            for command in (
                [sys.executable, str(SCRIPTS / "build_motion_board.py"), "--plan", str(plan_path)],
                [sys.executable, str(SCRIPTS / "approve_motion_board.py"), "--plan", str(plan_path), "--note", "Smoke approval"],
            ):
                result = subprocess.run(command, text=True, encoding="utf-8", capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
            captions = root / "captions.json"
            captions.write_text(json.dumps({"cues": plan["captions"]}, ensure_ascii=False), encoding="utf-8")
            source_manifest = root / "source-project.json"
            source_manifest.write_text(json.dumps({"engine": "video-shotcraft", "assets": [{"path": "card.png"}]}), encoding="utf-8")
            export = subprocess.run(
                [sys.executable, str(SCRIPTS / "export_jianying.py"), "--plate", str(video), "--plan", str(plan_path), "--captions", str(captions), "--staging-root", str(root / "staging"), "--draft-name", "vda-smoke", "--source-project-manifest", str(source_manifest)],
                text=True, encoding="utf-8", errors="replace", capture_output=True,
            )
            self.assertEqual(export.returncode, 0, export.stderr or export.stdout)
            result = json.loads(export.stdout)
            self.assertEqual(result["video_segments"], 1)
            self.assertEqual(result["caption_segments"], 1)
            self.assertFalse(result["template_internal_layers_editable_in_jianying"])
            content = json.loads((Path(result["draft"]) / "draft_content.json").read_text(encoding="utf-8"))
            material_paths = [row.get("path") for kind in ("videos", "audios") for row in content.get("materials", {}).get(kind, [])]
            self.assertNotIn("card.png", "\n".join(str(path) for path in material_paths))


if __name__ == "__main__":
    unittest.main()
