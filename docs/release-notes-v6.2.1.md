# HFC v6.2.1

本版更新内置原生飞书运行时至 [NousResearch Feishu 2.2.3](https://github.com/NousResearch/hermes-official-plugins/tree/565f6b52e901fde599e74d33c45040fb295edd10/feishu)，保持 HFC 的原生接入方式，不修改 Hermes 源码。

## 安全与兼容性

- 群访问策略不仅约束发给机器人的消息，也约束卡片上的操作。被该群规则拒绝的成员不应消耗待处理卡片状态；Hermes 原有审批权限和待处理请求仍是执行依据。
- 上游还包含 WebSocket、媒体上传重试和消息格式处理的修复。内置运行时保留上游完整、未修改的源码。
- HFC 的老 V5 侧车兼容模式没有迁移到本原生权限修复路径。

## 验证范围

仅更新 Feishu pin 的候选在 Hermes 1.0.4（lark-oapi 1.7.5）与 1.1.2（lark-oapi 1.9.0）上分别完成 111 项单元测试和 78 次隔离集成检查，构建包完全一致。新群规则回归覆盖回调及异步再核验；包括普通非管理员的允许与拒绝路径，待处理句柄不被拒绝操作消耗。未验证点击与结算之间实时重载策略的展示恢复。云端完整 Gateway 场景受 UNIX 域套接字限制，最终提交、实际 Gateway 与发布资产需由正常 CI 及发布门禁独立确认。没有使用真实飞书账户或真实模型完成本次隔离验证。

在版本正式发布后，从[发布页](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v6.2.1)下载并校验 ZIP。见[安装与回退](hfc6.md)。

感谢 [NousResearch 官方飞书插件](https://github.com/NousResearch/hermes-official-plugins/commit/565f6b52e901fde599e74d33c45040fb295edd10) 的群权限修复，[baileyh8](https://github.com/baileyh8) 负责本次适配验证。

## English summary

HFC 6.2.1 bundles the unmodified Feishu 2.2.3 runtime. The group’s access policy also applies to card actions, while Hermes retains its own approval authority and original pending request. Denied users do not consume the prompt. This update is for the native V6 plugin, not the legacy sidecar.

The pin-only candidate passed 111 unit tests and 78 isolated integration executions on each of Hermes 1.0.4 and 1.1.2 with identical package bytes. The regression checks the actual pending approval, including a permitted non-admin and a denied actor at callback and async settlement. Recovery of the displayed card when policy is reloaded between callback and settlement has not been validated. Full Gateway and final release gates are separate; no live Feishu account or live model was used. [Install or roll back](hfc6.en.md).
