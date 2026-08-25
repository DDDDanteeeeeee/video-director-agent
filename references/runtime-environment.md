# Codex / IDE 本机运行环境契约

Video Director Agent 是 Codex 或兼容 IDE 中的 Skill，不是包含全部编解码器、剪辑软件和模型的桌面安装包。Skill 的代码与运行环境必须分离，边界见 [Skill 包边界](package-boundary.md)。

## 核心环境

| 工具 | 最低要求 | 用途 |
|---|---|---|
| Python | 3.10+ | 初始化项目、字幕对齐、计划与交付校验 |
| FFmpeg + ffprobe | 同一可执行发行版 | 媒体探测、转码、抽帧、混音与机械 QA |
| Node.js + npm + npx | 22+ | HyperFrames、Remotion 与模板工具链 |
| Git | 当前受支持版本 | 获取并固定 Video Shotcraft |

Codex Desktop 自带且能被当前任务执行的 Python、Node.js 或 Git 可以复用；Codex 应先通过自身的 workspace dependency discovery 获得真实路径。一次性运行可写入当前进程的 `VIDEO_DIRECTOR_*`，持久运行则在用户明确授权后用 `configure_runtime.ps1` 记录路径。其它 IDE 使用其终端可见的 PATH 或同一用户配置。Skill 不猜某个 IDE 的私有缓存目录，也不因 PATH 形式不同而重复安装工具。

以上四项是固定运行条件，不因本片最终是否选择 A-roll、B-roll 或某种模板而取消。

## 固定项目运行时与任务开关

每个视频 run 都必须通过 `bootstrap.ps1` 建立隔离核心运行时：`requirements-core.txt`、固定版本 HyperFrames、固定提交的 Video Shotcraft，并完成其 Remotion/npm 依赖准备。它们是导演台随时可调用的核心能力，不能等计划选完才临时安装。

只有以下部分按任务启用：

- 没有可信词级时间戳：当前项目需要 `faster-whisper`；模型下载与推理空间另行检查。
- 请求剪映可编辑工程：用户电脑需要安装剪映专业版，并确认 `全局设置 → 草稿位置`；当前项目只需 `pyJianYingDraft`。Video Shotcraft 与剪映交付互不依赖。
- 具体模板额外要求的字体、浏览器、GPU 或专有编解码器：只在计划选中后追加检查；这不改变 HyperFrames 与 Shotcraft 核心运行时必须预先就绪的规则。
- GPU、专有编解码器、字体和模型只在项目确实需要时列入，不作为所有用户的固定前置。

## 运行前只读预检

```powershell
powershell -ExecutionPolicy Bypass -File scripts\preflight.ps1 `
  -JsonOut .\preflight.json
```

首次宿主预检不追加项目开关。宿主就绪并运行 bootstrap 后，项目复检始终传入 `-ProjectRoot <RUN>`，再按任务追加：

- `-RequireAsr`
- `-RequireJianying`
- `-ProjectRoot <RUN>`（始终检查核心 Python、HyperFrames 与 Shotcraft；`-RequireShotcraft` 仅保留旧调用兼容）

`status=blocked` 或退出码 `2` 时查看 `phase`：`blocked-host` 先配置外部工具或剪映路径，`needs-bootstrap` 只配置当前项目隔离依赖。预检不会安装软件、下载依赖、修改 PATH、连接剪映或读取用户媒体。

工具已安装但当前 IDE 无法从 PATH 发现时，经用户授权写入持久配置：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\configure_runtime.ps1 `
  -PythonPath <PYTHON> -FfmpegPath <FFMPEG> -FfprobePath <FFPROBE> `
  -NodePath <NODE> -NpmPath <NPM> -NpxPath <NPX> -GitPath <GIT>
```

需要剪映时另行记录用户在剪映设置中确认的草稿位置：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\configure_runtime.ps1 `
  -JianyingDraftRoot <JIANYING_DRAFT_ROOT>
```

磁盘空间敏感时，可把 ASR 模型缓存放到空间充足的盘：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\configure_runtime.ps1 `
  -AsrModelCache <MODEL_CACHE>
```

Windows 默认写入 `%LOCALAPPDATA%\VideoDirectorAgent\runtime.json`；其它系统写入 `~/.config/video-director-agent/runtime.json`。配置只保存路径，不包含二进制、凭据或用户媒体。

## 外部环境配置

用户可以自行配置，也可以明确授权 Codex/IDE 在当前电脑上代为配置。代为配置时使用当前操作系统的正常渠道，例如 Windows Winget、macOS Homebrew、Linux 发行版包管理器或厂商官方安装程序；先展示将执行的命令与影响范围。Skill 仓库不提供安装包、不复制系统二进制、不修改全局 ACL，也不内置 `sudo` 或管理员权限流程。

Windows 常见包标识仅作为提示：

```text
Python.Python.3.12
Gyan.FFmpeg
OpenJS.NodeJS.LTS
Git.Git
```

实际安装动作必须发生在 Skill 之外，并得到用户授权。完成后重启终端/IDE，重新运行预检；复检成功才进入媒体项目。

## 当前项目隔离依赖

核心环境已就绪且用户允许联网后，可以运行：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\bootstrap.ps1 `
  -ProjectRoot <RUN> `
  -WithAsr `
  -WithJianying
```

`bootstrap.ps1` 只为当前项目建立 `.video-director`：始终创建隔离 Python 环境、安装核心校验依赖、固定并准备 Video Shotcraft/Remotion、安装固定 HyperFrames；`-WithAsr` 与 `-WithJianying` 只追加各自依赖。它不安装 Python、FFmpeg、Node.js、Git 或剪映客户端。已有相同固定版本的 Shotcraft checkout 可通过 `-ExistingShotcraftRoot` 复用。

剪映草稿实际写入属于用户本地环境动作：先在 staging 目录生成并结构校验；只有用户明确要求放入剪映草稿库且草稿根目录已确认时，才执行 `export_jianying.py --install`。随后必须在目标机器实际打开，对支持的 plate、字幕或音频轨完成一次修改并保存。Shotcraft/HyperFrames/Remotion 内部素材必须在进入剪映前通过动效分镜确认并写入源工程；需要替换时由 Agent 修改源工程并局部重渲染。当前正式支持与验收目标为 Windows 剪映；其它系统只可生成 staging 草稿，未在目标剪映实际打开前不得宣称可编辑交付完成。
