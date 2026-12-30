# HFC 6.1.0 原生插件开发版

[安装与回退](../hfc6.md) · [V5 迁移清单](2026-12-30-v5-to-v6.md) · [构建与测试](../../plugins/hfc6/README.md)

开发版还没有发布。现有 6.0.1 安装保留原配置即可。以下示例只用于隔离环境，插件仍通过 Hermes 的 `feishu` 平台处理消息。Hermes 负责执行、授权和会话，HFC 只负责显示和投递。

## 先看旧配置会产生什么效果

在含有已解压的 `hfc-feishu/` 目录的父目录执行以下命令。Python 环境需有 PyYAML。示例里的 profile、应用和聊天标识换成要核对的值。

```bash
python -B -m hfc-feishu.preview --profile default --app cli_example --kind group --chat oc_example < /path/to/v5-config.yaml
```

命令从标准输入读取最多 256 KiB 的 YAML，输出该会话的投递方式与支持的展示字段。V5 的 `bots.items` 按 `app_id` 匹配，重复时拒绝选择。它不写入配置，不导入账号、监听端口、旧服务和审批记录。输出已合并当前层级，只用于核对，不能整段复制为全局配置。

## 逐项试用

把需要的选项合并进测试用 `config.yaml` 的 `plugins.entries.hfc-feishu.settings`。改动后重启测试 Gateway。删掉新增字段、恢复原值再重启即可回退。注意保留原有机器人的访问规则。

```yaml
card:
  layout: mist
  tool_activity: full
  show_reasoning: false
  over_limit: segmented
  native_tables: true
  forms: true
  approval_rule_hints: true
  interaction_reminder: 120
  attachment_summary: true
  completion_notify:
    enabled: true
    min_duration_seconds: 60
  streaming_mode: false
  footer_fields: [duration, model, input_tokens, output_tokens, context, output_rate, subscription_usage]
bindings:
  default_delivery: {group: native, p2p: card}
  card_chats: [oc_example]
profiles:
  default:
    bots:
      cli_example:
        card: {timeline_expanded: false}
```

全局、profile、全局机器人、profile 下的机器人依次覆盖。机器人键使用实际应用 ID。指定聊天优先于群聊或私聊默认值，同一聊天不能同时出现在 `card_chats` 和 `native_chats`。默认走卡片。示例让指定群和私聊走卡片，其他群走原生消息。诊断命令 `/hfc help`、`/hfc status`、`/hfc doctor` 和 `/hfc monitor` 只读，显示默认配置，不能推断某个群的实际路由。

| 场景 | 预期行为和限制 |
| --- | --- |
| 长答与表格 | 默认超限交给原生通道。开启分段后按每张卡最终序列化的 28,000 字节预算分成最多五张。超过五张或无法完整保留时回到原生。收到下一张的有效地址才加导航。部分送达时沿用原 UUID 核对，禁止另发整份正文。 |
| 取消、失败与重试 | 已有预览按 Hermes 终态收尾。未确认时不显示完成。旧回执按原布局核对，保留上限 256 条、30 分钟。重启后仍须由 Hermes 认领投递，不能通过卡片恢复执行。 |
| 审批与提问 | 授权范围以 Hermes 为准。规则提示需要原请求提供分类。复选、自填只在原始多选请求仍有效时生效。稍后填写会清空草稿，重开不会延长时限。审批提醒以秒计，默认关闭。 |
| 工具与附件 | 工具最多记录 128 项，超过时提示省略。仅显示可确认的后台标记、数量上限和有限错误类别。可选附件回执统计官方发送回调，不接管文件传输。定时任务继续用官方发送器。 |
| 通知 | 完成提醒要求 Hermes 成功、终稿确认并达到时长。静默与 `notice_ttl` 撤回只处理显式带有 `system_notice` 和合法 `notice_kind` 的独立通知。没有分类的通知照常发送，不按正文猜测类型。 |
| 页脚与动效 | 柔雾把耗时放在上方，底部按需显示模型名、用量、上下文容量和百分比。速率需要实际计量。额度需要本轮 Codex 账号、模型和提供方匹配的用量快照。缺数据就留空。V5 的 `streaming_mode: true` 启用 CardKit，需有 `cardkit:card:write` 权限。默认保留普通消息流式更新。 |

## 验收边界

同一份开发包在 Hermes 1.0.4 和 1.1.2 上各通过 102 项单元测试、46 项不同的集成检查，覆盖切换前后、重启和回退等阶段。两次构建的 SHA-256 均为 `a0870c3bd1a9530781c0a342e9573ef17143ac4eb9979b2b0dc84ec7c6e3c630`。这两个版本是测试样本，插件按接口判断兼容性。

回环测试使用真实 Hermes、官方飞书插件和飞书 SDK，飞书服务由本地程序模拟。验证内容包括同话题并发、跨群拒绝、审批续答、复选表单过期与重开、附件回执、取消收尾、长答去重、CardKit 终稿和官方插件回退。

飞书桌面端的表单控件、长表格、续卡跳转和动画仍要用开发版实测。当前宿主如果没有发送带分类的通知、审批规则或账号额度，插件不会另建监听器或调用其他账号补齐。后台审批仍按官方通道处理。本版不引入 V5 的独立进程和执行恢复逻辑。
