# 动效分镜契约

动效分镜位于导演计划与 4–8 秒代表性视频样片之间。它用低成本静态图片提前确认板块、素材、构图、层级和效果方向，避免在视频渲染后才发现内容或视觉路线错误。

## 输出

```text
review/motion-board/
├─ overview.png
├─ B01-hero.png
├─ B02-entry.png
├─ B02-hero.png
├─ B02-hold.png
└─ B02-exit.png
```

- `overview.png`：一张可直接发送给用户查看的总览图，按时间顺序排列全部 beat 和状态。
- 逐面板图片：必须是目标画幅中的真实构图，不是只有文字的表格。
- `director-plan.json.motion_board`：记录状态、总览图、面板图片、说明和用户审批。

## 面板要求

- 每个 beat 至少一张 `hero`，表示该板块最终稳定可读的主构图。
- 使用 Video Shotcraft、HyperFrames、Remotion、PiP、分屏、mixed 或非普通硬切的 beat，必须提供 `entry`、`hero`、`hold`、`exit`。
- `entry`：观众刚开始识别该视觉任务时的画面。
- `hero`：信息层级和素材关系最完整的核心构图。
- `hold`：动作落定后的阅读窗口；不能与 hero 完全重复而没有说明。
- `exit`：进入下一 beat 前的层级和遮挡状态，用于提前发现闪底与错误底层。

面板标注放在画面外侧或总览图说明区，至少包含 beat ID、口播时间、状态、视觉模式、实际素材、模板/效果和运动说明，不能遮挡需要审核的画面。

## 生成路径

- A-roll/B-roll：从真实素材抽帧；不得用预计内容替代。
- PiP/分屏：使用真实素材按计划坐标合成静态构图，并显示字幕、人脸和产品安全区。
- Video Shotcraft/Remotion：先读取准确配方卡和 demo，将目标素材装入代码，通过 still 帧输出四种状态；此时不渲完整视频。
- HyperFrames：先建立 hero frame，再对 paused、可 seek 的时间线输出指定状态截图。
- 素材缺失：面板明确标记 `MISSING ASSET`、所需类型和影响；不能用低质或生成素材假装已经锁定。

## 审批门禁

面板准备完成后先由脚本生成真实总览、读取图片尺寸并冻结哈希：

```powershell
python scripts\build_motion_board.py --plan plan\director-plan.json
```

把 `review/motion-board/overview.png` 展示给用户。用户可以批准整体，也可以按 beat 提出修改。只有用户明确确认素材、板块、构图和效果方向后，才运行批准脚本；不得手工把 JSON 状态改成 `approved`：

```powershell
python scripts\approve_motion_board.py --plan plan\director-plan.json --note "用户批准的原话或准确摘要"
python scripts\validate_plan.py plan\director-plan.json --stage board
```

批准哈希同时绑定当前计划、4–8 秒样片区间、面板与总览图；任何一项变化都会使批准失效。用户提出修改时先重建总览、递增 revision，再重新展示和批准。验证通过后才制作 4–8 秒代表性视频样片。静态分镜批准不代表运动质量已经通过；样片仍需检查真实缓动、节奏、转场连续性和声音同步。
