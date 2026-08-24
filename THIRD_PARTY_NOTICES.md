# Third-party integrations

This repository does not vendor the following projects or system runtimes. Preflight reports missing tools; system installation and project bootstrap run only after the operator authorizes the corresponding machine or network changes.

- Video Shotcraft — <https://github.com/Vincentwei1021/video-shotcraft>, pinned by default to commit `0d6f0b57f0d4d6700761644c07f7ef03c3e50234`, MIT License.
- HyperFrames CLI — invoked through `npx hyperframes@0.7.107`; review its package license and release notes before changing the pin.
- FFmpeg/ffprobe — external system binaries; distribution and codec terms depend on the user's build.
- faster-whisper — task-conditional local ASR dependency; required when trusted word-level timestamps are not supplied and installed only with `-WithAsr`.
- pyJianYingDraft — optional Jianying draft dependency, installed only with `-WithJianying`.

Video Shotcraft recipes and demo code remain governed by their upstream license. Reference videos and downloaded B-roll remain governed by their respective owners and licenses.
