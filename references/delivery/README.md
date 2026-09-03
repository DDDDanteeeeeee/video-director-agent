# Video Director Agent 交付资产 README

## 这是什么

本目录是 `video-director-agent` 0.6.0 的交付说明资产，包含可直接交接给新操作者的项目交付文档。发布 ZIP 的根目录同时附带主 `README.md`；两份 README 都说明资产边界、使用角色、运行方式和问题归属。

本轮资产清单：

| 资产 | 作用 | 当前状态 |
|---|---|---|
| `project-delivery.md` | 从安装、环境、输入、导演流程、渲染、QA 到交接的完整操作文档 | 已编写并执行文档检查 |
| `../../README.md` | 下载或打开仓库后的首要入口 | 已包含交付四问 |
| `dist/video-director-agent-0.6.0-delivery.zip` | 供其他本机下载、解压和安装的候选交付包 | 本地生成并验证；未自动发布到 GitHub |

历史 ZIP 只用于追溯，不作为本轮交付入口：

- `video-director-agent-0.5.0.zip`：旧版本；
- `video-director-agent-0.6.0.zip`：本轮交付文档加入前的早期包；
- `video-director-agent-0.6.0-master-audio.zip`：主音频流程落地后的前一检查点包。

## 谁在用

- 交付接收者：需要在 Codex 或兼容 IDE 中安装本 Skill 的视频团队；
- 直接操作者：负责创建 run、规划画面、制作动效、审核成片的 Agent 操作者；
- 审批者：确认数字人片段清单、动效分镜和最终审美的项目负责人；
- 末端编辑：在剪映中调整 plate、字幕、音频和普通时间线的剪辑师。

## 怎么用

1. 先阅读根目录 `README.md` 的包内/包外边界；
2. 按 `project-delivery.md` 的模块一完成只读预检和项目隔离运行时；
3. 按模块二到模块四从完整口播主音频开始执行导演、分镜、样片、成片和 QA；
4. 需要升级或回退时按模块五操作，不从历史 ZIP 猜版本；
5. 只有验收表中的对应项获得真实证据后，才能标记为已验证。

## 出问题找谁

| 问题类型 | 第一责任角色 | 联系入口 |
|---|---|---|
| Skill 规则、脚本、校验器、安装包缺陷 | 仓库维护者 | [GitHub Issues](https://github.com/DDDDanteeeeeee/video-director-agent/issues) |
| 本片脚本、素材、版权、审美或批准结论 | 当前视频项目负责人 | 当前项目约定的沟通渠道；姓名与 SLA 待业务负责人登记 |
| Python、FFmpeg、Node.js、Git、网络、权限、磁盘 | 当前电脑的环境维护者 | 本机 IT/管理员；Skill 不携带系统安装包 |
| 剪映草稿打开、保存和人工末调 | 当前草稿的剪辑师与电脑所有者 | 剪映所在工作站的交接记录 |

问题反馈至少附带：Skill 版本、run 的 `run-state.json`、失败命令、退出码、相关报告路径，以及不含敏感素材的最小日志。不要把客户媒体、凭据或本机绝对路径提交到公开 Issue。
