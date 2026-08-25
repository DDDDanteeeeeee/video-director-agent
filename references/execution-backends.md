# 执行器契约

导演计划决定“做什么”，执行器只决定“怎么实现”。不能因为某个工具擅长某种效果，就反向改变已经锁定的叙事。

## 动效分镜静态输出

- A-roll/B-roll 使用真实抽帧；PiP/分屏按导演计划中的 overlays 和安全区构图。
- Video Shotcraft/Remotion 使用最终目标素材加载准确 demo，在 entry、hero、hold、exit 对应帧输出 still，不先渲完整视频。
- HyperFrames 先完成 hero frame HTML/CSS，再在确定性 paused timeline 的指定状态截图。
- 所有面板汇总为 `review/motion-board/overview.png`，逐帧保存在同目录；`director-plan.json.motion_board.panels` 记录 beat、状态、图片、素材和效果说明。
- 静态分镜通过只证明素材、构图和效果方向，不证明缓动、节奏或转场连续性；这些仍由后续 4–8 秒代表性样片验证。

## FFmpeg / ffprobe

- 读取真实媒体时长、帧率、分辨率、音轨和编码。
- 保留原始口播时钟、生成代理、抽帧、转码、混音和做机械 QA。
- 不用无依据的滤镜堆叠代替导演包装。
- A-roll 画面与音频需要分开变换时，始终验证最终音画长度一致。

## HyperFrames

- 适合主时间线、字幕、PiP、标签、信息图、信号路径和可参数化包装。
- HTML/CSS 是 hero frame 真相；先静态构图并验证安全区，再写 GSAP。
- 所有时间线 paused、同步注册、可 seek、确定性；禁 `Math.random()` 和实时计时。
- 多场景先声明节奏，再执行 lint、validate、inspect、animation map 和局部预览。
- 复杂 scene 可作为独立 plate 嵌入主时间线；plate 在剪映中只做整段变速/重排。

## Video Shotcraft / Remotion

- Bootstrap 使用 [runtime-pins.json](runtime-pins.json) 中经过验证的 commit 写入项目 `runtime-lock.json`，不自动追最新 main。
- 用 `shotcraft_catalog.py` 解析准确卡名和源文件。读配方卡与 demo 源码后再复制到当前工作工程；不从 Skill 仓库跨目录 import。
- 保留模板的运动语义、缓动、动作顺序、时值比例、hold 和已知坑；替换产品、品牌、文案和素材。
- 一个模板只承担一个叙事任务。模板不匹配时拒绝，而不是大改到失去成熟参数。

## 素材编辑

- 用户/官方产品素材是事实证据；设计型场景只能解释，不能冒充实拍。
- 网络下载前记录用途和授权。下载后记录 URL、来源、许可证、哈希和实际使用窗口。
- 代理、裁切、转码和抠图都写入 `work/`；原件保持不可变。

## Clean plate 与剪映

最终时间线支持一个 plate 模式：

- 保留画面和连续口播。
- 移除屏幕空间字幕、SFX 和 BGM。
- 用户明确需要可编辑品牌文字时才从 plate 拆出；否则复杂字效烘焙以保持设计质量。

`export_jianying.py` 将 plate 按 beats 切成可重排段，把字幕写成按计划样式生成的原生文字轨，把每条 SFX/BGM 写成独立轨。`--source-project-manifest` 只把代码场景、配方和来源映射归档为 `source-project-manifest.json`，便于 Agent 之后定位源工程重新渲染；这些记录不会注册成无用的剪映素材，也不与烘焙 plate 内部图层动态关联。

示例：

```powershell
python scripts\export_jianying.py `
  --plate delivery\clean-plate.mp4 `
  --plan plan\director-plan.json `
  --captions plan\captions.json `
  --source-project-manifest plan\source-project-manifest.json `
  --staging-root work\jianying-staging `
  --draft-name Video-Editable-R1 `
  --install --bundle
```

这不是把 Remotion/HyperFrames 的程序动效翻译成剪映关键帧。剪映负责 plate 重排、裁切、字幕和声音调整；需要修改模板卡片、文字、素材或运动机制时，回到随交付保留的源工程局部重渲染。导出器只依赖 `pyJianYingDraft` 和本机草稿路径，不依赖正在运行的 Video Shotcraft。首次在新机器上必须做一个短项目冒烟测试。
