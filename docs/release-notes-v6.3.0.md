# HFC v6.3.0

这一次重点完善原生飞书的定时报告体验，以及从 V5 兼容模式转向原生插件时的安全恢复。原生插件继续使用未修改的 [Feishu 2.2.5 官方运行时](https://github.com/NousResearch/hermes-official-plugins/tree/d03e252e8e5a3f6d0ab5816e1023a74f5b91f2e5/feishu)，不修改 Hermes 源码，不需要侧车。

## 本版变化

- **原生定时卡片（[#621](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/621)）。** 适用的本地 Gateway Cron 最终结果默认渲染为一张静态卡片。复用 HFC 样式和表格正文，不伪造执行耗时或模型用量。实际执行、授权、附件、目标仍由 Hermes 管理。单消息与卡片预算、准确话题以及每次执行的回执绑定共同防止不当改发或重复发送；无法核实的目标或需拆分的长答保留宿主原发送。也可设置 `plugins.entries.hfc-feishu.settings.cron.enabled: false` 关闭。
- **兼容模式恢复（[#574](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/574)）。** 用户在旧插件启用后删除其他插件或自有配置时，兼容 CLI 恢复可以保留原有空映射，而不是留下无效的空 YAML 值或恢复用户已经删除的内容。保持已有证据和歧义拒绝规则；仅安装原生 ZIP 不会更新旧 CLI。迁移前须核对对应的兼容 CLI、配置与受管补丁恢复证据。
- **依赖与 CI（[#622](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/622)）。** Ruff、mypy 与 CodeQL 安全更新。原生兼容验收以最新正式 Hermes 稳定版为门禁，滚动 main 保留前瞻监测；纯原生变更按实际 Git 差异选择验证范围，混合或未知改动保守全量验收，仍保留独立打包与正式发布门禁。

## 验证范围

原生插件已在最新正式 Hermes 1.1.3（`2973acab`）与官方 Feishu 2.2.5（lark-oapi 1.9.0）的隔离 Gateway 验收通过，包括 119 项单测、六阶段 103 次集成测试（58 项不同检查）及完整扩展验收。此前候选也通过 Hermes 1.1.2 的完整验收。滚动 main `f16227c8` 的前瞻检查同样通过，两份报告与独立重建的原生 ZIP 字节一致。[实际 CI 与验收报告](https://github.com/baileyh8/hermes-feishu-streaming-card/actions/runs/53193305266)。测试覆盖实际 SDK 卡片请求构建、定时执行与话题定位、同次投递防重、未知回执及静默/超长/容量回退。兼容恢复通过贡献者回归用例、Hermes 1.1.2 严格 YAML 读取与隔离安装的兼容 wheel 恢复事务验证。正式发布包以精确 tag CI 与发布页资产为准。没有使用真实飞书账号、真实模型或生产配置，不宣称未测试的宿主与客户端现场兼容。

感谢 [JohnZhong505](https://github.com/JohnZhong505) 的功能建议、[ysun0804](https://github.com/ysun0804) 的配置恢复修复与复现证据，以及官方插件维护者。版本正式发布后，可从[发布页](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v6.3.0)下载原生 ZIP 和同版校验文件，参考[安装与回退](hfc6.md)及 [Cron 设置](plans/hfc-cron-native.md)。

## English summary

HFC 6.3.0 improves native scheduled reports and safe migration from the compatibility mode. It retains the unmodified official Feishu 2.2.5 runtime and does not patch Hermes or require a sidecar for native operation.

- **Native Cron result cards ([#621](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/621)):** Eligible local Gateway final results use a static HFC card by default, retaining the report text and style without inventing execution time or token usage. Exact execution, topic and receipt checks keep ambiguous writes from blindly replaying as plain text. Unproved routes, quiet delivery, and replies requiring chunking or exceeding the card budget retain ordinary delivery. Set `plugins.entries.hfc-feishu.settings.cron.enabled: false` to opt out. Hermes owns scheduling, execution, permissions and attachments.
- **Compatibility restore ([#574](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/574)):** Preserve explicitly empty pre-existing mappings when users removed unrelated plugin entries or their own settings after enablement. Existing ownership and ambiguity guards remain. The native ZIP alone does not repair the installed compatibility CLI; verify the correct legacy CLI and recovery evidence before switching providers.
- **Quality and CI ([#622](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/622)):** Update Ruff, mypy and the CodeQL security pin. Latest official stable Hermes remains the native release gate; rolling main is independently monitored. Exact native-only Git changes select the relevant tests; mixed and uncertain changes keep broad regression and artifact integrity gates.

The native plugin passed isolated Gateway validation on the latest stable Hermes 1.1.3 (`2973acab`) with official Feishu 2.2.5 (lark-oapi 1.9.0): 119 unit tests, 103 integration executions across six phases (58 distinct checks), and the full extended Gateway suite. The earlier candidate passed the full Hermes 1.1.2 check. Rolling main `f16227c8` also passed; both reports and the independent rebuild match the native ZIP byte for byte. [CI and actual verification reports](https://github.com/baileyh8/hermes-feishu-streaming-card/actions/runs/53193305266). Coverage includes actual SDK request construction, exact-fire/topic routing, uncertain delivery, quiet/oversized delivery and receipt capacity. Compatibility recovery checks cover contributor regressions, Hermes 1.1.2 strict YAML reading and isolated installed-wheel restore transactions. Formal assets are governed by the exact tag CI and release page. No live Feishu account, model or production configuration was used.

Thanks to [JohnZhong505](https://github.com/JohnZhong505) for the feature request and [ysun0804](https://github.com/ysun0804) for the restore fix and reproduction, and to the upstream plugin maintainers. After publication, download the matching native ZIP and SHA-256 file from the [release](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v6.3.0). [Install or roll back](hfc6.en.md) · [Cron configuration and scope](plans/hfc-cron-native.md#english).
