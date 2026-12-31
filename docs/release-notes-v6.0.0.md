# HFC v6.0.0

**HFC 现在可以作为 Hermes 的飞书插件运行。** 新增的 `hfc-feishu` 直接在飞书适配器里发送和更新卡片，沿用原来的 `feishu` 平台名、会话和文档工具。Hermes 继续负责模型调用、工具执行和权限判断。使用原生插件无需修改 Hermes 源码，也无需启动 HFC 侧车。

## 选哪个安装包

| 使用场景 | 安装包 | 启用方式 |
| --- | --- | --- |
| 在独立 profile 中使用原生插件，体验柔雾卡片 | [`hfc-feishu-v6.0.0.zip`](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/download/v6.0.0/hfc-feishu-v6.0.0.zip) · [SHA-256](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/download/v6.0.0/hfc-feishu-v6.0.0.zip.sha256) | 按[安装与回退指南](https://github.com/baileyh8/hermes-feishu-streaming-card/blob/v6.0.0/docs/hfc6.md)手动切换。验证组合为 Hermes 1.0.4 和包内的官方飞书插件 2.1.5 |
| 保留现有 V5 安装方式，或仍需要原有的复杂表单、订阅额度等功能 | [macOS](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/download/v6.0.0/hermes-feishu-card-v6.0.0-macos.tar.gz) · [Linux](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/download/v6.0.0/hermes-feishu-card-v6.0.0-linux.tar.gz) · [Windows](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/download/v6.0.0/hermes-feishu-card-v6.0.0-windows.zip) | 沿用[侧车兼容模式](https://github.com/baileyh8/hermes-feishu-streaming-card/blob/v6.0.0/README-install.md)。解压后进入 `hermes-feishu-card-v6.0.0-<platform>` 子目录运行安装器。升级后不会自动切换到原生插件 |

**同一 profile 只能启用一种方式。** 启用 `hfc-feishu` 前须停用该 profile 的 `feishu` 和 `hermes-feishu-card` 入口。已有 V5 源码补丁的环境请先保留原配置和兼容路径。原生插件不会自动清理旧补丁，也不会导入侧车配置。

## 柔雾卡片

选择 `layout: mist` 即可使用柔雾。左上角的小标签显示状态，右上角显示耗时，下面直接读正文。喜欢更轻的分隔线可选清透（`single_line`）。不指定样式时沿用 V5 任务卡（`task`）。

展开「执行过程」可以查看工具调用的序号、状态和耗时。实时思考默认关闭。开启后，只有上游提供可见片段时才会显示预览。回答完成后，卡上保留工具记录，移除思考原文。收起面板仍能看到页脚。

Mac 飞书的窄话题栏里，一次真实回复的页脚分成了两行。

```text
deepseek-v4.1-flash　↑1.1k · ↓110
ctx 640/1m <1%
```

这轮共请求模型两次，输入分别为 414 和 640，累计 1,054。上下文按最后一次输入计算，640 占 100 万窗口的 0.064%，显示为 `<1%`。缺少可信用量或窗口上限时，卡片会省略对应数字。

## 群聊、审批和断线重试

- 同一话题里多人提问，插件按原消息和发送人分别更新卡片。迟到的内容不能改写另一轮回复。
- 需要审批时，前面的说明留在原卡，审批单独显示。Hermes 接受选择后，审批卡换成静态回执。工具是否成功要看后续结果。
- 同一段回复重试时，插件复用原请求标识或已确认的消息 ID。持续收不到回执时保留未确认状态，避免把投递不明算成成功。

## 验证范围

开发版在 Mac 飞书单人测试群实测了允许、拒绝和续答。柔雾测试从飞书读回真实提问，交给独立的 Hermes 进程和 DeepSeek V4.1 Flash，再向原话题投递。客户端核对了实时思考、工具时间线和页脚。多人交错、断线重试、官方插件切换与回退在隔离环境中验证。此次采用 macOS 完成桌面端验收，Android 和 iOS 不在验收范围内。两名真人同时操作尚未验证。

## 本期贡献者

- [baileyh8](https://github.com/baileyh8) 负责原生插件和卡片展示。hfc-rsi-baileyh8 bot 在 [#614](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/614) 修正了 CI 对单元测试变更的回归范围判定。
- 原生插件复用 [NousResearch 官方飞书插件 2.1.5](https://github.com/NousResearch/hermes-official-plugins/tree/476032dffe67297f35f9fed6e2e9ab001b71d1fd/feishu) 和 [HFC v5.0.42](https://github.com/baileyh8/hermes-feishu-streaming-card/tree/v5.0.42) 的展示代码。平台接口设计参考了 [HateYouLittle/hermes-feishu-card2](https://github.com/HateYouLittle/hermes-feishu-card2/tree/aab2036b0e244b21f6f430f39aefe2dbab10d697)。
- 感谢历次贡献代码、复现问题和参与实测的朋友。[贡献记录](https://github.com/baileyh8/hermes-feishu-streaming-card/blob/v6.0.0/README.md#贡献者)保留了对应的 PR 和 Issue。

## English summary

The optional `hfc-feishu-v6.0.0.zip` plugin handles Feishu cards inside Hermes without source patches or an HFC sidecar. The tested combination uses Hermes 1.0.4 and the bundled Feishu plugin 2.1.5. Enable only one Feishu provider per profile. The existing platform installers keep the compatibility path for users who need V5 features such as complex forms or subscription quotas.

Choose `layout: mist` for a compact status row, a collapsible tool timeline and a separate usage footer. The default is `task`. Live reasoning previews are opt-in. Mac Feishu checks used development builds in a single-user test group. Android and iOS are outside the desktop acceptance scope. Concurrent use by two people remains unverified.

[Installation and rollback](https://github.com/baileyh8/hermes-feishu-streaming-card/blob/v6.0.0/docs/hfc6.en.md) · [Mac screenshots](https://github.com/baileyh8/hermes-feishu-streaming-card/blob/v6.0.0/README.en.md#mist-cards)
