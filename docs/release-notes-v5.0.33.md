# v5.0.33 · Hermes v0.23.5

适配官方 Hermes v0.23.5 的 PM 安装和后台回复投递。

HFC 按官方提交 `a428f5344f77` 核验 PM 配置写入器、启动入口和完成回调。原位升级时沿用原 Hermes HOME 和配置。升级后运行 doctor，核对兼容状态为 full，且能找到 `admission_completion`。

排队回合允许静默时，HFC 可识别单独出现的 `~silent` 和 `~silent~`，包括分多次到达的片段。`~silent/notes` 等普通正文原样保留。感谢 mouyong 提供截图，原现场的事件来源仍待确认。 [#536](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/536)

感谢 Lite-G 和 ywarmy 在 [#559](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/559) 提供 Linux 和 macOS 原位升级证据。CodeQL 依赖更新来自 Dependabot 的 [#560](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/560)。

新增可选设置 `card.emoji_theme`，默认 `off`。启用 `classic` 或 `lobster` 后，动作行会显示图标，`lobster` 也会更换标题的状态图标。飞书桌面测试群的两张候选卡均显示「📖 读取文件：render.py」，标题分别显示 ⏳ 和 🦞。本次使用合成工具事件，Android、iOS 及真实 Gateway/model 回合未验证。感谢 jackwude 提交实现。 [#546](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/546)
