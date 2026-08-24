# QA 契约

审核分成五种证据，不能互相冒充：

1. **结构验证**：计划 JSON、模板路径、素材来源、依赖和工程结构。
2. **机械验证**：ffprobe、完整解码、帧率、分辨率、时长、黑场和响度。
3. **定点视觉验证**：在语义锚点、转场中点、问题时间码和 hero frame 查看真实渲染帧。
4. **正常速度跨模态验证**：带声音播放，检查画面是否晚于口播、字幕是否同步、SFX 是否遮挡语音。
5. **用户确认**：用户对审美、素材、内容和可编辑工程的最终判断。

## 分阶段门禁

- Gate 0a：运行不依赖 Python 的 `preflight.ps1`；系统工具缺失时不读取媒体，只报告并等待用户自行配置或授权 IDE 在 Skill 之外代为配置。
- Gate 0b：项目 bootstrap 后用项目虚拟环境运行 `doctor.py`；项目依赖不可用时不开始高成本制作。
- Gate 1：真实字幕、beat map、素材来源、导演计划通过 `validate_plan.py --stage plan`。
- Gate 2：一个 4–8 秒代表性样片，检查正常速度和 hero frame。
- Gate 3：低成本全片预览；逐 beat 检查画面到达与字幕。
- Gate 4：最终分辨率，运行 `validate_plan.py --stage final` 与完整 `validate_delivery.py`。
- Gate 5：若导出剪映，检查轨道/段数/素材注册，并在目标机器实际打开、播放和修改一次。

## 定点抽帧

```powershell
python scripts\validate_delivery.py `
  --video delivery\final.mp4 `
  --plan plan\director-plan.json `
  --window 54:56 `
  --window 58:60 `
  --output review\final-qa
```

`qa-report.json` 的 `status=pass` 只代表机械门槛通过。若生成了 `review_frames`，其 `visual_review_status` 初始是 `pending-agent-review`；Agent 查看帧并记录结论后才可声称视觉通过。

## 必查问题

- 关键词前 4–8 帧，产品/状态是否已经可识别？
- 字幕进入、结束和断句是否与实际发音一致？
- 人脸、嘴部、产品端口、UI 证据和字幕区是否被遮挡？
- 转场是否在中间帧露出错误底层、混入下一镜头或提前清空上一镜头？
- B-roll 是否真的证明/解释当前句子，还是仅仅“能放”？
- 强效果是否重复，A-roll 是否因每句话发生无意义推拉？
- 画面是否存在低清拉伸、错误裁切、帧率转换跳变或硬编码字幕残留？
- 对白是否清楚，SFX 是否和可见动作对齐？

## 失败路由

- 时序错误 → 字幕/beat map/主时间线。
- 素材错误 → 素材选择与来源表。
- 遮挡错误 → hero frame 布局和安全区。
- 模板错误 → 能力导演重新选型，不在错误模板上继续打补丁。
- 转场闪底 → 出/入画层级和 plate 生命周期。
- 编码错误 → FFmpeg/渲染配置。

修复后至少重跑受影响区间、完整解码和最终文件哈希。不要把旧 QA 报告继续当作新版本证据。
