# Hermes Feishu Streaming Card Wiki

这个目录是项目维护 wiki。README 面向用户介绍能力，`docs/release-notes-*` 记录版本变化；这里沉淀长期有效的维护知识、运行链路和验收清单。

## 一句话理解

**当前推荐 V6 原生插件**：`hfc-feishu` 在 Hermes 进程内接收飞书消息并处理卡片与投递，无需修改 Hermes 源码、无需侧车。Hermes 仍管理会话、执行和授权。旧 V5 兼容模式才使用受管 hook 与独立 sidecar。

**Current recommended V6:** `hfc-feishu` runs inside Hermes, handling Feishu cards and delivery without source patches or a sidecar. Hermes owns sessions, execution and authorization. Older V5 compatibility mode uses managed hooks and a separate sidecar.

- [V6 原生架构、安装与回退 / native installation](../hfc6.md) · [English](../hfc6.en.md) · [原生 Cron / native Cron](../plans/hfc-cron-native.md)
- [V5 兼容侧车架构 / compatibility architecture](../architecture.md) · [English](../architecture.en.md)

## 开发入口与项目方向

[开发规则与技术栈](development-rules.md) · [功能准入与体验规则](feature-rules.md) · [卡片视觉体验规范](card-visual-guidelines.md) · [2026-10-03 代码审查](../reviews/2026-10-03-project-review.md) · [V5 功能与体验建议](../roadmap-v5.md)。审查和路线建议不代表功能已经实现；当前发行版本以根目录 README 和 CHANGELOG 为准。

V5 历史重构的执行依据（不是当前 V6 的实施入口）：[完整重构与升级计划](../plans/2026-10-13-refactor-upgrade.md)。总体范围、依赖、验收和回退在此维护，审查与切口文档保留依据。

## V4.6.4 历史版本资料

[V4.6.4 范围](../release-notes-v4.6.4.md) · [交互续答](interaction-continuation.md) · [阅读预设](reading-presets.md) · [真实验收清单](feishu-acceptance-v4.6.4.md) · [实施状态](../superpowers/plans/2026-09-20-v4.6.x-experience.md)。真实客户端验收与公开发布证据分别记录。

## V5 兼容及历史维护阅读路径

[交互责任与提交顺序](interaction-protocol.md) 说明 runtime admission、callback、到期与回执的唯一责任方，以及锁内核验和锁外投递的顺序。

1. [维护指南](maintenance-guide.md)
   - 适合改代码前阅读，说明 hot files、风险边界和测试矩阵。
2. [事件流和卡片生命周期](event-flow.md)
   - 适合排查卡片不更新、重复灰色消息、topic/thread 锚点问题。
3. [真实飞书验收清单](feishu-acceptance.md)
   - 适合每个 UX/兼容性版本发布前人工验证。
4. [飞书 CLI 验收与诊断](feishu-cli-playbook.md)
   - 适合用已认证的 `lark-cli` 旁路核对群成员、卡片回调和 topic/message 锚点。
5. [发布手册](release-playbook.md)
   - 适合发版前按步骤核对版本号、测试、tag、release assets。
6. [Fail-open 边界](fail-open-boundaries.md)
   - 适合判断异常时应退回 Hermes 原生路径，还是必须拒绝启动、请求或修复。
7. [V4.1 安全控制与排障](v4.1-safety-controls.md)
   - 适合配置 per-chat native policy、表格预算、runtime integrity 与 sidecar manager，并排查升级后的 readiness。
8. [单进程多 profile 与共享 sidecar](shared-profile-routing.md)
   - 区分 multiplex 逐消息路由与多进程固定身份，配置无需名为 `default` 的 profile。
9. [审批与思考阅读方式](card-readability.md)
   - 配置展开的思考代码块，并了解完整审批内容的展示和大小限制。
10. [Docker / s6 启动](docker-s6-startup.md)
    - 同运行用户、共享认证目录与保留诊断输出的启动示例。
11. [Hermes 最新源码与完整性迁移](hermes-decomposed-patcher.md)
    - 固定正式版/主分支兼容基线，无 Git 快照证据与安全迁移边界。

## V5 兼容及历史核心能力

- 普通会话流式卡片：`message.started` / `answer.delta` / `thinking.delta` / `tool.updated` / `message.completed` 聚合到同一张卡片。
- 新版 Hermes 兼容：首事件缺少 `message.started` 时也能创建初始卡片。
- Feishu/Lark 话题体验：后续事件通过 `reply_to_message_id` 回到原卡片，避免 topic timeline 停住。
- 群聊诊断：`/hfc status` 提示 chat binding、fallback/default 路由和群内 slash command 边界，真实 @/白名单准入仍由 Hermes 控制。
- 系统提示卡片化：`Working`、上下文窗口/压缩、session reset、skill loading、自我改进 review 等归一为 `system.notice`。
- 全命令反馈卡片：所有进入 Hermes 的 slash command（含 built-in、alias、plugin/quick 和 unknown command）只要产生非空文本反馈，就由独立 Feishu interactive card 承载；V4.2.0 的私聊裸 `/update` 使用专用维护确认卡，群聊/非飞书/别名/参数化更新保持 Hermes 原路径。
- 安装与诊断：`install/setup/doctor/repair/restore/uninstall` 覆盖本机、Hermes venv、Docker/source-stripped Hermes。
- V4.1 安全控制：exact `native_chats`、无损 table compact、认证 runtime readiness、strict repair 与不隐式提权的 service manager。
- V4.3 Hybrid runtime：固定 Hermes v2026.8.3 capability proof、真实 Plugin entrypoint、17-group/7-target V3 ownership、single-owner runtime interaction 与 linger 校验的 persistent user service。

## 文档分层

| 层级 | 位置 | 用途 |
|---|---|---|
| 产品说明 | `README.md` / `README.en.md` | 面向第一次访问仓库的人，讲项目价值、安装和展示图 |
| 原生插件指南 / Native plugin | `docs/hfc6.md` / `docs/hfc6.en.md` | V6 原生安装、功能与回退 / V6 install, features and rollback |
| V5 兼容手册 | `docs/user-guide.md` / `docs/user-guide.en.md` | 旧兼容配置、升级、CLI、版本史和排障细节 |
| 长期维护 wiki | `docs/wiki/` | 面向维护者和 Agent，讲如何安全改动和验证 |
| 版本说明 | `CHANGELOG.md` + `docs/release-notes-*` | 面向版本使用者，记录每个版本变化 |
| 测试说明 | `docs/testing.md` | 面向开发者，列出测试命令和覆盖范围 |
| V5 兼容侧车架构 / Compatibility architecture | `docs/architecture.md` / `docs/architecture.en.md` | 只说明 V5 侧车及历史实现 / legacy sidecar only |
| 项目审查与路线建议 | `docs/reviews/` + `docs/roadmap-v5.md` | 有日期的证据与待决策方案，不作为当前能力声明 |

## 与 Obsidian LLM Wiki 的关系

仓库内 wiki 是公开、可随项目发布的维护资料；Bailey 的 Obsidian LLM Wiki 是长期检索层，会保存项目总览、维护规则和跨项目复用经验。

个人记忆与外部 wiki 仅在明确要求时同步，不作为仓库工作的隐含步骤；仓库文档不记录本机绝对路径。

## v4.2 maintenance update

The private Feishu `/update` workflow is documented in
[`event-flow.md`](event-flow.md), operated through
[`maintenance-guide.md`](maintenance-guide.md), and verified with the
[`feishu-acceptance.md`](feishu-acceptance.md) checklist.

V4.6.5：[通知归属](notice-ownership.md)、[验收记录](feishu-acceptance-v4.6.5.md)、[发布说明](../release-notes-v4.6.5.md)。

开发分支新增[本地诊断报告](local-support-report.md)、[已加载与精简阅读配置](reading-presets.md)和[观测耗时口径](observed-timing.md)，明确区分 HFC 事件耗时、模型调用与客户端可见时间。[模块边界记录](refactor-boundaries.md)说明实际实现所有者及兼容入口。
