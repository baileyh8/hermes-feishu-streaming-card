# 原生 Cron 结果静态卡片 / Native static Cron result cards

## 功能与边界

在 HFC 原生插件中直接承接 Hermes 已完成的定时任务最终结果。静态卡片替代原结果消息，不新增侧车、进程、飞书账号或 Hermes 源码变更；不修改定时任务本身的触发、执行、授权及目标选择。

对于运行中的本地 Gateway，符合原生路由、当前执行标识、聊天卡片策略及单卡预算的最终结果默认使用静态卡片。无需为每条任务提供模板；沿用 HFC 卡片外观及表格正文。不伪造执行耗时、模型用量或执行过程。要关闭此功能：

```yaml
plugins:
  entries:
    hfc-feishu:
      settings:
        cron:
          enabled: false
```

未确认 topic anchor、跨 profile/relay、无当前 Cron 执行标识、失败通知、宿主显式静默投递、超出宿主单消息分段或单卡预算、仅独立发送器路径、显式原生消息策略等继续原生投递。POSIX 私有回执无法得到可靠读取或写入时不发起新的卡片请求，并明确标记不确定，不把可能曾提交的消息转为重复发送。收到明确的无写拒绝才允许原发送路径；不确认回执时，不再另发同一份正文，也不伪报成功。附件仍由 Hermes 负责，回执不明时不尝试盲重发附件。回执仅存哈希、随机 UUID 和已证实的消息 ID，不存正文或凭据；4096 条回执容量达到上限后新任务回到原生发送路径并记录诊断警告，未确认记录不会被自动逐出。

已有定时任务如果显式调用 `lark-cli`（或其他接口）自行发送一张卡片，HFC 不会取消该独立发送。先选一条符合条件的报告，按授权方式确认仅由 Gateway 返回最终结果；如确认新卡片满足用途，再移除该任务中重复的显式发送，避免出现两条有意发送的消息。不要全量删除模板或改动其他任务。

v6.3.0 引入原生静态卡片。v6.3.1 修复 #628：当本地 Gateway 在后台队列中投递时，原生插件只读核对同进程当前持有的队列执行、任务和运行会话 ID、origin 或明确飞书地址与完整清理后正文。它不改动 Hermes 执行上下文或队列状态。若身份、目标或内容无法证实，不发起新卡片；未知回执只能按先前精确身份核对，不能盲目补发。同一队列中的独立任务不能借用回执。

本文描述 v6.3.x 原生功能与边界；真实飞书/模型未验收。最新版宿主和官方插件 pin 的隔离、完整 Gateway、正常 PR / main / tag 和正式资产校验完成后，才声明该版本支持。历史宿主结果不作为新功能发版门禁。

## English

The native HFC adapter can format an eligible completed local Gateway Cron result as one static card, enabled by default. It reuses HFC's card style, preserves report tables, and requires no sidecar or modification of Hermes. Set `plugins.entries.hfc-feishu.settings.cron.enabled: false` to opt out. Hermes keeps ownership of scheduling, execution, permissions, delivery routing and attachments.

Unsupported or ambiguous routes, old/unproved execution metadata, failure notices, explicit quiet delivery, native-chat policy, reports requiring host chunk splitting or exceeding the card budget and standalone-only deliveries retain stock behavior. A topic card requires a confirmed matching reply anchor. A reserved receipt binds the exact execution and target; an ambiguous write is not replayed as plain text or declared confirmed. A definitively rejected card may fall back. The private POSIX receipt store contains only hashes, random UUIDs and confirmed message IDs. It is bounded to 4096 records and logs a warning when capacity is reached. No new card is attempted when secure storage or capacity is unavailable. An unreadable receipt that may already represent a write is surfaced as uncertain, not replayed.

If an existing Cron job explicitly sends its own card with `lark-cli` or another API, HFC does not cancel that independent send. Start with one eligible report and verify its final Gateway result in an authorized test. Retire only the redundant explicit send in that job if the new card meets your needs; otherwise keep both only if two messages are intentional. Do not remove all templates or change unrelated jobs.

V6.3.0 introduced native static cards. V6.3.1 fixes #628: on a local Gateway background queue drain, the native plugin reads only the current process-owned queue claim and checks the exact job/run session, origin or explicit Feishu address, and full cleaned report. It does not mutate Hermes execution context or queue state. Unproved identity, target or content cannot start a new card; ambiguous receipts reconcile only the previously witnessed identity. Another execution cannot inherit its receipt.

HFC v6.3.x scope: live Feishu and live models have not been tested. Gate new functionality on the latest official stable Hermes and reviewed official Feishu pin, full isolated Gateway and normal release CI. Do not claim untested historical host compatibility.
