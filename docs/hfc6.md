# HFC 6.3 原生飞书插件安装与回退

[English](hfc6.en.md) · [项目首页](../README.md) · [版本说明](release-notes-v6.3.1.md) · [V5 兼容模式](user-guide.md)

`hfc-feishu` 在 Hermes 内部接收飞书消息，直接发送和更新卡片。平台名仍为 `feishu`，会话、工具执行和审批决定都归 Hermes。安装目录插件无需修改 Hermes 源码，也无需启动 HFC 侧车。

**新装和升级都推荐 v6.3.1 原生插件。** 后续功能和版本更新只在 V6 发布。V5 只为既有侧车环境保留兼容支持。想让 Agent 操作，可直接[复制安装指令](../README.md#交给-agent-安装)。

## 从 V5 迁移

1. 确认目标 profile、机器人和旧侧车的管理方式。用[配置预览](plans/hfc-6.1.0.md)核对分群规则与卡片样式。V6 不会自动导入 V5 的凭据、服务或审批记录。
2. 下载并校验 ZIP。等进行中的任务、审批和投递全部结束，保存原配置和恢复记录，按原有管理方式停止目标 Gateway 和旧侧车，确认侧车不会自动重启。
3. 若 Hermes 源码有受管补丁，用原安装的 [V5 CLI](user-guide.md#cli-命令) 核对 `doctor --explain`，确认目标和恢复记录一致后再按提示执行 `restore`。恢复被拒绝时停止迁移，保留现场。不要手改源码、删除记录或强行覆盖。
4. 确认旧补丁已撤销，再按下文安装到目标 profile。保留官方 `feishu` 目录和访问控制。迁移后在一个测试群核对卡片、工具记录和回复归属。

如果原兼容 CLI 因 #574 已知空映射恢复缺陷拒绝迁移，请先按[兼容安装指引](../README-install.md)核对并更新同一环境的兼容 CLI 至包含修复的正式版本，再重新核对恢复证据。只安装原生 ZIP 不会修复旧 CLI。不能安全确认时停止并保留现场。

## 从 V6 升级

沿用已有配置。先校验新包，等任务、审批和投递结束后停下目标 Gateway。保存配置，把原 `plugins/hfc-feishu` 移到插件搜索目录之外，再把新目录放回原位置。核对插件启用状态后按原方式启动。若升级失败，停下进程，移出新目录，放回原目录并还原本次改动的配置，再启动原服务。

下文命令使用独立测试目录。已有环境按实际 profile 替换路径和启动方式，无需再次运行 `gateway setup`。同一机器人只保持一条接收连接。

[6.1 配置与迁移](plans/hfc-6.1.0.md) · 多选表单、长答分段和附件回执按需开启。先在一个测试群验证，再扩大范围。

## 先确认使用的安装包

| 包的来源 | 兼容方式 |
| --- | --- |
| [v6.3.1 发布页](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v6.3.1) | 一个 ZIP 适用于接口兼容的 Hermes。v6.0.0 的原始 ZIP 仍限定 1.0.4 |
| [当前分支构建](../plugins/hfc6/README.md) | 同一份 ZIP 可以在接口兼容的 Hermes 上加载。插件检查实际用到的接口，没有 Hermes 版本白名单。使用构建生成的配套校验文件 |

v6.3.1 以最新正式 Hermes 1.1.3 的隔离 Gateway 为验收主线，使用 Hermes 1.1.2 复现 #628 的原生 Cron 队列投递问题；实际结果见本版发行说明。版本号仅用于记录测试范围。关键接口不兼容时插件拒绝注册，按下文回退到官方入口。缺少可选展示事件时省略相关信息。文件写入预览、审批人范围按 Hermes 的原始请求核对，不能完整呈现就保留官方卡片。详见 [6.1 功能与限制](plans/hfc-6.1.0.md)。

## 先准备独立测试环境

- 包内带官方飞书插件 2.2.5 的运行代码。本版最新稳定验收环境使用 Hermes 1.1.3 配 `lark-oapi 1.9.0`。历史宿主的验证记录仍在历史发行说明中。平台插件需要在 Hermes 进程内运行，`plugins.isolation: host` 不支持平台注册。不要为此降低共享环境的隔离等级。
- 下文用独立测试机或独立系统账户，专用根目录为 `$HOME/.hermes-hfc6-test`，选择该根目录的 `default` profile。使用未被其他 Gateway 占用的测试应用。只换 profile 仍可能接入已有宿主 Gateway，同一应用的并行长连接还可能分走消息。没有独立环境时，先不要启动下面的 Gateway。
- 先给测试环境配置可用的模型。首次配置机器人时，运行下方的 `gateway setup`，选择 Feishu，跳过常驻服务安装。已有可用的测试机器人就跳过这一步。按[官方飞书指南](https://github.com/NousResearch/hermes-official-plugins/tree/d03e252e8e5a3f6d0ab5816e1023a74f5b91f2e5/feishu)设置事件订阅和卡片回调。凭据 `FEISHU_APP_ID` 与 `FEISHU_APP_SECRET` 只存测试环境，核对 `FEISHU_ALLOWED_USERS` 和群规则。确认当前终端没有继承生产凭据。

```bash
HERMES_HOME="$HOME/.hermes-hfc6-test" hermes --profile default --version
HERMES_HOME="$HOME/.hermes-hfc6-test" hermes --profile default gateway setup
```

用下方命令在前台启动测试 Gateway，到测试群提及机器人，确认官方插件能正常回答。等当前请求全部结束，按 Ctrl+C 退出，确认进程和连接都已关闭。若提示已有宿主或服务，请停止操作，不要加 `--replace` 或 `--force`。

```bash
HERMES_HOME="$HOME/.hermes-hfc6-test" hermes --profile default gateway run
```

## 校验并安装

从 [v6.3.1 发布页](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v6.3.1) 下载 [hfc-feishu-v6.3.1.zip](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/download/v6.3.1/hfc-feishu-v6.3.1.zip) 和 [对应的 SHA-256 文件](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/download/v6.3.1/hfc-feishu-v6.3.1.zip.sha256)，放在同一目录。请保留压缩包，避免浏览器自动解压。下面是 macOS 终端示例，在下载目录执行。

```bash
(
  set -eu
  umask 077
  root="$HOME/.hermes-hfc6-test"
  backup="$root/before-hfc6-v6.3.1"
  target="$root/plugins/hfc-feishu"
  shasum -a 256 -c hfc-feishu-v6.3.1.zip.sha256
  test -d "$root"
  test ! -L "$root"
  test -f "$root/config.yaml"
  test ! -L "$root/config.yaml"
  test ! -L "$root/plugins"
  test ! -e "$target"
  test ! -L "$target"
  mkdir "$backup"
  cp "$root/config.yaml" "$backup/config.yaml"
  unzip -q hfc-feishu-v6.3.1.zip -d "$backup"
  test -f "$backup/hfc-feishu/plugin.yaml"
  test -f "$backup/hfc-feishu/__init__.py"
  mkdir -p "$root/plugins"
  mv "$backup/hfc-feishu" "$target"
  printf 'Installed %s\n' "$target"
)
```

确认校验结果为 `OK`，最后一行是 `Installed` 和目录路径。若任一步失败，先查明原因。已存在的安装或备份会使示例停止，不要直接删除。插件清单应位于 `$HOME/.hermes-hfc6-test/plugins/hfc-feishu/plugin.yaml`，不要多套版本目录。备份包含原配置，请妥善保管。

## 启用柔雾

编辑测试根目录下的 `config.yaml`，将以下字段合并到已有配置。示例只列出 HFC 相关项，请保留其他插件和 `platforms.feishu` 下的机器人配置、访问控制及连接方式。每个顶层键只保留一份。

```yaml
plugins:
  enabled: [hfc-feishu]
  disabled: [feishu, hermes-feishu-card]
  entries:
    hfc-feishu:
      settings:
        card:
          layout: mist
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

- **插件互斥。** 从 `enabled` 移除 `feishu` 和 `hermes-feishu-card`，并把两者都写进 `disabled`，即使没有安装 V5。将 `hfc-feishu` 从 `disabled` 移除并加入 `enabled`。缺少这两项禁用声明或平台已被其他适配器占用时，HFC 会拒绝注册。不要关闭 `platforms.feishu.enabled`。
- **外观。** `mist` 是柔雾，左侧状态标签、右侧耗时，执行过程有浅灰底。`single_line` 是清透，使用小图标和细分隔线。`task` 保留 V5 标题栏，也是未配置或填错时的默认样式。插件读取 `settings`，兼容旧 `config`。修改后重启测试进程，新消息使用新外观。
- **工具。** `tool_progress: "off"` 关闭飞书原生进度行，`tool_activity: full` 让卡片接手。可改为 `summary` 简化运行中的记录，或用 `hidden` 隐藏整轮工具记录。缺少可核实的工具事件时不会补造记录。
- **实时思考。** 默认关闭。需要预览时，在同一个 `plugins` 段设置 `stream_reasoning_deltas: true`，并将 `plugins.entries.hfc-feishu.settings.card.show_reasoning` 改为 `true`。保持 `display.platforms.feishu.show_reasoning: false`。`stream_reasoning_deltas` 影响整个 profile，开启前请核对其他订阅该事件的插件。预览需要正文流和上游可见片段。终稿与 HFC 回执不保留思考原文，飞书可能保留曾收到的内容。

## 定时报告设置

满足条件的定时任务最终结果默认渲染为一张静态卡片。若希望使用宿主原发送方式，在 `plugins.entries.hfc-feishu.settings.cron` 设置 `enabled: false`。见 [Cron 适用范围与安全回退](plans/hfc-cron-native.md)，不要将普通任务、附件或无法核实的路由强行转为卡片。

## 检查是否生效

```bash
HERMES_HOME="$HOME/.hermes-hfc6-test" hermes --profile default plugins list --plain --no-bundled
HERMES_HOME="$HOME/.hermes-hfc6-test" hermes --profile default plugins show hfc-feishu
```

应看到 `hfc-feishu` 的版本为 `6.3.1`，状态为 `enabled`，运行位置为 `Hermes process`。已安装的 `feishu` 和 `hermes-feishu-card` 应为 `disabled`。这些命令只核对目录和配置。确认无误后，用上面的 `gateway run` 命令重新启动测试进程，在飞书检查实际结果。

| 测试 | 预期结果 |
| --- | --- |
| 在测试群提及机器人，请它回复一句话 | 完成后只有一份答案。柔雾卡左上显示“已完成”，耗时不足一秒时右侧留空 |
| 让机器人用已授权的只读工具核对测试文件 | 展开“执行过程”能看到工具和状态。收起后仍能看到可核实的用量。回复很快时，可能只看到终稿 |
| 在已有审批策略下触发一次可安全拒绝的测试操作 | 审批前说明为“状态更新”。核对完整范围，选“拒绝”后原卡变为静态回执，续答与回执分开。回执只表明选择已记录 |

[Mac 飞书实测 · 折叠](assets/feishu-v6-mist-folded.png) · [展开](assets/feishu-v6-mist-expanded.png)

页脚中的 `↑`、`↓` 是整轮去重累计的输入、输出。上下文 `ctx` 取最后一次请求的输入量和模型窗口上限。例如 `ctx 640/1m <1%` 表示最后一次输入 640 个 token，窗口 100 万。模型或用量归属不明时省略对应字段。只有本轮 Codex 账号、模型和提供方与用量快照匹配时，才能显示订阅额度。卡片不估算费用。

**验证范围。** Mac 飞书实测了柔雾卡片更新和页脚、复选自填、文字续答、文件审批、表格翻页和续卡定位。后台审批沿用官方通道。未测试两名真人交错提问、Android 和 iOS。超出卡片容量时优先保留完整答案，必要时交还原生通道。

## 回退或撤销

只想恢复 V5 卡面时，保留插件并改成 `layout: task`，重启测试进程即可。切回官方插件前，先核对没有进行中的请求、待审批或未确认的投递。HFC 的短期回执位于测试根目录的 `hfc6-display/receipts.sqlite`，只供 Hermes 重新认领后核对原发送信息，不能恢复执行或授权。不要清空数据库来消除重试。

等测试进程退出后，确认配置自安装以来没有其他改动，再执行以下命令。若有其他改动，请对照备份手动还原本次改过的字段，保留其他设置。把插件移到 `plugins/` 之外，避免 Hermes 再次发现它。

```bash
(
  set -eu
  umask 077
  root="$HOME/.hermes-hfc6-test"
  backup="$root/before-hfc6-v6.3.1"
  test ! -L "$root"
  test ! -L "$root/plugins"
  test ! -L "$root/plugins/hfc-feishu"
  test -f "$root/plugins/hfc-feishu/plugin.yaml"
  test ! -L "$root/config.yaml"
  test ! -L "$backup"
  test -f "$backup/config.yaml"
  test ! -L "$backup/config.yaml"
  test ! -e "$backup/config-with-hfc6.yaml"
  test ! -L "$backup/config-with-hfc6.yaml"
  test ! -e "$backup/hfc-feishu"
  test ! -L "$backup/hfc-feishu"
  cp "$root/config.yaml" "$backup/config-with-hfc6.yaml"
  mv "$root/plugins/hfc-feishu" "$backup/hfc-feishu"
  cp "$backup/config.yaml" "$root/config.yaml"
)
```

重新运行 `plugins list`，确认恢复了原有官方入口，按原方式启动测试 Gateway 并再问一句。保留备份直到确认收发正常。以上操作不卸载其他插件，也不替换生产 Gateway。

## 来源与许可

插件及展示层采用[本项目的 MIT 许可](../LICENSE)。包内 `upstream/` 来自 [Nous Research 官方飞书插件 2.2.5](https://github.com/NousResearch/hermes-official-plugins/tree/d03e252e8e5a3f6d0ab5816e1023a74f5b91f2e5/feishu)。来源版本和摘要见 `UPSTREAM.txt`。再分发时请保留 `LICENSE`、`upstream/LICENSE` 中的版权声明和许可全文。
