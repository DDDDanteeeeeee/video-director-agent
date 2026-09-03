# Run 状态与恢复契约

`run-state.json` 是连接中断、Codex 重启或长渲染后继续执行的唯一阶段依据。它由 `new_project.py` 创建，绑定 `project.json` 哈希；不得根据聊天记忆或文件名推断已经完成到哪一步。

阶段顺序固定为：

```text
initialized → timing-ready → avatar-plan-ready → media-ready → plan-ready → board-ready → board-approved
→ sample-rendered → preview-rendered → final-rendered → delivery-validated
→ jianying-exported（仅请求剪映时）
```

选择性数字人路径在 `initialized` 时已经具备完整口播主音频；词级对齐后进入 `timing-ready`，用户批准带精确时间码的 `avatar-requests.json` 后进入 `avatar-plan-ready`，回传片段通过 `attach_media.py` 后进入 `media-ready`。兼容的整段口播视频路径允许 `timing-ready → plan-ready`，跳过两个数字人专用阶段。

每个阶段完成且相应验证通过后，记录至少一个真实产物：

```powershell
python scripts\run_state.py --run <RUN> --stage timing-ready --artifact analysis\captions.json
python scripts\run_state.py --run <RUN> --stage plan-ready --artifact plan\director-plan.json
python scripts\run_state.py --run <RUN> --stage board-ready --artifact review\motion-board\overview.png
```

脚本只允许推进一个相邻阶段，并保存产物 SHA-256。查看状态：

```powershell
python scripts\run_state.py --run <RUN> --show
```

恢复时先核对输入 manifest 和最后一个阶段的产物哈希。产物缺失、哈希改变、阶段跳跃或输入 manifest 变化时停止，不自动覆盖旧结果；把新 revision 写入 `renders/revisions/` 或 `delivery/revisions/`，通过验证后再提升为当前版本。
