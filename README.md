# Hermes 飞书流式卡片插件

<img src="docs/assets/readme-cover-v6.webp" width="100%" alt="HFC V6 飞书原生插件，流式卡片与工具进度">

[中文](README.md) | [English](README.en.md)
<p align="center">
<a href="https://github.com/baileyh8/hermes-feishu-streaming-card/stargazers"><img alt="GitHub stars" src="https://img.shields.io/github/stars/baileyh8/hermes-feishu-streaming-card?style=for-the-badge&logo=github&label=Stars&color=2f80ed"></a> <a href="https://github.com/baileyh8/hermes-feishu-streaming-card/releases"><img alt="Latest release" src="https://img.shields.io/github/v/release/baileyh8/hermes-feishu-streaming-card?style=for-the-badge&logo=githubactions&label=Release&color=22c55e"></a> <a href="https://github.com/baileyh8/hermes-feishu-streaming-card/actions/workflows/tests.yml"><img alt="Tests" src="https://img.shields.io/github/actions/workflow/status/baileyh8/hermes-feishu-streaming-card/tests.yml?branch=main&style=for-the-badge&label=Tests&logo=githubactions"></a>  <img alt="V6 native plugin" src="https://img.shields.io/badge/V6-Native%20Plugin-176E86?style=for-the-badge"> <img alt="Feishu/Lark" src="https://img.shields.io/badge/Feishu%20%2F%20Lark-Streaming%20Cards-00D6B4?style=for-the-badge">  <a href="LICENSE"><img alt="License" src="https://img.shields.io/github/license/baileyh8/hermes-feishu-streaming-card?style=for-the-badge&color=64748b"></a>
</p>

**HFC v6.3.1 让 [Hermes Agent](https://github.com/NousResearch/hermes-agent) 的日常对话、任务审批和定时报告拥有同一套自然的飞书卡片体验。** 回答实时更新，需要时再展开工具记录。遇到选择或审批，不离开原话题就能继续原任务。日报、巡检和表格结果也能在任务结束后呈现为一张静态卡片。不需要改 Hermes 源码，也不必另起侧车。

**本版修复：原生定时任务的后台队列投递。** v6.3.0 新增定时报告静态卡片；v6.3.1 补齐本地 Gateway 队列投递的执行身份核验，符合条件的报告默认沿用 HFC 样式。不确定是否已送达时不盲目补发普通消息，无法证明的路径保持 Hermes 原投递方式。[本版变化与验收范围](docs/release-notes-v6.3.1.md)

**[复制给 Agent](#交给-agent-安装)　·　[手动安装](#手动安装或升级)　·　[定时报告](#定时报告静态卡片)　·　[实测截图](#飞书里的四个场景)　·　[配置示例](docs/plans/hfc-6.1.0.md)　·　[更新说明](docs/release-notes-v6.3.1.md)**

| 原生接入 | 对话与交互 | 自动化报告 | 投递安全 |
| --- | --- | --- | --- |
| 在 Hermes 内运行，无需源码补丁或侧车。 | 实时读答案，展开工具和用量，选择或审批后续答。 | 合格的定时任务结果默认使用静态卡片，如日报、巡检和表格。 | 核对原话题与目标，已确认回复可复用，回执不明不盲目补发。 |

**新装和升级都推荐 v6.3.1 原生插件。** 后续功能和版本更新只在 V6 发布。V5 仅为已有侧车环境保留[兼容安装包](README-install.md)。

**界面演示**

https://github.com/user-attachments/assets/df1969c7-446f-4e98-bf7a-76da41d4153a

## 交给 Agent 安装

点下方代码块右上角的复制按钮，整段发给能操作 Hermes 所在机器的 Agent。已有 V5 或 V6 也用这段。若目标 Gateway 就是当前 Agent 的运行环境，请通过独立终端完成切换，以免重启打断安装。

```text
请在运行 Hermes 的机器上安装或升级 HFC v6.3.1 原生飞书插件 hfc-feishu。
安装指南
https://github.com/baileyh8/hermes-feishu-streaming-card/blob/v6.3.1/docs/hfc6.md

1. 查明实际运行的 Hermes、目标 profile、配置目录、飞书入口和服务管理方式。
   目标不唯一时先问我。不要输出密钥。
2. 从上面仓库的 v6.3.1 Release 下载 hfc-feishu-v6.3.1.zip 和 hfc-feishu-v6.3.1.zip.sha256，
   核对 SHA-256。校验失败就停止。不要运行侧车安装脚本。
3. 检查插件接口和旧补丁。已有 V5 时先预览配置，核对旧侧车、补丁和恢复记录。
   不要手改 Hermes 源码。
4. 等任务、审批和待投递消息处理完，保留原配置和回退所需文件。按原管理方式停止目标 Gateway，
   避免两个进程抢消息。迁移 V5 时按指南停用旧侧车并恢复受管补丁。无法安全恢复就停下说明原因。
5. 将插件放在目标配置根目录的 plugins/hfc-feishu/，旧版先移出 plugins。
   保留官方插件目录、其他插件和机器人设置。合并配置，启用 hfc-feishu，
   禁用 feishu 和 hermes-feishu-card 两个插件入口，保持飞书平台开启。
   新装示例显式设置 layout: mist（柔雾）；未配置或无效布局时默认 task。升级保留原设置。
6. 按原方式启动 Gateway。核实版本、实际加载的飞书提供方和连接状态。
   失败就恢复原配置、插件和服务并复查。仅在已授权的测试会话实发，确认只收到一份卡片回复。
   没有授权则列为待测。最后报告版本、变更、验证结果和回退方法。
```

## 手动安装或升级

请仅下载已正式发布的同一版本 ZIP 与校验文件；如果本页目标版本尚未出现在 [Releases](https://github.com/baileyh8/hermes-feishu-streaming-card/releases)，请使用上一正式版对应的安装指南，不要混用版本。

[下载原生插件 ZIP](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/download/v6.3.1/hfc-feishu-v6.3.1.zip) · [SHA-256](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/download/v6.3.1/hfc-feishu-v6.3.1.zip.sha256) · [V5 迁移](docs/hfc6.md#从-v5-迁移) · [V6 升级](docs/hfc6.md#从-v6-升级)

1. **确认环境。** 先让 Hermes 的飞书机器人正常收发消息。找出目标 profile 的 `config.yaml`，下文称它所在的目录为配置根目录。按插件接口判断兼容性，本版以最新正式 Hermes 1.1.3、官方 Feishu 2.2.5 的隔离 Gateway 为验收范围，Hermes 1.1.2 用于复现 #628，实际测试结果见发行说明。
2. **下载并校验。** 从 [v6.3.1 发布页](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v6.3.1) 下载上面的 ZIP 和校验文件。按[校验并安装](docs/hfc6.md#校验并安装)核对 SHA-256。ZIP 已包含官方飞书插件 2.2.5 的运行代码。
3. **准备切换。** 等在途任务、审批和投递结束，保存原配置，停下目标 Gateway。V6 升级先将旧插件移出 `plugins/`。从 V5 迁移先[预览旧配置](docs/plans/hfc-6.1.0.md)，按[迁移步骤](docs/hfc6.md#从-v5-迁移)处理旧补丁和侧车。
4. **安装并启用。** 解压到配置根目录的 `plugins/`，确认文件是 `plugins/hfc-feishu/plugin.yaml`。按[配置示例](docs/hfc6.md#启用柔雾)合并设置。只启用 `hfc-feishu` 作为飞书入口，禁用插件 `feishu` 和 `hermes-feishu-card`，保持 `platforms.feishu.enabled` 开启。
5. **启动并验证。** 用原来的方式启动 Gateway，按[验收步骤](docs/hfc6.md#检查是否生效)核对版本与连接。在测试群提及机器人，确认回复只有一份。有工具调用时，展开执行过程核对记录。异常时按[回退步骤](docs/hfc6.md#回退或撤销)恢复。

<details>
<summary>展开柔雾配置示例和首次验收方法</summary>

将下方字段合并到目标 profile 的 `config.yaml`。示例显式选择柔雾（mist），并非插件默认值；未配置或填错布局时默认 task。保留其他插件、飞书凭据和访问规则。

```yaml
plugins:
  enabled: [hfc-feishu]
  disabled: [feishu, hermes-feishu-card]
  entries:
    hfc-feishu:
      settings:
        card:
          layout: mist
          forms: true
          native_tables: true
          over_limit: segmented
          tool_activity: full
          show_reasoning: false
streaming:
  enabled: true
display:
  platforms:
    feishu:
      tool_progress: "off"
      show_reasoning: false
```

重启后在测试群里提及机器人，发一句「把苹果 16 箱、梨 12 箱、桃子 6 箱列成表格，并告诉我合计多少箱」。预期只收到一份回复，合计 34 箱。若重复回复，先检查同一机器人是否有两个接收连接。

</details>

## 定时报告静态卡片

例如每天让 Hermes 按计划汇总服务器巡检结果。符合条件的最终正文可直接呈现为一张 HFC 卡片，而不需要每条任务分别维护模板。示例内容如下（仅说明用途，不是真实飞书截图）：

| 检查项 | 状态 |
| --- | --- |
| 服务 | 正常 |
| 存储 | 正常 |

功能默认开启。若希望继续用原投递方式，在 `plugins.entries.hfc-feishu.settings.cron` 中设置 `enabled: false`。仅适用于可核实当前执行和投递目标的本地 Gateway 最终结果；静默投递、无法确认的话题、超出单卡预算等情况沿用宿主发送。详见 [设置与边界](docs/plans/hfc-cron-native.md)。

## 飞书里的四个场景

### 01　收起读答案，展开看工具

让 Hermes 对照两份收货记录，它读完文件后在原卡上答复。**少了哪三箱，打开话题就能看到。** 想核对它做了什么，再点开「执行过程」。

| 收起时读答案 | 展开后看工具记录 |
| :--- | :--- |
| [![柔雾卡片收起状态，正文下方显示两次工具调用和本轮用量](docs/assets/feishu-v6-mist-folded.png)](docs/assets/feishu-v6-mist-folded.png) | [![同一张卡展开后显示两次 read_file 的序号、结果和耗时](docs/assets/feishu-v6-mist-expanded.png)](docs/assets/feishu-v6-mist-expanded.png) |

同一条回复在 Mac 飞书话题栏里的两张截图。测试用的是模拟收货单，实际调用了 `deepseek-v4.1-flash`。右上角的 `7s` 是整轮耗时。页脚的 `↑1.1k · ↓110` 是本轮累计输入和输出，`ctx 640/1m <1%` 是最后一次请求占用的上下文。两次调用累计输入 1,054，最后一次输入 640，所以两个数不同。

### 02　多选后补充答案

选中梨和桃子，再填入猕猴桃。模型收到了三项，`clarify` 已完成，页脚合计了提问前后的用量。

![复选后补充 kiwi，模型确认三项，工具行显示完成](docs/assets/feishu-v6-choose.png)

### 03　拒绝后确认文件没变

这次测试拒绝了文件写入。顶部写明“已答复 · 已选拒绝”，展开后能看到写入没有执行。审批预览会保留完整目标，群成员也能看到，请在合适的会话里使用。

![用户拒绝后，写入未执行，工具记录显示拒绝原因](docs/assets/feishu-v6-denied.png)

### 04　翻到签收表的最后一页

34 行记录分成 4 页。最后一页列出第 31 至 34 箱，下方仍能看到整表汇总和本轮用量。

<p align="center"><img src="docs/assets/feishu-v6-table.png" width="355" alt="飞书签收表局部，页码 4/4，合计 34 箱"></p>

## 为什么使用 HFC 6

HFC 把 Hermes Agent Gateway 的飞书/Lark 回复变成持续更新的交互式卡片。普通问答保持原卡，V6 把投递移进了基于官方飞书插件的适配器。

| 场景 | HFC 6.3 的体验 |
| --- | --- |
| 定时发送日报或巡检 | 满足条件的最终结果改用一次性静态卡片；不确定回执不会盲目补发。 |
| 需要补充信息 | 开启多选表单后，直接选名称或填入其他答案。稍后填写会清空草稿，原时限不变。续答页脚合计提问前后的用量。 |
| 答案太长 | 可开启分段，最多五张卡。下一张的位置确认后才显示「查看续答」。无法定位时仍可在原话题顺序阅读。 |
| 需要交付文件 | 可按官方发送结果显示附件回执。完成提醒只在 Hermes 成功且终稿确认后触发。 |
| 接入和回退 | 平台名仍是 `feishu`。沿用官方插件的消息接收和文档工具，切换时保留官方插件目录。安装原生插件无需给 Gateway 打补丁。 |
| 群里同时提问 | 按会话、话题、发送人和原消息区分回复，避免更新到别人的卡上。投递重试会复用请求标识或已确认的消息，减少重复回复。 |
| 工具需要授权 | 审批前的说明保留在原卡。选择被 Hermes 接受后，审批卡显示静态回执，执行结果在续答里查看。 |
| 想看处理过程 | 柔雾把状态和耗时放在一行，工具时间线可展开。可选的思考预览只显示上游提供的可见片段，完成后移除。模型名、用量和上下文留在页脚。 |

要用图中的柔雾样式，在原生插件的 `plugins.entries.hfc-feishu.settings.card` 下设置 `layout: mist`。默认沿用任务卡 `task`，也可选清透 `single_line`。[查看完整配置](docs/hfc6.md#启用柔雾)

**历史版本验证范围**　Mac 飞书实测覆盖审批续答、多选自填、表格翻页、续卡定位、工具记录和用量。多人交错与插件切换在隔离环境验证。未测试 Android 和 iOS。

**技术文档：** [V6 原生架构、安装与回退](docs/hfc6.md) · [V5 兼容侧车架构](docs/architecture.md) · [维护 Wiki](docs/wiki/README.md)。

## V5 兼容模式

仅供维护已有侧车环境时查阅。[兼容安装包](README-install.md) 沿用旧部署方式，不会自动迁移到 V6。

<details>
<summary>展开 V5 旧环境的安装、配置与排障</summary>

[快速安装](#快速安装) · [配置方法](#配置方法) · [使用手册](docs/user-guide.md) · [升级指南](docs/upgrade-v4-to-v5.md)

### 侧车功能

V5 重新整理了从任务开始、等待确认到输出最终答案的阅读流程。普通问答保持原卡；需要你操作时保留选择回执，续答送达后再收起旧段。

| 变化 | 你会看到什么 |
| --- | --- |
| **任务分区** | 状态、正文、执行过程与统计各有位置；长回答优先保留完整内容，过程可展开回看 |
| **交互续答** | 审批、单选、多选和文本输入继续使用 Hermes 原有流程；有可靠目标时，旧卡出现“查看续答” |
| **明确结果** | 拒绝显示“已拒绝”，自然超时显示“已超时”；过期后保留问题与选项记录，撤下操作按钮 |
| **本轮统计** | 底部显示实际取得的模型、用时、输入/输出 token 与上下文用量；缺失字段不编造数值 |
| **配置可核对** | 对照“进程已加载”和“下次加载”的值，生成精简 YAML，先离线预览再调整 |

安装、恢复、事件处理与卡片渲染的职责也做了拆分。Hermes 继续负责模型与工具执行，HFC 不改变授权决定。卡片明确接管后减少重复原生文本；附件与无法确认送达的路径仍保留必要回退。

**想直接使用 V5 任务布局：** 在现有配置的全局 `card` 下合并这两个字段，然后重启 sidecar。不要覆盖整份配置；profile / bot 的显式值仍可能覆盖全局设置。

```yaml
card:
  reading_preset: task
  timeline_expanded: false
```

这组设置让执行过程默认收起，完成后仍可展开。`task` 预设本身默认展开；第二行明确选择收起。升级不会自动把 `classic`、`focused` 或 `detailed` 改成 `task`。

V5.0.22 增加 Hermes v0.23.1 精确兼容与 config schema 53 安装校验（#520），保留源码漂移拒绝与受管恢复。已审查的 slash-confirm requester-authority 调用改用精确 AST 定位；这不代表任意 main 构建都受支持。见[发行说明](docs/release-notes-v5.0.22.md)。

V5.0.21 将本轮实际 model/provider 传入完成事件，使符合归属条件的 Codex 回合可显示订阅额度，并为 Windows PM 路径明确子进程输出解码（#518/#497）。Windows 现场的 `source_digest` 拒绝原因仍在核验，精确源码校验保留。验收证据与边界见[发行说明](docs/release-notes-v5.0.21.md)。

V5.0.11 为固定 Hermes `9b904dcc22` 增加 admission 完成交接与首个展示策略的归属核验（#471）。安装适配限定为已有官方 PM generation、HFC 已启用且 `allow_tool_override: false`、schema2 member 无 observer marker 的前态；SDK 须不存在或为官方 PM 管理的 1.7.5。全新安装、旧 v1 receipt、缺失或 true 的 flag、手装 SDK 1.6.8 等前态仍提前拒绝。候选验收和恢复/卸载范围见[发行说明](docs/release-notes-v5.0.11.md)，以正式 Release 为准。不要删除保护记录或手改 Hermes 源码绕过检查。

V5.0.10 处理已核验的异步完成交接、终局确认竞态，以及配置恢复时保留用户无关编辑的问题（#469/#470，并补充 #451 诊断）；验收记录和现场限制见[发行说明](docs/release-notes-v5.0.10.md)。

V5.0.9 修复原生 admission 身份、Windows 字节 I/O 与配置子进程隔离、历史 PM wheel 恢复及固定恢复诊断（#451/#459/#462/#463）；验收范围见[发行说明](docs/release-notes-v5.0.9.md)。

V5.0.8合并 PM 外部 wheel 来源保护与迁移安全重绑，并处理实际 PM 启动目录和官方镜像配置写入兼容（#458/#459/#462）；验收进度与限制见[发行说明](docs/release-notes-v5.0.8.md)。

V5.0.7 针对 Hermes v0.22.5 安装兼容、思考/工具回调及终局交接诊断；验证进度和边界见[发行说明](docs/release-notes-v5.0.7.md)。

V5.0.6 将三平台安装包收进各自的版本化顶层目录，修复旧 tar 包根条目可能改写解压目标目录权限的问题（[#454](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/454)）。解压后先进入 `hermes-feishu-card-v5.0.6-linux/`、`hermes-feishu-card-v5.0.6-macos/` 或 `hermes-feishu-card-v5.0.6-windows/` 再运行安装器；归档与实际解压门禁见[发行说明](docs/release-notes-v5.0.6.md)。


V5.0.4 为 eligible legacy 安装补齐可选 `output_rate`，修复已核验 Session Authority 跨 Task 投递后的完成卡收尾，并将精确 Preflight/压缩完成提示接入 15 秒撤回。生成速率默认关闭，未知源码保留 Hermes 原生交付。见[发行说明](docs/release-notes-v5.0.4.md)。

V5.0.2 修复已知中英文 busy 回执和中文裸压缩提示的自动撤回。排队、子代理降级排队说明、onboarding 指南与持续 Working 心跳保持原行为，未知翻译保留原生路径。见[通知生命周期](docs/wiki/notice-lifecycle.md)。

V5.0.1 支持 Hermes 0.22.x 的继承式 completion 与审批 renderer 接点，固定源码回归覆盖 `297552a9` 和 `7bda2a33`。PM 管理的安装会将精确 HFC wheel 登记为持久依赖，供后续环境代次继续安装；实现边界、卸载和验证范围见[维护指南](docs/wiki/maintenance-guide.md#hermes-022x-与-pm-依赖登记)。

### 兼容模式适用场景

| 你关心的事 | 卡片里的体验 |
| --- | --- |
| **知道任务有没有在推进** | 实时显示当前工具动作、过程记录和答案；区分运行、等待、失败与完成 |
| **少打字，也少刷屏** | 审批、澄清支持按钮或表单；系统提示集中展示，减少重复消息 |
| **长回答读得清楚** | 正文与思考/工具过程分区，支持 Markdown、代码和表格；可选阅读预设 |
| **交互前后内容连贯** | 审批后按实际输出创建续答卡，保留此前正文和操作回执 |
| **适配自己的使用方式** | 支持私聊、群聊、话题、多 bot / 多 profile；指定会话可使用原生消息 |
| **出问题有线索** | 提供状态检查、兼容性诊断、安全修复和恢复命令 |

`/model` 与 Hermes CLI 使用同一 Provider/模型列表，按 **Provider → Model** 两级选择；`/resume` 可选择历史会话。页脚可显示模型、耗时、Token 和上下文用量，具体字段取决于 Hermes 提供的数据。

<img alt="Sidecar Python 3.9+" src="https://img.shields.io/badge/Sidecar%20Python-3.9%2B-3776AB?style=for-the-badge&logo=python&logoColor=white"> <img alt="Native plugin and legacy sidecar" src="https://img.shields.io/badge/Runtime-Plugin%20%7C%20Sidecar-7C3AED?style=for-the-badge">

## 从 V4.x 升级到兼容模式

**已有机器人不必重新创建。** 沿用实际 Hermes 目录、配置文件、凭据文件和 profile；不要把示例路径直接套到分离 HOME、Docker 或多实例环境。

1. 记下当前 HFC / Hermes 版本及服务启动方式，备份现有配置、`.env` 和安装器恢复资料。等任务结束，使用原服务管理器停止 Gateway、Desktop 和 sidecar。
2. 等 tag 正式发布后，使用下面的脚本固定安装 `v6.3.1`，继续传入原来的配置与凭据路径。安装器会检查旧安装的来源与兼容性。
3. 如果诊断要求先恢复旧 hook，按其给出的官方 `restore` 命令处理后重装。未知源码漂移应停止并排查，不手改 `gateway/run.py`，不删除 manifest 或 backup 强行继续。
4. 需要新版任务布局时合并上面的两行配置；其余凭据、路由、原生表格和阅读预设按原配置保留。
5. 按安装输出恢复原服务管理器，重启 Gateway / Desktop，运行 `status`、`doctor --explain` 和 `card-config --running`，再给机器人发一条消息确认卡片和 footer。

macOS / Linux 示例（先把路径改为你当前安装所用的值）：

```bash
export HERMES_DIR="$HOME/.hermes/hermes-agent"
export HFC_CONFIG="$HOME/.hermes/config.yaml"
export HFC_ENV_FILE="$HOME/.hermes/.env"
curl -fsSL https://raw.githubusercontent.com/baileyh8/hermes-feishu-streaming-card/v6.3.1/install.sh | bash -s -- --version v6.3.1 --config "$HFC_CONFIG" --env-file "$HFC_ENV_FILE"
```

Windows、Docker、分离 HOME 的完整步骤，以及验证与回退方法，见 **[V4.x → V5 升级指南](docs/upgrade-v4-to-v5.md)**。升级 HFC 与升级 Hermes 是两件事；飞书 `/update` 不能当作本插件的版本升级命令。

## 快速安装

**准备好：** 已安装的 Hermes Agent、Python 3.9+，以及已接入 Hermes 的飞书/Lark 机器人（App ID / App Secret）。初次接入、权限与环境说明见[安装手册](README-install.md)。

**macOS / Linux**

```bash
curl -fsSL https://raw.githubusercontent.com/baileyh8/hermes-feishu-streaming-card/main/install.sh | bash
```

**Windows PowerShell**

```powershell
irm https://raw.githubusercontent.com/baileyh8/hermes-feishu-streaming-card/main/install.ps1 | iex
```

脚本默认解析最新稳定 Release，安装到 Hermes 使用的环境，读取或提示凭据并写入本地 `.env`，再完成配置、hook 安装和 sidecar 启动。已有包也可手动运行整合安装器（将路径替换为实际路径）：

```bash
python3 -m hermes_feishu_card.cli setup --hermes-dir ~/.hermes/hermes-agent --config ~/.hermes/config.yaml --yes
python3 -m hermes_feishu_card.cli status --config ~/.hermes/config.yaml
python3 -m hermes_feishu_card.cli doctor --config ~/.hermes/config.yaml --hermes-dir ~/.hermes/hermes-agent --explain
```

按安装输出启动或重启 Hermes Gateway，再给机器人发一条消息，确认卡片能从运行态更新到最终答案。`status` 表示服务状态；实际发卡仍需这一步确认。

- **Linux：** systemd user manager 与 linger 就绪时，`setup` 默认启用常驻服务；否则警告后临时启动。`--transient` 可显式选择临时运行。
- **macOS：** 默认临时运行，`enable` 不支持 macOS。登录自启动可自行配置 LaunchAgent，以 `RunAtLoad=true` 执行一次 `start`，不要设置 `KeepAlive=true`。详见[安装安全](docs/installer-safety.md)。
- **Docker：** 在已有 Hermes 容器中，使用仓库内的安装脚本：

```bash
export FEISHU_APP_ID=cli_xxx FEISHU_APP_SECRET=xxx HFC_VERSION=v6.3.1
bash install-docker.sh
```

默认 `HERMES_DIR=/opt/hermes`、`HFC_CONFIG=/opt/data/config.yaml`、`HFC_ENV_FILE=/opt/data/.env`。详见[容器安装](README-install.md)与 [Compose 示例](docker-compose.example.yml)；示例不是官方镜像。

## 配置方法

卡片上哪些区域能改、有什么限制，见[卡片配置地图](docs/user-guide.md#卡片上能改什么)。先选阅读预设，不要整段复制示例；同层显式字段会覆盖预设。

`setup` 会准备配置。需要手动调整时，参考 [config.yaml.example](config.yaml.example)，编辑安装时选中的 `--config` 文件；不要直接覆盖已有 Hermes 配置。

### 1. 开启 Hermes 流式输出

在 Hermes 配置中设置 `streaming.enabled`，使用 edit transport：

```yaml
streaming:
  enabled: true
  transport: edit
```

不要设置 `display.platforms.feishu.streaming: false`；不要把 `display.show_reasoning` 当作插件必需开关。HFC 直接处理流式思考与答案。

### 2. 配置凭据与卡片

最小配置示例（凭据优先放 `.env`）：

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
  table_overflow_mode: compact
  native_tables: false
  footer_fields: [duration, model, input_tokens, output_tokens, context]
bindings:
  native_chats: []
integrity:
  mode: safe
service:
  manager: auto
```

`card.width_mode` 支持 `default`、`compact`、`fill`（自适应聊天窗口宽度），仅作用于 JSON 2.0 卡片；默认保持原布局，支持 profile/bot 覆盖，显式 `default` 可重置继承值。JSON 1.0 审批卡不变，最终尺寸仍由客户端决定。详见[卡片宽度配置](docs/user-guide.md#卡片宽度)。

`card.native_tables`（默认 `false`）把正文 Markdown 表格渲染成飞书卡片原生 `table` 组件：列宽按内容计算，`row_height: auto` 让长内容换行而不是被单元格末尾省略。无法用原生组件表示的表格、以及因此超出卡片预算的整卡，都会回退到 Markdown 布局。详见[正文表格](docs/user-guide.md#正文表格)。

`card.over_limit`（默认 `native`）决定终态答案在所有卡内降级后仍超出安全预算时的策略：`native` 保持既有 limit handoff（占位卡＋全文走 Hermes 原生消息）；`segmented` 在终态投递主卡（开头正文＋统计＋可折叠过程面板）后追加**少量**编号续卡（「续 i/N」，每张都经预算校验），定位是「一张卡装不下、出文档又太重」的中间段，张数有硬上限——超长内容保持 native handoff，由文档/原生投递承载全文而不是刷屏。流式期间仍是单张实时卡；任一续卡切分不可行或投递失败时整体回退既有 native handoff，不产生静默截断。

配置同目录的 `.env`：

```dotenv
FEISHU_APP_ID=cli_xxx
FEISHU_APP_SECRET=xxx
FEISHU_CONNECTION_MODE=websocket
FEISHU_HOME_CHANNEL=oc_xxx
```

优先级：YAML < 配置同目录 `.env` < `--env-file` 显式文件 < 进程环境。`setup` / `start --env-file ...` 读取选定文件，不自动回退到全局 `.env`。缺凭据会报告 degraded / noop，不会真正发卡。

### 3. 选择阅读方式（可选）

```yaml
card:
  reading_preset: task
  timeline_expanded: false
```

| 预设 | 适合的阅读方式 |
| --- | --- |
| 缺省 / `classic` | 保持现有展示方式，过程面板折叠 |
| `focused` | 重点看答案；思考放在面板，正常完成后精简成功工具行 |
| `detailed` | 展开思考与工具过程，便于追踪任务 |
| `task`（4.7.0 起） | 状态和动作分区、正文优先；V5 过程默认展开，完成后保留历史 |

4.7.0 新增可选 `task` 布局与九种状态的离线预览。启用方式、配置来源和回退见[任务卡片](docs/task-cards.md)。订阅周额度仅在实际使用 `openai-codex` 的 GPT 回合显示，其他模型或来源不明时隐藏。

同层显式字段优先于预设。若从完整示例复制了旧显示开关，预设可能被覆盖；用 `hermes-feishu-card card-config --config <配置路径>` 检查有效值，重启 sidecar 后生效。更多选项见[阅读预设](docs/wiki/reading-presets.md)。

V5 可追加 `--running` 核对进程已加载值，或用 `--minimal-yaml` 生成所选层的精简阅读片段。排障时先用 [`doctor --support-report`](docs/wiki/local-support-report.md) 预览脱敏报告；这些命令不会自动改配置或重启。

| 想调整什么 | 配置 / 文档 |
| --- | --- |
| 实时思考不进入正文 | `card.stream_thinking_to_body: false` |
| 正文只看最新思考 | `card.thinking_body_tail_chars: 2400`（默认 `0` 不截断） |
| 完成后精简成功工具行 | `card.hide_completed_tool_activity: true`，保留异常工具 |
| 群聊不显示进行中的工具命令 | `card.tool_activity: summary` 或 `hidden`（默认 `full`），见[进行中工具信息](docs/wiki/reading-presets.md#进行中工具信息) |
| 进行中副标题带动作表情 | `card.emoji_theme: classic`（📖 读取 / ⌨️ 执行 / 🔍 搜索等，默认 `off` 不显示）；`lobster` 另有标题状态表情 🦞/😵/🛎 |
| 群聊默认不发卡片、个别群例外 | `bindings.default_delivery` 与 `bindings.card_chats` |
| 不同群显示不同 | `card.chat_overrides`，用 `card-config --chat-type/--chat-id` 核对 |
| 字号、页脚与订阅额度 | `card.text_sizes`、`card.footer_fields`；可选 `subscription_usage`、`output_rate` |
| 指定会话使用原生回复 | `bindings.native_chats` 精确匹配；多 profile 在对应 profile 下配置 |
| 多机器人、群聊与 profile | [配置与路由](docs/user-guide.md#配置) |
| 可选 CardKit 流式更新 | [开关与权限要求](docs/wiki/cardkit-streaming.md) |

开发分支：Hermes 0.22.x legacy 安装在核验逐调用 hook 后，通过官方流程启用只观察指标的插件；旧安装需重新执行 HFC install 并重启 Gateway 才获得此数据源。`output_rate` 仍默认关闭，仅依赖完整、精确的逐调用观测，与可能为会话累计值的 legacy 页脚 token 数独立；插件未加载、`plugins.isolation: host`、usage/计时不完整、混合模型/provider 或同 session 轮次归属不明确时隐藏。Hybrid 行为不变。口径与恢复边界见[观测耗时](docs/wiki/observed-timing.md)。

旧配置缺少 `integrity` 时保持 `notify`，不会静默开启自动修复。完整配置及边界见[安全控制与排障](docs/wiki/v4.1-safety-controls.md)。

## 日常使用与排障

| 入口 | 用途 |
| --- | --- |
| 飞书 `/hfc status` | 查看当前会话与群聊绑定状态 |
| 飞书 `/hfc doctor` | 查看诊断与可用的修复操作 |
| CLI `status` / `doctor --explain` | 核对进程、实际加载版本与 Hermes 兼容性 |
| CLI `card-config` | 查看最终生效的阅读配置及来源 |
| CLI `repair` / `restore` | 按诊断修复可验证状态，或恢复原始受管文件 |
| CLI `start --config ...` / `stop --config ...`，`enable` / `disable` | 分别管理临时 sidecar 与 Linux 常驻服务 |

CLI 命令均以 `hermes-feishu-card` 为前缀，并使用实际配置路径。Hermes 升级后先运行 `doctor --explain`，按诊断给出的命令恢复；不要手改安装目录里的 `gateway/run.py`。兼容性取决于实际源码和能力检测，不只看版本号。

兼容模式采用 **sidecar-only** 架构：Hermes 运行任务，安装器管理必要 hook，独立 sidecar 处理卡片状态、投递和更新。更多内容见[使用手册](docs/user-guide.md)、[V5 兼容架构](docs/architecture.md)、[维护 Wiki](docs/wiki/README.md)和[测试说明](docs/testing.md)。

<details>
<summary>More technical documentation / 更多技术文档</summary>

- V6 原生架构与安装 / V6 native architecture and installation：[中文](docs/hfc6.md) · [English](docs/hfc6.en.md)
- V5 兼容侧车架构 / V5 compatibility sidecar architecture：[中文](docs/architecture.md) · [English](docs/architecture.en.md)
- Event protocol / 事件协议：[中文](docs/event-protocol.md) · [English](docs/event-protocol.en.md)
- Installer safety / 安装安全：[中文](docs/installer-safety.md) · [English](docs/installer-safety.en.md)
- Migration / 迁移：[中文](docs/migration.md) · [English](docs/migration.en.md)
- E2E verification / 端到端验收：[中文](docs/e2e-verification.md) · [English](docs/e2e-verification.en.md)
- Release readiness / 发布检查：[中文](docs/release-readiness.md) · [English](docs/release-readiness.en.md)
- Testing / 测试：[中文](docs/testing.md) · [English](docs/testing.en.md)

</details>

</details>

## 近期更新

| 版本 | 重点 |
|---|---|
| [v6.3.1](docs/release-notes-v6.3.1.md) | 定时报告队列投递与安全回退修复。 |
| [v6.3.0](docs/release-notes-v6.3.0.md) | 原生定时结果静态卡片、迁移恢复与 CI 安全改进。 |
| [v6.2.2](docs/release-notes-v6.2.2.md) | Feishu 2.2.5 入站顺序与群权限兼容。 |
| [v6.2.1](docs/release-notes-v6.2.1.md) | Feishu 2.2.3 与群卡片操作权限修复。 |
| [v6.2.0](docs/release-notes-v6.2.0.md) | 终稿重试防重、审批续答与 Hermes 升级兼容检查。 |
| [v6.1.0](docs/release-notes-v6.1.0.md) | 多选续答、长答导航、附件回执与分群配置。 |
| [v6.0.1](docs/release-notes-v6.0.1.md) | 按接口判断兼容性，保留文件写入预览和审批人范围。 |
| [v6.0.0](docs/release-notes-v6.0.0.md) | 新增原生飞书插件和柔雾卡片，保留 V5 兼容安装包。 |
| [v5.0.42](docs/release-notes-v5.0.42.md) | [#570](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/570) · [#573](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/573) · [#580](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/580) · [#584](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/584) · [#585](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/585) |
| [v5.0.41](docs/release-notes-v5.0.41.md) | [#603](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/603) |

更早版本见[历史更新](docs/release-history.md)；完整记录见 [CHANGELOG](CHANGELOG.md) 与 [GitHub Releases](https://github.com/baileyh8/hermes-feishu-streaming-card/releases)。

## 贡献者

v6.3.1 · [yaoge103](https://github.com/yaoge103) 提供定时队列投递[复现 #628](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/628)。

v6.3.0 · [JohnZhong505](https://github.com/JohnZhong505) 提出[原生定时卡片需求 #621](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/621)；[ysun0804](https://github.com/ysun0804) 提供[配置恢复修复 #574](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/574)与验证证据；[#622](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/622) 整合工具依赖及 CodeQL 安全更新。

v6.2.2 · [baileyh8](https://github.com/baileyh8) 验证 Feishu 2.2.5 接入。

v6.2.1 · [baileyh8](https://github.com/baileyh8) 更新上游运行时并补充卡片权限回归。

v6.2.0 · [baileyh8](https://github.com/baileyh8) 改进投递恢复并完成 Mac 飞书实测。[#602](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/602) 更正了历史版本的署名。

v6.1.0 · [baileyh8](https://github.com/baileyh8) 负责原生插件功能迁移、续答统计和飞书桌面验收。

v6.0.1 · [baileyh8](https://github.com/baileyh8) 负责接口兼容和文件审批预览。

v6.0.0 · [baileyh8](https://github.com/baileyh8) 开发原生插件和卡片，hfc-rsi-baileyh8 bot 修正 [CI 回归范围 #614](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/614)。

原生插件复用 [NousResearch Feishu 2.2.5](https://github.com/NousResearch/hermes-official-plugins/tree/d03e252e8e5a3f6d0ab5816e1023a74f5b91f2e5/feishu) 的运行代码，平台接入方式参考了 [HateYouLittle/hermes-feishu-card2](https://github.com/HateYouLittle/hermes-feishu-card2/tree/aab2036b0e244b21f6f430f39aefe2dbab10d697)。

<details>
<summary>展开全部贡献记录</summary>

- v5.0.42 · Cassius0924, wjiemin49-ux
- v5.0.41 · hfc-rsi-baileyh8 bot, ywarmy · 问题报告 [github-liu](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/600)
- v5.0.40 · 报告与诊断 [DMarshall0114](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/592#issuecomment-7804435484) ([#592](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/592)) · 代码实现 hfc-rsi-baileyh8[bot] ([#594](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/594))
- v5.0.34–v5.0.39 · hfc-rsi-baileyh8 bot; v5.0.34 另有 baileyh8、Bailey
- V5.0.33 · jackwude 提交两套动作主题。 [#546](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/546) 感谢 Lite-G 和 ywarmy 在 [#559](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/559) 提供 Linux 和 macOS 原位升级证据。CodeQL 依赖更新来自 Dependabot 的 [#560](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/560)。 感谢 mouyong 提供静默标记截图。 [#536](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/536)
- V5.0.32 · baileyh8 在 [PR #557](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/557) 提交投递修复与回归测试。感谢 github-liu 在 [#556](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/556) 报告后台任务重复回复并提供诊断线索。
- V5.0.31：[baileyh8](https://github.com/baileyh8) 提交 Hermes v0.23.4 兼容、重复原生中间回复去重与 macOS CI 夹具校验修复（[PR #554](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/554)）；感谢 [github-liu](https://github.com/github-liu) 在 [#553](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/553) 报告 Hermes v0.23.4 兼容问题，感谢 [Lite-G](https://github.com/Lite-G) 在 [#552](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/552) 提供重复原生中间回复的配置、截图与复现证据。问题证据与代码作者分开记录，原提交与历史署名保留。
- V5.0.30：[baileyh8](https://github.com/baileyh8) 提交飞书投递与安装恢复修复，以及上游 CI 分片校准。 [PR #550](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/550) · [PR #549](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/549)
- V5.0.29：感谢 [Lite-G](https://github.com/Lite-G) 在 [#500](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/500) 提出按会话类型与单群抑制系统通知卡的场景需求与边界说明。问题证据/建议与代码作者分开记录，原提交与历史署名保留。
- V5.0.28：感谢 [tidytorch](https://github.com/tidytorch) 在 [#540](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/540) 提供跨多节点自管理 PM 升级窗口的 `selection_added: false` 诊断与复现证据，以及 [Dependabot](https://github.com/apps/dependabot) 的 [PR #542](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/542)。问题证据与代码作者分开记录，原提交与历史署名保留。
- V5.0.27：感谢 [0x3st](https://github.com/0x3st) 在 [#537](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/537) 提供 119 文件漂移与 cohort 分析，并在 [#538](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/538) 提交 `pm-0233` 兼容实现；感谢 [mouyong](https://github.com/mouyong) 在 [#535](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/535) 提供后台回执 `NO_REPLY` 截图与时间线证据。问题证据与代码作者分开记录，原提交与历史署名保留。
- V5.0.26：感谢 [Lite-G](https://github.com/Lite-G) 在 [#532](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/532) 提供可复现报告，并在 [#533](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/533) 提交兼容实现。
- V5.0.25：感谢 [leavrcn](https://github.com/leavrcn) 提供 [#529](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/529) 的终局重复投递时序，[nmtlcxb](https://github.com/nmtlcxb) 提供 [#526](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/526) 的 Windows 恢复与 PowerShell 5.1 证据。问题证据与代码作者分开记录，全部历史署名保留。

- V5.0.24：感谢 [lvanwei180-lvan](https://github.com/lvanwei180-lvan) 提供 [#524](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/524) 的 PM 重建现场，[jackwude](https://github.com/jackwude) 提出 [#525](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/525) 审批提示建议，[nmtlcxb](https://github.com/nmtlcxb) 提供 [#526](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/526) 的 Windows 回合反馈。问题证据、建议与代码作者分开记录，历史署名保留。

- V5.0.23：[tidytorch](https://github.com/tidytorch) 提交 [#513](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/513) 的有界分段投递（4 个原提交），[Cassius0924](https://github.com/Cassius0924) 提交 [#508](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/508) 的 mention fallback 身份路由（4 个原提交），[jackwude](https://github.com/jackwude) 提交 [#502](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/502) 的通知最短时长门槛。原提交作者身份保留，历史贡献记录完整。

- V5.0.22：感谢 [Lite-G](https://github.com/Lite-G) 提供 [#520](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/520) 的 main 锚点证据，[ywarmy](https://github.com/ywarmy) 补充 v0.23.1 stable 字节与安装分析；Dependabot 提供 #516/#517 维护提交。问题证据与代码作者分开记录，原提交与历史贡献保留。

- V5.0.21：感谢 [github-liu](https://github.com/github-liu) 提供 [#518](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/518) 的完成卡与额度诊断，[DMarshall0114](https://github.com/DMarshall0114) 提供 [#497](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/497) 的 Windows 安装、编码与复测证据。问题证据与代码作者分开记录，历史贡献保留。

- V5.0.20：感谢 [hnzwx](https://github.com/hnzwx) 提供 [#512](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/512) 的官方 Docker 多 profile 布局、脱敏诊断与源码分析；这是问题证据署名，代码作者以 Git 提交为准。

- V5.0.19：感谢 [lvanwei180-lvan](https://github.com/lvanwei180-lvan) 提供 #507 的安装现场证据，[czh9101-lang](https://github.com/czh9101-lang) 提供 #509 的 NTFS 根因定位与最小复现；问题证据与代码作者分开记录，历史贡献保留。

- V5.0.18：感谢 [Lite-G](https://github.com/Lite-G) 提供 #497 的精确源码定位与复测建议；问题证据与代码作者分开记录，历史贡献保留。

- V5.0.15：感谢 [Lite-G](https://github.com/Lite-G) 提供 #489、#491、#492 定位与 [PR #490](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/490) 的参考实现，[ywarmy](https://github.com/ywarmy) 提供 #495 字节级 writer 数据，[WenhuaXia](https://github.com/WenhuaXia) 提供 #494 受管部署复现记录。问题证据与代码作者分开记录，历史贡献记录保留。
- V5.0.14：感谢 [coder-zhw](https://github.com/coder-zhw) 提供 #441 复测证据、[leavrcn](https://github.com/leavrcn) 提供 #482 报告，以及 Dependabot 提交 #483/#484 工具维护。问题证据与代码作者分开记录。感谢 [Lite-G](https://github.com/Lite-G) 提供 #485 的兼容性报告及 [PR #486](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/486) 的原始实现；原提交作者与历史贡献记录保留。

- V5.0.13：感谢 [Lite-G](https://github.com/Lite-G) 的 #479 报告与分析，以及 [Kevinzz224](https://github.com/Kevinzz224) 的 #478 报告。#479 初始补丁由 Bailey 提供的 ChatGPT 修复会话交付；问题证据与代码署名分开记录。

- V5.0.12：感谢 [Alex-HJY](https://github.com/Alex-HJY) 的 #474 报告、分析和现场补丁证据，以及 [leavrcn](https://github.com/leavrcn) 的 #469 复测与差异定位。问题证据与代码作者分别记录，既有署名保留。
- V5.0.11：感谢 [lv86snorlax](https://github.com/lv86snorlax) 在 [#471](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/471) 提供固定源码、故障报告与源码分析；修复代码作者以 Git 提交为准。既有贡献署名保留。
- V5.0.10：感谢 [leavrcn](https://github.com/leavrcn) 的 #469/#470 报告与分析，以及 [kludgezol](https://github.com/kludgezol) 在 #451 补充多 profile 现场证据。问题证据与代码作者分别记录，此前署名全部保留。
- V5.0.9：感谢 [coytus](https://github.com/coytus) 的 #451 报告，以及 [leavrcn](https://github.com/leavrcn) 在 #451 提供的原生身份对照、复现与候选验证；感谢 [mingyangtech666](https://github.com/mingyangtech666) 的 #463 与 #458 原实现、[mouyong](https://github.com/mouyong) 的 #462，以及 [ywarmy](https://github.com/ywarmy) 的 #459 补充证据；Dependabot 提供 #464/#465/#466。原提交和历史署名保留，问题证据与代码作者分别记录。
- v5.0.8 · 感谢 [mingyangtech666](https://github.com/mingyangtech666) 的 PR #458 提供 PM workspace 外部 wheel 方案；[ywarmy](https://github.com/ywarmy) 在 Issue #459 提供 PM 迁移与配置恢复证据。后续安全事务补充与原始贡献分别保留。 感谢 [mouyong](https://github.com/mouyong) 在 Issue #462 提供 PM 启动目录及官方容器安装对照证据；问题证据与代码作者身份分别记录。
- V5.0.7：感谢 [coder-zhw](https://github.com/coder-zhw)（#456）、[Kevinzz224](https://github.com/Kevinzz224) 和 [ywarmy](https://github.com/ywarmy)（#453），以及 [coytus](https://github.com/coytus)、[Lite-G](https://github.com/Lite-G)、[leavrcn](https://github.com/leavrcn)（#451）提供报告、分析及复测证据；代码作者以 Git 提交为准。
- V5.0.6：感谢 [leavrcn](https://github.com/leavrcn) 提供 [#454](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/454) 的归档元数据问题报告与复现证据。这是问题证据署名，代码作者以 Git 提交为准；全部历史贡献记录保留。
- V5.0.5：修复与 CI 维护由 [baileyh8](https://github.com/baileyh8) 完成（[PR #448](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/448)、[PR #449](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/449)、[PR #452](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/452)）。感谢 [coytus](https://github.com/coytus) 提供 [#451](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/451) 现场报告，以及 [Lite-G](https://github.com/Lite-G) 的源码分析；这两项是问题证据和分析署名，与本次代码作者分开记录。


- V5.0.4：感谢 [Lite-G](https://github.com/Lite-G) 在 #441 提供问题证据并在 [PR #442](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/442) 贡献原始代码；感谢 [Timeral](https://github.com/Timeral) 在 #434 提供现场复测证据。原始代码作者与问题证据分别保留。

- #443：感谢 [JohnZhong505](https://github.com/JohnZhong505) 提供 [Session Authority completion 问题证据](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/443)，以及 [Lite-G](https://github.com/Lite-G) 的补充源码分析。这些是问题报告与分析署名，独立于本轮修复代码作者；全部历史贡献记录保留。

- V5.0.3：感谢 [Lite-G](https://github.com/Lite-G) 在 [PR #436](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/436) 贡献逐调用生成速率，并在 [#437](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/437) / [PR #438](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/438) 提供 Hermes 兼容修复；感谢 [Thxzzzzz](https://github.com/Thxzzzzz) 在 [PR #430](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/430) 贡献交互过期后续答修复；感谢 Dependabot 的 #388、#389、#390、#439。保留原始提交作者和全部历史署名。

- V5.0.2：感谢 [Timeral](https://github.com/Timeral) 在 [#434](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/434) 提供复现与源码定位。

- V5.0.1：感谢 [lanx214](https://github.com/lanx214) 报告 [#428](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/428) 与 [#431](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/431)，感谢 [za8209](https://github.com/za8209) 在 #428 提供 macOS 复现日志与源码定位。这些署名对应 issue 证据，与代码作者分开记录；此前代码与贡献记录全部保留。 感谢 [Lite-G](https://github.com/Lite-G) 在独立 [PR #432](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/432) 提供同类兼容性分析与方案，该 PR 代码未纳入本版。

- #384：感谢 [lanx214](https://github.com/lanx214)、[Lite-G](https://github.com/Lite-G) 与 [7360403-coder](https://github.com/7360403-coder) 提供分离 HOME、共享源码与 NAS 容器的复现及诊断证据。

- [yulong-ge](https://github.com/yulong-ge) 在 [#382](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/382) 提供 PM 托管环境安装失败的复现与诊断证据。

- V4.7.7: [ywarmy](https://github.com/ywarmy)（[PR #391](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/391)）贡献原生表格实现与 API 验收证据，保留原始提交作者。
- V4.7.3: [lanx214](https://github.com/lanx214)（#378）提供性能故障证据；[ywarmy](https://github.com/ywarmy)（#372）提供现场复测和恢复文档建议。
- V4.7.2: [Nevoker](https://github.com/Nevoker) ([PR #373](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/373)); [DaveWang888](https://github.com/DaveWang888) (#375), [ffdxdynotable](https://github.com/ffdxdynotable) (#374), [ywarmy](https://github.com/ywarmy) (#372), [jackwude](https://github.com/jackwude) (#370). 分别贡献 Python 3.14 修复、故障证据和配置引导建议；保留原提交作者。

- V4.7.1：[baileyh8](https://github.com/baileyh8) 根据用户提供的日志修复命令确认回调，见 [PR #371](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/371)；报告者尚未提供可公开署名。

- V4.7.0：延续 [jackwude](https://github.com/jackwude) 在 [#328](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/328) 和 [leavrcn](https://github.com/leavrcn) 在 [#333](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/333) 提出的阅读体验需求。本轮提交作者为 [baileyh8](https://github.com/baileyh8)；保留全部历史代码作者、方案和现场证据记录。

- V4.6.13: 感谢 [ffdxdynotable](https://github.com/ffdxdynotable) 在 [#367](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/367) 报告控制 token 的命令行暴露，提供 Termux 现场证据与私有文件方案。

- V4.6.12: 感谢 [cbatbj](https://github.com/cbatbj) / chenbing1 通过 [PR #351](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/351) 贡献分层卡片宽度配置与回归测试，保留原始提交和全部历史贡献。

- V4.6.11：感谢 [leavrcn](https://github.com/leavrcn) 在 [#362](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/362) 提供长思考复现与尾部窗口补丁方案；感谢 [mouyong](https://github.com/mouyong) 的 [#361](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/361) 后台等待现场证据，以及 [Dependabot](https://github.com/apps/dependabot) 的 [PR #363](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/363)。保留代码作者与全部历史贡献记录。

感谢每一位提供代码、方案、问题复现与现场验证的贡献者。历史署名与关联 PR / Issue 完整保留在下方。


- V4.6.10: [Nevoker](https://github.com/Nevoker) (PR #355), [shichenshuo-star](https://github.com/shichenshuo-star) (PR #358); [leavrcn](https://github.com/leavrcn) (#359), [lanx214](https://github.com/lanx214) (#352), [kite40](https://github.com/kite40) (#353), [ywarmy](https://github.com/ywarmy) and [mslchy](https://github.com/mslchy) (#354), [Love4yzp](https://github.com/Love4yzp) (PR #355 deployment evidence). 保留 PR 原始代码作者；感谢问题报告者的复现与诊断证据。

- V4.6.9: 感谢 [cainiaozp](https://github.com/cainiaozp) 在 [#348](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/348) 提供群聊并发复现与根因线索；感谢 [mouyong](https://github.com/mouyong) 在 [PR #349](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/349)提供紧凑单选布局实现与测试，保留原始代码作者。

- V4.6.8：感谢 [coder-zhw](https://github.com/coder-zhw) 的 [PR #347](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/347)，提供 macOS 安装、未知 pidfile 与登录启动提示的现场分析、实现和回归测试。
- V4.6.6: 感谢 [mouyong](https://github.com/mouyong) 在 [PR #338](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/338) / [PR #339](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/339) 的通知、阅读与审批方案，以及 [#337](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/337) / [#340](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/340)的现场证据；本版以投递确认、有界清理和保留默认的方式适配，保留真实代码署名。 同时感谢 [tidytorch](https://github.com/tidytorch) 的 [PR #342](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/342) 延迟交互确认修复；保留原作者提交，并补强总等待预算与真实 HTTP 丢响应回归。
- V4.6.4：感谢 [sthnow](https://github.com/sthnow) 在 [#335](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/335) 提供冷启动按钮与交互后排序证据，以及补丁作者 **babypanda** 的 eager-hook 实现；适配部分保留 `Co-authored-by`。感谢 [mouyong](https://github.com/mouyong) 的 [PR #331](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/331) 续答与通知生命周期方案、代码贡献及 [#330](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/330) 提交前验证需求；本轮按子项吸收，不等于整 PR 合并。可选阅读预设继续回应 [jackwude](https://github.com/jackwude) 的 [#328](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/328) 与 [leavrcn](https://github.com/leavrcn) 的 [#333](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/333)。保留以下全部历史贡献记录。
- V4.6.3：感谢 [leavrcn](https://github.com/leavrcn) 的 [#333](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/333) 长思考复现与配置建议；适配 [mouyong](https://github.com/mouyong) 的 [PR #331](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/331) 工具排序、耗时与中断用量实现，保留代码署名；通知撤回等其余改动仍独立审查。
- V4.6.2：感谢 [jackwude](https://github.com/jackwude) 提出 [#328](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/328)，并补记其对 4.6.1 [#329](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/329) 的复现贡献；[mouyong](https://github.com/mouyong) 在 [PR #331](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/331) 提供 `hide_completed_tool_activity` 配置方案。本版仅适配这一功能，保留默认显示并覆盖 completed/failed；#331 其余改动仍待审查。
- V4.6.1：感谢 [mouyong](https://github.com/mouyong) 的 [PR #325](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/325) 与 [#326](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/326) 定位，保留原始提交。
- V4.6.0：感谢 [mouyong](https://github.com/mouyong) 的 [PR #310](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/310) 新增修复及 [#320](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/320) 现场证据；[zhangzq](https://github.com/zhangzq) 提供 [#319](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/319) 结构化思考诊断；[qqqq560204-maker](https://github.com/qqqq560204-maker) 定位 [#323](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/323) 自定义 profile 撤回路由。保留 PR 原作者。
- V4.5.1–V4.5.2：感谢 [mouyong](https://github.com/mouyong) 的 [PR #310](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/310)，以及 #282、#304、#305、#307、#311–#314、#318/#321 的现场反馈、复测及排队结果、心跳撤回修复；[lanx214](https://github.com/lanx214) 的 [Issue #316](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/316) 和 [PR #317](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/317) 提供 Hermes clarify 抽取兼容修复；[qqqq560204-maker](https://github.com/qqqq560204-maker) 与 [7360403-coder](https://github.com/7360403-coder) 在 [Issue #306](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/306) 提供 CardKit 300301 诊断线索。两项 PR 保留原始提交作者，维护者补充安全边界与回归验证。#282 已按报告者意愿关闭，未认定手机问题已修复。

- V4.4.5–V4.4.6: [tidytorch](https://github.com/tidytorch) (#286/#291), [Jentlezhi](https://github.com/Jentlezhi) (#292), [sp960817](https://github.com/sp960817), [Cyber-Yichen](https://github.com/Cyber-Yichen), [shichenshuo-star](https://github.com/shichenshuo-star), [ywarmy](https://github.com/ywarmy) (#288/#294/#296), [7360403-coder](https://github.com/7360403-coder) (#298), [mouyong](https://github.com/mouyong) (#276/#280/#282/#289/#301). 感谢代码、测试和现场证据；保留 #291/#292 原始提交作者身份。
### V4.4.3
- [mouyong](https://github.com/mouyong)：[#268](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/268) 的 multiplex 生产反馈与 [#269](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/269) 的空 timeline 体验建议。#268 尚待报告者真实多 bot 环境复验。
### V4.4.2
- [ywarmy](https://github.com/ywarmy): [#261](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/261), Hermes 0.21 completion-marker report.
- [Ricadre](https://github.com/Ricadre): [#265](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/265), stale integrity migration reproduction.
- [mouyong](https://github.com/mouyong): [#83](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/83), [#263](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/263), [#264](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/264), [#266](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/266), Docker/source-only and multiplex evidence; [#258](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/258), approval readability feedback.
### V4.4.1
- [liooil](https://github.com/liooil)：[PR #257](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/257) 提供 Hermes facade 拆分适配实现；[Clarence-G](https://github.com/Clarence-G)：[PR #251](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/251) 提供话题后续投递、queue/redirect 与 cron 相关修复。原始代码提交和作者身份予以保留。
- [mouyong](https://github.com/mouyong)：[#83](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/83)、[#252](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/252)、[#253](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/253)、[#258](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/258)、[#259](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/259) 的单进程 profile、话题和阅读体验反馈；[shiboyumm](https://github.com/shiboyumm)：[#83](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/83) 最初的配置问题；[Boer2333](https://github.com/Boer2333)：[#250](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/250) 的 provider 展示需求。
- [sp960817](https://github.com/sp960817)：[#254](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/254)、[Kevin32623](https://github.com/Kevin32623)：[#255](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/255)、[shichenshuo-star](https://github.com/shichenshuo-star)：[#256](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/256) 的 Hermes 0.21 兼容性报告；[hnzwx](https://github.com/hnzwx) 与 [leavrcn](https://github.com/leavrcn)：[#254 的复现与兼容性审查](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/254)；[micah928](https://github.com/micah928)：[#73](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/73) 的历史无卡片诊断证据，该环境仍待新版复测。
- Dependabot 提供 [PR #247](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/247) 和 [PR #248](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/248) 的 CodeQL 依赖更新。
- 历史署名补全：[lanx214](https://github.com/lanx214) 在 [Issue #240](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/240) 提供 Linux 复现（[V4.3.7](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v4.3.7)）；[Lite-G](https://github.com/Lite-G) 报告、复现、测试并实现 [PR #235](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/235) 的 Feishu edit fallback 修复（[V4.3.5](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v4.3.5)）；[lyp88997](https://github.com/lyp88997) 提供 toast-only `200673` 修复方向及跨环境更新观察（[V4.3.2](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v4.3.2)）。这些是此前版本的贡献，本轮恢复遗漏的历史署名。

这里同时记录代码、PR 方案、Issue 复现和真实环境复测贡献。GitHub 的 [Contributors](https://github.com/baileyh8/hermes-feishu-streaming-card/graphs/contributors) 图按进入 Git 历史的 commit 统计；只提供 Issue、评论、日志或复测证据的贡献者可能不会出现在图中，但仍在这里保留署名。

- [gischuck](https://github.com/gischuck) - [PR #12](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/12) Accept-Encoding 修复；[PR #76](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/76) 思考与工具 timeline 体验建议与实现探索
- [fengs2021](https://github.com/fengs2021) - [PR #17](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/17) 锁架构优化与更新间隔改进
- [colinaaa](https://github.com/colinaaa) - [PR #87](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/87) WebSocket `interaction.select` clarify/approval 卡片交互支持；[PR #88](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/88) 话题群 `message_id` 复用下第二轮消息新卡片修复；[PR #91](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/91) cron 结果回到飞书话题群原线程的 `thread_id` 路由修复
- [zayn-0101](https://github.com/zayn-0101) - [PR #77](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/77) cron `deliver=origin/all` 路由意图卡片投递修复；[PR #196](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/196) 非阻塞 slash-confirm；[Cassius0924](https://github.com/Cassius0924) - [PR #199](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/199) 多选与自定义回答表单
- [Zanetach](https://github.com/Zanetach) - [PR #84](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/84) / @Zanetach：卡片 progress-status 路由与 `.env` 白名单扩展的 profile 环境支持（V3.9.0）
- [colinaaa](https://github.com/colinaaa) - [PR #93](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/93) 打断任务后将旧卡片可靠收束为终态；[PR #97](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/97) 保留完整完成答案（V3.9.1）
- [wjiemin49-ux](https://github.com/wjiemin49-ux) - [PR #52](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/52) loopback 健康检查代理问题的诊断与修复方向（V3.9.1 采用）
- [colinaaa](https://github.com/colinaaa) - [Issue #94](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/94) 裸 `/resume` 原生会话选择器的需求、交互流程与安全边界（V3.10.0）
- [charles5g](https://github.com/charles5g) / jackmim - [PR #98](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/98) 模型选择回调异步化、原卡片状态更新与 footer 语义色创意；主线实现补充 HTML 转义并保持布局不变（V3.9.1–V3.10.0）
- [tianqiii](https://github.com/tianqiii) - [Issue #107](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/107) Codex 订阅配额 footer 的需求、Hermes 原生接口方案与展示格式（V4.0.2）
- [sthnow](https://github.com/sthnow) - [Issue #110](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/110) Markdown 代码中的 `MEDIA:` 字面量误解析复现、根因与期望边界（V4.0.4）
- [zkyken](https://github.com/zkyken) - [Issue #112](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/112) lark SDK 预绑定 callback 下交互按钮失效的日志、根因线索与修复方向（V4.0.4）
- [ShakuOvO](https://github.com/ShakuOvO) / [blakejia](https://github.com/blakejia) - [Issue #106](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/106) 与 [#111](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/111) 图片回答灰色正文重复的报告、复测与截图（V4.0.1–V4.0.3）；另感谢 [blakejia](https://github.com/blakejia) 在 [#115](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/115) 提供 Gateway venv 旧版本证据、完整升级步骤与复测指标（V4.0.5）；感谢 [nasvip](https://github.com/nasvip) / [hzy](https://github.com/hzy) / [lRoccoon](https://github.com/lRoccoon) 贡献 V4.0.6 的 Hermes 升级恢复复现、background 通知卡片实现，以及 Hermes 0.18.x completion hook 生产诊断与修复；V4.0.7 继续感谢 [nasvip](https://github.com/nasvip) 的 [Issue #125](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/125) systemd/Python 环境完整证据，以及 [hzy](https://github.com/hzy) 的 [PR #124](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/124) 自我改进通知卡片实现与回归测试；V4.0.8 感谢 [zyq2552899783-lgtm](https://github.com/zyq2552899783-lgtm) 报告 [Issue #127](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/127) 的 cron 附件只显示文件名问题；V4.0.9 感谢 [Jasonsun77](https://github.com/Jasonsun77) 在 [Issue #130](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/130) 提供 Linux crash-loop A/B、完整时间线、SDK 版本与上游 reconnect 关联证据
- V3.4–V3.8 历史 PR：感谢 [wzgrx](https://github.com/wzgrx)（PR #30/#35/#36/#38）、[zsfjim](https://github.com/zsfjim)（PR #33）、[atop0914](https://github.com/atop0914)（PR #42）、[0269chaoup](https://github.com/0269chaoup)（PR #49）、[dominofeng-maker](https://github.com/dominofeng-maker)（PR #50）、[coder-zhw](https://github.com/coder-zhw)（PR #51）、[x-giraffee](https://github.com/x-giraffee)（PR #54）、[jackwude](https://github.com/jackwude)（PR #72）与 [bestkxt](https://github.com/bestkxt)（PR #85）提交版本检测、进度事件、cron/话题路由、session 回收、配置、Hermes venv、同步脚本与投递策略方案；感谢 [Thomas0x1f](https://github.com/Thomas0x1f) 的 PR #143 多选交互探索。部分方案由主线以更严格边界重新实现，并非全部逐字合并。
- V4.0.10–V4.0.21：感谢 [tianxia3111](https://github.com/tianxia3111)（Issue #133/#153/#155）、[nasvip](https://github.com/nasvip)（Issue #136）、[ati121](https://github.com/ati121)（Issue #141/#142）与 [Cassius0924](https://github.com/Cassius0924)（Issue #147）提供 compaction、systemd 凭据、工具展示、长任务重复卡片、notice 投递和内容完整性证据。
- V4.1.x：感谢 [shutdown-awa](https://github.com/shutdown-awa)（Issue #157）、[Redeemer-w](https://github.com/Redeemer-w)（Issue #159）、[Cyber-Yichen](https://github.com/Cyber-Yichen)（PR #156）、[wholegale39](https://github.com/wholegale39)（PR #160）、[dake6767](https://github.com/dake6767)（PR #168）、[foras910521-lab](https://github.com/foras910521-lab)（Issue #169）与 [simon881](https://github.com/simon881)（Issue #171）贡献聊天排除、表格截断、systemd、Hermes 新入口、answer-delta、TurnRunner 与 Windows 迁移的方案或现场证据。
- V4.2.x：感谢 [Cassius0924](https://github.com/Cassius0924)（PR #177/#199/#205/#206）、[mslchy](https://github.com/mslchy)（PR #180/#181）、[ati121](https://github.com/ati121)（Issue #187）、[xingdongcai](https://github.com/xingdongcai)（Issue #188）、[Cyber-Yichen](https://github.com/Cyber-Yichen)（Issue #189）、[createpjf](https://github.com/createpjf)（PR #190）、[Crystalxd](https://github.com/Crystalxd)（Issue #192）、[simon881](https://github.com/simon881)（Issue #193）、[jdysya](https://github.com/jdysya)（Issue #197）、[AnyNice](https://github.com/AnyNice)（Issue #198）、[Timeral](https://github.com/Timeral)（Issue #202）、[chinakids](https://github.com/chinakids)（Issue #208）与 [yuqianma](https://github.com/yuqianma)（Issue #183）贡献话题卡、Windows runner、重复交互、终态正文、Hermes 0.20、引用摘要、旧卡收束、plugin-style runtime 与自启动的实现、复现和复测。
- V4.3.x：感谢 [leavrcn](https://github.com/leavrcn)（Issue #210/#211/#212/#221/#237）、[jsuper](https://github.com/jsuper)（Issue #214）、[nasvip](https://github.com/nasvip)（Issue #215/#244）、[mouyong](https://github.com/mouyong)（Issue #217）、[Timeral](https://github.com/Timeral)（Issue #245）、[Cassius0924](https://github.com/Cassius0924)（PR #213/#220/#228）、[PureWhiteWu](https://github.com/PureWhiteWu)（PR #242）与 [L261173157](https://github.com/L261173157)（Issue #222 / PR #223）贡献 Hybrid runtime、交互状态、常驻服务、升级恢复、授权、话题投递、HTTP proxy 与 callback 重试的关键证据或方案；感谢 [saulgoodmanngabriel](https://github.com/saulgoodmanngabriel) 和 [zhangzq](https://github.com/zhangzq) 在 Issue #216 提供真实 Hermes 0.20 / 飞书 WebSocket 点击与流式恢复证据；感谢 [RanHuang](https://github.com/RanHuang) 的 PR #226 揭示 persistent service identity、systemd `WorkingDirectory` 与 tokenless health 对账缺口。
- 另感谢 [Akes119](https://github.com/Akes119)（PR #184）和 [yaoge103](https://github.com/yaoge103)（PR #185/#186）提交完成通知与 interaction identity 的替代实现。相关补丁没有按原样合入，因为会造成重复完成通知或削弱 profile/sequence fencing，但这些探索仍作为公开技术讨论保留。

</details>

参与开发请先阅读 [AGENTS.md](AGENTS.md) 与[测试说明](docs/testing.md)。提交问题时请附 Hermes/HFC 版本、复现步骤及脱敏日志。

## 安全与 License

兼容模式的侧车默认仅监听 `127.0.0.1`。非回环部署需要显式开启与 HMAC 鉴权，并自行配置 TLS；不要提交 App Secret、token、真实聊天标识或未脱敏截图。详见[安装安全](docs/installer-safety.md)。

[MIT License](LICENSE)。

<details>
<summary>可选服务与赞助披露</summary>

[ScrapingAnt](https://scrapingant.com/?ref=zwq4ngy) 是可选网页抓取服务，不是本插件的依赖。此链接为 Affiliate link；符合条件的首次付费订阅可能为项目带来佣金。

</details>
