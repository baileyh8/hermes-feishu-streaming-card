# Hermes 飞书流式卡片插件

[项目首页](../README.md) | [English](user-guide.en.md)

本文介绍 HFC 6.0 的 **sidecar 兼容模式**，沿用 V5 的安装和配置。使用 `hfc-feishu` 目录插件请看[原生插件指南](hfc6.md)。

<p align="center">
  <a href="https://github.com/baileyh8/hermes-feishu-streaming-card/stargazers"><img alt="GitHub stars" src="https://img.shields.io/github/stars/baileyh8/hermes-feishu-streaming-card?style=for-the-badge&logo=github&label=Stars&color=2f80ed"></a>
  <a href="https://github.com/baileyh8/hermes-feishu-streaming-card/releases"><img alt="Latest release" src="https://img.shields.io/github/v/release/baileyh8/hermes-feishu-streaming-card?style=for-the-badge&logo=githubactions&label=Release&color=22c55e"></a>
  <a href="https://github.com/baileyh8/hermes-feishu-streaming-card/actions/workflows/tests.yml"><img alt="Tests" src="https://img.shields.io/github/actions/workflow/status/baileyh8/hermes-feishu-streaming-card/tests.yml?branch=main&style=for-the-badge&label=Tests&logo=githubactions"></a>
  <img alt="Python 3.9+" src="https://img.shields.io/badge/Python-3.9%2B-3776AB?style=for-the-badge&logo=python&logoColor=white">
  <img alt="Feishu/Lark" src="https://img.shields.io/badge/Feishu%20%2F%20Lark-Streaming%20Cards-00D6B4?style=for-the-badge">
  <img alt="Sidecar only" src="https://img.shields.io/badge/Runtime-Sidecar--only-7C3AED?style=for-the-badge">
  <a href="../LICENSE"><img alt="License" src="https://img.shields.io/github/license/baileyh8/hermes-feishu-streaming-card?style=for-the-badge&color=64748b"></a>
</p>

![Hermes Feishu Streaming Card 封面](assets/readme-cover.png)

Hermes 飞书流式卡片插件把 Hermes Agent Gateway 的飞书/Lark 回复变成持续更新的交互式卡片：普通问答保持原卡，审批、澄清后按实际输出创建续答卡；思考过程、工具调用、最终答案、问题与选择和运行统计继续可回看，而不是被拆成刷屏的灰色原生消息。

它重点解决飞书接入 Hermes 时最常见的痛点：流式内容漏字/乱序、长表格和代码块渲染成 raw markdown、工具调用过程不可见、approval/clarify 需要手工回复、sidecar 故障难排查、多 bot / 多 profile 难运维，以及升级 Hermes 后 hook 兼容不确定。

![Hermes 飞书卡片命令交互、结果反馈与工具 timeline 横向展示](assets/feishu-card-showcase-v385.png)

V3.8.2 起，最终答案保留在主内容区，pre-tool answer 会按“正文展示 -> 下一段到来后归档进 timeline”的节奏收束，思考与工具在折叠区使用不同字号和灰度层级；卡片底部不再重复展示同一份工具调用摘要。

## 卡片上能改什么

编辑安装时实际选用的 `--config` 文件里的 `card:`。先选 `reading_preset`，再加确实需要覆盖的字段；不要整段复制示例。同层显式字段覆盖预设，配置按全局 → profile → bot 合并。

| 卡片区域 / 需求 | 可以调整 | 限制 |
| --- | --- | --- |
| 整体阅读方式 | `reading_preset`：`classic`、`focused`、`detailed`、`task` | 未设置保持原默认；task 是已发布的可选布局 |
| 顶栏 | `title`，支持 profile / bot 覆盖 | 状态文案、颜色和动作副标题由运行状态决定，不能自由设置 |
| 答案正文 | `text_sizes.body` | 内容来自 Hermes，不通过外观配置改写答案 |
| 回答前的正文思考 | `stream_thinking_to_body`；`thinking_body_tail_chars` 保留尾部 | 尾窗只作用于运行中且尚无答案的正文思考；`0` 不额外截取 |
| 正文工具行 | `hide_completed_tool_activity` | 隐藏结束轮次的正文工具行，不删除时间线或次数；task 另保留失败/中断说明 |
| 思考与工具面板 | `show_reasoning`、`reasoning_format`、`timeline_expanded`、`timeline_order` | 关闭 show_reasoning 会隐藏整个思考/工具区域；面板标题不能自定义 |
| 过程信息密度 | `max_reasoning_chars`、`max_timeline_items`、`timeline_tools_per_reasoning` | 受整卡容量约束，不是无限历史；不裁剪最终答案 |
| 审批与澄清 | `interaction_mode`、`mentions_in_cards`、`interaction_mentions`、`approval_rule_hints` | 问题和权限由 Hermes 决定；显示设置不会恢复过期授权 |
| 页脚统计 | `footer_fields` 决定字段和顺序；`text_sizes.footer` | 数据必须有真实来源；订阅额度只在可归属的 GPT / openai-codex 轮次显示 |
| 宽度与字号 | `width_mode`、`text_sizes`（支持 pc / mobile） | 不设置像素高度，实际折行由客户端决定 |
| 超长表格 | `table_overflow_mode` | `compact` 保留为字段列表；`truncate` 沿用表格截断策略 |
| 超长正文 | `over_limit` | `native`（默认）保持 limit handoff；`segmented` 终态主卡＋编号续卡，失败回退 native handoff |
| 正文表格 | `native_tables` | 开启后正文表格用原生 `table` 组件（列宽 + 自动行高）；默认 `false` 保持 Markdown 布局 |
| 完成提醒 | `completion_notify.enabled`、`placement`、`mention`、`min_duration_seconds` | 默认关闭；编辑卡片里的 @ 不保证推送通知；`min_duration_seconds` 让短轮次保持安静 |
| 附件摘要 | 随附件出现 | 没有独立隐藏开关 |
| 整个聊天不用卡片 | `bindings.native_chats` | 属于投递选择，回到 Hermes 原生回复 |
| 群聊默认不发卡片 | `bindings.default_delivery.group: native` | 私聊可单独设 `p2p: card`；`card_chats` 列举例外群 |
| 不同群显示不同 | `card.chat_overrides` | 仅允许显示类字段；精确 chat 覆盖类型覆盖 |

字段取值与约束以 [配置示例](../config.yaml.example) 和 `card-config` 为准。`display.show_reasoning`、`display.runtime_footer` 是 Hermes 配置，不能代替 HFC 外观设置。`server`、`service`、`integrity` 管理连接和运行，不要为了调外观修改它们。

改好后运行 `hermes-feishu-card card-config --config <实际配置路径>` 检查值与来源，通过原服务管理方式重启 sidecar，再发新消息验证。`card-config` 不证明运行中的进程已加载；历史终态卡片不会自动重画。离线预览见[任务卡片](task-cards.md)。

## 项目亮点

- **流式卡片体验**：`thinking.delta`、`answer.delta`、`tool.updated`、`message.completed` 聚合到同一张飞书卡片，减少刷屏和上下文断裂。
- **卡片内交互**：Hermes approval / clarify choices 优先渲染成飞书按钮；V3.8.5 起，飞书/Lark WebSocket 长连接场景下 `/new`、`/reset`、`/model` 等独立 slash 命令的确认、选择和执行结果都会使用原生 interactive card，不可用时再退回 Hermes 原生文本 fallback。
- **运行提示收束**：V3.8.8 起，Hermes 原生 `Working` 心跳、上下文窗口/压缩提示、自动 session reset、skill 加载和自我改进 review 会优先进入卡片或独立小卡片，减少灰色原生消息散落。
- **话题内体验一致**：V3.8.9 起，飞书/Lark 话题回复里的流式事件和系统提示会回到同一张卡片更新，避免话题面板中 timeline 不动、灰色提示重复外溢。
- **群聊诊断更清楚**：V3.8.10 起，群内 `/hfc status` 会提示 chat binding、fallback/default 路由、绑定命令和 slash command 行为边界。
- **诊断命令不双发**：V3.8.11 起，已接管的 `/hfc status` 不会再同时触发灰色 `Unknown command /hfc` 原生回复。
- **附件摘要不再重复 reply**：V3.8.12 起，完成卡片里的 `colors.csv` / `styles.csv` 等附件摘要不会再导致整段最终答案以原生 reply 重复发送。
- **Hermes 升级更稳**：V3.8.13 起，安装器以 `gateway/run.py` 的可验证 anchor 作为最终准入条件；版本字符串支持 `v2026.7.7.2` 和 `Hermes Agent v0.18.2 (...)` 这类新版格式，完全不可解析时也可在 anchors 通过后继续安装。
- **WebSocket 交互闭环**：V3.8.14 起，agent clarify/approval 按钮在 Feishu/Lark WebSocket 长连接下也能通过原生 `interaction.select` card action 回到 sidecar。
- **输入附件不再重复 reply**：V3.8.15 起，用户输入 `.docx/files` 上下文只作为卡片附件摘要，不再误触发 Hermes 原生最终文本 reply。
- **话题群第二轮继续出卡片**：V3.8.16 起，Feishu/Lark 话题群复用同一 `message_id` 时，第二条及后续消息会创建新卡片。
- **Cron 路由意图继续出卡片**：V3.8.17 起，cron `deliver: origin` / `deliver: all` / `origin,all` 会解析到 Feishu 目标并发送卡片。
- **Cron 话题线程保持一致**：V3.8.18 起，从飞书话题线程创建的 cron 任务会携带 `thread_id`，卡片回到原线程；非飞书来源的 thread id 不会泄漏到飞书路由。
- **运维恢复有边界**：V3.9.0 的运维卡提供诊断、重新检测、两步安全修复和重启确认；私聊不比较操作者，群聊只允许发起者确认，卡片不可用时使用 CLI。普通流式卡的 footer/layout 不变。
- **可靠性热修**：V3.9.1 修复完成答案截断、打断任务卡片终态、模型选择回调超时和可验证的 marker-only 安装损坏；普通流式卡的 footer/layout 仍保持不变。
- **会话恢复更直接**：V3.10.0 起，裸 `/resume` 在飞书使用原生下拉卡；群聊/topic 只允许发起者点击，卡片不可用时自动回到 Hermes 文本列表。
- **footer 轻量增强**：识别到常见模型前缀时只给模型名增加转义后的语义色，既有 footer/layout、字段顺序和字号不变。
- **长内容更稳**：长 Markdown 表格和 fenced code block 按结构边界切分，降低飞书 raw markdown 和半截代码围栏问题。
- **工具详情更可读**：`tool.updated` 可展示参数摘要、耗时和失败原因，长详情仍保持紧凑折叠。
- **多 bot / 多 profile**：支持多飞书机器人、多 Hermes profile、群聊绑定、群聊安全诊断、bot/profile 标题和路由诊断。
- **sidecar-only 架构**：Hermes hook fail-open，飞书发送/更新、状态机、重试、健康检查都在 sidecar 中独立运行。
- **安装和发布友好**：支持一行安装、Release 安装包、`doctor` 诊断、`start/status/stop` 进程管理和安全 restore/uninstall。

## 解决的真实痛点

| 痛点 | 项目能力 |
|------|----------|
| 飞书里只能看到一大段最终文本，看不到 Agent 思考和工具进度 | 思考、答案、工具状态、footer 统计持续更新在同一张卡片 |
| 模型调用工具时内容乱序、漏字、完成后又冒出灰色原生消息 | per-message 顺序、PATCH 合并、终态优先和原生 resend 抑制 |
| Hermes 运行中不断冒出 Working、上下文提示、skill loading 等灰色提示 | `system.notice` 卡片化：当前任务内进入“思考与工具”，任务外用独立小卡片 |
| 飞书话题里卡片发出来了，但思考/工具不更新，系统提示还在外面重复出现 | 话题事件按 `reply_to_message_id` 回到原卡片，系统提示被 sidecar 接管后不再原生重复发送 |
| 群聊里不知道是否已经绑定到正确 bot，或 slash command 和普通会话行为不一致 | `/hfc status` 在群内给出 binding 提示、fallback 路由说明和 slash command 边界 |
| `/hfc status` 已经出卡片，但下面还出现灰色 `Unknown command /hfc` | 已接管的 `/hfc` 命令会快速 ACK Hermes Gateway，卡片发送转后台，避免原生 unknown fallback |
| 卡片完成后已经显示附件摘要，但下面又出现一条内容相同的原生 reply | 普通附件摘要保持 card-only；真实媒体/文件路径才保留 Hermes 原生投递 |
| Cron 配置 `deliver: origin` 或 `deliver: all` 后只收到 plain text，没有卡片 | 路由意图先解析到 Feishu origin / targets，再进入 cron card delivery；`local` 仍保持本地无投递 |
| Hermes 请求授权、让用户选择选项，或 slash 命令需要确认时，需要手工输入编号 | Agent 任务内选项留在当前卡片，独立 slash 命令使用独立命令卡片；不可用时退回编号文本 |
| 长表格/长代码块被飞书渲染成 raw markdown | Markdown-aware split，重复表头和完整 code fence |
| 多机器人、多群聊、多 profile 难确认路由 | `bindings.chats`、`group_rules` 安全诊断、profile-aware session key、`/health.routing` 诊断 |
| sidecar 或 hook 出问题难定位 | `doctor`、runtime import 检查、`/health` metrics、fail-closed installer、restore/uninstall |

## V4.4.0 新版 Hermes 原生能力中心

V4.4.2 增加 Hermes 0.21 facade 拆分兼容、多 profile 与话题后续回复修复。审批命令保留完整范围，超出卡片预算时交回原生审批；可使用 `card.reasoning_format: code` 直接展示思考片段，默认 `panel` 保持折叠布局。详见 [V4.4.2 说明](release-notes-v4.4.2.md) 和 [卡片阅读配置](wiki/card-readability.md)。

V4.4.0 以 Hermes `v2026.8.27` / `0.20.6` 为正式兼容基线，并用 `main@4f225435` 验证向前兼容。新版 Hermes 已把命令统一到 `hermes_cli.commands.COMMAND_REGISTRY`，因此飞书 `/commands` 不再显示 HFC 维护的固定列表，而是从当前运行时读取命令名称、分类、alias、参数、subcommand、argument mode、busy policy，以及 plugin/skill commands。Hermes 新增或调整 `/bg`、`/btw`、`/plan`、`/busy` 后，能力中心可以自动跟随。

能力中心支持首页、分类和命令详情三层浏览。`/status`、`/context`、`/usage`、`/agents`、`/sessions`、`/profile`、`/version` 以及已有 `/model`、`/resume` 原生 picker 可以从卡片快捷启动；HFC 会复制原 `MessageEvent` 并重新进入 Hermes adapter，因此权限检查、busy policy、plugin hook 和原 handler 仍由 Hermes 决定。群聊快捷动作只允许原发起人点击；`/update`、`/new`、`/stop`、`/undo` 等会改变状态的命令不会提供一键执行。

`/status`、`/context`、`/usage`、`/agents`、`/sessions` 和 `/reasoning` 等原生输出会把稳定的 `Label: Value` 字段提升为 KPI columns，同时在下方保留完整原文；无法识别时只显示原文，不会为了可视化丢数据。

本版还把 `update_queue_peak` 从 0/1 信号升级为一次 PATCH 执行期间的真实 coalesced backlog depth，并收紧长内容的最后一条不安全 fallback：普通长表格和单个超长单元格继续结构化拆分，只有完全无法形成合法 Markdown table 的表头或行才显示明确安全折叠提示。五表格 `compact` / `truncate`、28,000-byte budget 和完整原生答案 handoff 保持不变。

## V4.3.8 常驻 setup、batch clarify 与 HTTP proxy

V4.3.8 的 `setup` 会在 Linux systemd user manager 与 linger 已就绪时默认启用 HFC ownership 保护的 persistent service；不会自行开启 linger、调用 sudo 或进入 system manager。能力不可用时会明确说明 sidecar 无法跨主机重启存活，启动 transient fallback，并打印后续 `enable` 命令；需要保持旧行为时使用 `setup --transient`。

连续 batch clarify 中，card action 的内部完成事件不再占用 Hermes `/events` sequence，下一题不会误判为重复事件；callback card 在锁内快照，不会显示随后到达的下一题。远程 Feishu/Lark HTTP 请求遵循标准 proxy 环境变量，本机、私网、link-local 和 unspecified 目标继续绕过。

## V4.3.7 Hermes delivery filter 安装兼容

Hermes 2026-08-25 core 会把当前 session key 显式传给 Base media/local delivery filter：`filter_*_delivery_paths(..., session_key=session_key)`。V4.3.7 的 installer exact matcher 同时接受该调用与旧版无关键字调用；任何额外关键字、错误名称或值、`**kwargs`、缺少或增加位置参数都会拒绝安装，避免在未知 Base contract 上打补丁。

该修复只影响 `install` / `setup` / `doctor` 的 Hermes source contract 识别，不改变 Feishu 卡片/API 投递。升级 Hermes 后如果看到 `exact_delivery_contract: missing_or_unsupported`，先升级 HFC 到 V4.3.7，再重新运行官方 `setup` 或 `install`；不要手工修改 Hermes `gateway/platforms/base.py`。

## V4.3.6 话题 create 与发起人提及

飞书 create API 不支持 `receive_id_type=thread_id`。V4.3.6 起，有真实 reply anchor 的话题继续使用 reply API；只有 `thread_id`、没有 anchor 的通知或 cron create 会回落到父 `chat_id`，避免 `99992402`，但不会猜测 thread root。

approval/clarify 交互卡和启用后的完成通知默认可 `@` 发起人。可按需关闭：

```yaml
card:
  mentions_in_cards: true
  interaction_mentions:
    approval: true
    clarify: false
  completion_notify:
    enabled: true
    mention: false
    min_duration_seconds: 60
```

`mentions_in_cards: false` 是总关闭开关；它会覆盖所有 per-kind 与 completion mention 设置。关闭 completion mention 后，无 sender 的系统/后台任务仍可发送普通完成通知。

### 审批卡原生规则提示（默认关闭）

`card.approval_rule_hints` 默认 `false`。开启后，审批卡在完整命令下方、按钮上方追加一行「Hermes 原生审批规则提示」，只翻译 Hermes 自己已命中的审批规则类别（如「递归删除文件」），标题即注明这不是完整影响判断。

- 数据只来自 Hermes 审批事件里的原生规则键（`pattern_keys`，缺省时单个 `pattern_key`），HFC 不解析命令、不推断路径或全部副作用、不推荐任何按钮。
- 命中键超出已知清单或来自插件/代码执行等动态规则时，统一显示「原生规则名未知」，绝不回显原始键值，也不会把命令说成只读或无害。
- 该行是可牺牲的展示增强：与其他内容组合超出整卡预算时优先丢弃，完整命令、按钮与原授权流程不变；渲染异常同样静默省略，原卡照常显示。

```yaml
card:
  approval_rule_hints: true
```

修改后用 `card-config` 检查并重启 sidecar；该开关只影响新发出的审批卡，历史卡不重画。

启用后的完成通知默认每条 chat 轮次都会推送。只想在长任务结束时被打断时，设置 `completion_notify.min_duration_seconds`：低于该时长（秒）的轮次不发通知，也不会在 `message.completed` 重放时补发；`0`（默认）保持原来的每条都推送。时长优先取 Hermes 上报的本轮耗时，缺失时用会话记录的实际存活时间，避免续接或中断收尾的轮次被误判为短轮。

## V4.2.0 飞书私聊安全升级

在飞书私聊发送精确的裸 `/update` 时，HFC 会先只读检查 Hermes 版本、Git 工作树、managed hook、当前 `origin/main` 快照、当前任务和已缓存的同版本维护 wheel，再显示 120 秒有效的确认卡。确认即授权官方 `hermes update --yes` 在执行时重新 fetch 最新 `origin/main`；若远端在确认后推进，流程会先重装同一 HFC 版本、恢复 hook、sidecar 和 Gateway，再在原卡片将快照变化报告为失败。只有 runtime 能以单次聚合采样证明 turn/cron/API 计数完整，并证明实际 `HERMES_HOME` 与 checkout marker 目录一致时，卡片自动更新才可用。

- 仅飞书私聊的裸 `/update` 进入维护卡；群聊、非飞书、别名和带参数命令仍由 Hermes 原处理器负责。
- 非 HFC tracked 改动、未完成 Git 操作、维护 artifact 漂移或验证失败会停止流程；untracked 文件保留，不执行自定义 Git 回滚。
- setup 会在 Hermes checkout 外 provision 独立 runtime。使用前运行 `hermes-feishu-card maintenance status`，异常时可用 `maintenance resume` 从 durable journal 恢复。
- V4.2.1 在 runtime control 启动前登记 live Gateway runner，因此 Gateway 重启后的首个 heartbeat 就能证明完整聚合计数，第一条私聊裸 `/update` 不再需要其他消息预热。
- V4.2.2 在按钮回调快速 ACK 后异步 PATCH 原确认卡：取消进入“已取消更新”终态且不启动 updater；确认先显示锁定/准备状态，再启动独立维护任务。
- V4.2.3 让 WebSocket hook 将更新证据指纹 `update_evidence_fingerprint` 原样转发给 sidecar，使确认/取消进入既有的证据绑定状态转换；证据缺失或不匹配仍 fail-closed。
- V4.2.4 让每个新的话题引用回复使用真实入站 message ID 创建独立卡片；同一轮后续流式事件仍通过 reply alias 更新本轮卡片，不会覆盖上一轮。
- V4.2.5 用 canonical `turn_id` 固定整轮 session/sequence/policy，收紧 maintenance owner、checkout 与 external drain 恢复，并让 doctor、三端 installer 与 Release Assets 在不可验证时 fail closed。
- V4.2.6 兼容 Hermes 0.20 exact Base ledger，保留终态短后记前的完整流式答案，把重复选项提升到最新卡片，并修复裸 `/update` 的 venv symlink、慢 fetch 与版本误报。
- V4.2.8 让 macOS/Linux、Docker 与 PowerShell 安装器把进程环境中的飞书凭据持久化到私有 `.env`。
- V4.2.9 让已完成卡片的引用保留回答摘要，并以 token/chat 绑定的表单支持多选与自定义回答；慢速 slash-confirm 在 callback 外完成。
- V4.2.7 修复 Windows 冷启动探针超时、旧 manifest 反斜杠路径、parent `HERMES_HOME` 查找、detached venv runner PID 重绑与 PowerShell 错误传播。

完整边界和验收步骤见 [V4.2.0 发布说明](release-notes-v4.2.0.md)。

## V4.1.0 投递策略、内容保护与运行安全

V4.1.1 在不改变下述投递体验的前提下修复升级恢复：首次 heartbeat 等待不写持久化 fence；`integrity acknowledge-review` 受双 plan 检查、stopped sidecar、无 pidfile、target binding 与 CAS snapshot 约束；setup 以隔离 Python 复检 Hermes venv，并按 `/health` 的 package/Python identity 决定是否重启。detached 进程通过 token 认证自停，不再按数字 PID/PGID 强制 kill。完整恢复顺序见 [V4.1 安全控制与排障](wiki/v4.1-safety-controls.md)。

按会话切换只使用精确匹配：

```yaml
bindings:
  native_chats: []
card:
  table_overflow_mode: compact  # compact | truncate
integrity:
  mode: safe  # safe | notify | off
service:
  manager: auto  # auto | systemd-user | systemd-system | detached
```

`bindings.native_chats` 在多 profile 模式下必须写在对应 `profiles.<id>.bindings` 内，且不会继承顶层列表。用 `chats use-native CHAT_ID --config CONFIG` 与 `chats use-card CHAT_ID --config CONFIG` 修改，用 `chats list --config CONFIG` 查看掩码结果；修改从下一条新消息生效。policy 请求、配置 reload 或 profile 校验失败会 fail-open 到 Hermes 原生消息，`/hfc` 运维面仍保持卡片。

`bindings.default_delivery` 可写标量 `card` / `native`，或 `{group: native, p2p: card}` 这样按类型设默认；`bindings.card_chats` 列出在原生类型默认下仍要出卡片的群。优先级是单 chat（`native_chats` / `card_chats`）→ 会话类型 → 全局默认；同一 chat 同时出现在两个列表会在加载配置时报错。chat_type 缺失或无法识别时不套用类型设置，单 chat 规则仍生效。两个设置都写在对应 profile 的 `bindings` 内，不继承顶层。

`card.chat_overrides` 只能覆盖 `tool_activity`、`show_reasoning`、`stream_thinking_to_body` 和 `hide_completed_tool_activity`；顺序是现有 global → profile → bot 合并结果，再叠加类型覆盖，最后叠加精确 chat 覆盖。决策与覆盖在会话创建时固定，进行中的卡片不会中途改外观。用 `card-config --chat-type group --chat-id <CHAT_ID>` 查看生效值和来源，输出不回显 chat ID；`--minimal-yaml` 不支持 chat 选择器。未配置时默认行为与旧版本一致。

Issue #162 所述的多机器人群聊需要显式使用原生模式：把目标群加入 `bindings.native_chats`，让 post 创建时就携带 `@bot`；被 @ 的应用同时开通 `im:message.group_at_msg.include_bot:readonly`、保留 `im.message.receive_v1` 事件订阅，并在新增权限后发布新版本使权限生效。流式卡片后续 PATCH 出现的 mention 不会补发一条 `im.message.receive_v1`，HFC 也不会在生成途中按答案内容自动切换。

`table_overflow_mode: compact` 默认把第 6 张及后续表格转换为有序字段列表并保留全部数据；`truncate` 是显式旧行为。scanner 不把 fenced code 当表格。实际 card JSON 超过 5 张 table、200 个 tagged element 或 28,000 UTF-8 byte 时，非终态继续收集，终态不发送截断卡。Hermes 0.19 默认 profile 的无附件普通 final-answer，只有在受管 Base 已给出真实 ledger obligation，并且 content/plan/route exact binding 完整时，才通过 V2 descriptor、逐分片 UUID 与 ledger `delivered` 后 ACK 提供一小时窗口内的 bounded idempotency；terminal 响应丢失会先用相同 binding 查询刚提交的 descriptor。窗口外 descriptor 失效、sidecar 标记 `uncertain`，Hermes 仍可能用带可见 `RECOVERED_MARKER` 的有界普通 native recovery 避免丢答案，该随机 UUID 路径不属于 exact 契约。Hermes 0.19 startup recovery 不遍历 secondary profile 的独立 ledger，所以 secondary profile、附件/媒体、Cron、direct command 与缺失 exact binding 的路径均保留原生 best-effort/fail-open，不承诺永久 exactly-once。

新安装写 `integrity.mode: safe`，旧配置缺段时按 `notify` 加载。旧安装显式执行 `integrity migrate-safe --config CONFIG --hermes-dir HERMES_DIR --yes` 后会得到 `sidecar.restart_required: true`、`gateway.restart_required: false`，需要重启 sidecar；若后续 strict repair 重新安装 hook，才会显示 `gateway.restart_required: true`，且 HFC 不自动重启 Gateway。认证 `runtime.hello` / `runtime.heartbeat` 用于区分进程存活与真实发卡 readiness。

`service.manager: auto` 只选择可用的 `systemd-user`，否则使用 `detached`，从不隐式进入 `systemd-system` 或调用 sudo。`systemd-system` 仅 Linux 显式 opt-in 且只用 transient unit；Docker 保持普通容器进程与 `detached`。完整排障见 [V4.1 安全控制与排障](wiki/v4.1-safety-controls.md)。

如果 Hermes 使用升级时会重建、回收的 PM 环境，可在 HFC 配置中设置 `service.python_executable: /absolute/path/to/hfc-venv/bin/python`，让侧车使用独立且长期保留的 HFC 环境。该环境必须预先普通安装与当前 CLI 相同版本的 HFC；路径须为绝对路径，不能指向会被清理的测试环境。`setup`、`start`、`enable` 都遵守此设置，仍先验证 Hermes 当前环境中的 hook。未设置时保持原解释器选择；指定环境缺失、版本不符或来自 editable/源码目录时拒绝启动，不自动安装依赖或切回 PM。修改后通过原进程所有者重启侧车；不要仅凭同版本判断旧进程已切换。这个设置隔离的是侧车依赖，不能绕过升级后的 hook 修复和完整性围栏。


Linux 上的引导式 `setup` 会在 user manager 可用且 linger 已开启时，默认创建受 HFC ownership 保护的开机常驻 user unit；不会自行开启 linger、调用 sudo 或切换到 system manager。能力不可用时会明确警告“重启后不会存活”，临时启动现有 transient sidecar，并打印满足条件后可执行的精确 `enable` 命令。即使能力就绪，也可用 `setup --transient` 显式关闭自动常驻。独立 `start` 的默认值仍是 transient。

也可以先由用户或管理员确认 linger，再显式创建常驻服务：

```bash
loginctl enable-linger "$USER"
hermes-feishu-card enable \
  --config ~/.hermes_feishu_card/config.yaml \
  --hermes-dir ~/.hermes/hermes-agent \
  --yes
```

`enable` 会先安全停止已有 verified transient/detached sidecar，再写入 mode `0600` 的 unit 与私有 SHA-256 manifest，执行 `systemctl --user enable --now` 并核对 `/health` 的 package/Python identity。未启用 linger、同名未知 unit、unit/manifest 漂移、停服失败或 Hermes integration 未安装都会拒绝。移除时使用 `hermes-feishu-card disable`；不要手工删除 unit 或 ownership manifest。

## V4.0.0 实时双轨卡片

- 运行态 Header title 保留用户自定义标题（默认 `Hermes Agent`），subtitle 根据工具名和 Hermes `progress_callback.preview` 显示动作摘要；完整命令留在 timeline。
- 正文显示公开 `thinking.delta` 阶段输出；`answer.delta` 开始后主回答优先。
- 等待态显示 Hermes 原始交互问题，失败态保留最后工具 preview；普通聊天完成态只保留飞书原生回复引用作为 Header，不再叠加配置标题。
- 运行、等待、失败 Footer 只显示状态；普通聊天完成态 Footer 显示“已完成”并接续最终统计。
- preview 缺失时自动回退到现有标题，不要求新的 Hermes patch 字段。
- `/model` 与 Hermes CLI 使用同一 Provider/模型列表，先选 Provider、再选模型；Provider → Model、返回、取消和最终切换都在同一张命令卡片中完成，不再摊平全部供应商模型。

| 运行中 | 等待用户 |
|---|---|
| ![真实飞书运行态：Header 实时显示当前工具动作](assets/feishu-v4-runtime-running.png) | ![真实飞书等待态：原生按钮保持在同一张卡片](assets/feishu-v4-runtime-waiting.png) |
| 失败 | 已完成 |
| ![真实飞书失败态：保留最后工具预览](assets/feishu-v4-runtime-failed.png) | ![真实飞书完成态：仅保留原生回复 Header 与最终结果](assets/feishu-v4-runtime-completed.png) |

完整说明见 [V4.0.0 release notes](release-notes-v4.0.0.md)。

## V3.10.0 原生会话恢复与轻量视觉增强

裸 `/resume` 会读取 Hermes 已按当前用户/会话权限过滤的最近命名会话，发送一个 `select_static` 下拉卡。选择后先即时 ACK，再把复制出的 `/resume <session_id>` 事件交给 original Hermes handler，因此 ownership、continuation、running-agent release 和 model/reasoning override cleanup 都沿用上游实现。带参数 `/resume`、非飞书、空列表、卡片失败和群聊身份不可验证均 fail-open。

群聊与 topic 必须由原发起者 `open_id` 点击；私聊不额外比较操作者。模型 footer 的颜色创意来自 PR #98（@charles5g / jackmim），主线增加 HTML escape，并保持 footer/layout 不变。Issue #94 的需求、流程与安全验收由 @colinaaa 提出。

完整说明见 [V3.10.0 release notes](release-notes-v3.10.0.md)。

## V3.9.1 可靠性热修

V3.9.1 修复 issue #96 / PR #97 的完成答案截断、issue #92 / PR #93 的打断任务卡片终态竞争，以及 PR #98 的模型选择 callback 超时。安装器可恢复 manifest/backup 完全可验证的 marker-only 损坏，source-stripped Hermes 则明确显示 metadata 缺失；普通流式卡 footer/layout 不变。

贡献者：@colinaaa（PR #93、PR #97）、@charles5g（PR #98）、@wjiemin49-ux（PR #52 的 loopback 诊断与修复方向）。完整说明见 [V3.9.1 release notes](release-notes-v3.9.1.md)。

## V3.9.0 运维与可靠性基础

V3.9.0 合并 PR #84（贡献者 @Zanetach）的卡片 progress-status 路由与 `.env` 白名单扩展的 profile 环境支持，并将诊断和恢复能力收束为可选运维卡；普通流式卡的 footer/layout 保持不变。

- **受控恢复**：运维卡只用于诊断、重新检测、两步安全修复和 Gateway 重启确认。私聊后续确认不比较操作者；群聊 repair/restart 必须由发起者确认。卡片不可用、超时或不适用时继续使用 `doctor`、`repair`、`install`、`status`、`start/stop` CLI。
- **零配置 transport root**：sidecar state-dir 自动创建私有权限的 transport secret，不写入 config 或环境变量，也不会回显到卡片、`status` 或诊断输出。
- **profile 路由排障**：setup 的 `--profile-id` / `--event-url` 显式参数优先于进程环境、选定 env file 和默认值；仅 `doctor` 显示脱敏的完整 identity/profile/event endpoint route chain；`status` 只显示运行时的 `last_route` 和各 profile 的 events/profile-source 摘要；`/health` 只返回当前 `active_sessions`、`metrics`、`routing` 和 `profile_diagnostics` 等实际字段。
- **安全 repair 与清理**：install/setup 仅自动修复已知安全的 manifest/backup 状态，`--no-repair` 可关闭；无法验证的用户编辑仍拒绝覆盖。lifecycle cleanup 回收终态 runtime state，并保留有界 hash 化 metrics/history。
- **兼容与验收边界**：Hermes/Docker 自动化回归已覆盖参数与行为边界；existing-container Docker、真实飞书私聊/群聊 repair/restart、topic、cron 和 profile mismatch 仍为待验收，不能视为已通过。

完整发布说明见 [V3.9.0 release notes](release-notes-v3.9.0.md)。

## V3.8.18 Cron 话题线程回传补丁

V3.8.18 合并 PR #91（贡献者 @colinaaa），修复 issue #90：从飞书话题群线程创建的 cron job 在触发时没有携带 `thread_id`，卡片会被发成群里的新 topic，而不是回到原线程。

- **保留原话题线程**：cron event 会优先使用 scheduler 已解析的 Feishu target，其次使用 Feishu origin，再按兼容部署使用显式环境 fallback。
- **避免跨平台泄漏**：只有 `origin.platform == feishu` 时才读取 origin thread id，Telegram 等非飞书来源不会影响 Feishu 投递。
- **普通投递不变**：没有 thread id 的 cron 仍按原有 `chat_id` 发送，不会改变普通群聊或私聊行为。

完整发布说明见 [V3.8.18 release notes](release-notes-v3.8.18.md)。

## V3.8.17 Cron 路由意图卡片投递补丁

V3.8.17 合并 PR #77（贡献者 @zayn-0101），修复 cron job 使用 `deliver: origin`、`deliver: all` 或 `origin,all` 时，完成结果没有进入 Feishu/Lark 卡片、而是退回 Hermes 原生 plain text 的问题。

- **routing intent 不再被当成平台名**：`origin` / `all` 会先通过 cron origin 或 scheduler 预解析 targets 找到真实 Feishu 目标，而不是把 platform 误判成 `origin` / `all` 后直接放弃卡片。
- **`local` 语义保持不变**：`deliver: local` 仍表示本地/无投递，不会因为 fallback 被意外送到飞书。
- **兼容性更宽**：显式 `deliver: {"platform": "feishu", "chat_id": "oc_xxx"}` 继续可用；非 Feishu origin 的 chat id 不会泄漏到 Feishu 发送路径；安装 hook 找不到 Hermes `_resolve_delivery_targets` 时保持 fail-open。

完整发布说明见 [V3.8.17 release notes](release-notes-v3.8.17.md)。

## V3.8.16 话题群 message_id 复用新卡补丁

V3.8.16 合并 PR #88（贡献者 @colinaaa），修复 issue #89：Feishu/Lark 话题群里连续消息可能复用同一个 `message_id`，第一轮完成后第二轮 `message.started` 会撞到旧的 completed session，导致不发送新卡片；如果第二轮触发 clarify/approval，交互卡片不出现，用户点击也无从完成。

- **第二条及后续消息重新出卡片**：如果同一个 topic `message_id` 对应的旧 session 已经 `completed` / `failed`，sidecar 会清理旧的 card id、bot id、card config 和 flush controller，再创建新 session 并发送新卡。
- **clarify/approval 不再无卡片挂起**：第二轮 `interaction.requested` 可以继续渲染交互卡片，按钮或文本 fallback 才有可响应的目标。
- **活跃中的重复 started 仍安全**：如果当前 session 还在 streaming，重复 `message.started` 仍会被忽略，不会误发第二张卡。

完整发布说明见 [V3.8.16 release notes](release-notes-v3.8.16.md)。

## V3.8.15 输入附件重复 reply 抑制补丁

V3.8.15 修复 issue #82 的后续复现：在延续上一天 session、并带有用户输入 `.docx` 文件上下文时，完成卡片成功发送后仍可能出现一条内容相同的原生 Feishu/Lark reply。根因是 completion hook 把 Hermes locals 里的 `files` 当成“必须保留原生文件投递”，但这个场景里的 `files` 是输入上下文，不是模型新生成的输出文件。

- **输入文件只做卡片摘要**：`files` / `file` locals 仍会显示在卡片附件摘要里，但不会自动让最终文本从 Hermes 原生路径再发一遍。
- **真实输出仍 fail-open**：最终 answer 明确包含 `MEDIA:/tmp/...` 或本地文件路径时，仍保留 Hermes 原生文件/媒体投递。
- **结构化媒体输出继续保护**：`media_files`、`image_files`、`audio_files`、`video_files` 等输出字段仍会把 `native_delivery` 标记为 required。

完整发布说明见 [V3.8.15 release notes](release-notes-v3.8.15.md)。

## V3.8.14 WebSocket 交互卡片补丁

V3.8.14 合并 PR #87，修复 issue #86：Feishu/Lark WebSocket 长连接部署下，agent 发起的 clarify / approval 交互卡片按钮会通过 Hermes adapter 的原生 card action 通道送达，而不是直接访问 sidecar 的公网 HTTP callback。现在 hook runtime 会接管 `interaction.select`，转发到 sidecar `/card/actions`，并把更新后的卡片返回给 Feishu/Lark。

- **clarify/approval 按钮不再退回编号文本**：本地/private sidecar 可以继续使用卡片按钮完成选择。
- **安全边界仍在 sidecar**：`/card/actions` 继续校验 `interaction_id`、callback token，以及 callback payload 中存在的 chat id。
- **拒绝路径保持 fail-open**：过期、无效或 sidecar 拒绝的交互会返回空 Feishu callback response，不崩溃也不落到未知原生 handler。

完整发布说明见 [V3.8.14 release notes](release-notes-v3.8.14.md)。

## V3.8.13 Hermes 升级兼容补丁

V3.8.13 修复 Hermes 升级到 `v2026.7.7.2` / `0.18.2` 后卡片失效的问题：新版 Hermes 可能使用四段 Git tag，并在升级时覆盖 `gateway/run.py`，导致旧 hook 不在但 backup/manifest 还残留。现在检测、repair 和 reinstall 都能识别这个升级场景。

- **版本格式更宽容**：`v2026.7.7.2`、`0.18.2`、`Hermes Agent v0.18.2 (...)` 这类版本 metadata 都能识别。
- **anchor 优先保持可用**：版本 metadata 完全不可解析时，只要 `gateway/run.py` anchors 可验证，仍可用 `VERSION + gateway anchors` / `git tag + gateway anchors` 兜底。
- **升级残留可修复**：当前无补丁源码与旧 backup 相同时，`repair` 会自动清理 stale backup/manifest；如果 Hermes 升级确实替换了源码，默认仍拒绝，用户确认升级后需显式使用 `--accept-hermes-upgrade --yes`，且不会用旧 backup 覆盖新源码。

完整发布说明见 [V3.8.13 release notes](release-notes-v3.8.13.md)。

## V3.8.12 附件摘要重复 reply 抑制补丁

V3.8.12 修复 issue #82 的后续复现：完成卡片已经包含 `colors.csv` / `styles.csv` 等附件摘要时，插件之前会保守放行 Hermes 原生最终 reply，导致卡片下方又出现一条内容相同的 reply。现在 completed event 会区分普通卡片摘要和真实原生文件/媒体投递需求。

- **普通附件摘要保持 card-only**：`attachments` 中的展示摘要不会再强制放行整段最终回复。
- **真实文件/媒体路径仍 fail-open**：`MEDIA:/tmp/...`、本地文件路径、`files`、`media_files` 和 image/audio/video locals 仍保留 Hermes 原生投递路径。
- **Gateway completion guard 更精细**：patcher 通过 `native_delivery` 判断是否需要保留 native delivery，而不是只看 attachments 是否为空。

完整发布说明见 [V3.8.12 release notes](release-notes-v3.8.12.md)。

## V3.8.11 `/hfc` 原生未知命令抑制补丁

V3.8.11 修复真实 Feishu/Lark 里 `/hfc status` 已经触发 Hermes Agent 卡片，但 Gateway 仍继续发送灰色原生 `Unknown command /hfc` 的竞态。根因是 `/commands` 等待真实卡片发送完成，而 Gateway hook 的接管超时时间较短；现在 sidecar 接受命令后会先返回 `handled: true`，再后台发送卡片。

- **卡片接管后不再双发**：`/hfc status` 的预期结果是一张 Hermes Agent 诊断卡片，不再附带灰色 unknown command。
- **慢 Feishu 发送不影响接管判断**：真实卡片发送、网络或 tenant token 请求变慢时，Gateway 仍知道该 `/hfc` 命令已经由插件接管。
- **Gateway 文本解析更稳**：hook runtime 会从 `event.text` / `event.content` 补读 slash command 文本，覆盖真实 Gateway event 中 helper 不完整的情况。

完整发布说明见 [V3.8.11 release notes](release-notes-v3.8.11.md)。

## V3.8.10 群聊诊断与工具详情增强

V3.8.10 把 TODO 中的群聊能力拆清楚：Hermes Gateway 继续负责真实的 @机器人触发、白名单和是否允许群消息进入 Agent；插件侧负责把已经进入 Hermes 的群聊消息渲染成正确卡片，并在 `/hfc status` 中给出可执行的路由诊断。

- **chat binding 自动提示**：在群内发送 `/hfc status` 时，如果当前群还没有出现在 `bindings.chats`，卡片会提示正在使用 fallback/default bot，并给出 `hermes-feishu-card bots bind-chat ...` 命令。
- **白名单与 @ 触发边界**：`bindings.group_rules` 只用于安全诊断和展示计数，不泄漏真实 chat/user id；真实 @bot 和 allowlist 准入仍由 Hermes Feishu adapter 控制。
- **群内 slash command 行为差异**：`/new`、`/model`、`/reset` 等独立命令先通过 Hermes 群聊准入，再使用独立命令卡片；群内 `/update` 继续保持 Hermes 原生后台升级流程，V4.2.0 的维护确认卡仅用于私聊裸命令。
- **工具详情增强**：工具 timeline 会尽量显示参数摘要、耗时和失败原因，方便从卡片里判断慢工具、失败工具和输入是否正确。

完整发布说明见 [V3.8.10 release notes](release-notes-v3.8.10.md)。

## V3.8.9 飞书话题卡片连续更新补丁

V3.8.9 修复飞书/Lark 话题回复场景：创建话题后与 bot 对话，首张卡片能出现，但后续 `answer.delta`、`thinking.delta`、`tool.updated` 或 `system.notice` 可能因为 Hermes 内部流式 `message_id` 变化而没有更新同一张卡片，系统提示还可能同时出现在卡片 timeline 和外部灰色消息里。

- **话题内同一张卡持续更新**：sidecar 会用 `reply_to_message_id` 把后续 topic 事件映射回当前运行中的卡片 session。
- **系统提示不再重复外溢**：session-scoped `system.notice` 成功进入卡片并排入异步 PATCH 后返回 `applied: true` 与 `delivery.outcome: accepted`，Hook 不会把“已排队”误判为投递未知；真正的异步更新失败会进入 `notice_update_failures` 与脱敏的 `last_update_error`。
- **适配 Hermes v0.18.x Relay 元数据**：hook runtime 会把 Relay `source.message_id` 保留下来作为话题原消息锚点。

![飞书话题内卡片连续更新与思考工具 timeline 展示](assets/feishu-topic-card-showcase-v389.png)

上图为真实飞书话题验证：话题回复面板里的卡片能持续更新，思考与工具 timeline、最终答案和 footer 统计保持在同一张卡片内；上下文窗口、自我改进等系统提示会进入卡片或独立小卡片，不再额外溢出成外部灰色消息。

完整发布说明见 [V3.8.9 release notes](release-notes-v3.8.9.md)。

## V3.8.8 Hermes 原生系统提示卡片化

V3.8.8 把 Hermes 原生灰色运行提示统一收束到飞书卡片体验里：`Working` 长任务心跳、上下文窗口/压缩提示、自动 session reset、skill 加载和 self-improvement review 会被识别为 `system.notice`。如果当前任务卡片仍可更新，提示会进入“思考与工具”区域；如果没有可用任务卡片，则发送一张紧凑的独立提示卡片。

- **少一些灰色散落消息**：上下文窗口、压缩、session reset、skill loading、自我改进 review 等提示优先卡片化。
- **长任务心跳会更新同一条记录**：`Working — iteration ...` 这类 heartbeat 会复用同一个 `notice_id`，避免 timeline 里刷出多条重复提示。
- **保持 fail-open**：sidecar 不可用、提示无法识别或卡片发送失败时，Hermes 原生文本路径继续可用，不阻断任务。

完整发布说明见 [V3.8.8 release notes](release-notes-v3.8.8.md)。

## V3.8.7 新版 Hermes 首事件兼容补丁

V3.8.7 修复 issue #75：部分新版 Hermes 流式事件可能不再先发送 `message.started`，而是直接从 `answer.delta`、`thinking.delta`、`tool.updated` 或 `message.completed` 开始。旧版 sidecar 因为没有现成 session，会把这些首事件全部计为 `events_ignored`，导致飞书里没有初始卡片。现在这些消息事件也可以创建 session 并立即发送首张 Feishu/Lark 卡片。

- **不再依赖 `message.started`**：首个 answer/thinking/tool/completed 事件都会触发卡片创建。
- **保留既有链路**：已有 `message.started`、interaction、cron completion 和终态诊断逻辑保持兼容。
- **与 V3.8.6 叠加**：Docker/source-stripped Hermes 缺 `VERSION` 的 Gateway anchor 兜底继续有效。

完整发布说明见 [V3.8.7 release notes](release-notes-v3.8.7.md)。

## V3.8.6 Docker / Hermes v0.18.0 兼容补丁

V3.8.6 修复 issue #70 的 Docker 容器安装场景：Hermes v0.18.0 / `v2026.7.1` 上游发布包可能没有顶层 `VERSION` 文件，容器镜像也常常不保留 `.git` 元数据。现在 `doctor --explain`、`install` 和 `setup` 会在缺少版本文件时继续读取 `gateway/run.py` 的真实代码 anchor，只要 anchor 可验证，就按 `gateway_run_013_plus` 安装，不再误报 `Hermes VERSION missing, unknown, or invalid`。

- **Hermes v0.18.0**：`v2026.7.1` / `0.18.0` / `v0.18.0` 已加入兼容矩阵，继续使用 `gateway_run_013_plus`。
- **Docker 无 VERSION 兜底**：诊断会显示 `version_source: gateway anchors`、`version: unknown` 和推断出的 `hook_strategy`。
- **版本文案更宽容**：后续版本会从描述型 `VERSION` 中提取数字版本；如果版本文案完全不可解析，但 `gateway/run.py` anchors 可验证，诊断会显示 `VERSION + gateway anchors` 并继续安装。文件不可读、symlink、必要 anchor 缺失或结构不兼容仍 fail-closed。

完整发布说明见 [V3.8.6 release notes](release-notes-v3.8.6.md)。

## V3.8.5 命令结果反馈卡片补丁

V3.8.5 补齐 V3.8.4 的“始终允许/无需确认”路径：当 Hermes 直接执行 `/new`、`/reset`、`/clear`、`/undo`、`/stop` 或直接 `/model <model>` 后，执行结果也会以 Feishu/Lark interactive card 回复，而不是退回灰色原生文本。`/model` 切换后的反馈继续稳定留在绿色卡片里。当时 `/update` 仍保持 Hermes 后台升级命令；V4.2.0 起仅私聊裸命令改走专用维护确认卡。

- **直通结果卡片化**：patcher 会把当前 `event` 传给 hook runtime，Feishu adapter `send()` 能识别独立 slash command 的返回结果。
- **交互更新更干净**：按钮/下拉点击后只依赖 Feishu callback response 更新原卡片，不再额外调用飞书不支持的 interactive `message.update`。
- **升级兼容**：重新运行 `install` 会把 V3.8.4 的旧 command-card hook block 升级为 V3.8.5 的 `event=event` 形式。

完整发布说明见 [V3.8.5 release notes](release-notes-v3.8.5.md)；上一版 WebSocket 原生命令卡片说明见 [V3.8.4 release notes](release-notes-v3.8.4.md)。

## V3.8.4 Feishu WebSocket 命令卡片热修

V3.8.4 修正 V3.8.3 在本地/private sidecar 场景下只能退回灰色文本的问题：`/new`、`/reset`、`/undo` 这类确认命令现在会直接复用 Hermes Feishu adapter 的 WebSocket card action 通道发送原生 interactive card；`/model` 也会用同一套原生卡片完成选择。正在运行的 Agent 流式卡片仍只承接 approval、clarify、对话选项和思考/工具 timeline，不和独立命令混在一起。

- **WebSocket 原生确认卡片**：插件动态补上 Feishu adapter 的 `send_slash_confirm(...)`，按钮点击由 `_on_card_action_trigger` 进入 `tools.slash_confirm.resolve(...)`。
- **WebSocket 原生模型选择卡片**：当 Hermes 请求 Feishu adapter 的 `send_model_picker(...)` 时，插件会补上 Feishu-only picker，选择模型后回写同一张命令卡片。
- **不重复弹选择卡**：WebSocket 原生卡片可用时会跳过 sidecar 预交互，`/new` 不再同时出现 sidecar 选项卡和原生按钮卡。
- **当时的 `/update` 边界**：V3.8.4 不给 `/update` 增加按钮卡；V4.2.0 起仅飞书私聊裸命令使用有证据绑定的维护确认卡，其他路径不变。
- **安全 fallback**：Feishu 原生卡片不可用、sidecar 不可用、卡片应用失败、超时或完成态更新失败时，继续交给 Hermes 原生文本路径，避免命令卡死。

完整发布说明见 [V3.8.4 release notes](release-notes-v3.8.4.md)；上一版独立命令卡片基础说明见 [V3.8.3 release notes](release-notes-v3.8.3.md)。

## V3.8.2 卡片 timeline 阅读体验补丁

V3.8.2 聚焦飞书卡片折叠区的真实阅读体验：工具调用前的自然语言预分析会先停留在正文区，直到下一段预分析或完成态再归档到“思考与工具”；完成态会剥离已经归档过的中间说明，只把最终答案留在主内容区。

- **pre-tool answer 延迟折叠**：上一段预分析不会一闪而过，只有下一段预分析或终态到来时才移入折叠 timeline。
- **完成态正文更干净**：若最终答案包含已经归档的 preface，terminal card 会自动去重，避免“分析过程 + 最终答案”一起挤在正文。
- **timeline 层级更清楚**：思考条目保持小字号主层级，工具详情使用更小字号和弱化灰度，长命令不再抢主回答注意力。
- **raw thinking 保持隐藏**：底层 `thinking.delta` 仍只作为内部流式状态，不混入正文和折叠区；折叠区只展示用户可读的 pre-tool answer。

完整发布说明见 [V3.8.2 release notes](release-notes-v3.8.2.md)。

## V3.8.1 高频流式与飞书内诊断补丁

V3.8.1 修复 issue #74：在 Hermes Agent 0.17.0+、thinking model、长上下文和 token-by-token 高频 delta 场景下，hook 会先在 Hermes Gateway 进程内合并 `thinking.delta` / `answer.delta`，再发送到 sidecar，降低 stream-reader 线程上的对象构造、锁竞争和 HTTP 调度压力，避免启用插件后触发 `Stream stale for 180s`。

- **Gateway-side delta 合并**：新增 `HERMES_FEISHU_CARD_DELTA_COALESCE_MS`、`HERMES_FEISHU_CARD_DELTA_COALESCE_CHARS`、`HERMES_FEISHU_CARD_DELTA_COALESCE_MAX_PENDING`，默认无需配置。
- **终态前主动 flush**：`message.completed` / `message.failed` 前会先 flush 同一消息的 pending delta，避免最后卡片缺少尾部内容。
- **飞书内只读诊断命令**：支持 `/hfc help`、`/hfc status`、`/hfc doctor`、`/hfc monitor`，结果以飞书卡片回复，不会执行写操作。
- **诊断信息脱敏**：`/messages/{message_id}/summary` 和 `/hfc` 卡片只展示 hash 后的 chat/message/thread 上下文。

完整发布说明见 [V3.8.1 release notes](release-notes-v3.8.1.md)。

## V3.8.0 卡片体验与流式稳定性升级

V3.8.0 聚焦真实飞书阅读体验：最终答案固定在最重要的主内容区，reasoning / tool timeline 收进辅助区域；长表格、代码块、工具 burst 和终态事件堆积时，卡片会先合并并 drain 待更新内容，再写入最终态。

- **主回答更清楚**：最终答案不被长思考和工具列表挤到卡片底部，工具过程进入辅助 timeline。
- **减少重复展示**：启用辅助 timeline 时，底部不再额外渲染一份“工具调用 N 次”摘要。
- **流式终态更稳**：terminal card 渲染前 drain pending updates，避免最后一张卡被旧的中间状态覆盖。
- **诊断更准**：`doctor` 的 Hermes runtime import 检查会在 Hermes 项目根目录执行，避免当前仓库路径导致误判。
- **Docker 同步发布**：V3.8.0 发布时同步了 Docker 安装示例，容器内安装仍使用 `install-docker.sh`。

完整发布说明见 [V3.8.0 release notes](release-notes-v3.8.0.md)。

## V3.6.6 中断去重与安装诊断补丁

V3.6.6 修复 issues #67 和 #68：`message.completed` 会基于 sidecar 返回的 `applied` 结果判断卡片链路是否真正接管，terminal 事件不再等待慢 Feishu PATCH 才响应 Hermes，避免中断或更新堆积后同时出现流式卡片和灰色原生答复；`doctor --explain` / `install` 在 `--hermes-dir` 指错时会读取 `hermes -V` 的 `Project:` 路径，并直接提示正确的 Hermes 目录。

完整发布说明见 [V3.6.6 release notes](release-notes-v3.6.6.md)。

## V3.7.0 Docker 容器适配

V3.7.0 在已有 Hermes 容器中补齐安装与升级路径（issue #70）。`install-docker.sh` 会按容器默认路径执行更新。

完整发布说明见 [V3.7.0 release notes](release-notes-v3.7.0.md)。

## V3.6.5 流式终态稳定性补丁

V3.6.5 修复 issues #64 和 #65：Feishu thread / 话题场景下，`message.started` 现在会使用和 streaming callbacks 一致的 reply anchor 作为 card session `message_id`，避免 `events_applied=0`；DeepSeek 等一次性返回最终答案的模型，即使没有任何 `thinking.delta` / `answer.delta`，也会从 `message.completed` / `agent_result.final_response` 回填最终内容并完成同一张卡片。

完整发布说明见 [V3.6.5 release notes](release-notes-v3.6.5.md)。

## V3.6.4 话题回复与定时投递补丁

V3.6.4 修复 issues #61 和 #62：用户在飞书 thread / 话题里发消息时，初始 streaming card 会使用飞书 reply API 发回同一 thread，并继续用同一张卡片做后续 PATCH 更新；cron job 配置 `deliver: "feishu:oc_xxx"` 时也能从 `deliver` 字段解析 chat id，避免定时任务退回普通文本。

完整发布说明见 [V3.6.4 release notes](release-notes-v3.6.4.md)。

## V3.6.3 Hermes v0.17 兼容与交互补丁

V3.6.3 修复 issues #56-#59：Hermes v0.17.0+ / `v2026.6.19+` 将真实 streaming callback 移到 `_run_agent_inner` 后，patcher 会优先在 `_run_agent_inner` 注入 `tool.updated`、`answer.delta`、`thinking.delta`、clarify 和 approval hook，避免卡片停在“思考中”。

localhost/private sidecar 默认使用 `card.interaction_mode: auto`，sidecar-owned choices 会通过 Feishu/Lark WebSocket 长连接原生 card action 保持按钮交互，不需要公网 HTTP callback。只有显式配置 `card.interaction_mode: text` 时才会显示编号选项并交还 Hermes 原生文本交互。`/new`、`/reset`、`/model` 等独立命令同样复用这条路径，命令执行结果也会保持卡片反馈。

这一版还隔离了非飞书平台事件，安装插件后不会影响 Telegram 原生消息；Windows `HERMES_HOME=C:\Users\...\AppData\Local\hermes\profiles\thinking` 也能正确解析 profile。

完整发布说明见 [V3.6.3 release notes](release-notes-v3.6.3.md)。

## V3.6.2 安装可靠性补丁

V3.6.2 修复 issue #53：`setup` / `install` 不只把插件装进当前用户 Python，还会检测 Hermes Gateway 实际运行的 venv Python（例如 `~/.hermes/hermes-agent/venv/bin/python`），并在打 hook 前把同一版本的 `hermes-feishu-streaming-card` 安装进去。

`doctor --explain` / `doctor --json` 新增 `runtime_import` 检查，会明确告诉你 Hermes runtime 是否能 import `hermes_feishu_card.hook_runtime`。hook import/emit 失败也不再完全静默，仍保持 fail-open，但会在 Hermes stderr 写入 `[hermes-feishu-card] hook failed: ...` 诊断 warning。

完整发布说明见 [V3.6.2 release notes](release-notes-v3.6.2.md)。

## V3.6.1 兼容补丁

V3.6.1 修复 issue #47：Hermes `VERSION` 文件写成 `0.15.1` 这类无 `v` 前缀语义版本时，`doctor --explain` 不再误报 unsupported。`0.15.x` / `v0.15.x` 会继续按新版 Hermes 走 `gateway_run_013_plus`，前提是 `gateway/run.py` 的必要 anchor 仍存在。

完整发布说明见 [V3.6.1 release notes](release-notes-v3.6.1.md)。

## V3.6.0 运维增强

V3.6.0 面向真实线上使用后的排障和维护场景：当 Hermes 升级、hook 状态异常、媒体/文件消息进入会话，或一个 sidecar 服务多个 profile/bot 时，用户可以更快判断“哪里坏了、能不能自动修、该验证哪条路由”。

- **诊断可读可机器解析**：`doctor --explain` 给人工排障摘要，`doctor --json` 输出 config、sidecar、Hermes、streaming、install_state 和 recommendations。
- **安装状态可自救**：新增 `repair --hermes-dir ... --yes` 和 `setup --repair`，只修复可验证的 manifest/backup 状态，遇到用户改动会拒绝覆盖。
- **媒体/文件更安全**：识别 Hermes 结构化 `attachments` / `files` / `media_files` / image/audio/video 对象，卡片保留摘要，同时不抑制 Hermes 原生媒体/文件投递路径。
- **多 Profile 更好排障**：`smoke-feishu-card --profile-id`、`bots test --profile-id`、CLI `status` 和 `/health.routing.profiles` 都能按 profile 展示路由状态。
- **兼容矩阵更明确**：自动化覆盖 Hermes `v2026.4.23`、`v2026.5.7`、`v2026.5.16+`、`v2026.5.29`、`0.13.x`、`0.14.x`、`0.15.x` 和带/不带 `v` 前缀语义版本的 hook strategy。

完整发布说明见 [V3.6.0 release notes](release-notes-v3.6.0.md)，历史路线见 [docs/roadmap-v3.6.0.md](roadmap-v3.6.0.md)。

## V3.6.0 解决了什么

| 场景 | V3.6.0 的变化 |
|------|---------------|
| 用户只知道“卡片没回来”，不知道 hook、sidecar 还是 Hermes anchor 出问题 | `doctor --explain` 给出分区诊断和下一步建议 |
| manifest/backup 丢失导致 restore/install 拒绝，但当前 patch 其实可验证 | `repair` 自动重建缺失状态文件，无法验证时保持拒绝 |
| 图片、文件、音频、视频进入 Hermes locals 后卡片里看不到上下文 | 卡片显示附件摘要，原生媒体/文件发送路径继续保留 |
| 多 profile / 多 bot 下不知道消息走了哪个机器人 | `status` 和 `/health.routing.profiles` 展示 bot 数、群聊绑定、last_route、last_route_error |
| 升级 Hermes 后不确定用新版还是旧版 hook strategy | 测试和文档明确各 Hermes key release 对应的 `gateway_run_013_plus` / `legacy_gateway_run`，并覆盖 `0.15.x` |

## V3.5.x 功能基线

**交互能力**

- 新增飞书按钮交互闭环：`interaction.requested` 渲染按钮，`/card/actions` 记录选择，Hermes hook 轮询 `/interactions/{interaction_id}` 后继续执行。
- 授权/选项按钮采用飞书 JSON 2.0 `button + behaviors.callback`，避免旧式 action 容器在飞书端更新失败。
- approval / clarify hook 透传 Hermes event loop，交互请求和流式 delta 共用同一条 message send lock，减少事件乱序。

**流式稳定性**

- 修复 issue #41：多条回复和新版 Hermes streaming flow 继续走卡片更新，最终回答不再从第二条开始退回原生 text。
- 修复 issue #39：`message.completed.answer` 为空时不再清空已通过 `answer.delta` 展示的内容，避免 DeepSeek V4 Pro 工具调用后卡片最终无内容。
- 修复 issue #31：同一张飞书卡片 PATCH 串行化，避免旧快照后到覆盖新内容。
- 修复 issue #25：Hermes v2026.5.7 的 `event_message_id` 作为显式 `message_id` 使用，保证 `message.started` 和 `message.completed` 落在同一张 fallback 卡片。
- 同一消息的 HTTP 事件发送按 message id 加锁；多线程 Hermes callback 产生的 sequence 不会互相踩踏。
- `answer.delta` / `thinking.delta` 保留原始边界空格，避免中文、英文、代码片段被拼坏。
- `thinking.delta(mode=append_block)` 以完整思考片段追加，修复思考过程句子漏字、截断和粘连。
- sidecar 事件快速 ACK，卡片 PATCH 合并更新，刷新间隔降到 `0.2s`，终态事件在后台优先补齐最终卡片。
- queued follow-up 完成后抑制原生 resend，避免“卡片已完成但下面又冒出一大段灰色原生消息”。

**长内容与渲染**

- 长 Markdown 表格超过 `MAIN_CONTENT_CHUNK_CHARS` 后重复表头分块，仍保持合法表格。
- fenced code block 超长后拆成多个完整 fenced block，避免飞书显示半截代码围栏。
- 保留 V3.3.0 的飞书 5 表格限制保护，超限时自动截断并提示。

**兼容与安装**

- Hermes 0.13.0+/0.14.0/0.15.x/0.17.x/0.18.x、`v2026.5.16+` / `v2026.6.19+` / `v2026.7.1+` 使用 `gateway_run_013_plus`。
- 旧版本 Hermes（`v2026.4.23` 到 `v2026.4.x` / `0.12.x`）继续使用 `legacy_gateway_run`。
- `doctor` 输出 `version_source`、`version`、`hook_strategy`、`compatibility`、anchor/anchors 和 `reason`，便于安装前确认。
- 升级插件后必须重新安装 hook：运行 `install --hermes-dir ... --yes`，让 Hermes 使用匹配当前版本的 hook。
- 处理 PR #42：cron 卡片路由优先使用 `job['deliver']` 和 scheduler 解析出的 Feishu target。
- 多 profile / multi bot 体验补齐：issue #23、per-bot/profile title、cron final cards、attachment summaries + native media delivery、reply card context。
- V3.6.0 进一步补齐 profile 定向 smoke、routing profile diagnostics、structured attachment summaries 和 safe repair。

**配置与运行安全**

- 默认 `server.host: 127.0.0.1` 属于本机进程互信；不要把 sidecar 未鉴权暴露到网络。
- 非 loopback 必须显式设置 `server.allow_non_loopback: true`，并强制使用私有 state directory 的 HMAC 事件鉴权；事件鉴权不提供加密，公网仍需 TLS/mTLS 或受控反向代理。
- Windows non-loopback 在无法验证 state directory 的 ACL 私有性时拒绝启动；Windows loopback 继续使用本机进程互信，但不宣称 ACL 私有性已验证。
- `--config` 指向的配置文件同目录存在 `.env` 时，会自动读取 `FEISHU_APP_ID`、`FEISHU_APP_SECRET`、`HERMES_FEISHU_CARD_HOST`、`HERMES_FEISHU_CARD_PORT`；`setup` / `start --env-file ...` 选中的 env file 也会进入同一配置加载链。
- 优先级固定为 YAML < 配置同目录 `.env` < 显式选中的 env file < 真实进程环境变量；不会隐式读取全局 `~/.hermes/.env`。
- 多 Profile 模式下继续要求每个 profile 显式配置 Feishu 凭据，顶层环境变量不会覆盖 profile 凭据。
- 无凭据时 sidecar 使用 no-op client，不会向真实飞书发卡；`/health` 显示 `status: degraded`、`noop_mode: true`、`delivery.mode: noop`，发送返回 `not_sent` 并计入 `feishu_noop_attempts` / failure，不再伪造成功 message id。

## 一行安装

macOS / Linux：

```bash
curl -fsSL https://raw.githubusercontent.com/baileyh8/hermes-feishu-streaming-card/main/install.sh | bash
```

Windows PowerShell：

```powershell
irm https://raw.githubusercontent.com/baileyh8/hermes-feishu-streaming-card/main/install.ps1 | iex
```

安装脚本会自动安装/升级插件、读取或提示填写飞书凭据、写入 `~/.hermes/.env`，并调用整合安装器：

```bash
python3 -m hermes_feishu_card.cli setup --hermes-dir ~/.hermes/hermes-agent --config ~/.hermes/config.yaml --yes
```

本地脚本、Docker 脚本和 PowerShell 安装器支持同一组显式参数：`--config`、`--env-file`、`--version`、`--profile-id`、`--event-url`、`--no-repair`；PowerShell 使用对应的 `-Config`、`-EnvFile`、`-Version`、`-ProfileId`、`-EventUrl`、`-NoRepair`。旧的一行安装命令无需修改。参数解析优先级固定为：显式参数 > 进程环境变量 > 选中的 `.env` > 脚本默认值。

```bash
bash install.sh \
  --config ~/.hermes/config.yaml \
  --env-file ~/.hermes/.env \
  --version latest \
  --profile-id child \
  --event-url http://127.0.0.1:8765/events \
  --no-repair
```

`setup` 只会原子更新 selected `.env` 中的 `HERMES_FEISHU_CARD_PROFILE_ID` 和 `HERMES_FEISHU_CARD_EVENT_URL`，其他注释、顺序和未知 key 保持不变。event URL 必须是无凭据、query 和 fragment 的 HTTP(S) `/events` endpoint；host 可使用 loopback、`host.docker.internal` 或单标签 Docker Compose service 名称。

安装完成后可以检查 sidecar 状态：

```bash
python3 -m hermes_feishu_card.cli status --config ~/.hermes/config.yaml
```

常用环境变量：

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `HFC_VERSION` | `latest` | 指定安装版本，例如 `v3.8.18`、`v3.6.6` 或 `main` |
| `HERMES_DIR` | `~/.hermes/hermes-agent` | Hermes Agent Gateway 目录 |
| `HFC_PYTHON` | 优先自动检测 Hermes venv | 显式覆盖 `install.sh` 使用的 Python |
| `HFC_CONFIG` | `~/.hermes/config.yaml` | sidecar 配置路径 |
| `HFC_ENV_FILE` | `HFC_CONFIG` 同目录 `.env` | 飞书凭据保存位置 |
| `HFC_SKIP_START` | `0` | 设为 `1` 时只安装 hook，不启动 sidecar |
| `HFC_NO_PROMPT` | `0` | 设为 `1` 时禁止交互式输入，适合自动化安装 |

高频流式调优变量默认无需配置，只有在超高频 thinking/burst 场景下才需要调整：

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `HERMES_FEISHU_CARD_DELTA_COALESCE_MS` | `250` | Gateway runtime 内合并 delta 的最大等待时间；设为 `0` 可关闭 |
| `HERMES_FEISHU_CARD_DELTA_COALESCE_CHARS` | `600` | pending delta 累积到该字符数后立即 flush |
| `HERMES_FEISHU_CARD_DELTA_COALESCE_MAX_PENDING` | `128` | 同时保留的 pending delta session 上限 |

## Docker 容器内安装 / 更新

以下示例固定 `v6.2.1`，等 tag 发布后再执行。默认 `latest` 解析已发布稳定版。 [发行说明](release-notes-v6.0.1.md)

如果 Hermes 运行在已有 Docker 容器里，优先使用 `install-docker.sh`。它默认读取：

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `HERMES_DIR` | `/opt/hermes` | 容器内 Hermes Agent Gateway 目录 |
| `HFC_CONFIG` | `/opt/data/config.yaml` | sidecar 配置路径 |
| `HFC_ENV_FILE` | `/opt/data/.env` | 飞书凭据文件 |
| `HFC_VERSION` | `latest`（脚本）/ `v6.2.1`（Compose 示例） | 指定安装 tag 或分支 |
| `HFC_PYTHON` | 自动检测 Hermes venv | 显式指定容器内 Python |

示例：

```bash
export FEISHU_APP_ID=cli_xxx
export FEISHU_APP_SECRET=xxx
export HFC_VERSION=v6.2.1
bash install-docker.sh --profile-id child --event-url http://hfc-sidecar:8765/events
```

`docker-compose.example.yml` 只是适配示例，不是官方镜像。它展示 `/opt/hermes`、`/opt/data` 挂载和非交互安装方式。

也可以从 Release 下载 `hermes-feishu-card-<version>-macos.tar.gz`、`hermes-feishu-card-<version>-linux.tar.gz` 或 `hermes-feishu-card-<version>-windows.zip`，解压后运行包内的 `install.sh` / `install.ps1`。完整安装包说明见 [README-install.md](../README-install.md)。

## 手动安装

```bash
git clone https://github.com/baileyh8/hermes-feishu-streaming-card.git
cd hermes-feishu-streaming-card
pip install -e ".[test]"

export FEISHU_APP_ID=cli_xxx
export FEISHU_APP_SECRET=xxx

python3 -m hermes_feishu_card.cli setup --hermes-dir ~/.hermes/hermes-agent --yes
```

`setup` 是整合安装器：自动生成配置、检查 Hermes 版本和代码 anchor、把插件安装到 Hermes Gateway 实际运行的 venv Python、安装 hook、启动 sidecar 并做健康检查。Linux 上若 systemd user manager 可用，sidecar 会进入独立、可自动重启的 transient user service，不再与 `hermes-gateway` 共用 cgroup；macOS、Windows 和无可用 user manager 的环境继续使用 detached-process fallback。它支持 `v2026.4.23` 起的旧版 Hermes，也支持 Hermes 0.13.0+/0.14.0/0.15.x/0.17.x/0.18.x 与 `v2026.5.16+` / `v2026.6.19+` / `v2026.7.1+` 新版 anchor；Hermes `VERSION` 可带或不带 `v` 前缀，也可从 `Hermes Agent v0.18.2 (...)` 这类描述型版本中提取数字版本。V3.8.6 起，Docker/source-stripped 环境缺少 `VERSION` 和 `.git` 时也可用 `gateway/run.py` anchor 兜底识别；当前版本在 `VERSION` 可读但不可解析时，也会在 anchors 可验证后继续安装。

多 profile 安装后可用 `doctor` 只读检查完整脱敏 route chain；`status` 仅摘要运行时路由和 profile 事件，`/health` 仅报告实际 routing health 字段。`doctor` 输出不包含 App Secret、token 或 URL credentials：

```bash
python3 -m hermes_feishu_card.cli doctor \
  --config ~/.hermes/config.yaml \
  --hermes-dir ~/.hermes/hermes-agent \
  --profile-id child \
  --explain
```

如果你使用 Hermes 默认目录，也可以把凭据放在 `~/.hermes/.env`：

```bash
FEISHU_APP_ID=cli_xxx
FEISHU_APP_SECRET=xxx
FEISHU_CONNECTION_MODE=websocket
FEISHU_HOME_CHANNEL=oc_xxx
```

之后使用：

```bash
python3 -m hermes_feishu_card.cli start --config ~/.hermes/config.yaml
```

V3.6.2 会继续自动读取 `~/.hermes/config.yaml` 同目录的 `~/.hermes/.env`。更宽泛的 `.env` 搜索路径会作为独立小项评估，不和 venv 安装修复混在同一版里。

## 升级

升级到 v6.0.1 前，等当前任务结束、分段回复发送完毕，再按现有服务管理方式停止进程。保留原配置、凭据和 HOME。macOS/Linux 的 PM 安装可用安装器打印的 `status` 命令核对安装状态，换目录也可执行。 [兼容模式升级指南](upgrade-v4-to-v5.md) · [PM 安装与恢复](wiki/pm-recovery.md)

从 V3.2.x/V3.3.0/V3.4.x/V3.5.x/V3.6.x/V3.7.x/V3.8.0-V3.8.17 升级到 V3.8.18 向后兼容，**单 Profile 配置无需任何修改**。如果 Hermes 使用自己的 venv，升级后请重新跑 `setup` 或 `install`，让插件同时进入 Hermes runtime Python 并刷新 hook。V3.8.18 保留 V3.8.10 的群聊诊断、V3.8.11 的 `/hfc` 命令接管修复、V3.8.12 的附件摘要重复 reply 抑制、V3.8.13 的 Hermes 升级兼容、V3.8.14 的 WebSocket interaction 按钮闭环、V3.8.15 的输入附件重复 reply 抑制、V3.8.16 的话题群复用 `message_id` 新卡修复、V3.8.17 的 cron 路由意图修复，并修复 cron 卡片无法回到飞书话题原线程的问题；建议升级后执行一次 `doctor --explain`，并在普通会话、话题和目标群聊里各发送一次普通问题、`/hfc status`、`/new`、`/model`，在同一话题里连续发送两条消息，并用一个从话题线程创建的 cron 任务验证卡片回到原线程。

```bash
# 1. 停止 sidecar
python3 -m hermes_feishu_card.cli stop --config ~/.hermes_feishu_card/config.yaml

# 2. 更新代码
cd /path/to/hermes-feishu-streaming-card
git checkout v3.8.18
pip install -e ".[test]" --upgrade

# 3. 诊断 Hermes hook strategy 与 anchors
python3 -m hermes_feishu_card.cli doctor \
  --config ~/.hermes_feishu_card/config.yaml \
  --hermes-dir ~/.hermes/hermes-agent

# 4. 重新安装 hook
python3 -m hermes_feishu_card.cli install --hermes-dir ~/.hermes/hermes-agent --yes

# 5. 启动 sidecar
python3 -m hermes_feishu_card.cli start --config ~/.hermes_feishu_card/config.yaml
```

`doctor` 会优先从 `VERSION` 或 Git tag `v2026.4.23+` 判断 Hermes 支持状态。Hermes 0.13.0+/0.14.0/0.15.x/0.17.x/0.18.x 与 `v2026.5.16+` / `v2026.6.19+` / `v2026.7.1+` 应命中 `gateway_run_013_plus`；旧版本 Hermes 应命中 `legacy_gateway_run`。如果 Docker 镜像缺少 `VERSION` 和 `.git` 元数据，V3.8.6 会用 `gateway/run.py` anchor 兜底，输出 `version_source: gateway anchors`；如果 `VERSION` 或 Git tag 存在但格式不可解析，当前版本会在 anchors 可验证时输出 `VERSION + gateway anchors` 或 `git tag + gateway anchors`。若 `doctor --explain` 提示可自动修复，先执行 `repair --hermes-dir ... --yes` 再重新安装 hook。

## 核心功能

- **飞书流式卡片**：`message.started`、`thinking.delta`、`answer.delta`、`tool.updated`、`message.completed`、`message.failed` 汇聚到同一张卡片。
- **授权/选项交互**：Hermes approval、clarify choices 和独立 slash 命令优先显示为飞书按钮卡片；不可用时显示编号/文本 fallback，并交还 Hermes 原生文本选择流程。
- **多 bot 与群聊绑定**：`bots.items` 注册多个飞书机器人，`bindings.chats` 按 `chat_id` 路由，`group_rules` 用于群聊安全诊断；真实 @机器人触发和白名单准入仍由 Hermes Gateway 控制。
- **多 Profile 进程内隔离**：一个 sidecar 服务多个 Hermes profile，使用 `profile_id:message_id` 隔离 session。
- **Profile / Bot 卡片标题**：全局、profile、bot 均可设置标题，bot 级优先。
- **Cron 最终卡片与回复上下文**：cron 任务可发送最终卡片，reply card context 保留必要上下文。
- **附件摘要与原生媒体投递**：卡片内展示 attachment summaries，hook 不抑制 Hermes 原生媒体/文件投递路径。
- **DeepSeek 思维链兼容**：过滤 `<think>`/`</think>` 与 `<thinking>`/`</thinking>` 标签。
- **工具调用跟踪**：累计工具调用次数和每个工具的当前状态。
- **运行统计 footer**：显示耗时、模型、token、上下文占比；非终态卡片显示旋转生成中状态。
- **故障隔离**：sidecar 不可用时 hook fail-open，Hermes 原生文本继续运行。
- **安全安装/恢复**：安装器 fail-closed，`restore`/`uninstall` 检测文件改动后拒绝覆盖。

## 配置

复制 `config.yaml.example` 到本地使用，不要提交真实凭据。

**单 Profile 最小配置**

```yaml
server:
  host: 127.0.0.1
  port: 8765
feishu:
  app_id: ""
  app_secret: ""
card:
  title: Hermes Agent
  width_mode: default  # default | compact | fill
  footer_fields: [duration, model, input_tokens, output_tokens, context]
```

**单 Profile + 多 Bot / 群聊**

```yaml
server:
  host: 127.0.0.1
  port: 8765
feishu:
  app_id: ""
  app_secret: ""          # fallback
bots:
  default: default
  items:
    sales:
      app_id: "cli_sales_xxx"
      app_secret: "xxx"
    support:
      app_id: "cli_support_yyy"
      app_secret: "yyy"
bindings:
  fallback_bot: default
  chats:
    oc_example_sales: sales
  group_rules:
    enabled: false
    require_mention: true
    allowed_chats: []
    allowed_users: []
card:
  title: Hermes Agent
  footer_fields: [duration, model, input_tokens, output_tokens, context]
```

**多 Profile**

单进程 multiplex、仅包含 `ai-secretary` 等命名 profile 的配置，以及多个独立进程共享端口的方法，见[共享 sidecar 路由](wiki/shared-profile-routing.md)。

```yaml
server:
  host: 127.0.0.1
  port: 8765
profiles:
  engineering:
    feishu:
      app_id: "cli_eng_xxx"
      app_secret: "xxx"
    bots:
      default: default
      items:
        default:
          app_id: "cli_eng_xxx"
          app_secret: "xxx"
    bindings:
      fallback_bot: default
      chats: {}
  sales:
    feishu:
      app_id: "cli_sales_xxx"
      app_secret: "xxx"
    bots:
      default: default
      items:
        default:
          app_id: "cli_sales_xxx"
          app_secret: "xxx"
    bindings:
      fallback_bot: default
      chats: {}
card:
  title: Hermes Agent
  footer_fields: [duration, model, input_tokens, output_tokens, context]
```

多 Profile 模式下，`FEISHU_APP_ID` / `FEISHU_APP_SECRET` 不会覆盖 profile 内的 `feishu` 配置。`footer_fields` 支持 `duration`、`model`、`input_tokens`、`output_tokens`、`context`、`subscription_usage`、`output_rate`。其中 `subscription_usage` 默认关闭；显式加入后，仅在本轮 GPT 模型明确归属 `openai-codex` 时，通过 Hermes runtime 的 `fetch_account_usage("openai-codex")` 显示 `5h 26% · weekly 89%` 风格的剩余额度。归属来自本轮 `provider` 或 `openai-codex/gpt-…` 模型标识；只知道裸 GPT 名称不足以区分订阅与 API key。非 GPT、其他 provider、未知模型/归属都不查询、不显示这份额度，切换模型不会沿用上一轮额度。旧 Hermes 未报告归属、未登录、网络错误或超时会静默跳过。

`output_rate` 同样默认关闭，仅显示在完成卡片页脚。它用本轮各次模型调用的实际 `output_tokens` 之和除以对应观测窗口之和：流式调用取首个 chunk/event 到响应结束，显示 `~42 tok/s (流式)`；首事件可能是 role、reasoning 或 lifecycle 帧，因此不是纯答案解码速度。没有首 chunk 时间时使用整次请求耗时，显示 `~42 tok/s (含TTFT)`，该耗时还可能包含重试等待。调用间的工具执行与等待不计入，同一 `api_request_id` 只记一次。任一调用缺少 usage 或有效时间、模型/provider 切换、MoA 聚合调用（usage 不含各 advisor）、输出少于 20 tokens 或总窗口不足 0.3 秒时隐藏，不用文本长度估算。数据来自 Hermes `post_api_request` 的 `usage`、`started_at`、`ended_at`、`first_chunk_at`、`api_duration`。运行中的实时速率未实现；详见[观测口径](wiki/observed-timing.md)。

### 卡片宽度

`card.width_mode` 使用飞书原生 [Card JSON 2.0 宽度模式](https://open.feishu.cn/document/feishu-cards/card-json-v2-structure)：

- `default`（默认）：保持现有布局，不在发送的 JSON 中写入 `config.width_mode`；不会自动启用 `fill`。
- `compact`：输出 `config.width_mode: compact`，请求紧凑宽度。
- `fill`：输出 `config.width_mode: fill`，请求自适应聊天窗口宽度。

优先级为全局 `card.width_mode` < `profiles.<id>.card.width_mode` < 所选 bot 的 `card.width_mode`。单 profile 的 bot 位于 `bots.items.<id>`，多 profile 的 bot 位于 `profiles.<id>.bots.items.<id>`。省略字段时继承上一级；显式 `default` 可重置继承的 `compact` / `fill`。值会去除首尾空白并转为小写；空串、`null` 或其他值会报配置错误。

以下是合并到现有配置的宽度片段（保留已有凭据、bot 与路由配置）：

```yaml
card:
  width_mode: default
profiles:
  engineering:
    card:
      width_mode: fill
    bots:
      items:
        default:
          card:
            width_mode: compact  # 优先于 profile；改为 default 可重置为默认布局
```

该设置适用于 HFC 的 JSON 2.0 发卡路径，包括回复流式/终态、超长内容交接与修复卡片。JSON 1.0 审批/旧版卡片不支持此字段，仍使用原有 `wide_screen_mode`，不会被转换成 JSON 2.0。宽度模式不是固定像素尺寸控制；不能设置固定像素高度，也不能绕过 Feishu/Lark 客户端的窗口、设备和布局限制，最终显示由客户端决定。

### 正文表格

`card.native_tables`（默认 `false`）把正文里的 Markdown 表格渲染成飞书卡片**原生 `table` 组件**：

```yaml
card:
  native_tables: true
```

飞书富文本（Markdown）组件的表格语法**不支持设置列宽**，列宽只能由客户端按内容自动分配，长值列容易被挤成中文硬折。原生 `table` 组件支持 `row_height: auto`（行高随内容撑开，而不是把单元格末尾省略）与逐列 `width`。开启后 HFC 会：

- 按内容计算列宽百分比，合计 100%；2–6 列采用 15%~70% 范围，单列占满宽度，更多列相应降低最小宽度；
- 固定 `row_height: auto`、`row_max_height: 999px`、灰色表头；
- `page_size` 取 `min(数据行数, 10)`（飞书只接受 1~10）；
- 表格按原顺序与前后正文交错，`element_id` 形如 `main_content_t0`。

边界与回退：

- 只转换能被原生组件表示的表格：没有数据行、列数超过 50、任一规范化表头或单元格超过 1,200 字符时，整表保留完整 Markdown，其余合格表格仍可转换。1,200 字符是 HFC 的展示策略，不代表平台 API 上限。
- 开启后整卡若超出飞书安全预算（5 张表 / 200 个元素 / 28,000 UTF-8 字节），会先按 `false` 重新渲染一次 Markdown 版本，再退回超长内容交接，不会为了表格丢掉答案。
- 单张卡片最多 5 个表格组件的限制不变（第 6 张起仍由 `table_overflow_mode` 处理）。
- `row_height: auto` 需要飞书客户端 V7.33+，`data_type: markdown` 需要 V7.14+；更旧的客户端会退化为固定行高并省略单元格末尾。
- 默认 `false` 保持 Markdown 布局；无法拆分的表格现保留完整原文，不再仅显示折叠提示；支持 profile / bot 覆盖，改完需要重启 sidecar。

### 卡片字号

`card.text_sizes` 可配置 `body`、`reasoning`、`tool`、`notice`、`footer`。base、profile、bot 按角色合并，bot 优先级最高：

```yaml
card:
  text_sizes:
    body: large
    reasoning: small
    footer:
      default: x-small
      pc: x-small
      mobile: notation
```

映射字段只允许 `default`、`pc`、`mobile`。字号只允许 `heading-0`、`heading-1`、`heading-2`、`heading-3`、`heading-4`、`heading`、`normal`、`notation`、`xxxx-large`、`xxx-large`、`xx-large`、`x-large`、`large`、`medium`、`small`、`x-small`；`normal_v2` 是平台示例里的自定义 alias，不接受。未配置字号时保持原有字号 JSON；宽度模式见上节，最终布局仍由 Feishu/Lark 客户端控制。

## 飞书应用配置

```bash
export FEISHU_APP_ID=cli_xxx
export FEISHU_APP_SECRET=xxx

# 真实飞书 smoke 测试
python3 -m hermes_feishu_card.cli smoke-feishu-card \
  --config config.yaml.example \
  --chat-id oc_xxx
```

如果凭据未配置，sidecar 会使用 no-op client；进程仍可被 `start/status/stop` 管理，但 health 为 degraded，任何发卡事件都会明确返回 `not_sent`。真实联调前请检查：

```bash
python3 -m hermes_feishu_card.cli status --config ~/.hermes/config.yaml
```

确认 health 不是 degraded、`/health.routing.bot_count` 大于 0，且 `last_route_error` 为空。

## Hermes Gateway 流式配置

确保 Hermes `config.yaml` 中启用流式编辑：

```yaml
streaming:
  enabled: true
  transport: edit
```

不要设置 `display.platforms.feishu.streaming: false`。也不要把 `display.show_reasoning` 当成本插件的必需开关；它可能在最终回复中追加 reasoning 代码块，反而干扰卡片流式体验。若模型只返回最终答案、没有 thinking 增量，卡片会直接显示最终答案。

## CLI 命令

| 命令 | 说明 |
|------|------|
| `setup --hermes-dir ... --yes` | 一键安装：配置、检测、hook、sidecar、健康检查；Linux 能力就绪时默认开机常驻，否则警告后 transient 启动；可加 `--transient` 显式关闭常驻，确认 Hermes 替换了源码时可加 `--accept-hermes-upgrade` |
| `doctor --config ... --hermes-dir ...` | 诊断 Hermes 版本、runtime import、`hook_strategy`、`compatibility`、anchors 和原因；支持 `--explain` / `--json` |
| `install --hermes-dir ... --yes` | 安装插件到 Hermes runtime venv，并安装 hook；确认 Hermes 替换了源码时可加 `--accept-hermes-upgrade` 一步恢复并重装 |
| `repair --hermes-dir ... --yes` | 修复可验证的 hook manifest/backup 状态，不覆盖用户改动；真实升级源码变更需显式加 `--accept-hermes-upgrade` |
| `setup --repair ... --yes` / `--no-repair` | 自动修复已知安全状态，或显式关闭自动 repair |
| `restore --hermes-dir ... --yes` | 恢复原始 Hermes 文件 |
| `uninstall --hermes-dir ... --yes` | 卸载并恢复 |
| `start --config ...` | 启动 sidecar；已配置 `HERMES_DIR` 时先检查升级是否覆盖 hook，异常则拒绝静默启动 |
| `stop --config ...` | 停止 sidecar；校验 PID/token，并通过记录的 systemd unit 或进程身份安全停止 |
| `status --config ...` | 查看 sidecar、routing、profile diagnostics、metrics 与 Hermes hook 安装状态 |
| `smoke-feishu-card --profile-id ... --chat-id ...` | 按指定 profile 发送真实飞书 smoke 卡片 |
| `bots list|show|add|remove --config ...` | 管理飞书 Bot 注册 |
| `bots test --profile-id ... --chat-id ...` | 按指定 profile/bot 做真实飞书 bot smoke |
| `bots bind-chat|unbind-chat --config ...` | 管理 `bindings.chats` 群聊绑定 |

## 架构

```text
Hermes Gateway
  └─ minimal hook in gateway/run.py
       └─ hermes_feishu_card.hook_runtime
            └─ HTTP POST /events ——→  sidecar server
                                      ├─ CardSession 状态机
                                      ├─ render_card() 卡片渲染
                                      ├─ Feishu CardKit HTTP client 已实现
                                      ├─ tenant token / send / update
                                      ├─ 节流、合并、重试、锁、诊断
                                      └─ /health 指标
```

Hermes hook 将事件 fail-open 转发给 sidecar。sidecar 持有完整会话状态和飞书边界，可独立测试、重启、诊断。历史实现集中归档在 `legacy/`（`installer_v2.py`、`gateway_run_patch.py`、`patch_feishu.py` 等），不是 active runtime；当前主线以 `hermes_feishu_card/` 为准。迁移说明见 [docs/migration.md](migration.md)。

## 常见问题

- **卡片没有思考/不流式**：检查 `streaming.enabled: true` 与 `streaming.transport: edit`，确认模型确实输出 `thinking.delta`。
- **真实飞书没有卡片**：检查凭据是否进入 sidecar；没有凭据时是 no-op client。V3.6.2 会读取 config 同目录 `.env`，真实环境变量仍优先。
- **hook 已安装但 Hermes 卡片完全不工作**：跑 `doctor --explain`，查看 `Runtime import` 是否为 `ok`。如果 Hermes venv 不能 import `hook_runtime`，重新执行 `setup` 或 `install --hermes-dir ... --yes`。
- **Gateway 在运行但飞书完全不回应**：跑 `doctor --explain`，查看 `Feishu SDK`。若出现 `feishu_sdk_incompatible`，重新执行 `setup` 或 `install --hermes-dir ... --yes`，让安装器补齐兼容 SDK，再重启 Hermes Gateway。
- **卡片停在“思考中”**：看 `/health.diagnostics.last_terminal_event` 和 `feishu_update_failures`，确认终态事件是否到达、飞书 PATCH 是否成功。
- **重启后看见新答复与旧占位卡**：飞书已接受占位卡、但检查点未写入时，正文可以另开一张卡。原占位卡可能仍可见。旧版如果已发建卡请求但丢失回执，且缺少检查点，升级后重投仍可能重复建卡或重复已发出的续卡。 [卡片恢复与重试](wiki/card-restart-recovery.md)
- **静默系统通知后仍看到类似文字**：`card.suppressed_notice_kinds` 只作用于已验证来源的系统通知。普通回复和编辑即使逐字引用通知模板，也照常发送。 [通知来源与抑制规则](wiki/notice-ownership.md)
- **出现灰色原生文本**。选用原生投递、全文超出卡片容量，或卡片写入无法确认时，Hermes 仍可用原生文本发送完整答案。出现重复正文时，检查终局是否已有飞书送达确认。 [卡片恢复与重试](wiki/card-restart-recovery.md)
- **思考过程漏字/截断**：V3.5.x 已用 ordered send、append_block、PATCH 合并与终态优先修复；若仍出现，先检查 `/health.metrics.feishu_update_failures`。
- **长表格/代码显示成 raw markdown**：V3.5.x 会结构化拆分；如果仍异常，减少单个表格列宽或代码块长度。
- **重复卡片**：检查 `/health` metrics（`events_received`、`events_applied`、`feishu_send_successes`）。多 Profile 下 session key 为 `profile_id:message_id`。
- **多 Profile 路由不确定**：跑 `status --config ...`，查看 `routing.last_route`、`profile.<id>.events`、`profile.<id>.last_profile_source`，再用 `smoke-feishu-card --profile-id ...` 或 `bots test --profile-id ...` 定向验证。
- **Hermes 0.13.0+/0.14.0/0.15.x/0.17.x/0.18.x 升级后无卡片**：先跑 `doctor --config ... --hermes-dir ...`，确认 `hook_strategy` 为 `gateway_run_013_plus`。如果安装器报告当前无补丁源码与旧 backup 不同，并且你已确认这是有意的 Hermes 升级，执行 `install --hermes-dir ... --accept-hermes-upgrade --yes`；否则不要绕过默认拒绝。
- **恢复失败**：`restore`/`uninstall` 检测到文件改动会拒绝覆盖，先跑 `doctor --explain` 看 manifest/backup/run.py 状态；若提示可自动修复，执行 `repair --hermes-dir ... --yes`。只有确认 Hermes 升级替换了源码时才使用 `repair --hermes-dir ... --accept-hermes-upgrade --yes`；其他差异先备份再人工确认。
- **只想验证本地 sidecar**：可以用 no-op client 跑测试；真实飞书 smoke 需要真实 App ID/Secret 和 chat id。

## 版本历史

| 版本 | 日期 | 主要变更 |
|------|------|---------|
| [v4.4.0](release-notes-v4.4.0.md) | 2026-08-31 | 新版 Hermes 动态能力中心、分类/详情/安全快捷命令、原生 KPI 卡片、真实 backlog depth 与极端 Markdown 安全折叠 |
| [v4.3.8](release-notes-v4.3.8.md) | 2026-08-29 | Issue #244：setup 默认常驻与显式 transient fallback；Issue #245：修复 batch clarify sequence 竞态；PR #242：远程 Feishu/Lark HTTP 支持 proxy 环境 |
| [v4.3.7](release-notes-v4.3.7.md) | 2026-08-26 | Issue #240 / PR #241：installer exact matcher 兼容 Hermes session-scoped media/local delivery filters，并对其他关键字调用保持 fail-closed |
| [v4.3.6](release-notes-v4.3.6.md) | 2026-08-25 | Issue #237：无 reply anchor 的话题 create 改用 `chat_id`，避免 `receive_id_type=thread_id` 被飞书以 `99992402` 拒绝；PR #228：approval/clarify 交互卡与 completion notification 支持可配置地 `@` 发起人 |
| [v4.3.5](release-notes-v4.3.5.md) | 2026-08-24 | 修复 HFC `edit_message` wrapper 向 Hermes v2026.8.3 Feishu adapter 转发不受支持的内部 `metadata` 所触发的 `TypeError`，并保留支持该参数的 adapter 与其他未知关键字的原有语义 |
| [v4.3.4](release-notes-v4.3.4.md) | 2026-08-24 | runtime interaction listener 避免 reverse-DNS 启动阻塞并允许未显式 close 时进程退出；V3 Hybrid `doctor --json` 改用 V3 inspector，消除 Legacy manifest/hash/path 误报 |
| [v4.3.3](release-notes-v4.3.3.md) | 2026-08-24 | 首回复建 thread 固定 reply anchor 与 `reply_in_thread` placement；completion notification 保持 thread，缺 anchor 的显式 thread text reply fail-closed |
| [v4.3.2](release-notes-v4.3.2.md) | 2026-08-23 | Issue #227：稳定分离 schema 2.0 streaming owner 与 legacy interaction callback card，修复 `230099/200800` 与 `200673` |
| [v4.3.1](release-notes-v4.3.1.md) | 2026-08-20 | 修复 Hermes 0.20 / 飞书 WebSocket 点击后的 profile/callback/流式恢复与 text fallback 首次回复，并修复 v4.3.0 persistent enable 对账 |
| [v4.3.0](release-notes-v4.3.0.md) | 2026-08-19 | Hermes v2026.8.3 Hybrid 能力探测与 V3 installer、单 owner runtime interaction、fixed-tag restore、systemd linger 常驻及 Issues #210–#223 本地候选修复 |
| [v4.2.12](release-notes-v4.2.12.md) | 2026-08-11 | 审批卡能力收敛与服务端选项校验；零工具卡保持稳定 reasoning timeline |
| [v4.2.11](release-notes-v4.2.11.md) | 2026-08-10 | Issue #202 旧交互卡冻结为“已转入交互卡片”历史快照，保留内容与工具记录，并维持 PATCH fail-open |
| [v4.2.10](release-notes-v4.2.10.md) | 2026-08-10 | 非回环 sidecar HMAC、交互绝对过期/晚到回调拒绝，以及跨平台 CI、CodeQL、Dependabot 与 Action SHA 固定 |
| [v4.2.9](release-notes-v4.2.9.md) | 2026-08-09 | Issue #197 回答引用摘要、PR #196 非阻塞 slash-confirm、PR #199 多选/自定义回答表单与严格 token/chat 鉴权 |
| [v4.2.8](release-notes-v4.2.8.md) | 2026-08-05 | 三平台安装器持久化进程环境中的飞书凭据，POSIX `.env` 权限为 `0600`，日志不输出凭据值 |
| [v4.2.7](release-notes-v4.2.7.md) | 2026-08-05 | Issue #193、PR #180/#181：Windows 探针超时、manifest 路径、parent `HERMES_HOME`、detached runner PID 与 PowerShell 失败传播 |
| [v4.2.6](release-notes-v4.2.6.md) | 2026-08-04 | Issue #187–#190、Hermes 0.20 exact Base、重复选项卡、终态短后记保留，以及飞书裸 `/update` venv/fetch/version 修复 |
| [v4.2.5](release-notes-v4.2.5.md) | 2026-08-02 | 审查安全热修：canonical turn 隔离、maintenance 恢复、可执行 doctor 建议、固定 stable-tag 安装与 exact tested tag 发布门禁 |
| [v4.2.4](release-notes-v4.2.4.md) | 2026-08-01 | 连续引用同一条话题消息时，每条新消息创建独立卡片；同一轮流式更新仍通过 reply alias 关联 |
| [v4.2.3](release-notes-v4.2.3.md) | 2026-08-01 | WebSocket hook 保留 `/update` 动作的证据指纹，使 sidecar 能完成证据绑定的确认/取消状态转换；证据缺失或不匹配仍 fail-closed |
| [v4.2.2](release-notes-v4.2.2.md) | 2026-08-01 | `/update` 确认/取消在快速 ACK 后异步 PATCH 原卡片；取消进入终态且不启动 updater，确认先显示准备状态再调度维护任务 |
| [v4.2.1](release-notes-v4.2.1.md) | 2026-07-31 | Gateway 启动即绑定 live runner，首个 heartbeat 提供完整任务计数证据，修复重启后第一条私聊 `/update` 被拒绝 |
| [v4.2.0](release-notes-v4.2.0.md) | 2026-07-31 | 飞书私聊裸 `/update` 使用证据绑定确认卡与独立维护 runtime，运行官方 updater 后恢复同版本 HFC、hook、sidecar 和 Gateway |
| [v4.1.4](release-notes-v4.1.4.md) | 2026-07-31 | Issue #171：在旧版 owned hook 与干净 backup 可逐字互证时，Windows 官方 install/setup 可安全重建缺失 manifest；用户块外改动和不一致证据继续拒绝 |
| [v4.1.3](release-notes-v4.1.3.md) | 2026-07-29 | Issue #158：同一 Hermes target 的已验证 plan 过渡可通过官方 acknowledgement 原子收敛，doctor 给出明确迁移/确认命令 |
| [v4.1.2](release-notes-v4.1.2.md) | 2026-07-29 | 修复 stale heartbeat 二次 restart fence，并消除同一工具调用被 stable callback 与 legacy progress path 重复记录 |
| [v4.1.1](release-notes-v4.1.1.md) | 2026-07-28 | 升级恢复热修：heartbeat 等待不写 fence、受约束的 review acknowledgement、legacy pidfile/process fail-closed、setup 对齐 Hermes venv 与运行 identity |
| [v4.1.0](release-notes-v4.1.0.md) | 2026-07-28 | 精确 per-chat 原生策略、超量表格无损 compact、认证 runtime 完整性与 strict repair、四种显式 service manager |
| [v4.0.21](release-notes-v4.0.21.md) | 2026-07-28 | Issue #155：仅显式 `answer -> tool` 边界归档答案，避免 post-tool 最终答案进入 timeline；Issue #147 真实飞书验收已观测 completion card + native image、两段答案留在同一卡、无匹配原生重复或 uncertain-delivery warning；不宣称截图或桌面/移动端视觉 QA |
| [v4.0.20](release-notes-v4.0.20.md) | 2026-07-22 | Issue #153：notice 异步 ACK 使用 `accepted`，真实 PATCH 失败增加脱敏指标和错误码 |
| [v4.0.19](release-notes-v4.0.19.md) | 2026-07-22 | Hermes venv 安装不再误用 `pip --user`，pip 失败会立即中止并保留真实错误 |
| [v4.0.18](release-notes-v4.0.18.md) | 2026-07-22 | Hermes Feishu SDK 构造能力诊断、旧版 `lark-oapi` 自动修复与运维卡提示 |
| [v4.0.17](release-notes-v4.0.17.md) | 2026-07-22 | 并行同名工具按真实调用 ID 独立关联，真实调用次数与每条耗时正确显示 |
| [v4.0.16](release-notes-v4.0.16.md) | 2026-07-22 | 加载态去重、工具开始后移除空正文占位，并恢复真实工具耗时 |
| [v4.0.15](release-notes-v4.0.15.md) | 2026-07-22 | Issue #141：紧凑工具事件样式、同卡加载动画，以及 Hermes 升级覆盖 hook 的 CLI 主动防护 |
| [v4.0.14](release-notes-v4.0.14.md) | 2026-07-20 | Issue #142：orphan 长任务 heartbeat 保持运行态、按原始消息锚点复用同一卡，并由最终完成事件正常收束 |
| [v4.0.13](release-notes-v4.0.13.md) | 2026-07-20 | 全部 Hermes slash command 的非空文本反馈统一卡片化，同命令多反馈原位更新，手动 `/compress` 显示运行态与终态 |
| [v4.0.12](release-notes-v4.0.12.md) | 2026-07-18 | Issues #133/#136：上下文压缩可见、五类字号与 PC/mobile 映射、selected env 凭据加载，以及 degraded Noop 健康状态和失败指标 |
| [v4.0.9](release-notes-v4.0.9.md) | 2026-07-16 | Issue #130：保持 live Lark WebSocket event handler identity，仅在 WS 线程更新卡片 callback；感谢 @Jasonsun77 提供完整 crash-loop 证据 |
| [v4.0.8](release-notes-v4.0.8.md) | 2026-07-16 | Issue #127：cron 卡片保留正文，Hermes 原生 `media_files` 链路继续上传真实附件；感谢 @zyq2552899783-lgtm 报告 |
| [v4.0.7](release-notes-v4.0.7.md) | 2026-07-16 | Linux/systemd sidecar 独立可重启 user service、Hermes venv Python 优先，以及 PR #124 自我改进通知卡片隔离 |
| [v4.0.6](release-notes-v4.0.6.md) | 2026-07-15 | Hermes 0.18.x terminal/queued completion、无灰色且可收束的 background 通知卡片，以及显式 fail-closed 的 Hermes 升级恢复 |
| [v4.0.0](release-notes-v4.0.0.md) | 2026-07-12 | 实时工具 preview Header、公开阶段输出正文、等待/失败/完成状态衔接与兼容降级 |
| [v3.10.0](release-notes-v3.10.0.md) | 2026-07-11 | 裸 `/resume` 原生会话下拉与模型 footer 安全语义色；布局和 Hermes 安全恢复路径不变 |
| [v3.9.1](release-notes-v3.9.1.md) | 2026-07-11 | 完成答案、打断终态、模型选择回调和 marker-only 安装恢复可靠性热修；普通 footer/layout 不变 |
| [v3.9.0](release-notes-v3.9.0.md) | 2026-07-11 | PR #84 / @Zanetach：卡片 progress-status 路由与 `.env` 白名单扩展的 profile 环境支持、运维安全修复/重启与 CLI fallback；普通流式卡的 footer/layout 保持不变 |
| [v3.8.18](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.18) | 2026-07 | PR #91：cron 卡片携带 `thread_id` 回到飞书话题原线程 |
| [v3.8.17](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.17) | 2026-07 | PR #77：cron `deliver=origin/all` 等路由意图会解析到 Feishu 目标并发送卡片 |
| [v3.8.16](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.16) | 2026-07 | issue #89 / PR #88：话题群复用 `message_id` 时第二条及后续消息重新发送卡片 |
| [v3.8.15](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.15) | 2026-07 | issue #82 后续复现：输入 `.docx/files` 上下文不再误触发重复原生最终 reply |
| [v3.8.14](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.14) | 2026-07 | issue #86 / PR #87，Feishu/Lark WebSocket 长连接下 agent clarify/approval `interaction.select` 按钮可原生回到 sidecar |
| [v3.8.13](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.13) | 2026-07 | Hermes `v2026.7.7.2` / `0.18.2` 升级兼容，anchor fallback 与 stale install state repair |
| [v3.8.12](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.12) | 2026-07 | issue #82，带 `colors.csv` / `styles.csv` 等附件摘要的完成卡片不再重复发送原生最终 reply |
| [v3.8.11](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.11) | 2026-07 | `/hfc status` 卡片接管后不再同时触发灰色 `Unknown command /hfc` 原生回复 |
| [v3.8.10](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.10) | 2026-07 | 群内 `/hfc status` 提示 chat binding、fallback/default 路由和 slash command 边界；工具详情展示参数摘要、耗时和失败原因 |
| [v3.8.9](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.9) | 2026-07 | 飞书/Lark 话题内卡片连续更新：后续流式事件和 `system.notice` 通过 `reply_to_message_id` 回到原卡片，避免 timeline 停住和灰色提示重复 |
| [v3.8.8](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.8) | 2026-07 | Hermes 原生系统提示卡片化：Working 心跳、上下文窗口/压缩提示、session reset、skill loading、自我改进 review 进入卡片或独立小卡片 |
| [v3.8.7](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.7) | 2026-07 | issue #75，新版 Hermes 缺少 `message.started` 时，`answer.delta` / `thinking.delta` / `tool.updated` / `message.completed` 首事件也会创建卡片 |
| [v3.8.6](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.6) | 2026-07 | issue #70，Docker/source-stripped Hermes 缺少 `VERSION` 时用 Gateway anchor 兜底，补齐 Hermes v0.18.0 / `v2026.7.1` 兼容 |
| [v3.8.5](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.5) | 2026-07 | 始终允许 `/new` 等直通命令的执行结果也保持 Feishu/Lark 卡片反馈，移除无效 interactive direct update |
| [v3.8.4](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.4) | 2026-07 | Feishu/Lark WebSocket 长连接 slash/model 原生命令卡片，修复 V3.8.3 本地 sidecar 只显示灰色文本 fallback 的问题 |
| [v3.8.3](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.3) | 2026-07 | 独立 slash 命令卡片，`/new`/`/reset`/`/undo` 确认、`/model` 选择卡片、`/update` 非交互边界和文本 fallback |
| [v3.8.2](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.2) | 2026-07 | 卡片 timeline 阅读体验补丁，pre-tool answer 延迟归档、终态正文去重、思考/工具折叠区层级区分、真实折叠/展开截图更新 |
| [v3.8.1](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.1) | 2026-07 | issue #74，高频 delta Gateway-side 合并、终态前 flush、飞书内 `/hfc` 只读诊断命令、summary/诊断上下文 hash 脱敏 |
| [v3.8.0](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.0) | 2026-07 | 卡片主回答与辅助 timeline 分离、工具摘要去重、terminal drain、Hermes runtime import 诊断修正、Docker 示例同步 |
| [v3.7.0](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.7.0) | 2026-06 | issue #70，补齐现有 Hermes Docker 容器内安装与更新路径 |
| [v3.6.6](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.6.6) | 2026-06 | issues #67/#68，中断/慢 PATCH 场景避免卡片和原生答复双发，doctor/install 提示 `hermes -V` 的真实 Project 目录 |
| [v3.6.5](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.6.5) | 2026-06 | issues #64/#65，Feishu thread `message_id` 归一化、DeepSeek completed-only 最终答案回填并更新同一卡片 |
| [v3.6.4](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.6.4) | 2026-06 | issues #61/#62，飞书 thread 卡片回复到原话题、cron `deliver: "feishu:oc_xxx"` 解析为卡片投递 |
| [v3.6.3](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.6.3) | 2026-06 | issues #56-#59，Hermes v0.17 `_run_agent_inner` hook、localhost 交互 text fallback、Telegram 隔离、Windows profile path |
| [v3.6.2](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.6.2) | 2026-06 | issue #53，安装到 Hermes runtime venv、doctor runtime import 检查、hook 失败 warning 诊断 |
| [v3.6.1](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.6.1) | 2026-06 | issue #47，支持 Hermes `0.15.x` 和无 `v` 前缀 VERSION，避免 `doctor --explain` 误报 unsupported |
| [v3.6.0](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.6.0) | 2026-06 | `doctor --json/--explain`、安全 `repair`、结构化媒体/文件摘要、多 profile 定向 smoke、routing profile diagnostics、Hermes 兼容矩阵 |
| [v3.5.2](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.5.2) | 2026-06 | 跨平台一行安装、Release 安装包、macOS `.env` 安全解析、uv/PEP 668 Python 安装适配、Windows installer CI 解析验证 |
| [v3.5.1](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.5.1) | 2026-06 | 流式更新排序与合并、飞书 JSON 2.0 按钮修复、queued follow-up 原生消息抑制、`.env` 凭据回退、README 首页重整 |
| [v3.5.0](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.5.0) | 2026-06 | 飞书按钮交互闭环、issue #41、PR #42、长表格/代码块结构拆分、thinking 漏字修复 |
| [v3.4.3](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.4.3) | 2026-05 | issue #39、Markdown 结构化切分、Hermes v0.14.0 / v2026.5.16+ 验证 |
| [v3.4.2](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.4.2) | 2026-05 | issue #31，避免并发 PATCH 和 sequence 竞争导致内容回退/漏字 |
| [v3.4.1](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.4.1) | 2026-05 | issue #25，Hermes v2026.5.7 fallback message id 生命周期一致 |
| [v3.4.0](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.4.0) | 2026-05 | Hermes 0.13.0+ 兼容、旧版本 strategy、issue #23、多 profile/multi bot、附件与回复上下文 |
| [v3.3.0](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.3.0) | 2026-05 | 多 Profile、DeepSeek 兼容、表格保护、Footer 动画、平台判断修复 |
| [v3.2.1](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.2.1) | 2026-04 | Accept-Encoding 修复 |
| [v3.2.0](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.2.0) | 2026-04 | 多 Bot 路由、群聊绑定、Bot CLI、路由诊断 |
| [v3.1.0](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.1.0) | 2026-04 | Sidecar 架构、流式卡片、健康端点、安装向导 |
| [v3.0.0](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.0.0) | 2026-04 | Sidecar-only 初始发布 |

完整更新日志：[CHANGELOG.md](../CHANGELOG.md)。

## 测试与验收

```bash
python3 -m pytest -q
```

本版本自动化覆盖配置加载、hook patch、Hermes runtime event、sidecar session、飞书按钮 callback、长表格/代码块切分、queued follow-up completion、cron deliver precedence 和文档约束。

已完成的人工/集成验收包括：真实 Feishu E2E 主链路、真实 Hermes Gateway E2E、真实飞书应用卡片验证、16k 长卡压力测试、`doctor -> install -> restore` 闭环、多 Profile 路由、DeepSeek 标签过滤。Feishu CardKit HTTP client 已实现，并通过 mock Feishu server 和真实飞书 smoke 验证。

## 文档

- 项目维护 Wiki：[docs/wiki](wiki/README.md)
- 架构说明：[中文](architecture.md) / [English](architecture.en.md)
- 事件协议：[中文](event-protocol.md) / [English](event-protocol.en.md)
- 安装安全：[中文](installer-safety.md) / [English](installer-safety.en.md)
- 迁移说明：[中文](migration.md) / [English](migration.en.md)
- 端到端验证：[中文](e2e-verification.md) / [English](e2e-verification.en.md)
- 发布准备：[中文](release-readiness.md) / [English](release-readiness.en.md)
- 测试说明：[中文](testing.md) / [English](testing.en.md)

## 贡献者

感谢以下贡献者对项目的改进：

- [gischuck](https://github.com/gischuck) — [PR #12](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/12) Accept-Encoding 修复（V3.2.1 brotli 兼容）
- [gischuck](https://github.com/gischuck) — [PR #76](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/76) 思考与工具 timeline 体验建议与实现探索（V3.8.x）
- [fengs2021](https://github.com/fengs2021) — [PR #17](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/17) 锁架构优化与更新间隔改进（V3.3.0）
- [colinaaa](https://github.com/colinaaa) — [PR #87](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/87) WebSocket `interaction.select` clarify/approval 卡片交互支持（V3.8.14）
- [colinaaa](https://github.com/colinaaa) — [PR #88](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/88) 话题群 `message_id` 复用下第二轮消息新卡片修复（V3.8.16）
- [colinaaa](https://github.com/colinaaa) — [PR #91](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/91) cron 结果回到飞书话题群原线程的 `thread_id` 路由修复（V3.8.18）
- [zayn-0101](https://github.com/zayn-0101) — [PR #77](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/77) cron `deliver=origin/all` 路由意图卡片投递修复（V3.8.17）
- [Zanetach](https://github.com/Zanetach) — [PR #84](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/84) 卡片 progress-status 路由与 `.env` 白名单扩展的 profile 环境支持（V3.9.0）
- [colinaaa](https://github.com/colinaaa) — [PR #93](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/93) 打断任务终态；[PR #97](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/97) 完成答案保留（V3.9.1）
- [charles5g](https://github.com/charles5g) — [PR #98](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/98) 模型选择异步 callback 与原卡更新（V3.9.1）
- [wjiemin49-ux](https://github.com/wjiemin49-ux) — [PR #52](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/52) loopback 健康检查代理诊断与修复方向（V3.9.1 采用）
- [colinaaa](https://github.com/colinaaa) — [Issue #94](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/94) 裸 `/resume` 原生选择器的需求、流程与安全边界（V3.10.0）
- [charles5g](https://github.com/charles5g) / jackmim — [PR #98](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/98) 模型 footer 语义色创意（V3.10.0，主线补充 HTML 转义）
- [tianqiii](https://github.com/tianqiii) — [Issue #107](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/107) Codex 订阅配额 footer 的需求、Hermes 原生接口方案与展示格式（V4.0.2）
- [zyq2552899783-lgtm](https://github.com/zyq2552899783-lgtm) — [Issue #127](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/127) cron 定时任务附件只显示文件名、未执行原生上传的报告（V4.0.8）
- [Jasonsun77](https://github.com/Jasonsun77) — [Issue #130](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/130) Linux 上安装 hook 前后 WebSocket 稳定性 A/B、3–6 分钟断连时间线、SDK 版本与上游 reconnect 缺陷关联证据（V4.0.9）

## 安全说明

默认 loopback 采用本机进程互信；非 loopback 必须显式启用 `allow_non_loopback` 并通过事件鉴权。不要把 App Secret、tenant token、真实 chat_id 提交到仓库。效果图仅用于展示卡片效果，生产凭据保存在本机配置或环境变量中。

## License

MIT License，详见 [LICENSE](../LICENSE)。

## 安装版本解析

`latest` 会一次性解析为 GitHub 最新稳定 Release 的精确 `vX.Y.Z` tag，并固定安装该 ref。查询、JSON 解析或 tag 校验失败会在凭证提示、pip、doctor、setup 和 Docker 状态写入前停止；显式 release tag 不访问 Release API，只有显式 `--version main` 才选择移动的开发分支。

## 完成后的正文工具区

设置 `card.hide_completed_tool_activity: true`，在 completed/failed 后隐藏成功的正文工具行及工具摘要回退；失败、取消和中断工具仍保留。默认 `false` 保持已有显示；运行进度、审批布局、折叠过程和 footer 工具计数不变。修改配置后重启 sidecar 生效。

## V4.6.3：进行中思考正文开关

设置 `card.stream_thinking_to_body: false`，答案未输出时正文保留等待状态或工具活动，实时思考进入有长度上限的折叠预览；默认 `true` 保持旧行为。预览由 `show_reasoning` 控制，使用 `max_reasoning_chars`，不写入持久时间线。完成/失败内容、审批和历史 `reasoning_format` 不变。超长自定义面板预算和超长答案仍受整卡容量限制。修改后重启 sidecar。

## V4.6.6：审批、工具可见性与通知收尾

已完成审批只有在独立完整回执确认投递后才精简重复审阅区。较早仍在运行的工具及其前一步优先进入有界过程面板，与正文编号一致。已知原生重启通知在 15 秒后撤回，或由同路由成功投递提前收尾；成功后台任务的一行提示也会到期撤回。原生过期审批的未执行纠正提示、失败、带输出结果与完整审批回执保留。详见[发布说明](release-notes-v4.6.6.md)、[阅读设置](wiki/reading-presets.md)与[验收证据](wiki/feishu-acceptance-v4.6.6.md)。


## V4.6.7：心跳与审批布局

Working 心跳保留原地编辑，不再由 HFC 定时撤回。审批按钮改用紧凑自动宽度列，完整正文与回调身份保留。

## V4.6.8：macOS 安装提示

macOS 的持久服务提示明确 Linux systemd 限制；缺少可验证 pidfile 不代表 launchd 托管。一次性登录启动、外部托管和停止边界见[安装安全说明](installer-safety.md)与[发布说明](release-notes-v4.6.8.md)。本版不管理 launchd 或改变卡片行为。

## V4.6.11：长思考与后台任务

- 希望正文持续显示最新思考但不刷满整卡时，设置 `card.thinking_body_tail_chars: 2400`。仅在 `stream_thinking_to_body: true`、未有答案且本轮未结束时生效。默认 `0` 保留旧行为；整数范围为 0–1000000。窗口按字符保留尾部，并在整卡预算不足时尝试进一步缩小；思考时间线、工具区和完整答案不裁剪。其他区域仍超限时沿用原有原生投递兜底。修改后重启 sidecar。
- `terminal` 返回后台进程标识后，或 `process` / `process_manage` 返回明确命令与输出后，同一轮后续 `wait` 会展示已观测命令、最近回报及状态。进程关联最多保留 32 项，限制在当前卡片会话内存中，重启不会恢复该关联。
- “最近输出”是工具上次回报，不是实时日志订阅；进程没有新事件时不推测百分比。`timeout` 显示为“请求等待上限（非预计完成时间）”，Hermes 还可能按自身配置缩短实际等待。没有观测到命令时明确显示未知，不跨轮或跨 profile 查询其他进程。


## 控制凭据文件（V4.6.13）

受管启动只把 `--token-file` 路径传给 runner，token 存在私有 state 目录的 `sidecar-control.token`（POSIX 0600）。文件需保留供 systemd 自动重启；不可安全读写时必须失败，不回退 argv。升级后通过原服务管理入口重启 sidecar；不要手工删除仍被服务使用的文件。同用户访问与 Windows ACL 边界见 [发布说明](release-notes-v4.6.13.md)。


## 任务布局与离线预览（开发分支）

新增可选 `reading_preset: task`，以及 `card-config --preview-dir`。状态、字号、完整审批范围、配置来源与回退方式见[任务卡片说明](task-cards.md)。当前尚未发布；HTML 使用示例数据模拟排版，不代表真实客户端验收。

### PM 环境与安装来源错误

Hermes 的 PM 托管依赖通常在 checkout 外。应以 `committed_venv()` 选择的环境为准，不能凭 checkout 下存在 `.venv` 就向其中安装。若探测失败或已选择的环境丢失，先恢复 Hermes 的依赖环境；不要用旧 `.venv` 绕过检查。

`Hermes runtime Python cannot import ... and no install spec is available` 表示运行环境缺少可用的 HFC 包，而且当前 CLI 没有可验证的安装来源；它发生在 hook 安装之前。通过 `uv run --frozen` 启动一个已安装的 CLI，并不等于 Gateway 的环境已安装同一包。请使用 README 的官方安装入口，或将 `HFC_INSTALL_SPEC` 显式指向已核验的同版本 wheel 后运行 setup。HFC 不会根据错误信息猜测包来源或跳过版本校验。

### 程序目录与 HERMES_HOME 分离

分离布局可通过显式绑定验证 Gateway 身份，例如源码 `/usr/local/lib/hermes-agent` 与进程 HOME `/root/.hermes`。在原安装入口传入 `--hermes-home /root/.hermes`；`setup` 会把 `HERMES_FEISHU_CARD_HERMES_HOME` 写入选定的 HFC `.env`，重启后仍使用该绑定。也可在 HFC 配置中设置：

```yaml
service:
  hermes_home: /root/.hermes
  shared_source: true  # 多个 Gateway 共用源码时，每个 sidecar 都设置，包括默认 HOME
```

多个独立 Gateway 应各用自己的 HFC 配置、显式 env file、私有 state 目录和监听端口，避免共用配置父目录下的同一 `.env`。

`hermes_home` 是进程数据目录，须为包含 Hermes `config.yaml` 的绝对路径；不是 HFC 的聊天路由 `profile_id`。专用 `.env` 值按既有优先级覆盖 YAML，进程中的专用 HFC 环境变量优先级最高；普通 `HERMES_HOME` 不会被侧车猜作安装绑定。`--hermes-home` 与现有绑定冲突时 setup 拒绝，须先核对并修改所选配置。两项设置均需重启 sidecar；更新 HFC 后也需按原服务管理方式重启 Gateway。

认证心跳校验源码与进程 HOME 的共同身份，不匹配的 HOME、共享源码下的另一个 profile、重复心跳均不能接管；健康响应只暴露摘要。Hermes 必须提供进程级 `get_process_hermes_home()`；旧的 task-local HOME API 不足以证明分离布局，保持拒绝。未配置 HOME 时沿用源码父目录，普通布局无需迁移。doctor 会区分已配置绑定和实际运行证明；最终仍需看到 `readiness=ready`、`generation_match=true`、`drain_home_verified=true`。

分离 HOME 或声明 `shared_source: true` 的实例，卡片 `/update` 在确认前拒绝，并引导终端维护。HFC 不负责跨实例排空：共享源码升级前先停止接纳并排空所有使用者，再通过原服务管理器维护。默认 HOME 的 sidecar 也必须声明共享源码，不能只设置独立 profile。此限制不影响正常发卡和 readiness。不要清除其他完整性围栏或手改 hook；`integrity.last_reason` 现在保留脱敏的 owner 原因，便于与 readiness 对照。旧维护任务缺少 HOME 字段时保持原目录语义；新任务携带 HOME，旧版读取时会拒绝，降级前应结束维护任务。

使用独立 env file 时，诊断也传入 `doctor --env-file /原/HFC.env`（或设置 `HFC_ENV_FILE`）；`--hermes-home` 可用于只读诊断，但与已保存绑定冲突时拒绝，不写回配置。
