# 素材账本与质量门禁

导演台先为 beat 定义“画面需要证明或解释什么”，再找素材。A-roll、B-roll、PiP、产品/UI 证据、设计动效与模板都是候选方法；没有任何一种因形式本身获得优先级。

每个进入 `broll`、`pip`、`split` 或 `mixed` 的外部素材必须在 `director-plan.json` 记录：

- `path` 与冻结后的 `sha256`；
- `source_role`：`evidence`、`context`、`explanation` 或 `brand`；
- `provenance`：用户提供、官方产品页或具体公开 URL；
- `license`：用户拥有、官方授权或明确的许可条件；
- `quality_review=approved`：分辨率、压缩、构图、运动和内容均适合目标镜头；
- `watermark_review=clear`：没有平台水印、第三方 Logo 或不可接受的硬字幕。

公开素材要保留来源 URL、作者/站点、下载时间和本地哈希。`context` 只能建立氛围或语境，不能冒充能证明产品主张的 `evidence`。低清、错误主体、过度商业库存感、风格冲突或仅仅“能放”的素材必须拒绝；此时导演台应重新选择 A-roll、设计解释、官方证据或干净停留，并明确素材缺口。

计划在 `--stage final` 时会重新计算文件哈希并拒绝来源、许可、质量或水印状态不完整的外部视觉素材。
