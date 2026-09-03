# Video Director Agent 0.6.0 项目交付文档

本文面向接手 `video-director-agent` 的 Codex/兼容 IDE 操作者、视频导演、审核人、剪辑师和本机环境维护者，从“获得仓库或 ZIP”开始，完成“脚本与完整口播主音频先行、按需数字人、内容驱动视觉规划、动效分镜、样片、成片、QA 和可选剪映交付”。全文包含五个模块，适用于 0.6.0 与当前 Windows 正式验收目标。不包含数字人生成服务、脚本改写、系统软件安装包、第三方模型、客户素材、账号操作、发布或上传。

> 状态说明
>
> - 已验证：有 2026-09-01 当前本机执行证据。
> - 配置要求：必须完成，但不代表已经执行。
> - 预期结果：按步骤执行后应该出现，当前项目未必已经观察。
> - 未验证：本次没有执行或缺少所需依赖/目标应用证据。
> - 待确认：需要业务负责人补充信息或做选择。

## 当前交付状态

| 项目 | 状态 | 当前证据 |
|---|---|---|
| Skill 版本 | 已验证 | `VERSION=0.6.0`，`SKILL.md` metadata 为 0.6.0 |
| 包结构与私有路径扫描 | 已验证 | `scripts/validate_skill_package.py` 返回 `status=pass`、`errors=[]` |
| Python 单元测试 | 已验证/有跳过 | 16 项中 15 通过，1 项因当前测试环境未启用 `pyJianYingDraft` 跳过 |
| 官方 Skill 格式校验 | 已验证 | `skill-creator/scripts/quick_validate.py` 返回 `Skill is valid!`；运行时显式启用 UTF-8 |
| Windows 预检与干净安装冒烟 | 已验证 | `tests/test_windows.ps1` 返回 `Windows runtime and clean-install checks passed.` |
| 本机已安装 Skill | 已验证但文档未同步 | 0.6.0 已安装；本轮交付文档只写入源码与新 ZIP，未在未获安装授权时覆盖本机安装目录 |
| 剪映真实打开、修改、保存 | 未验证 | 本轮没有启用 `pyJianYingDraft`，也没有打开剪映；不得把单元测试跳过当成已验证 |
| 导演经验等级 | `candidate` | 规则已在现有类型中落地，但尚无至少两个不同题材/画幅的前向真实项目证据 |
| GitHub 发布 | 未执行 | 本地工作树存在未提交改动；当前远端基线为 `60399b8`，本轮没有 push、release 或 PR |

## 工具定位与使用场景

### 工具定位

`video-director-agent` 是运行在 Codex 或兼容 IDE 中的视频导演与交付 Skill。它把完整口播音频作为唯一主时钟，先决定人物、B-roll、画中画、分屏、信息动效、成熟模板或干净停留各自该在什么位置出现，再调用 Video Shotcraft、HyperFrames、Remotion、FFmpeg 和可选剪映导出完成可审核交付。

它不是“一键套模板生成视频”的桌面软件，也不把外部工具、模型、素材或剪映打包进 Skill。

### 目标用户

- 直接操作者：在 Codex 或兼容 IDE 中执行导演规划、素材入库、模板选择、动效实现和 QA 的 Agent 操作者；
- 结果使用者：内容负责人、视频导演、审核人、发布前质量负责人和剪映末端编辑；
- 环境维护者：负责 Python、FFmpeg、Node.js、Git、剪映、权限、网络和磁盘的电脑所有者或管理员。

### 典型使用场景

1. 用户已有最终脚本与覆盖全文的完整口播音频，希望导演先规划真正需要生成的数字人片段，减少数字人额度浪费。
2. 用户已有整段口播/A-roll 视频，希望沿兼容路径完成 A-roll、B-roll、画中画、动效、字幕、声音和剪映交付。
3. 用户提供对标视频，希望只迁移节奏、镜头语法、信息层级和声音策略，不复制品牌、文案或受版权保护的独特画面。
4. 用户需要在高成本渲染前通过静态动效分镜确认素材、构图和效果，再进入 4–8 秒代表性样片与全片。

### 输入与输出

| 类型 | 内容 | 提供者/接收者 |
|---|---|---|
| 必填输入 | 最终脚本文案、覆盖全文的一条完整口播音频 | 当前视频项目负责人提供 |
| 后续输入 | 用户批准清单后生成的分段数字人视频 | 用户或数字人制作方提供 |
| 兼容输入 | 覆盖全文且含音频的整段口播/A-roll 视频 | 当前视频项目负责人提供 |
| 可选输入 | 对标视频、品牌规范、产品素材、授权 B-roll、Logo、字体、SFX/BGM、已有字幕或词级时间戳 | 当前视频项目负责人提供 |
| 计划输出 | `avatar-requests.json`、`director-plan.json`、素材账本、动效分镜与批准记录 | 项目负责人和执行 Agent 使用 |
| 视频输出 | 代表性样片、低成本全片预览、最终成片、clean plate、字幕、声音资产 | 审核人、发布负责人使用 |
| 交接输出 | 源工程、QA 报告、来源表、可选剪映草稿 | Agent、剪辑师和维护者使用 |

### 适用边界

- 适用：以脚本和真实语音为主轴的课程、产品说明、知识讲解、企业内容和带人物锚点的长短视频；
- 不适用：脚本从零创作、数字人平台调用、直播实时切换、未经许可的素材抓取、账号登录、付费、发布和删除；
- 证据边界：程序生成的解释画面不能冒充产品实拍或事实证据；来源未知的素材不能证明具体主张；
- 剪映边界：剪映可调整 plate、字幕、音频和普通时间线；代码模板内部卡片、文字、素材和运动必须回源工程修改并局部重渲染。

## 模块一：安装、环境与项目隔离运行时

完成本模块后，操作者能够确认 Skill 可被发现、宿主工具齐全，并在指定 run 内准备隔离的核心运行时。

### 1.1 定义路径并安装 Skill

> 配置要求
>
> 安装会写入用户的 Codex Skill 目录。覆盖已有安装必须显式使用 `-Force`；脚本会先把旧安装移动为时间戳备份。安装后必须重启 Codex。未经用户明确要求，不执行覆盖安装。

在 PowerShell 中定义本次路径：

```powershell
$SourceRoot = 'C:\path\to\video-director-agent'
$SkillRoot = Join-Path $HOME '.codex\skills\video-director-agent'
$RunRoot = 'D:\video-runs\project-id'
```

首次安装：

```powershell
powershell -ExecutionPolicy Bypass -File (Join-Path $SourceRoot 'install.ps1')
```

已有安装升级：

```powershell
powershell -ExecutionPolicy Bypass -File (Join-Path $SourceRoot 'install.ps1') -Force
```

预期结果：

```text
Installed Video Director Agent to $HOME\.codex\skills\video-director-agent
Restart Codex so the available skills list is refreshed.
```

验证方法：重启 Codex 后确认可用 Skills 列表包含 `video-director-agent`，并读取：

```powershell
Get-Content -LiteralPath (Join-Path $SkillRoot 'VERSION')
```

通过条件：输出 `0.6.0`，且 Codex 能按名称发现该 Skill。

### 1.2 只读宿主预检

在 `$SkillRoot` 运行：

```powershell
Set-Location -LiteralPath $SkillRoot
powershell -ExecutionPolicy Bypass -File .\scripts\preflight.ps1 -JsonOut .\preflight.json
```

固定宿主条件：

| 工具 | 最低要求 | 用途 |
|---|---:|---|
| Python | 3.10+ | 初始化、时间对齐、计划与交付校验 |
| FFmpeg + ffprobe | 同一发行版 | 媒体探测、转码、抽帧、混音和机械 QA |
| Node.js + npm + npx | 22+ | HyperFrames、Remotion 和模板工具链 |
| Git | 受支持版本 | 获取并固定 Video Shotcraft |

通过条件：`preflight.json` 中 `status=ready`。若为 `status=blocked` 或退出码 `2`，先看 `phase`：

- `blocked-host`：缺少宿主工具或明确要求的剪映草稿路径；
- `needs-bootstrap`：宿主已就绪，但当前 run 尚未准备隔离依赖。

预检不会安装软件、下载依赖、修改 PATH、连接剪映或读取用户媒体。

### 1.3 配置已有工具并 bootstrap 当前 run

> 强制执行
>
> 系统工具安装发生在 Skill 之外；只有用户明确授权后，Codex/IDE 才能通过正常系统渠道代为配置。项目 bootstrap 会联网下载项目依赖，也需要事先授权。

工具已经存在但当前 IDE 找不到时，记录真实路径：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\configure_runtime.ps1 `
  -PythonPath 'C:\path\to\python.exe' `
  -FfmpegPath 'C:\path\to\ffmpeg.exe' `
  -FfprobePath 'C:\path\to\ffprobe.exe' `
  -NodePath 'C:\path\to\node.exe' `
  -NpmPath 'C:\path\to\npm.cmd' `
  -NpxPath 'C:\path\to\npx.cmd' `
  -GitPath 'C:\path\to\git.exe'
```

为当前 run 准备固定核心运行时；缺少可信词级时间戳时加 `-WithAsr`，需要剪映时加 `-WithJianying`：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\bootstrap.ps1 `
  -ProjectRoot $RunRoot `
  -WithAsr `
  -WithJianying
```

固定版本：Video Shotcraft commit `986427ee909a14dfaa96f6fa6cd7cfaa69b55881`；HyperFrames `0.7.107`。

项目复检：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\preflight.ps1 `
  -ProjectRoot $RunRoot `
  -RequireAsr `
  -RequireJianying `
  -JsonOut (Join-Path $RunRoot 'preflight-project.json')
```

通过条件：项目复检为 `status=ready`，且 `$RunRoot\.video-director\runtime-lock.json` 存在。

### 1.4 目录、故障与回退

```text
$RunRoot/
├─ .video-director/       # 项目隔离依赖与 runtime-lock
├─ project.json           # 冻结输入与媒体元数据
├─ run-state.json         # 哈希绑定的阶段检查点
├─ input/                 # 默认复制的不可变输入
├─ analysis/              # ASR、词级对齐和参考片分析
├─ plan/                  # 数字人清单、导演计划、字幕和来源
├─ review/motion-board/   # 动效分镜与总览图
├─ renders/               # 样片、预览和版本化渲染
└─ delivery/              # 成片、clean plate、字幕、源工程和 QA
```

| 现象 | 检查位置 | 处理方法 | 是否需要回退 |
|---|---|---|---|
| `python` 不在 PATH | `preflight.json.commands.python` | 复用 Codex 工作区 Python或记录已安装路径；不要静默全局安装 | 否 |
| `phase=needs-bootstrap` | `preflight-project.json` | 对当前 `$RunRoot` 执行 `bootstrap.ps1` | 否 |
| 固定 Shotcraft revision 不匹配或 checkout dirty | `.video-director/runtime-lock.json` 与 vendor Git 状态 | 停止，不覆盖不明改动；使用正确固定版本或新 run | 视情况 |
| 项目 venv 损坏 | `.video-director/.venv` | 经确认后用 `bootstrap.ps1 -RepairVenv` 仅替换受管 venv | 是，限受管目录 |
| Skill 升级异常 | `.codex/skills/` 中名称带 `backup` 与时间戳的目录 | 停止 Codex，保留失败版本，恢复最近明确版本的备份目录 | 是 |

本模块交付产物：`preflight.json`、`preflight-project.json`、`.video-director/runtime-lock.json`。本轮没有替用户安装或升级任何系统工具。

## 模块二：主音频时间轴与选择性数字人

完成本模块后，操作者可以基于真实语音时间生成、审批并接收只在必要位置出现的数字人片段。

### 2.1 创建不可变输入 run

使用项目隔离 Python：

```powershell
$Python = Join-Path $RunRoot '.video-director\.venv\Scripts\python.exe'
& $Python .\scripts\new_project.py `
  --script 'D:\inputs\script.txt' `
  --master-audio 'D:\inputs\narration.wav' `
  --output $RunRoot `
  --name 'project-id'
```

默认 `--ingest-mode copy` 会复制输入并计算 SHA-256。只有明确磁盘紧张且能够保证源路径稳定时，才使用 `--ingest-mode reference`。

通过条件：`project.json`、`run-state.json`、`input/` 和 `plan/avatar-requests.json` 已创建；`composition.master_clock` 指向完整口播音频。

兼容的整段口播视频路径：

```powershell
& $Python .\scripts\new_project.py `
  --script 'D:\inputs\script.txt' `
  --aroll 'D:\inputs\speaker.mp4' `
  --output $RunRoot
```

### 2.2 生成真实词级时间并对齐脚本

没有可信词级时间戳时：

```powershell
& $Python .\scripts\transcribe.py `
  --media (Join-Path $RunRoot 'input\narration.wav') `
  --output (Join-Path $RunRoot 'analysis\transcript.json') `
  --language zh

& $Python .\scripts\align_script.py `
  --script (Join-Path $RunRoot 'input\script.txt') `
  --transcript (Join-Path $RunRoot 'analysis\transcript.json') `
  --json-out (Join-Path $RunRoot 'analysis\captions.json') `
  --srt-out (Join-Path $RunRoot 'analysis\captions.srt')
```

通过条件：对齐覆盖率达到项目门槛，字幕来自真实语音时间；不得按字数、预计语速或数字人片段时长猜时间。

记录检查点：

```powershell
& $Python .\scripts\run_state.py --run $RunRoot `
  --stage timing-ready --artifact 'analysis\captions.json'
```

### 2.3 审批数字人清单并回传片段

内容导演填写 `plan/avatar-requests.json`，每段必须包含：连续原文、精确起止时间、人物出镜理由、视觉模式、景别、表情、视线、手势、留白、优先级和首尾把手。

结构检查：

```powershell
& $Python .\scripts\validate_avatar_requests.py `
  (Join-Path $RunRoot 'plan\avatar-requests.json') --stage plan
```

用户明确批准后才能绑定批准；不能根据聊天上下文猜批准：

```powershell
& $Python .\scripts\approve_avatar_requests.py `
  --request (Join-Path $RunRoot 'plan\avatar-requests.json') `
  --note '用户已确认数字人片段与生成规格'
```

用户回传片段后：

```powershell
& $Python .\scripts\attach_media.py --run $RunRoot `
  --avatar 'AV01=D:\inputs\avatar-01.mp4' `
  --avatar 'AV02=D:\inputs\avatar-02.mp4'
```

通过条件：所有 `required=true` 片段均存在、可解码、哈希已记录、时长可用；完整口播仍是主时钟，数字人视频自带音频只用于口型和内容核对。

### 2.4 故障处理与本模块产物

| 现象 | 检查位置 | 处理方法 | 是否需要回退 |
|---|---|---|---|
| ASR 覆盖率不足 | `analysis/transcript.json`、对齐报告 | 听审错误区间、修正语言/模型/词级字幕；不允许用 `--allow-low-coverage` 假通过 | 是，回到 timing |
| 清单时间重叠或文本不连续 | `validate_avatar_requests.py` 输出 | 修正原文和真实时间码，重新让用户批准 | 是，回到 avatar plan |
| 回传片段 ID 不存在 | `attach_media.py` 输出 | 使用清单中的准确 ID；不自动重命名猜测 | 否 |
| 必需片段缺失或不可解码 | `plan/avatar-requests.json` 与媒体探测 | 请求重新生成/上传该片段；不得用低质占位片冒充 | 否，状态保持 blocked |

本模块交付产物：`analysis/transcript.json`、`analysis/captions.json`、`analysis/captions.srt`、`plan/avatar-requests.json`、批准哈希和分段数字人素材账本。

## 模块三：导演计划、素材与动效分镜

完成本模块后，操作者可以把口播语义、视觉手法、素材、模板、转场、声音和审核点锁成可验证的定时计划，并在视频渲染前完成图片审批。

### 3.1 生成内容驱动的导演计划

每个 beat 由论点、证据或情绪变化触发，不按标点或每句话切镜。A-roll、B-roll、PiP、分屏、产品/UI 证据、设计型解释、成熟模板和 `none` 都是平级选项；必须写明 `visual.reason`。

硬约束：

- 支撑画面在关键词前 4–8 帧或最迟同时可识别；
- A-roll 不因每句话做无意义推拉；
- 字幕来自真实语音时间并避开人脸、产品与证据区；
- 每个强效果通常只做一次主角；
- 转场必须检查出画和入画两侧；
- 一次只选择真正匹配叙事任务的模板，`none` 合法。

校验：

```powershell
& $Python .\scripts\validate_plan.py `
  (Join-Path $RunRoot 'plan\director-plan.json') --stage plan
```

通过条件：计划结构、时间覆盖、视觉到达、安全区、模板理由、转场动机和 4–8 秒代表性样片区间全部有效。

### 3.2 锁定素材与成熟模板

在 `plan/asset-ledger.json` 记录每个素材的路径、哈希、来源、许可、叙事角色、质量和水印审核。网络素材下载前必须获得授权，下载后记录 URL、作者/站点、许可证、时间和本地哈希。

Video Shotcraft 选择顺序固定为：

```text
library.json → 配方卡全文 → 卡片指定的准确 demo 源码 → 目标素材适配
```

只保留模板的运动语义、缓动、动作顺序、时值比例、hold 和已知坑；不凭名称重写“相似动画”。模板不匹配时换视觉策略，不在错误模板上继续打补丁。

### 3.3 制作并批准图片动效分镜

每个 beat 至少有 `hero`；模板、PiP、分屏、mixed 或非普通硬切 beat 必须有 `entry`、`hero`、`hold`、`exit`。面板使用真实候选素材，缺失素材必须显式标记 `MISSING ASSET`，不能留空或用垃圾素材假装锁定。

生成总览：

```powershell
& $Python .\scripts\build_motion_board.py `
  --plan (Join-Path $RunRoot 'plan\director-plan.json')
```

展示 `review/motion-board/overview.png`。用户明确批准后：

```powershell
& $Python .\scripts\approve_motion_board.py `
  --plan (Join-Path $RunRoot 'plan\director-plan.json') `
  --note '用户确认素材、构图和效果方向'

& $Python .\scripts\validate_plan.py `
  (Join-Path $RunRoot 'plan\director-plan.json') --stage board
```

通过条件：图片可解码、尺寸/哈希正确、状态齐全，批准哈希绑定当前计划、样片区间、面板和总览。任何一项变化都必须重新生成并审批。

### 3.4 故障处理与本模块产物

| 现象 | 检查位置 | 处理方法 | 是否需要回退 |
|---|---|---|---|
| B-roll 只能“搭边”不能证明当前句 | `asset-ledger.json` 与 beat `narrative_job` | 换为更强证据、人物、产品/UI、设计解释或干净停留 | 是，回到素材选择 |
| 模板好看但不匹配叙事 | 配方卡、demo、`template.reason` | 换模板或 `none`；不为保留效果牺牲内容 | 是，回到能力导演 |
| 分镜遮挡人脸/字幕/产品 | entry/hero/hold/exit 面板 | 调整构图、安全区和信息层级，重建总览 | 是，重新审批 |
| 只有 hero、没有动态状态 | `motion_board.panels` | 为设计型 beat 补齐四状态 | 否，仍未通过 board gate |

本模块交付产物：`plan/director-plan.json`、素材来源表、配方卡与 demo 来源映射、`review/motion-board/overview.png`、逐面板图片和批准记录。

## 模块四：样片、全片、QA 与剪映交付

完成本模块后，操作者可以按门禁完成低成本验证、最终渲染、真实帧审核和可选剪映草稿。

### 4.1 分级渲染

> 强制执行
>
> 本 Skill 没有一个脱离导演计划的通用“一键渲染所有视频”命令。Agent 根据计划把每个 scene 分配给 Video Shotcraft、HyperFrames、Remotion、FFmpeg 或直接剪切，并保留源工程。不能把计划文件已完成等同于视频已渲染。

顺序固定：

1. 动效分镜批准；
2. 渲染导演选定的 4–8 秒代表性样片；
3. 正常速度带声音审核真实缓动、字幕、转场、SFX、安全区和素材质量；
4. 渲染低成本全片预览并逐 beat 审核；
5. 通过后渲染最终分辨率成片与 clean plate；
6. 每阶段只在产物真实存在且验证通过后推进 `run-state.json`。

查看恢复点：

```powershell
& $Python .\scripts\run_state.py --run $RunRoot --show
```

连接中断后先核对最后阶段产物哈希，只从最后一个有效检查点继续。产物缺失、哈希变化或阶段跳跃时停止；新版本写入 `renders/revisions/` 或 `delivery/revisions/`，不覆盖旧结果。

### 4.2 最终机械与视觉审核

机械 QA：

```powershell
& $Python .\scripts\validate_plan.py `
  (Join-Path $RunRoot 'plan\director-plan.json') --stage final

& $Python .\scripts\validate_delivery.py `
  --video (Join-Path $RunRoot 'delivery\final.mp4') `
  --plan (Join-Path $RunRoot 'plan\director-plan.json') `
  --output (Join-Path $RunRoot 'review\final-qa') `
  --window '54:56'
```

`qa-report.json.status=pass` 只代表机械门槛。Agent/审核人必须查看语义锚点、转场中点、问题时间码和 hero frame，并以正常速度带声音播放，再记录：

```powershell
& $Python .\scripts\record_visual_review.py `
  --qa-report (Join-Path $RunRoot 'review\final-qa\qa-report.json') `
  --status approved `
  --note '已按正常速度检查画面到达、字幕、转场、遮挡、声音和素材质量' `
  --reviewer 'reviewer-role'
```

通过条件：完整解码、时长/帧率/分辨率、黑场/冻结、响度/峰值符合计划；视觉审核绑定准确视频与计划哈希且状态为 `approved`。

### 4.3 可选剪映交付

> 配置要求
>
> 需要 Windows 剪映专业版、用户确认的草稿目录和当前 run 中的 `pyJianYingDraft`。先生成 staging 并结构校验；只有用户明确要求写入草稿库时使用 `--install`。本轮没有做真实剪映打开、修改和保存验证。

```powershell
& $Python .\scripts\export_jianying.py `
  --plate (Join-Path $RunRoot 'delivery\clean-plate.mp4') `
  --plan (Join-Path $RunRoot 'plan\director-plan.json') `
  --captions (Join-Path $RunRoot 'plan\captions.json') `
  --source-project-manifest (Join-Path $RunRoot 'plan\source-project-manifest.json') `
  --staging-root (Join-Path $RunRoot 'work\jianying-staging') `
  --draft-name 'Video-Editable-R1' `
  --install --bundle
```

通过条件：草稿轨道/段数正确，`Resources/` 路径有效，并在目标机器实际打开、播放、修改一项支持内容并保存。烘焙 plate 的内部代码图层不可在剪映中拆分；卡片、文案、素材或运动机制修改必须回源工程重渲染。

### 4.4 故障处理与本模块产物

| 现象 | 检查位置 | 处理方法 | 是否需要回退 |
|---|---|---|---|
| 话先说、画面后到 | anchor 前 4–8 帧、真实播放 | 修正 beat 画面开始时间，局部重渲染并复检相邻帧 | 是，回到时间线 |
| 字幕错位 | 真实发音、caption cue | 修正词级对齐/断句，不按画面猜字幕 | 是，回到 timing/caption |
| 转场闪底、混层、硬跳 | 转场中点和相邻帧 | 修正出/入画层级与 plate 生命周期 | 是，局部重渲染 |
| `qa-report` 机械通过但观感差 | 正常速度跨模态审核 | 记录 `needs-fix` 与准确时间码，回到最早拥有问题的阶段 | 是 |
| 剪映草稿结构存在但打不开/不可保存 | staging 报告、目标机器 | 停止声称已交付；核对版本、草稿路径和资源，再做真实冒烟 | 视情况 |

本模块交付产物：代表性样片、全片预览、`final.mp4`、`clean-plate.mp4`、字幕、SFX/BGM、源工程、`qa-report.json`、视觉审核记录和可选剪映草稿。

## 模块五：打包、验收、交接与支持

完成本模块后，维护者可以生成不含客户素材和本机路径的 Skill ZIP，区分候选包与公开发布，并把问题路由给正确角色。

### 5.1 交付前验证

在源码根目录运行：

```powershell
$RepoRoot = 'C:\path\to\video-director-agent'
$ValidationPython = 'C:\path\to\python.exe'
Set-Location -LiteralPath $RepoRoot

& $ValidationPython .\scripts\validate_skill_package.py
& $ValidationPython -m unittest discover -s .\tests -p 'test_*.py' -v
$env:PYTHONUTF8 = '1'
& $ValidationPython 'C:\path\to\skill-creator\scripts\quick_validate.py' $RepoRoot
powershell -NoProfile -ExecutionPolicy Bypass -File .\tests\test_windows.ps1
```

通过条件：包验证无错误、单元测试没有失败、官方格式有效、Windows 冒烟通过。跳过测试必须逐项说明，不得计入通过。

### 5.2 生成候选交付包

```powershell
& $ValidationPython .\scripts\package_skill.py `
  --output .\dist\video-director-agent-0.6.0-delivery.zip
```

通过条件：ZIP 只有一个 `video-director-agent-0.6.0/` 根目录，包含 `README.md`、`SKILL.md`、`references/delivery/`、脚本、规则、测试和依赖清单；不含 `.git`、`dist`、缓存、媒体、模型、二进制、用户素材和本机绝对路径。

本地生成并验证不等于 GitHub 已发布。push、release、PR 或外部写入必须由用户明确要求。

### 5.3 回退与支持

| 问题 | 第一责任角色 | 入口 | 必带证据 |
|---|---|---|---|
| Skill 规则、脚本、验证器或 ZIP 缺陷 | 仓库维护者 | [GitHub Issues](https://github.com/DDDDanteeeeeee/video-director-agent/issues) | 版本、命令、退出码、最小日志、报告路径 |
| 本片脚本、素材、版权、审美、批准结论 | 当前视频项目负责人 | 项目交接渠道，姓名与 SLA 待确认 | beat/时间码、素材来源、批准记录 |
| Python、FFmpeg、Node.js、Git、权限、磁盘 | 当前电脑环境维护者 | 本机 IT/管理员 | `preflight.json`、工具版本和路径来源 |
| 剪映草稿与人工末调 | 剪辑师和目标电脑所有者 | 剪映交接记录 | 草稿名、版本、资源数、打开/保存结果 |

安全回退原则：

- Skill 升级使用 `install.ps1 -Force` 时保留的时间戳备份；恢复前停止 Codex 并核对目标目录确实是本 Skill；
- run 产物按 `run-state.json` 哈希恢复，不覆盖旧 revision；
- 不用旧 QA 报告证明新文件，不根据聊天记忆猜阶段；
- 不把客户媒体、凭据、本机绝对路径或受限资料提交到公开 Issue。

### 5.4 本模块交付产物

- `dist/video-director-agent-0.6.0-delivery.zip`：本地候选交付包；
- `README.md`：ZIP 根目录四问入口；
- `references/delivery/README.md`：交付资产四问清单；
- `references/delivery/project-delivery.md`：本交付文档；
- 包验证、单元测试、官方校验、Windows 冒烟和 ZIP 清单/哈希记录。

## 验收与交接

| 验收项 | 操作 | 预期结果 | 实际结果 | 状态 | 证据 |
|---|---|---|---|---|---|
| R1 事实与状态准确 | 核对版本、Git、安装副本、测试和发布状态 | 不把计划/跳过/本地包写成已验证或已发布 | 已区分通过、跳过、未验证、未发布和 candidate | 通过 | 本文“当前交付状态” |
| R2 运行闭环完整 | 从安装、预检、bootstrap、输入、时间轴、数字人、计划、分镜、渲染、QA 到回退逐项检查 | 每一步有前置、命令、完成信号和失败路由 | 五个模块已覆盖 | 通过 | 本文模块一至五 |
| R3 交付资产四问 README | 检查根 README 与交付目录 README | 明确“这是什么/谁在用/怎么用/出问题找谁” | 两处均已写入 | 通过 | `README.md`、`references/delivery/README.md` |
| R4 Skill 包结构 | 运行 `validate_skill_package.py` | `status=pass` 且无私有路径/媒体泄露 | 当前复验通过 | 通过 | 命令输出 |
| R5 Python 单元测试 | 运行 16 项测试 | 无失败；跳过单列 | 15 通过、1 跳过 | 部分通过 | `tests/test_core.py`；剪映测试未启用 |
| R6 官方 Skill 校验 | 运行 `quick_validate.py` | Skill 格式有效 | `Skill is valid!` | 通过 | 官方校验输出 |
| R7 Windows 运行与安装冒烟 | 运行 `tests/test_windows.ps1` | 预检、配置和干净安装通过 | 已通过 | 通过 | PowerShell 输出 |
| R8 剪映真实交付 | 在目标机器打开、播放、修改并保存 | 草稿资源有效且支持内容可改 | 本轮未执行 | 未验证 | 需目标剪映环境 |
| R9 跨类型导演稳定性 | 至少两个不同题材/画幅真实项目前向复测 | 规则可晋级 `proven` | 当前证据不足 | 未验证 | `references/experience-card.json` |
| R10 GitHub 发布 | push 并验证远端内容/CI/下载资产 | 远端包含本轮交付 | 本轮未执行 | 未验证 | 需要用户明确发布授权 |

### 已知限制

- 导演经验仍为 `candidate`，不能宣称跨题材稳定；
- 当前没有脱离具体计划的通用一键全片渲染命令，Agent 必须按导演计划调度执行器；
- 剪映不能把 Shotcraft/HyperFrames/Remotion 的烘焙 plate 还原成原生模板图层；
- 本轮测试环境未启用 `pyJianYingDraft`，真实剪映打开/保存未验证；
- ASR、模型、GPU、字体、专有编解码器和网络素材许可按项目单独检查；
- 当前本地改动尚未 GitHub 发布，下载者在远端看到的内容可能仍是旧基线。

### 待确认事项

- 业务负责人需登记具体支持联系人、沟通渠道和 SLA；
- 下一真实项目需确定题材、画幅和验收方式，用于 `candidate → proven` 的前向验证；
- 需要剪映交付时，需确认目标机器、剪映版本、草稿目录和实际打开/保存验收人；
- 是否提交、推送和创建 GitHub release 由用户另行明确授权。

### 接手入口

从 ZIP 根目录 `README.md` 开始；随后运行 `scripts/preflight.ps1`。宿主通过后，为明确的 `$RunRoot` 执行 `bootstrap.ps1`，再从脚本和完整口播音频初始化。运行状态只认 `$RunRoot/run-state.json`，验证记录位于当前 run 的 `review/` 与 `delivery/`。权限由当前视频项目负责人和本机环境维护者分别提供。
