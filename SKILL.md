---
name: video-director-agent
description: Plan and produce polished script-led videos using either a full talking-head recording or a director-selected set of avatar clips plus complete master narration audio. Use for selective A-roll requests, A-roll/B-roll/PiP decisions, captions, motion packaging, sound effects, template selection, rendered QA, and editable Jianying delivery; it plans avatar generation but does not call an avatar generator or write the script from scratch.
metadata:
  version: "0.7.0"
  short-description: "脚本与完整口播先行、按需数字人的视频导演和交付"
---

# Video Director Agent

把脚本文案、完整声音主时钟与按需人物素材变成内容驱动的专业成片。导演决策先于数字人生成和工具选择；Video Shotcraft、HyperFrames、Remotion、FFmpeg 和剪映导出只是执行器。

## 输入路由

### 内容驱动的库存 B-roll 能力（2026-09-15）

全片规划时读取 [库存 B-roll 获取与统一编排](references/stock-broll.md)。在已有生成视频与知识卡片路径之外，新增由 Agent 检索、筛选、获取授权库存素材的链路。按内容选择来源，再统一安排主画面、动效、画中画及后期；不安装 MoneyPrinterTurbo 整包，不自动连接账号或调用付费生成。前置交付扩展为三类素材清单及一条无歧义的最终显示时间线；其他既有制作和审核门禁保持不变。

### 当前固定角色外部生成路径（默认，2026-09-14）

素材准备必须前置：完整音频与逐字稿到位后，同时交付生成视频清单和知识卡片/其他视觉素材需求清单，明确内容分类、口播位置、精确文字/信息、制作提示词或说明、格式、后期用法、责任及优先级。用户按双清单手动制作后统一回传；已有素材复用与 Agent 本地动效包装另列，避免重复生成。详见现行 SOP 第4节。

最新补充为 [SOP rev4.1](references/director-sop-current.md)：最终接收完整音频、逐字稿、用户生成视频、用户知识卡片/其他视觉内容四类输入。资料允许部分覆盖；Agent 负责语义映射、可用性验收、逐段覆盖检查、在授权内补足内容及统一动效剪辑。已提供的合格生成素材直接接入，不重新要求外部生成；知识卡片按内容进行重点定位、分层解释或忠实重建，不能用低质填充或虚构证据补缺。

先读取 [导演台 SOP rev4](references/director-sop-current.md) 与 [逐镜生成包模板](references/generation-shot-template.md)。用户提供完整音频，导演先完成真实时间轴、对标分析和全片视觉规划，再提交固定角色/旁白动作/生成 B-roll 清单与明确包含画面和人物台词的提示词。用户手动外部生成、回传，经逐镜验收后统一剪辑。本文下方“选择性数字人”与旧标准工作流保留为旧脚本兼容说明；有顺序或职责冲突时，新路径以 rev4 为准。新流程的人工清单不冒充旧 JSON 契约或旧状态机，未完成全流程实片验证前不得宣称新路径已 proven。

启动选择性数字人导演规划必须输入：

- 脚本文案或脚本文件。
- 一条覆盖全文的完整口播音频；它从项目初始化起就是主时间线。

数字人片段是后续输入：

- **选择性数字人路径（默认）**：导演先按真实音频时间轴输出片段清单，用户只生成并回传清单中的数字人片段。
- **兼容路径**：也可在初始化时直接提供一条覆盖全文、同时包含音频的口播/A-roll 视频。

可选输入：

- 一条或多条对标视频。用户可直接在对话中上传；将其作为参考视频路径交给项目初始化与分析脚本。
- 品牌规范、产品素材、授权 B-roll、Logo、字体、音乐或 SFX。
- 已有字幕或逐字时间戳。

用户给齐脚本和完整口播音频时，创建 `selective-avatar` run；先完成真实词级对齐，再按 [选择性数字人契约](references/avatar-requests.md) 输出带精确时间码的 `plan/avatar-requests.json`，不得要求用户先生成整段数字人视频。用户已经给齐输入时，不重复做需求发现或全量环境扫描。读取 [包边界](references/package-boundary.md)、[输入契约](references/input-contract.md)、[运行环境契约](references/runtime-environment.md) 和 [导演规则](references/director-rules.md)。只有存在对标视频时再读取 [对标视频分析](references/reference-video.md)。

## 环境前置门禁

本 Skill 在 Codex 或兼容 IDE 中运行。包内只包含导演规则、执行脚本、模板契约、验证器和测试；Python、FFmpeg、Node.js、Git、剪映、模型及第三方仓库均属于用户电脑的外部运行环境。每个新机器或环境变化后，先运行不依赖 Python 的宿主预检：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\preflight.ps1 -JsonOut preflight.json
```

固定宿主条件是 Python 3.10+、FFmpeg/ffprobe、Node.js 22+、npm/npx 与 Git；它们不是按任务选择的能力。首次宿主预检不加项目开关。外部工具已就绪后，必须为每个 run 执行 `bootstrap.ps1`，安装隔离的核心 Python 依赖、固定版本 HyperFrames，并准备固定提交的 Video Shotcraft/Remotion 运行时；再用 `-ProjectRoot RUN` 复检。ASR 与剪映导出才是 `-RequireAsr`、`-RequireJianying` 控制的任务开关。`phase=blocked-host` 表示固定宿主工具或本次明确要求的剪映草稿路径未配置；`phase=needs-bootstrap` 表示宿主已就绪，只需准备当前项目依赖。

若退出码为 `2` 或 `status=blocked`，按 `phase` 停在相应边界。用户可以自行配置；也可以明确授权 Codex/IDE 使用该电脑的正常系统渠道代为配置。工具已经存在但 IDE 无法从 PATH 发现时，用 `scripts/configure_runtime.ps1` 把外部可执行文件和剪映草稿目录持久记录到用户配置；该配置不进入 Skill。Skill 不提供、不缓存也不分发系统安装包。不能因为用户调用了 Skill 就推定其授权安装软件或联网下载依赖。

## 决策架构

每个项目都由同一个 Video Director Agent 持有四类决策：

1. **内容导演**：先理解论点、语义锚点和情绪，并决定哪些文案真正需要人物出镜；完整口播原声是主时间线。
2. **视觉导演**：逐语义段在 A-roll、B-roll、画中画、分屏、产品/UI 证据、设计型解释、成熟模板和干净停留之间做选择。这些都是平级可选方法；输入内容、证据质量和叙事任务决定选择，A-roll 与 B-roll 都不是预设主轨或固定比例。
3. **能力导演**：为已经确定的视觉任务选择精确模板与执行器；`none` 是合法且常常更好的选择。
4. **审核导演**：在高成本渲染前拦截素材、时序、遮挡、字幕、模板误用和廉价感问题；渲后用真实帧复核。

## 标准工作流

0. 执行固定宿主预检；宿主通过后创建 run，始终 bootstrap 核心项目运行时，随后执行项目预检。只有 ASR 与剪映按本片需求启用。宿主未通过时不得读取用户媒体；项目依赖未通过时不得进入高成本制作。
1. 运行 `scripts/new_project.py --script ... --master-audio ...`，把脚本和完整口播音频冻结到独立 run，生成哈希、媒体元数据和计划骨架；完整音频立即成为 `master_clock`。原件不可修改。调用 Python 脚本时优先使用当前项目 `.video-director/.venv` 中的解释器。
2. 优先使用用户提供的时间戳字幕。否则运行 `scripts/transcribe.py` 生成真实词级时间，再用 `scripts/align_script.py` 对齐脚本并检查覆盖率。不得按预计语速、数字人片段时长或脚本文字长度猜时间。
3. 内容导演根据真实时间轴完成 `plan/avatar-requests.json`：逐段写明原文、精确起止时间、人物出现的叙事理由、全屏/PiP/分屏/抠像用途、景别、表情、视线、手势、留白、优先级和首尾把手。先给用户审核；明确批准后运行 `approve_avatar_requests.py`。
4. 用户只生成获批片段并回传。运行 `attach_media.py` 校验清单 ID、视频流、哈希、时长和必需片段；数字人素材只作为画面层，完整口播继续保持 `master_clock`。
5. 若有对标视频，运行 `scripts/analyze_reference.py`。机械分析只产生镜头节奏和抽帧证据；Agent 必须补全叙事结构、A/B-roll 比例、构图、转场、声音与审美判断。只迁移抽象语法，不复制对标片的品牌、画面、文案或受版权保护的独特表达。
6. 把 `plan/director-plan.json` 升级为完整定时计划。每个 beat 必须包含叙事任务、口播锚点、视觉到达时间、视觉模式及选择理由、素材来源、模板决定、转场、声音和审核帧。不能先假定 A-roll 再寻找装饰层。结构见 [计划契约](references/director-plan.md)。
7. 先锁素材再做效果。按 [素材账本](references/asset-ledger.md) 记录路径哈希、来源、许可、叙事角色、质量和水印审核；没有合适素材时重新选择 A-roll、产品证据、设计型解释或干净停留，并明确记录缺口，不能用低质量填充物掩盖。
8. 用 `scripts/shotcraft_catalog.py` 查询 Video Shotcraft。选中模板后必须遵循 `library.json → 配方卡全文 → 卡片指定的准确 demo 源码 → 素材适配`，保留配方命门、缓动、时值比例和 hold；不能只凭模板名字重写相似动画。
9. 在写动效代码和渲染视频前制作 [动效分镜](references/motion-board.md)。用真实候选素材和选定模板的静态状态图展示主构图；使用模板、画中画、分屏或设计动效的 beat 还要展示 entry、hero、hold、exit。先运行 `build_motion_board.py` 生成可解码总览并冻结图片哈希；用户明确批准后才运行 `approve_motion_board.py`，把批准绑定到当前计划、样片区间、面板和总览图的哈希。批准前不得渲染视频样片。
10. 按 [执行器契约](references/execution-backends.md) 实现。主时间线保留完整口播时钟；数字人片段和复杂动效都是可替换的 scene insert/plate，不重建或漂移原声。
11. 导演台必须在计划中选择 4–8 秒代表性样片区间，说明它覆盖的高风险项（时序、模板、转场、字幕、声音、安全区或素材质量），不能固定取开头。分镜批准后先渲该样片，再渲低成本全片预览；通过后才做最终分辨率成片。每一阶段都运行验证器并按 [Run 状态契约](references/run-state.md) 写入顺序检查点，连接中断后只从最后一个哈希有效的检查点恢复。
12. 最终导出至少包含成片、干净底片、字幕文件、导演计划、数字人请求清单、动效分镜、素材来源表、代码驱动场景源工程和 QA 报告。Video Shotcraft/HyperFrames/Remotion 的卡片、文字与视觉素材必须在分镜批准后写入源工程并完成渲染；进入剪映后不能把烘焙 plate 还原成原生图层。需要修改模板内部素材时，由自然语言驱动 Agent 修改源工程并局部重渲染。用户需要剪映时运行 `scripts/export_jianying.py`，将 clean plate、原生字幕和音频轨写入用户确认的草稿目录；剪映负责片段重排、字幕、声音和普通后期微调，不负责代码模板内部替换。

## 时序硬约束

- 支撑画面必须在关键词之前 4–8 帧或最迟与关键词同时可识别；禁止话先说、画面后到。
- beat 由论点、证据或情绪变化触发，不由标点、每句话或每次呼吸触发。
- A-roll 是稳定的人物锚点，不是每句话推拉一次的运镜触发器。
- 字幕来自真实语音时间；短语完整、进入与结束明确，并与人脸、产品和信息图保持安全区。
- 一种强效果通常只做一次主角；镜头和信息落定后必须留出可阅读的 hold。
- 转场需要同时检查出画与入画两侧，不允许 opacity 过渡露出不匹配的底层画面。
- 定点返修直接走 `问题时间码 → 相邻帧检查 → 局部修复 → 局部预览 → 最终文件验证`，不得重新扫描或重做无关部分。

## 能力选择

- **Video Shotcraft**：成熟镜头配方、准确 demo 实现与声音资产；只负责视觉执行，不负责剪映交付。
- **HyperFrames**：HTML/GSAP 主时间线、字幕、信息图、画中画、可确定性渲染。
- **Remotion**：只有选定模板或定制镜头需要 React/逐帧实现时使用，作为 scene insert，不夺取导演权。
- **FFmpeg/ffprobe**：媒体检查、转码、抽帧、原声保持、混音、编码和机械 QA。
- **剪映**：最终人工微调与二次编辑交付端；接收已完成时间线、字幕和音频轨，不参与模板选择、代码模板内部素材替换或程序动效渲染。
- **A-roll/直接剪切/none**：当人本身最有说服力时优先选择。

不得把品牌色当成创意策略本身；品牌只负责视觉一致性，镜头质量来自内容、素材、构图、运动和声音的共同判断。

## 审核门槛

交付前读取 [QA 契约](references/qa.md)，至少验证：

- 全片可解码、时长/帧率/分辨率正确、无意外黑帧或缺帧。
- 每个口播锚点的画面在锚点前或同时到达。
- 字幕与实际口播同步，不遮挡人脸、产品或证据区。
- A-roll、B-roll、画中画、标题和字幕没有非预期遮挡。
- 模板与叙事任务一致；未把“能用”误当成“应该用”。
- 转场逐帧连续，没有混层、闪底、提前消失或生硬跳变。
- 素材来源、许可与缺口已记录。

任何一项失败都回到最早拥有该问题的阶段修复。没有实际渲染证据时，不得声称成片完成。

## 权限与停止条件

- 安装 Python、FFmpeg、Node.js、Git、剪映或其它系统工具属于 Skill 之外的本机前置动作，必须展示缺失项并获得明确授权；不得静默安装，也不得把安装包复制进 Skill。
- 联网下载模板、依赖或素材前说明来源与用途并获得所需授权；不自动全局安装。
- 公开 B-roll 仍需记录 URL、作者/站点、许可、下载时间和本地哈希。
- 不把用户视频、脚本、字幕、品牌资料或本地绝对路径写入 Skill 仓库。
- 用户未授权发布、上传、账号登录、付费或删除时停止在本地交付。
- 若 ASR 覆盖率不足、素材无法证明关键主张、依赖不可用或真实帧审核失败，明确标记 `blocked`/`needs-fix`，不得用占位素材或假通过替代。

## 输出契约

环境阻塞时返回：预检报告路径、缺失工具、用途、外部配置建议和等待授权状态；不得把“Skill 已安装”等同于“运行环境已就绪”。环境就绪并完成制作后返回：导演摘要、最终成片路径、可编辑工程路径（若请求）、计划与素材来源路径、验证证据、未解决素材缺口和剩余风险。区分 `Skill 已安装`、`环境就绪`、`已规划`、`已实现`、`已渲染`、`已验证`、`用户已确认`。

## Observation hooks

每次真实运行只在当前视频 run 中记录：Skill 版本、`runtime-lock.json`、输入哈希、参考分析状态、字幕覆盖率、计划校验结果、模板卡与 demo 路径、渲染 QA、可编辑工程结构和用户反馈。不要把用户媒体、文本、绝对路径或私有证据回写到 Skill 仓库。

## Feedback hooks

出现以下反馈时更新相应规则或测试：画面晚于口播、字幕错位、B-roll 不相关/低质、标题遮挡人脸或产品、模板用错、转场闪底、可编辑工程无法打开、依赖版本漂移、明确返修仍触发全量重做。先保留失败时码和验证证据，再做窄修复；不得把单次审美偏好直接升级为所有项目的硬规则。

## Rollback

- 运行时失败：回到最后一个通过验证的 `director-plan.json` 与低成本预览；保留 `input/`、来源表和证据，只重新生成 `work/`、`renders/`、`review/`、`delivery/` 中受影响的产物。
- 依赖升级失败：按 `runtime-lock.json` 回到固定版本，不在失败环境继续叠加补丁。
- Skill 升级失败：使用 `install.ps1 -Force` 创建的时间戳备份恢复上一版；先重启 Codex 并重跑 `quick_validate` 和 smoke test。
- 不自动删除用户原件、已交付成片、剪映草稿或任何未确认可再生的数据。
