# HFC v6.2.2

本版计划使用 [NousResearch Feishu 2.2.5](https://github.com/NousResearch/hermes-official-plugins/tree/d03e252e8e5a3f6d0ab5816e1023a74f5b91f2e5/feishu)，包内运行时为未修改的上游源码，继续保留原生 V6 的安装和回退方式，不修改 Hermes 源码。

## 兼容修复

- 已接收但在等待合并的图片不被同一发送人的后续文字抢先；其他发送人、命令和未完成的慢下载不应被不必要地阻塞。
- 仅被群规则按名允许的成员还须经过 Hermes 的真实授权判断，未注册授权回调或拒绝时保留待处理请求。点击已接收但异步结算前撤权时，同一未结算的请求允许后续合法回调重试；不恢复已关闭或替换的请求。旧宿主没有新的 group_access_grant 接口时，不宣称新增群访问能力。
- 上游补充会议视频消息与用户身份映射；本版不改变 Hermes 的授权或执行归属，也不自动迁移旧 V5 兼容模式。

## 验证范围

本地原生候选在 Hermes 1.1.2（lark-oapi 1.9.0）完成 78 次原六阶段隔离检查，另有实际官方与 HFC 适配器的入站和群授权回归，包括同群同话题共享会话、媒体定时交错与实际待审批句柄的撤权及重试。回调后已静态化的卡片在真实飞书客户端上的显示恢复仍未验证。完整 Gateway、Hermes 1.0.4 和最终提交及发行资产仍以正式 CI 和发行门禁的证据为准。没有使用真实飞书账户或真实模型。

在正式发布后，从[发布页](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v6.2.2)下载并校验 ZIP。见[安装与回退](hfc6.md)。

感谢 [NousResearch 官方飞书插件](https://github.com/NousResearch/hermes-official-plugins/commit/d03e252e8e5a3f6d0ab5816e1023a74f5b91f2e5) 的修复。

## English summary

HFC 6.2.2 targets the unmodified official Feishu 2.2.5 runtime. Awaiting photo batches are delivered before later text from the same sender; unrelated senders, commands and incomplete downloads must not be blocked. Group-only named members still need Hermes authorization to act on cards. If authorization changes after the click but before the asynchronous resolver consumes it, a still-pending original request can receive a later valid callback without reopening a closed or replaced request. Older hosts without the new core group-access contract do not gain that authority.

The local overlay candidate passed the original 78 six-phase isolated checks on Hermes 1.1.2 and additional stock/HFC inbound and authorization controls, including shared group/topic sessions, media timer interleaving and the original pending approval during revocation and retry. Recovery of a card already replaced by the inline response has not been validated in a live Feishu client. Full Gateway, Hermes 1.0.4 and the final commit/release gates remain separate. No live Feishu account or model was used. [Install or roll back](hfc6.en.md).
