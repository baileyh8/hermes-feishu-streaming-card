# HFC v6.1.0

在飞书里一次选好多个答案，也可以自己补充。提交后，Hermes 继续原任务，工具记录和用量会随续答一起更新。

[下载原生插件](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/download/v6.1.0/hfc-feishu-v6.1.0.zip) · [SHA-256](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/download/v6.1.0/hfc-feishu-v6.1.0.zip.sha256) · [配置示例](https://github.com/baileyh8/hermes-feishu-streaming-card/blob/v6.1.0/docs/plans/hfc-6.1.0.md)

## 这次能做什么

- 多选表单按名称选择。点「稍后填写」会清空草稿，重新打开沿用原时限。审批仍由 Hermes 决定谁能回答。文件预览保留完整操作目标，群内成员可以看到这些信息。
- 原生表格可以翻页。开启长答分段后，最多发五张卡。只有能核实下一张卡的位置，才显示「查看续答」。缺少读取权限时可在原话题顺序阅读。
- 柔雾布局把耗时放在右上方，页脚显示本轮模型与用量。可选 CardKit 动效、附件回执和完成提醒。没有匹配的额度快照时不显示额度。
- 支持按群和机器人配置。可先预览旧配置的效果，再手动迁移展示选项。用 `/hfc doctor` 检查注册状态。

## 升级和验证

新装和升级都推荐 v6.1.0 原生插件。后续功能和版本更新只在 V6 发布。V5 仅用于兼容旧环境。V6 升级可保留原配置。从 V5 迁移请先预览配置，停用旧侧车并恢复受管补丁。一个机器人同时只接一个入口。[安装与回退](https://github.com/baileyh8/hermes-feishu-streaming-card/blob/v6.1.0/docs/hfc6.md)

插件按接口判断兼容性。隔离验证选用 Hermes 1.0.4 和 1.1.2。Mac 飞书实测了表单续答、文件审批和表格翻页。跨用户权限和进程恢复另用隔离环境验证。

[baileyh8](https://github.com/baileyh8) 负责本版开发与桌面验证。感谢 [NousResearch 官方飞书插件](https://github.com/NousResearch/hermes-official-plugins/tree/476032dffe67297f35f9fed6e2e9ab001b71d1fd/feishu) 和[历次贡献者](https://github.com/baileyh8/hermes-feishu-streaming-card/blob/v6.1.0/README.md#贡献者)。

## English summary

Use the native v6.1.0 plugin for new installs and upgrades. Future releases and features will target V6 exclusively. V5 is retained only for compatibility with existing deployments.

HFC 6.1 adds multi-select forms, custom answers, opt-in segmented replies, verified continuation links, file receipts and per-chat routing. Follow-up usage includes requests before and after the question. Hermes still owns approvals and execution. The native ZIP checks APIs at registration and preserves V6 settings. Run one Feishu provider per bot.

[Install or roll back](https://github.com/baileyh8/hermes-feishu-streaming-card/blob/v6.1.0/docs/hfc6.en.md)
