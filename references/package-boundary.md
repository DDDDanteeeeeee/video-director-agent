# Skill 包边界

`video-director-agent` 是供 Codex 或兼容 IDE 调用的流程型 Skill。它封装已经落地的视频导演项目，但不把用户电脑的运行环境重新打成一个软件安装包。

## 下载后已经具备

| 包内内容 | 作用 |
|---|---|
| `SKILL.md`、`agents/openai.yaml` | 触发、调度、导演决策和权限规则 |
| `references/` | 输入、导演计划、模板选择、执行器、剪映、QA 和来源契约 |
| `scripts/*.py` | 脚本与完整口播初始化、数字人请求审批与回传入轨、参考片分析、字幕/脚本对齐、计划校验、成片 QA、剪映草稿导出 |
| `scripts/preflight.ps1`、`scripts/environment.ps1` | 只读检查本机环境并生成缺失项报告 |
| `scripts/configure_runtime.ps1` | 经用户授权后，把已经存在的外部工具路径持久记录到用户配置；不安装工具 |
| `scripts/bootstrap.ps1`、`requirements-*.txt` | 在用户明确授权后准备当前视频项目的隔离 Python 依赖和固定版本 Video Shotcraft |
| `tests/`、打包与安装脚本 | 本地验证、GitHub 验证、Codex Skill 安装和版本发布 |

这些文件是 Skill 的可复用能力。用户的脚本、口播、参考片、B-roll、成片和剪映草稿都只能进入当前视频项目，不进入 Skill 仓库。

## 用户电脑必须另外具备

| 包外环境 | 何时需要 | 谁负责配置 |
|---|---|---|
| Python 3.10+ | 所有项目 | 用户自行配置，或明确授权 Codex/IDE 使用系统正常渠道配置 |
| FFmpeg + ffprobe | 所有真实媒体项目 | 同上 |
| Node.js 22+ + npm + npx | 所有项目；核心导演运行时包含 HyperFrames 与 Shotcraft/Remotion | 同上 |
| Git | 获取并固定 Video Shotcraft | 同上 |
| 剪映专业版及可写草稿目录 | 请求剪映可编辑工程时 | 用户电脑本地配置；Codex/IDE 可在授权后记录已确认路径 |
| `faster-whisper` | 没有可信词级时间戳时 | 安装到当前项目 `.video-director/.venv` |
| `pyJianYingDraft` | 请求剪映工程时 | 安装到当前项目 `.video-director/.venv` |
| Video Shotcraft 固定版本、HyperFrames 固定版本及核心 Python 依赖 | 所有项目；由项目 bootstrap 隔离准备 | 安装到当前项目 `.video-director` 或引用相同固定提交的 Shotcraft checkout |
| 字体、编解码器、GPU 驱动、模型 | 具体模板或项目确实需要时 | 运行前按任务单独检查 |

## 调用状态机

1. `Skill 已安装`：Codex/IDE 能发现 `video-director-agent`，不代表能渲染。
2. `环境检查`：运行 `preflight.ps1`，只读检查，不安装、不下载、不读取用户媒体。
3. `blocked`：列出缺失项、用途和配置范围，等待用户自行配置或授权代为配置。
4. `环境配置`：在 Skill 之外使用用户电脑的包管理器、官方安装程序和本地剪映设置；Skill 不提供安装包。IDE 看不到已有工具时，可把路径写入用户级 `runtime.json`。
5. `环境复检`：重新运行 preflight；只有 `status=ready` 才进入项目初始化。
6. `项目依赖`：始终运行 `bootstrap.ps1` 准备固定核心运行时，只把 ASR 与剪映作为任务开关；所有内容只写入当前项目的 `.video-director`。
7. `制作与交付`：执行导演计划、渲染、QA 和可选剪映草稿导出。

这个边界使同一 Skill 可以在不同 IDE 和不同电脑上复用，同时避免把机器环境、客户素材、缓存、凭据或大体积二进制误打进发布包。
