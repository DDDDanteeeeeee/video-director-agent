# Video Director Agent

一个可安装到 Codex 的独立视频导演 Skill。输入脚本文案和口播视频，Skill 负责内容理解、真实语音对齐、A-roll/B-roll/画中画决策、Video Shotcraft 模板选择、HyperFrames/Remotion 制作、声音包装、逐帧审核，以及成片和剪映可编辑工程交付。

对标视频是可选输入：用户可以直接在 Codex 对话中上传。Skill 会提取镜头长度、切点密度、节奏曲线和抽帧证据，再由导演层分析镜头语法、信息层级和声音策略；不会复制对标片的品牌、文案或独特画面。

## 安装

最直接的方式是把仓库克隆或解压到：

```text
~/.codex/skills/video-director-agent/
```

也可以在仓库根目录运行：

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

安装后重启 Codex。随后可直接说：

```text
请使用 $video-director-agent，根据我上传的脚本、口播视频和对标视频完成剪辑与包装，并交付成片和剪映工程。
```

## 包内与包外

下载到 Codex/IDE 的 Skill 包含已经落地的导演流程、执行脚本、规则、验证器、测试和剪映工程导出代码；不包含 Python、FFmpeg、Node.js、Git、剪映客户端、模型、Video Shotcraft 仓库、用户素材或缓存。完整边界见 [包边界](references/package-boundary.md)。

## 首次调用：先检查用户电脑

首次调用时运行不依赖 Python 的预检：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\preflight.ps1 -JsonOut .\preflight.json
```

如果返回 `status=blocked`，Codex/IDE 先把缺失工具、用途和配置范围告诉用户并等待选择，不能开始读取或剪辑素材。用户可以自己安装，也可以明确授权 Codex/IDE 在当前电脑上通过系统正常渠道帮助配置；这是 Skill 之外的本机环境动作，仓库不携带任何系统安装包。

工具已经存在但 IDE 无法从 PATH 发现时，可把真实路径持久写入用户配置：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\configure_runtime.ps1 `
  -PythonPath <PYTHON> -FfmpegPath <FFMPEG> -FfprobePath <FFPROBE> `
  -NodePath <NODE> -NpmPath <NPM> -NpxPath <NPX> -GitPath <GIT>
```

该配置位于 Skill 之外，升级或重装 Skill 不会丢失。配置完成后重新预检。

核心环境就绪、创建视频项目后，在获得用户允许联网安装项目级依赖的前提下运行：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\bootstrap.ps1 -ProjectRoot D:\my-video-project -WithAsr -WithJianying
```

如果机器上已经有同一固定版本的 Video Shotcraft，可避免重复下载：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\bootstrap.ps1 `
  -ProjectRoot D:\my-video-project `
  -ExistingShotcraftRoot D:\tools\video-shotcraft
```

核心依赖是 Node.js、Python 3.10+、FFmpeg/ffprobe 和 Git。没有可信时间戳时 ASR 是当前任务的必需依赖；需要可编辑剪映工程时，用户电脑还需安装剪映、确认草稿目录，项目环境需有 `pyJianYingDraft`。Video Shotcraft、ASR 与剪映 Python 包可由 `bootstrap.ps1` 安装到当前视频项目的 `.video-director`，不会污染系统 Python。Shotcraft 只服务视觉模板，剪映只接收最终可编辑时间线，两者没有运行依赖。详见 [运行环境契约](references/runtime-environment.md)。

## 输入

- 必须：脚本文案、口播/A-roll 视频。它的音频是时间线真相，画面只是 A-roll、B-roll、PiP、动效、模板等展示手段之一。
- 可选：对标视频、品牌规范、产品素材、授权 B-roll、Logo、字体、音乐/SFX、SRT 或词级时间戳。

初始化示例：

```powershell
python scripts\new_project.py `
  --script D:\inputs\script.txt `
  --aroll D:\inputs\speaker.mp4 `
  --reference D:\inputs\reference-01.mp4 `
  --output D:\video-runs\demo
```

默认复制输入并计算 SHA-256，以防聊天附件或临时路径失效。磁盘空间紧张时可显式使用 `--ingest-mode reference`，但源文件之后不能移动。

## 关键产物

```text
video-run/
├─ project.json
├─ input/
├─ analysis/
├─ plan/director-plan.json
├─ work/
├─ renders/
├─ review/
└─ delivery/
```

详尽流程、计划契约和 QA 门槛位于 `references/`。本仓库不包含任何 RF02 成片、客户素材、缓存或机器绝对路径。

## 发布状态

当前版本 `0.3.0`。导演规则来自一次完成机械 QA 的真实长视频交付，并已去除项目专属内容；因此经验等级为 `candidate`，不是跨多类型项目验证后的 `proven`。GitHub 发布后，应使用至少两个不同题材/画幅的真实项目做前向复测，再晋级稳定版。
