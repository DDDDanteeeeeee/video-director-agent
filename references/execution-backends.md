# 执行器契约

导演计划决定“做什么”，执行器只决定“怎么实现”。不能因为某个工具擅长某种效果，就反向改变已经锁定的叙事。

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

`export_jianying.py` 将 plate 按 beats 切成可重排段，把字幕写成原生文字轨，把每条 SFX 写成独立轨，再放入用户确认的剪映草稿目录。它只依赖 `pyJianYingDraft` 和本机草稿路径，不依赖 Video Shotcraft。首次在新机器上必须做一个短项目冒烟测试。
