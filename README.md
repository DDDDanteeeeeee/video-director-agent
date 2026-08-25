# Video Director Agent

一个可安装到 Codex 的独立视频导演 Skill。输入脚本文案和口播视频，Skill 负责内容理解、真实语音对齐、A-roll/B-roll/画中画决策、Video Shotcraft 模板选择、HyperFrames/Remotion 制作、声音包装、逐帧审核，以及成片和剪映可编辑工程交付。

对标视频是可选输入：用户可以直接在 Codex 对话中上传。Skill 会提取镜头长度、切点密度、节奏曲线和抽帧证据，再由导演层分析镜头语法、信息层级和声音策略；不会复制对标片的品牌、文案或独特画面。

在制作 4–8 秒代表性视频样片之前，Skill 会先交付一张图片形式的动效分镜总览：每个板块至少展示主构图，模板、画中画、分屏和设计动效展示入场、主构图、停留与出场。用户确认素材、构图和效果方向后才进入代码渲染，减少高成本返工。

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

固定宿主依赖是 Node.js 22+、Python 3.10+、FFmpeg/ffprobe、npm/npx 和 Git；固定项目运行时是核心 Python 校验依赖、HyperFrames 与已完成 npm/Remotion 准备的 Video Shotcraft。它们是导演台运行条件，不因本片最后选 A-roll 或 B-roll 而省略。没有可信时间戳时再追加 ASR；需要可编辑剪映工程时再追加剪映、草稿目录和 `pyJianYingDraft`。全部项目依赖由 `bootstrap.ps1` 安装到当前视频项目的 `.video-director`，不会污染系统 Python。详见 [运行环境契约](references/runtime-environment.md)。

代码驱动场景在进入剪映前完成：用户先批准动效分镜，Agent 再把最终卡片、文字和素材写入 Shotcraft/HyperFrames/Remotion 源工程并渲染 plate。剪映保留可重排的 plate、原生字幕和音频轨；模板内部素材需要修改时，通过自然语言修改随交付保留的源工程并局部重渲染，不能在剪映中把扁平视频还原为模板图层。

## 输入

- 必须：脚本文案、口播视频。它的音频是时间线真相；A-roll、B-roll、PiP、分屏、动效、模板与干净停留都是导演台按内容选择的平级展示手段。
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
├─ run-state.json
├─ input/
├─ analysis/
├─ plan/director-plan.json
├─ work/
├─ renders/
├─ review/motion-board/
└─ delivery/
```

详尽流程、计划契约和 QA 门槛位于 `references/`。本仓库不包含任何 RF02 成片、客户素材、缓存或机器绝对路径。

## 发布状态

当前版本 `0.5.0`。本版把固定运行时、真实图片分镜、哈希绑定审批、代表性样片选择、顺序检查点、素材/字幕硬校验和剪映边界落实为可执行契约。导演规则仍处于 `candidate`：现有证据不足以证明跨多类型项目均稳定；应使用至少两个不同题材/画幅的真实项目做前向复测，再晋级 `proven`。
