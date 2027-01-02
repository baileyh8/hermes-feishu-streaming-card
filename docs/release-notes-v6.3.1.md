# HFC v6.3.1

[English](#english-summary) · [安装与回退](hfc6.md) · [Cron 功能与边界](plans/hfc-cron-native.md)

## 本版修复

- **后台队列投递（[#628](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/628)）。** v6.3.0 新增的原生 Cron 静态卡片在普通 agent 定时任务经 Gateway 后台 drain 投递时缺少执行上下文，退回原消息。v6.3.1 在原生插件内只读核对当前本地 Gateway 持有的队列执行、任务和运行会话、确切投递目标与完整内容。符合条件的 origin 或明确飞书地址的最终报告仍默认使用静态卡片；不修改 Hermes 源码，不创建侧车，不改变 Hermes 的任务执行、授权、目标选择和附件。
- **投递回执保护。** 真实队列路径中的未知卡片回执沿用先前写入的执行身份；在独立发送器回退时核对同次执行和目标，不能确认时报告不确定，不盲目补发普通文本或声称成功。无法证明当前执行、路由或完整报告的请求仍保留宿主发送，不能借其他执行的回执。原有静默、显式关闭、超长内容、跨 profile/relay 和话题核验边界不变。
- **用户指引。** 中英文首页、原生/V5 兼容架构导航和安装指南已同步，快速安装示例显式选择柔雾，未配置或无效样式默认 Task；独立 `lark-cli` 显式发送不由最终结果卡替代。兼容 CLI 恢复路径仍单独维护。

## 验证边界

维护者使用 Hermes v1.1.2 的真实队列及隔离 Feishu SDK 复现了旧包 `post != interactive`。新回归实际执行 `enqueue → drain_delivery_queue → adapter/send`，而不是手动设置执行 ContextVar；覆盖真实队列、重复文本的不同执行、话题、明确地址、关闭/静默/失败通知、回执丢失后的实际 standalone 回退与队列读取异常。最新正式 Hermes 1.1.3、官方 Feishu 2.2.5 与 SDK 1.9.0 是本次正式原生验收主线。精确测试结果和资产校验见对应 GitHub Release 和 CI；未使用真实飞书账号、真实模型或生产 Gateway，不宣称报告者原机已验收。

感谢 [yaoge103](https://github.com/yaoge103) 的详细复现和队列路径线索。

## English summary

- **Queued delivery ([#628](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/628)).** V6.3.0 could fall back to ordinary messages when a scheduled agent report was delivered by Gateway's background queue drain after the fire's execution context ended. V6.3.1 verifies the exact current process-owned queue claim, job, run session, target and full report through a read-only check in the native plugin. Eligible origin or explicit Feishu-address reports use the static card by default. No Hermes source patch or sidecar; Hermes owns scheduling, execution, permissions, routing and attachments.
- **Receipt safety:** A possibly committed card in the real drain path preserves its exact identity for fallback reconciliation. Unknown writes are not blindly resent as plain text or reported as confirmed. Unproved routes or content retain host delivery; receipts cannot be borrowed from a different run. Existing opt-out, quiet, oversized, cross-profile/relay and topic controls remain.
- **Documentation:** Bilingual README, native/V5 compatibility navigation and install guides now distinguish the two modes. Mist is explicitly selected by the quick-start; missing/invalid layout defaults to Task. An independent explicit `lark-cli` send is not replaced by a Gateway final card. Legacy CLI restore remains a separate path.

The maintainer reproduced the previous package's `post != interactive` failure through the actual Hermes v1.1.2 queue and isolated Feishu SDK, not a fabricated fire ContextVar. New regression cases execute `enqueue → drain_delivery_queue → adapter/send`, including distinct fires, topics, explicit addresses, disabled/quiet/failure cases, uncertain acknowledgements during the actual standalone fallback and unavailable queue reads. Latest stable Hermes 1.1.3, official Feishu 2.2.5 and SDK 1.9.0 are the formal native verification scope. See the matching CI and GitHub Release for exact test and artifact evidence. No live Feishu account, live model or production Gateway was used; the reporter's original machine has not been verified by the maintainer.

Thanks to [yaoge103](https://github.com/yaoge103) for the detailed report and queue-path evidence.
