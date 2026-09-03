# 导演计划契约

`plan/director-plan.json` 是导演层与所有执行器之间的唯一机器可读合同。JSON Schema 见 [director-plan.schema.json](director-plan.schema.json)；先完成并通过 `scripts/validate_plan.py`，再制作画面。

选择性数字人路径在初始化时就写入完整口播 `master_clock`。完成词级对齐后先生成带精确时间码的 `plan/avatar-requests.json`；用户批准并回传片段后，再把数字人资产写入正式 timed plan。数字人清单契约见 [选择性数字人片段契约](avatar-requests.md)。

## 顶层字段

- `schema_version`：当前为 `1.0`。
- `project_id`、`status`。
- `composition`：`width`、`height`、`fps`、`duration_seconds`、`master_clock`。
- `workflow`：输入模式与当前阶段；选择性数字人路径引用 `plan/avatar-requests.json`。
- `timing`：真实时间戳来源和识别提前帧要求。
- `reference_profile`：无对标片时为 `null`；有时记录机械指标、定性画像与不可复制项。
- `motion_board`：代表性视频样片之前的真实图片分镜、revision、图片哈希和哈希绑定的用户审批；详细契约见 [动效分镜](motion-board.md)。
- `representative_sample`：导演台选择的 4–8 秒区间、覆盖 beat、选择理由与高风险覆盖项；不是固定取开头。
- `global_constraints`：最大支持层数、字幕安全区、人脸安全区和禁用机制。
- `caption_style`：剪映原生字幕的可编辑样式，不在导出器中硬编码。
- `delivery_profile`：编码、像素格式、色彩、采样率、目标响度和峰值门槛。
- `beats`：按时间排序的语义段。
- `captions`：内嵌 cue 或字幕 JSON 路径。
- `deliverables`：成片、clean plate、字幕和可编辑工程。

## Beat 字段

```json
{
  "id": "B02",
  "start": 2.0,
  "end": 4.0,
  "script_text": "关键产品在这里被说出",
  "narrative_job": "在问题之后揭示产品",
  "energy": "reveal",
  "anchor": {"label": "产品名", "start": 2.2, "end": 2.8},
  "visual": {
    "mode": "pip",
    "reason": "人物可信度与产品证据需要同时保留",
    "start": 2.0,
    "end": 4.0,
    "support_layers": 1,
    "assets": [
      {
        "path": "input/product.png",
        "source_role": "evidence",
        "provenance": "user-supplied",
        "license": "user-owned"
      }
    ],
    "overlays": [{"x": 1180, "y": 100, "width": 600, "height": 520}]
  },
  "template": {
    "engine": "video-shotcraft",
    "recipe": "exact-card-name",
    "style": "exact-style-key",
    "recipe_source": "absolute/path/to/card.md",
    "demo_source": "absolute/path/to/Demo.tsx",
    "preserved_invariants": ["readable hold", "original easing ratio"],
    "reason": "运动语义与产品揭示一致"
  },
  "transition_in": {"type": "focus-match", "duration": 0.3, "motivation": "从问题现场切到解决方案"},
  "sfx": [],
  "caption_ids": ["cap-002"],
  "review_points": [2.0, 2.2, 3.8]
}
```

## 校验阶段

- `--stage plan`：检查结构、时间覆盖、画面晚于口播、层数、安全区、模板决定和转场动机。
- `--stage board`：解码真实图片，核对尺寸/哈希、逐 beat 状态、4–8 秒样片选择，以及绑定当前计划与素材版本的用户批准。未通过不得制作视频样片。
- `--stage final`：额外检查素材来源、许可、质量/水印审核、素材哈希、配方卡、demo 源码、字幕 cue 时间和 caption ID 引用。

示例文件见 [example-director-plan.json](example-director-plan.json)。
