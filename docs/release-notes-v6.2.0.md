# HFC v6.2.0

Hermes 重试发送时，飞书里可能出现两份相同的答案。这次更新让 HFC 核对原消息、发送人和话题，尽可能沿用原卡。新装和升级都推荐使用 V6 原生插件。

[下载原生插件](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/download/v6.2.0/hfc-feishu-v6.2.0.zip) · [SHA-256](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/download/v6.2.0/hfc-feishu-v6.2.0.zip.sha256) · [安装与回退](https://github.com/baileyh8/hermes-feishu-streaming-card/blob/v6.2.0/docs/hfc6.md)

## 这一版改了什么

- **终稿防重。** Hermes 把发送交给另一个异步任务时，HFC 核验原投递 ID 和路由。飞书已经确认收件时复用消息 ID。丢失回执时，能还原请求就用原 UUID 重试。
- **审批和追问。** 表单提交前核对原请求与时限。审批状态无法确认时，不把等待中的任务误判为结束。后台审批继续由 Hermes 官方通道处理。
- **流式显示。** 即使首帧直接带正文，也能在确认归属后更新卡片。缺少可选事件时省略对应的工具记录或用量信息。
- **升级检查。** 自动对最新稳定版和 main 运行同一套插件测试，比较安装包哈希。官方飞书插件有变化时提醒维护者复核。

## 兼容范围

原生插件不修改 Hermes 源码，不按版本号限制安装。V6 用户可保留现有配置，切换前等在途任务结束。V5 仅保留兼容安装包，后续功能更新都在 V6。

同一 ZIP 在 Hermes 1.0.4、1.1.2 和 [main 快照](https://github.com/NousResearch/hermes-agent/commit/3bdb73b19511b20f32e4bbb54243b51940b2185f) 上通过隔离测试。Mac 飞书使用真实模型验证了多选自填续答、审批允许与拒绝、用量统计及表格翻页。五次提问各收到一份终稿。

重启补投如果缺少原投递 ID，HFC 仍需只读核对 Hermes 账本。记录不唯一或无法验证时，由官方通道处理。回执有保留期限，无法保证所有故障下都只投递一次。[验证细节](https://github.com/baileyh8/hermes-feishu-streaming-card/blob/v6.2.0/docs/plans/hfc-6.2.0.md)

[baileyh8](https://github.com/baileyh8) 负责本版开发和桌面验收。感谢 [NousResearch 官方飞书插件](https://github.com/NousResearch/hermes-official-plugins/tree/476032dffe67297f35f9fed6e2e9ab001b71d1fd/feishu) 和[历次贡献者](https://github.com/baileyh8/hermes-feishu-streaming-card/graphs/contributors)。本期还合入 [#602](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/602) 对 v5.0.40 的说明更正，保留 DMarshall0114 的诊断贡献和 hfc-rsi-baileyh8[bot] 的代码署名。

## English summary

HFC 6.2 reuses verified message IDs and original request UUIDs on retries. It checks ownership across asynchronous sends, validates pending interactions and tolerates missing optional display events. Background approvals stay with Hermes. Install the native V6 plugin without patching Hermes or pinning its version. V5 remains available for existing sidecar installations.

The same ZIP passed isolated checks on Hermes 1.0.4, 1.1.2 and main at 3bdb73b1. Five real-model requests in Feishu for Mac each produced one final answer. Cold recovery may still require read-only access to the Hermes delivery ledger. Unverified recovery falls back to Hermes. [Install or roll back](https://github.com/baileyh8/hermes-feishu-streaming-card/blob/v6.2.0/docs/hfc6.en.md)
