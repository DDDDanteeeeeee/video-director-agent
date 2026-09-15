# Video Director Agent

**库存 B-roll 新增能力（2026-09-15）：** 按内容选择生成视频、知识卡片或授权库存素材，Agent 负责库存检索、筛选与获取，再统一安排动效、画中画和后期。见 [库存 B-roll 作业链路](references/stock-broll.md)。Pexels 单素材已完成真实检索、下载、解码与配主音频入片测试，见 [实测记录](references/stock-smoke-20260915.md)；不代表全片验收或全部站点可用。未新增独立素材站 API 适配器，不依赖 MoneyPrinterTurbo 整包。

**最新输入与补缺规则：** 用户先提供完整音频和逐字稿，导演前置交付“生成视频”和“知识卡片/其他视觉素材”双清单，明确内容、位置、制作提示词/说明及责任。用户手动制作后统一回传；Agent 负责逐段匹配、缺口补足、动效包装与剪辑。卡片不要求覆盖全文。详细流程以 [导演台 SOP rev4.1](references/director-sop-current.md) 为准。

**当前导演 SOP（2026-09-14）：** [完整音频驱动、固定角色生成素材外部制作 rev4](references/director-sop-current.md)。先规划全片及图片分镜，再给出 [逐镜生成提示词](references/generation-shot-template.md)，用户手动生成并回传后统一验收剪辑。以下 0.6.0 数字人命令与发布说明保留作旧运行时兼容文档，不表示新外部生成路径已经自动化或通过全流程实片验收。

一个可安装到 Codex 的独立视频导演 Skill。用户先提供脚本文案和一条覆盖全文的完整口播音频，Skill 按真实词级时间轴选择真正需要人物出现的片段；用户只生成并回传这些数字人片段。Skill 再完成 A-roll/B-roll/画中画决策、Video Shotcraft 模板选择、HyperFrames/Remotion 制作、声音包装、逐帧审核，以及成片和剪映可编辑工程交付。原有“整段口播视频”输入仍兼容。

对标视频是可选输入：用户可以直接在 Codex 对话中上传。Skill 会提取镜头长度、切点密度、节奏曲线和抽帧证据，再由导演层分析镜头语法、信息层级和声音策略；不会复制对标片的品牌、文案或独特画面。

在制作 4–8 秒代表性视频样片之前，Skill 会先交付一张图片形式的动效分镜总览：每个板块至少展示主构图，模板、画中画、分屏和设计动效展示入场、主构图、停留与出场。用户确认素材、构图和效果方向后才进入代码渲染，减少高成本返工。

## 交付资产 README

### 这是什么

这是 `video-director-agent` 0.7.0 的可移植 Codex Skill：包内包含导演流程、执行脚本、规则、验证器、测试和交付说明；包外运行环境、第三方工具、用户素材和模型不随包分发。完整交付范围见 [项目交付文档](references/delivery/project-delivery.md)。

### 谁在用

- 直接操作者：在 Codex 或兼容 IDE 中负责视频规划、制作和复核的 Agent 操作者；
- 结果使用者：内容负责人、视频导演、审核人和需要在剪映中做末端调整的编辑；
- 环境维护者：当前电脑的所有者或本机管理员。

### 怎么用

安装后重启 Codex，先运行只读 `preflight.ps1`。环境通过后，以“脚本 + 覆盖全文的完整口播音频”创建 run；导演台输出需生成的数字人片段清单，用户只回传获批片段，再依次完成导演计划、动效分镜、代表性样片、全片预览、最终成片、QA 和可选剪映工程。具体命令、完成信号与回退方式见 [项目交付文档](references/delivery/project-delivery.md)。

### 出问题找谁

- 流程、脚本或仓库缺陷：提交到 [video-director-agent GitHub Issues](https://github.com/DDDDanteeeeeee/video-director-agent/issues)，由仓库维护者处理；
- 脚本、素材、版权、审美和批准结论：找当前视频项目负责人；
- Python、FFmpeg、Node.js、Git、剪映、磁盘或权限问题：找当前电脑的环境维护者；
- 剪映内的末端人工调整：找负责该草稿的剪辑师。未登记具体姓名和 SLA，项目交接时必须由业务负责人补充。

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
请使用 $video-director-agent，先对齐我上传的脚本和完整口播音频，规划真正需要生成的数字人片段；我回传这些片段后，再完成剪辑、包装、成片与剪映工程。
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

## 输入与两阶段流程

- 导演规划阶段必须：脚本文案和覆盖全文的完整口播音频。先完成词级对齐，再输出带精确时间码的 `plan/avatar-requests.json`。
- 用户确认清单后，只生成并回传其中 required 的数字人片段。完整口播音频始终是时间线真相。
- 兼容输入：一条覆盖全文、同时包含音频的口播/A-roll 视频。
- 可选：对标视频、品牌规范、产品素材、授权 B-roll、Logo、字体、音乐/SFX、SRT 或词级时间戳。

脚本与完整口播音频初始化：

```powershell
python scripts\new_project.py `
  --script D:\inputs\script.txt `
  --master-audio D:\inputs\narration.wav `
  --output D:\video-runs\demo
```

完成真实时间对齐、用户批准 `avatar-requests.json` 后，再接收分段数字人素材：

```powershell
python scripts\approve_avatar_requests.py `
  --request D:\video-runs\demo\plan\avatar-requests.json `
  --note "用户已确认数字人片段与生成规格"

python scripts\attach_media.py `
  --run D:\video-runs\demo `
  --avatar AV01=D:\inputs\avatar-01.mp4
```

兼容的整段口播视频初始化：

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
├─ plan/avatar-requests.json（选择性数字人路径）
├─ work/
├─ renders/
├─ review/motion-board/
└─ delivery/
```

详尽流程、计划契约和 QA 门槛位于 `references/`。本仓库不包含任何 RF02 成片、客户素材、缓存或机器绝对路径。

## 发布状态

当前版本 `0.7.0`。本版发布完整音频驱动的导演 SOP、外部生成提示词模板、知识卡片需求与补缺规则、库存素材获取及统一编排协议，并记录单素材真实入片测试。此次主要更新作业协议与证据，未新增自动生成服务或改造旧运行时状态机；保留 0.6.0 命令兼容路径。导演规则仍处于 `candidate`，新路径的全流程实片验收及跨题材验证尚未完成。
