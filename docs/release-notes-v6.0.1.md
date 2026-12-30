# HFC v6.0.1

**升级 Hermes 后，可以继续用同一份飞书原生插件。** v6.0.0 的清单只允许 Hermes 1.0.4 加载。v6.0.1 在注册前检查会话、审批、工具和投递接口，缺少可选展示事件时省略相应内容。关键接口不兼容时，插件会拒绝注册，请按指南恢复官方入口。

## 安装与升级

[原生插件 ZIP](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/download/v6.0.1/hfc-feishu-v6.0.1.zip) · [SHA-256](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/download/v6.0.1/hfc-feishu-v6.0.1.zip.sha256) · [安装与回退](https://github.com/baileyh8/hermes-feishu-streaming-card/blob/v6.0.1/docs/hfc6.md)

已有 v6.0.0 原生插件的用户，等当前请求、审批和投递结束后停止对应实例，把旧插件备份到插件目录外，解压新包并保留原设置，重启后确认只有一个飞书入口。切勿同时连接同一机器人。使用 V5 侧车的用户可保留当前安装。这次的接口兼容改动只适用于原生 ZIP。

## 文件审批与验证

- 新版 Hermes 的文件写入审批卡保留文件路径、写入预览和允许审批的人。若无法核对完整内容或遇到未知审批类型，保留官方卡片。审批结果仍由 Hermes 决定。
- 同一份插件在 Hermes 1.0.4 与 1.1.2 的独立环境验证了会话归属、允许和拒绝、越权点击、重启防重、工具展示与官方入口回退。测试使用回环服务和模拟模型。没有对所有 Hermes 版本作兼容承诺。
- [baileyh8](https://github.com/baileyh8) 负责本次修复。感谢 [NousResearch 官方飞书插件](https://github.com/NousResearch/hermes-official-plugins/tree/476032dffe67297f35f9fed6e2e9ab001b71d1fd/feishu) 和[历次贡献者](https://github.com/baileyh8/hermes-feishu-streaming-card/blob/v6.0.1/README.md#贡献者)。

## English summary

The native ZIP checks Hermes APIs at registration. The same plugin was tested on Hermes 1.0.4 and 1.1.2 in isolated environments. Guarded file writes preserve the preview and the approval audience. Unknown prompts keep the official card. The V5 sidecar remains a separate installation path.

[Installation and rollback](https://github.com/baileyh8/hermes-feishu-streaming-card/blob/v6.0.1/docs/hfc6.en.md)
