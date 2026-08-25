# Third-party integrations

This repository does not vendor the following projects or system runtimes. Preflight reports missing tools; system installation and project bootstrap run only after the operator authorizes the corresponding machine or network changes.

- Video Shotcraft — <https://github.com/Vincentwei1021/video-shotcraft>, pinned and validated through `references/runtime-pins.json` at commit `986427ee909a14dfaa96f6fa6cd7cfaa69b55881`, Apache License 2.0.
- HyperFrames CLI — installed project-locally at `hyperframes@0.7.107`; review its package license and release notes before changing the pin.
- Remotion — installed as part of the pinned Shotcraft npm runtime. Remotion has its own licensing terms, including commercial-use conditions; the operator must confirm that the intended use and organization are covered before a commercial render. The Skill does not grant or redistribute a Remotion license.
- FFmpeg/ffprobe — external system binaries; distribution and codec terms depend on the user's build.
- faster-whisper — task-conditional local ASR dependency; required when trusted word-level timestamps are not supplied and installed only with `-WithAsr`.
- pyJianYingDraft — optional Jianying draft dependency, installed only with `-WithJianying`.

Video Shotcraft recipes and demo code remain governed by their upstream license. Reference videos and downloaded B-roll remain governed by their respective owners and licenses.
