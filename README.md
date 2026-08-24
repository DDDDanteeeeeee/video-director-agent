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

## 首次运行

Skill 本体不携带第三方仓库和大型模型。创建视频项目后，在获得用户允许联网安装依赖的前提下运行：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\bootstrap.ps1 -ProjectRoot D:\my-video-project -WithAsr -WithJianying
```

如果机器上已经有同一固定版本的 Video Shotcraft，可避免重复下载：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\bootstrap.ps1 `
  -ProjectRoot D:\my-video-project `
  -ExistingShotcraftRoot D:\tools\video-shotcraft
```

核心依赖是 Node.js、Python 3.10+、FFmpeg/ffprobe 和 Git。ASR 与剪映导出是可选本地依赖；所有依赖都安装到当前视频项目的 `.video-director`，不会全局污染 Python 或 Node 环境。

## 输入

- 必须：脚本文案、A-roll/口播视频。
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

当前版本 `0.1.0`。导演规则来自一次完成机械 QA 的真实长视频交付，并已去除项目专属内容；因此经验等级为 `candidate`，不是跨多类型项目验证后的 `proven`。GitHub 发布后，应使用至少两个不同题材/画幅的真实项目做前向复测，再晋级稳定版。
