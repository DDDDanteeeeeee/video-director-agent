# 导演计划契约

`plan/director-plan.json` 是导演层与所有执行器之间的唯一机器可读合同。JSON Schema 见 [director-plan.schema.json](director-plan.schema.json)；先完成并通过 `scripts/validate_plan.py`，再制作画面。

## 顶层字段

- `schema_version`：当前为 `1.0`。
- `project_id`、`status`。
- `composition`：`width`、`height`、`fps`、`duration_seconds`、`master_clock`。
- `timing`：真实时间戳来源和识别提前帧要求。
- `reference_profile`：无对标片时为 `null`；有时记录机械指标、定性画像与不可复制项。
- `global_constraints`：最大支持层数、字幕安全区、人脸安全区和禁用机制。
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
- `--stage final`：额外检查素材、配方卡、demo 源码和字幕真实存在。

示例文件见 [example-director-plan.json](example-director-plan.json)。
