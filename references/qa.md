# QA 契约

审核分成五种证据，不能互相冒充：

1. **结构验证**：计划 JSON、模板路径、素材来源、依赖和工程结构。
2. **机械验证**：ffprobe、完整解码、帧率、分辨率、时长、黑场、冻结/疑似跳帧区间、响度和峰值。
3. **定点视觉验证**：在语义锚点、转场中点、问题时间码和 hero frame 查看真实渲染帧。
4. **正常速度跨模态验证**：带声音播放，检查画面是否晚于口播、字幕是否同步、SFX 是否遮挡语音。
5. **用户确认**：用户对审美、素材、内容和可编辑工程的最终判断。

## 分阶段门禁

- Gate 0a：运行不依赖 Python 的 `preflight.ps1`；系统工具缺失时不读取媒体，只报告并等待用户自行配置或授权 IDE 在 Skill 之外代为配置。
- Gate 0b：每个 run 固定 bootstrap 核心 Python、HyperFrames 与 Shotcraft/Remotion，再用项目虚拟环境运行 `doctor.py`；项目依赖不可用时不开始高成本制作。
- Gate 1：真实字幕、beat map、素材来源、导演计划通过 `validate_plan.py --stage plan`。
- Gate 2：动效分镜总览图与逐面板图片；每个 beat 有 hero，设计型 beat 有 entry/hero/hold/exit，用户明确批准后运行 `validate_plan.py --stage board`。
- Gate 3：按计划选出的 4–8 秒代表性样片，必须覆盖本片最关键的时序/模板/转场/字幕/声音/安全区/素材质量风险，不允许机械取开头；检查正常速度、实际缓动、节奏和 hero frame。
- Gate 4：低成本全片预览；逐 beat 检查画面到达与字幕。
- Gate 5：最终分辨率，运行 `validate_plan.py --stage final` 与完整 `validate_delivery.py`。
- Gate 6：若导出剪映，检查轨道/段数、草稿内 `Resources/` 文件数和路径有效性；再在目标机器实际打开、播放，对支持的 plate、字幕或音频轨完成一次修改并保存。不得把 Shotcraft/HyperFrames/Remotion 的烘焙 plate 宣称为剪映内部图层可替换；模板素材替换回到源工程并重渲染。

## 定点抽帧

```powershell
python scripts\validate_delivery.py `
  --video delivery\final.mp4 `
  --plan plan\director-plan.json `
  --window 54:56 `
  --window 58:60 `
  --output review\final-qa
```

`qa-report.json` 的 `status=pass` 只代表机械门槛通过。若生成了 `review_frames`，其 `visual_review_status` 初始是 `pending-agent-review`；Agent 必须真实查看总览帧并按正常速度带声音播放，再用 `record_visual_review.py` 把结论绑定到成片与计划哈希。未记录为 `approved` 不得声称视觉通过。

## 必查问题

- 关键词前 4–8 帧，产品/状态是否已经可识别？
- 字幕进入、结束和断句是否与实际发音一致？
- 人脸、嘴部、产品端口、UI 证据和字幕区是否被遮挡？
- 转场是否在中间帧露出错误底层、混入下一镜头或提前清空上一镜头？
- B-roll 是否真的证明/解释当前句子，还是仅仅“能放”？
- 强效果是否重复，A-roll 是否因每句话发生无意义推拉？
- 画面是否存在低清拉伸、错误裁切、帧率转换跳变或硬编码字幕残留？
- `freezedetect` 标出的区间是有意 hold，还是素材混乱、重复帧或错误拼接？
- 综合响度和 true peak 是否实际落在 `delivery_profile` 的门槛内，而不只是“已测量”？
- 对白是否清楚，SFX 是否和可见动作对齐？

## 失败路由

- 时序错误 → 字幕/beat map/主时间线。
- 素材错误 → 素材选择与来源表。
- 遮挡错误 → hero frame 布局和安全区。
- 模板错误 → 能力导演重新选型，不在错误模板上继续打补丁。
- 转场闪底 → 出/入画层级和 plate 生命周期。
- 编码错误 → FFmpeg/渲染配置。

修复后至少重跑受影响区间、完整解码和最终文件哈希。不要把旧 QA 报告继续当作新版本证据。
