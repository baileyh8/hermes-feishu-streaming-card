# 测试说明

[中文](testing.md) | [English](testing.en.md)

## CI 回归范围与耗时

普通 PR 按改动选择 docs、focused 或 full；main 和发布 gate 始终跑 full。完整矩阵保留 Linux Python 3.9–3.14 和 macOS 的全部用例，按耗时拆分为 Linux 十二片、macOS 十片和上游十二片并核对覆盖。单轮目标为 20 分钟内，以实际 workflow 用时为准。隔离方式、required check 和报告说明见[CI 回归分级](wiki/regression-ci.md)。

## 提交前检查（Issue #330）

在当前 checkout 根目录，用实际准备跑测试的 Python 执行：

```bash
python tools/preflight.py --check-only
python tools/preflight.py --suite focused
python tools/preflight.py --suite focused --base origin/main
python tools/preflight.py --suite focused --module runtime --module render
python tools/preflight.py --suite full
```

默认只检查，不运行全量，也不安装依赖、fetch、修改 Hermes 或重启服务。检查包括 cwd 是否属于本 checkout、Python/venv、pytest 依赖、实际包来源和固定 Hermes fixture 的文件摘要。`ready` 只表示检查通过，`pytest.status=not_run` 明确表示还没测试；`--suite` 才会运行真正的 `python -m pytest`，通过后分别检查指定 base 到 HEAD 的已提交差异、未暂存差异和暂存区的 `git diff --check`。

`focused` 默认按相对 `HEAD` 的暂存、未暂存及新增文件选择测试；`--base origin/main` 还包含当前分支已提交改动。删除同样参与选择，重命名按旧路径删除和新路径新增处理；删除的测试会要求明确选择替代矩阵，不能静默略过。也可重复指定 `--module runtime|render|appearance|quota|config|install|process|docs|preflight|ci`。未知改动或没有匹配测试时会提示显式选择模块，不会偷偷扩成全量。聚焦选择只是起点；复杂改动仍按 [维护指南](wiki/maintenance-guide.md) 增加相关矩阵。发布前必须具备精确提交的完整 CI 证据，不要求同时重复一套本地全量。

从 fork 提交 PR 时，先用 `git remote -v` 确认目标仓库。若 `origin` 指向自己的 fork，`upstream` 指向目标仓库，先运行 `git fetch upstream main`，再运行 `git merge-base HEAD upstream/main`。将输出的提交哈希用作上例中 `--base` 的值。预检直接比较指定提交和工作区，目标分支在分叉后的其他改动也可能触发无关测试。浅克隆若找不到共同祖先，请先补全相关历史再重试。

固定源码通过 `HFC_FIXED_TAG_SOURCE_ROOT` 指定，默认与现有测试一致。必须是包含 `.git` 的完整 Git checkout，Git 根目录必须与指定目录一致，HEAD 必须等于仓库内 provenance 的 commit，且暂存区、工作区和未跟踪文件均干净。工具还只读核对 provenance 的 SHA256，不下载、修复或修改该目录。仅解压官方 tag 的 tarball/zip，即使所有摘要相同，也不能替代 Git checkout：native capability 测试需要从它克隆并验证精确 commit。缺失返回 `missing`，摘要不同返回 `digest_mismatch`，没有 Git 信息返回 `git_checkout_required`，目录不匹配返回 `git_root_mismatch`，提交不匹配返回 `commit_mismatch`，本地改动返回 `dirty`。任一未验证状态使 check-only 返回 `incomplete`；需要 fixture 的测试和 `full` 会阻断，不能把缺环境当通过。不需要 fixture 的聚焦测试仍可执行，成功时整体为 `partial`，其 `pytest` 结果单独记录。

每次测试使用独立私有用户 home、HFC state 和 pytest 临时目录。测试子进程清除继承的 `HERMES_*`、`HFC_*`、`FEISHU_*`、`LARK_*` 覆盖，再注入私有 `HOME/USERPROFILE`、HFC state 和指定固定源码 fixture；不强制设置 `HERMES_HOME`、源码或配置路径，默认目标自然落在私有 home，安装测试仍可显式选择自己的目标。固定源码只供显式 fixture 测试读取，不作为默认可写 operations 目标。不会修改全局环境。原始 pytest 输出保存在本机私有日志，位置只写 stderr。stdout 是可分享 JSON，只含来源类别、相对测试路径、计数和退出码，不含绝对私有路径、凭据或原始异常。退出码 `0` 表示所请求检查/测试成功，`2` 表示前置检查不完整；pytest 失败保留它的退出码，详见 JSON 中的 `reason` 与 `pytest.exit_code`。

不要把本机原始日志直接贴到公开 issue；先检查脱敏。这个工具不替代真实飞书、手机/桌面、公开安装和 release 验收。

若报告缺少测试依赖，请在自己选用的开发环境执行 `python -m pip install -e ".[test]"`。完整矩阵需要独立克隆的官方 Hermes `v2026.8.3` Git checkout（含 `.git`，固定 commit `3c27eb6234bf91b8ceee9e9071591b31e9b148cb`），以 `HFC_FIXED_TAG_SOURCE_ROOT` 指向它；准备方式也见 `.github/workflows/tests.yml` 的 `fixed-hermes-fixture`。不要用运行中的 Hermes checkout 代替固定测试源码。

V5.0.7 新增独立 `issue456_0225` 来源，固定提交 `bf0203a794a07aac3ff764972ab9087baa4e4f4e`；保留 v0.22.4 与所有历史来源。官方 writer/PM 使用 `HFC_CONFIG_WRITER_0225_ROOT`，生成的完成/回调契约测试使用 `HFC_UPSTREAM_ISSUE456_0225_ROOT`；未知或漂移来源继续拒绝。

Issue #463 的 `native-windows-463` job 在 Python 3.12/3.14 上运行真实 Windows 字节 I/O、portable restore、PM dependency 和固定未改 family 的 v0.22.5 官方 enable。checkout 使用进程级 `GIT_CONFIG_COUNT=1`、`GIT_CONFIG_KEY_0=core.autocrlf`、`GIT_CONFIG_VALUE_0=false`，不修改 runner 的 global Git 配置；源码、wheel、runtime 和临时路径由 PowerShell/Python 写入 `GITHUB_ENV` 为 Windows 原生绝对路径，随后读回两个固定 SHA、普通 wheel 的每个包资源及 `direct_url.json` 摘要。该 job 的结果才是原生 Windows 验收证据；本机 POSIX 的 handle 语义模拟只证明事务控制流。

## Hermes v0.23.1 精确兼容验证

#520 固定 `3b421578588243f920886e6fe79a6faa87ea026e`。固定上游矩阵显式运行 `test_v0231_admission_sources.py`、`test_v0231_admission_topology.py` 与 `test_v0231_writer_family.py`，提供 `HFC_UPSTREAM_0231_ROOT` / `HFC_REQUIRE_0231_PIN=1` / `HFC_CONFIG_WRITER_0231_ROOT`。普通 full 中的 fixture skip 不构成该版本验收；preflight 会清理这些上游变量，须使用 CI 固定矩阵或记录过隔离环境的等价入口。

官方 v0.23.1 镜像保留和清除 bytecode 两种状态分别核验，并由上游真实迁移到 schema53，不能手改stamp。来源和精确 tag / digest 绑定，未知或不匹配的 image/source 在执行迁移前拒绝。`latest_stable` 仍表示历史 v0.22.4 固定基线，不代表滚动 stable。实际 Gateway/model 与客户端验收另记。

## Hermes v0.23.0 精确兼容验证

#497 固定 `2bd378ed1b8d6bf2192cb26e0a55ff3091e6bd19`，不替换 v0.22.5/v0.22.7 历史来源。CI 通过 `HFC_UPSTREAM_0230_ROOT` 与 `HFC_REQUIRE_0230_PIN=1` 验证 wrapper、admission 源码/绑定与漂移拒绝；`HFC_CONFIG_WRITER_0230_ROOT` 供 writer、普通 wheel 和 PM 安装事务使用。官方 v0.23.0 镜像以 digest 固定，分别验证 preserved/cleared 字节码状态。

这些检查与报告者 Linux/systemd user/split HOME 的真实 Gateway 重启、飞书投递复测分别记录；不把 detect full 或安装成功当作现场 readiness。

## 单元测试

固定上游矩阵在 2026-10-22 更新到 Hermes `v0.22.4`
（`4d04303818b61bf3aa09278af48356315515965b`）与 main
（`4e58c721c8cf9b51c46636ea84ea6a5cb540880a`）。Issue #451 的
`cf4f3a7396814ffcaef69d9af09f7cfdade3ddbe` 和 `rc.2-v0.22.3`
（`f83b4df3ce1ab2ec62f1e0e90f22e0a1db21cb68`）也单独保留。
`tests/fixtures/hermes_upstream_sources.json` 逐文件登记摘要，CI 执行安装、
重复安装、诊断及逐字恢复；新快照须包含 persistence、prepare、hygiene
拆分文件，不能复用旧稳定版的文件集合。

原 `v0.22.2`（`d923a5eb487a17c0a68801bba9ef0f56c81040a8`）与 main
（`0ab43d4f67e41be75f4f6c0fa14a86dbcfd3e5b3`）分别保留为
`baseline_0222` / `baseline_main_0ab`。旧 observer、writer 和 rate 契约继续
绑定这些来源；刷新 latest 不得隐式替换旧测试。channel pin 的已核验
`event.internal or getattr(event, "inherit_channel_pin", False)` 表达式仍保留，
来源重绑定、缺失 tuple 和未知继承条件仍拒绝。

CI 的普通 wheel 子进程对照官方 writer 的准确配置字节，并在旧 `7bda2a`、
v0.22.4 与新 main 上验证 PM A→B 重建及 `site-packages` 来源。
`HFC_REQUIRE_CONFIG_WRITER_CONTRACT=1` 和 `HFC_REQUIRE_PM_GENERATION=1`
使缺失的指定来源、普通 wheel 或解释器成为失败；测试只转发列出的 fixture
变量。这里的源码、私有 HOME 和本机子进程验证不代表真实 Gateway/model、
飞书 API 或客户端验收。

```bash
python3 -m pytest tests/unit -q
```

单元测试覆盖配置加载、事件模型、文本清理、卡片渲染、会话状态、安装器检测、manifest 和 patcher 行为。

## 集成测试

```bash
python3 -m pytest tests/integration -q
```

集成测试覆盖 CLI、doctor、sidecar server，以及基于 fixture Hermes 目录的安装、恢复和卸载流程。

官方 Hermes `v2026.4.23` Git tag 源码已用于人工安装/恢复 smoke；该上游标签没有顶层 `VERSION` 文件，因此安装器会在 `VERSION` 缺失时回退读取 Git tag。真实 Hermes Gateway 进程已配合真实 Feishu 测试应用完成 E2E 验证。

## Hermes hook runtime tests

```bash
python3 -m pytest tests/unit/test_hook_runtime.py tests/integration/test_hook_runtime_integration.py -q
```

这些测试会验证安装后的 Hermes hook 能把 `SidecarEvent` 发送到 mock sidecar，并在发送失败时保持 fail-open。它们只使用 fixture 和 mock sidecar，不访问真实飞书。

## V4.1.0 安全控制回归

```bash
python3 -m pytest \
  tests/unit/test_delivery_policy.py \
  tests/unit/test_text.py \
  tests/unit/test_render.py \
  tests/unit/test_runtime_control.py \
  tests/unit/test_integrity.py \
  tests/unit/test_process.py \
  tests/integration/test_hook_runtime_integration.py \
  tests/integration/test_server.py \
  tests/integration/test_cli_integrity.py \
  tests/integration/test_cli_process.py -q
```

这组测试覆盖 exact/profile-scoped native policy 与签名/重放、fenced-code-safe table compact/truncate、28,000-byte terminal native handoff、`runtime.hello` / `runtime.heartbeat` readiness、strict safe repair、四种 service manager 和 Docker 非 systemd 边界。loopback aiohttp 测试可能需要在允许绑定本机临时端口的环境运行。自动化不能替代真实 card → native → card、七表格、oversized handoff、Hermes upgrade、Linux manager 与普通 Docker Compose 验收。

## V4.0.21 内容完整性回归

```bash
python3 -m pytest \
  tests/unit/test_prepare_completed_answer_issue96.py \
  tests/unit/test_prepare_completed_answer_issue155.py \
  tests/unit/test_hook_runtime.py -q
```

`test_prepare_completed_answer_issue155.py` 锁定 Issue #155：只有显式 `answer -> tool` 边界可以归档答案；`tool -> answer -> completed` 的完成态必须保留完整用户可见答案。`test_v4021_hook_runtime_keeps_image_delivery_and_accepted_notice_in_same_turn` 锁定 Issue #147：匹配媒体文本只抑制一次、原生图片仍投递、accepted notice 不出现 uncertain-delivery warning。2026-07-28 的真实飞书验收已观测到 completion card + native image、两段答案保留在同一完成卡、无匹配原生重复或 uncertain-delivery warning，且候选 runtime 已进入 Hermes venv site-packages 4.0.21；这不宣称截图或桌面/移动端视觉 QA。公开 tagged installer 与 Release assets 仍待 post-tag 验证。

## Sidecar process tests

```bash
python3 -m pytest tests/integration/test_cli_process.py -q
```

该测试会启动真实本机 sidecar 进程，检查 `/health`、`status`、事件接收和 `stop` 清理。测试使用临时 pidfile 目录和 no-op Feishu client，不访问真实飞书。

`/health` 和 `status` 指标由 `tests/integration/test_server.py` 与 `tests/integration/test_cli_process.py` 覆盖，包括 `events_received`、`events_applied`、`events_rejected`、`feishu_send_successes`、`feishu_update_failures` 和 `feishu_update_retries`。更新卡片会验证一次有限重试；创建卡片失败会返回 JSON 错误并清理本地 session，避免盲目重试造成重复卡片。

V3.8.7 增加新版 Hermes 兼容回归：如果首个普通消息事件直接是 `answer.delta`、`thinking.delta`、`tool.updated` 或 `message.completed`，sidecar 应创建初始卡片而不是把事件计入 `events_ignored`。

V3.8.8 增加 Hermes 原生系统提示卡片化回归：`system.notice` 事件应能进入 session timeline 或创建独立提示卡片；Feishu adapter 的 `send` / `edit_message` 拦截在 sidecar 可用时抑制灰色原生文本，在不可用或无法识别时保持 fail-open fallback。

V3.8.9 增加飞书/Lark 话题回复回归：当首张卡片使用原始话题消息 `message_id` 创建，而后续 `tool.updated`、`answer.delta` 或 `system.notice` 使用不同流式 `message_id` 时，sidecar 应通过 `reply_to_message_id` 更新同一张卡片，不新增重复卡片，也不让系统提示回退成外部灰色消息；即使已识别系统提示的卡片投递超时，也应抑制原生灰色文本兜底。

V3.8.10 增加群聊诊断和工具详情回归：`bindings.group_rules` 只作为安全诊断输入，不能泄漏真实 chat/user id；群内 `/hfc status` 应提示 chat binding、fallback/default 路由和 slash command 行为边界；`tool.updated` 应尽量把参数摘要、耗时和失败原因带入紧凑 timeline。

V3.8.11 增加 `/hfc` 原生 unknown 抑制回归：`/commands` 接受 `/hfc status` 后必须先返回 `handled: true`，真实 Feishu/Lark 卡片发送放到后台；patcher 的早期 `/hfc` 拦截必须位于 Hermes 原生 slash fallback 前，避免卡片和灰色 `Unknown command /hfc` 双发。

V3.8.12 增加 issue #82 附件摘要重复 reply 回归：普通 `attachments` 摘要应在卡片完成后抑制原生最终回复；`MEDIA:/tmp/...`、本地文件路径、`files`、`media_files` 和 image/audio/video locals 仍应保留 Hermes 原生文件/媒体投递路径。

## Feishu HTTP client tests

```bash
python3 -m pytest tests/unit/test_feishu_client.py tests/integration/test_feishu_client_http.py -q
```

这些测试使用 mock Feishu server 验证 tenant token、发送 interactive card、更新卡片消息和错误处理，不访问真实飞书，也不需要真实 App Secret。

手动真实飞书 smoke：

```bash
FEISHU_APP_ID=cli_xxx FEISHU_APP_SECRET=xxx \
python3 -m hermes_feishu_card.cli smoke-feishu-card --config config.yaml.example --chat-id oc_xxx
```

该命令会真实发送并更新一张测试卡片。只有在本机环境提供凭据和目标 `chat_id` 时才运行；不要把 App Secret、tenant token 或真实 chat_id 写入仓库。

## 文档测试

```bash
python3 -m pytest tests/unit/test_docs.py -q
```

文档测试只做低脆弱度守卫：确认 README 保留 sidecar-only、`v2026.4.23` 旧版本支持范围和 Hermes `0.13.0+` / `0.14.0` / `0.15.x` / `0.17.x` / `0.18.x` / `0.19.0` / `v2026.5.16+` / `v2026.6.19+` / `v2026.7.1+` / `v2026.7.20` 兼容说明，确认主线文档仍明确 legacy/dual 代码不是 active runtime，并确保事件协议持续声明卡片状态。它不替代人工文档 review。

## E2E visual preview

```bash
python3 tools/generate_e2e_preview.py --output-dir docs/assets
python3 -m pytest tests/unit/test_e2e_preview.py -q
```

生成器会写入 `docs/assets/e2e-card-preview.svg` 和 `docs/assets/e2e-card-preview.json`，用于本地核对 `思考中`、`已完成`、工具调用计数、`</think>` 标签过滤和最终答案覆盖行为。该预览不访问真实飞书，不读取 App Secret。

## Fixture 安装恢复测试

`tests/fixtures/hermes_v2026_4_23/` 是安装器安全测试使用的 Hermes fixture。相关测试会复制 fixture 到临时目录，验证：

- `install` 写入 hook、备份和 manifest。
- `restore` 能恢复原始 `run.py`。
- `uninstall` 能移除本插件拥有的安装状态。
- 用户改动过 `run.py`、备份或 manifest 时拒绝覆盖。

## Doctor

本地检查命令：

```bash
python3 -m hermes_feishu_card.cli doctor --config config.yaml.example --skip-hermes
python3 -m hermes_feishu_card.cli doctor --config config.yaml.example --hermes-dir ~/.hermes/hermes-agent
python3 -m hermes_feishu_card.cli doctor --config config.yaml.example --hermes-dir ~/.hermes/hermes-agent --json
python3 -m hermes_feishu_card.cli doctor --config config.yaml.example --hermes-dir ~/.hermes/hermes-agent --explain
```

当前 CLI 的 `doctor` 需要显式传入 `--config`。`--skip-hermes` 适合仓库内 dry-run；真实安装前应使用 `--hermes-dir` 做只读 Hermes 检测。输出包含 `version_source`、`version`、`minimum_supported_version`、`run_py_exists`、`hook_strategy`、`compatibility`、anchors、`reason` 和 `runtime_import`，不写入 Hermes 文件、备份或 manifest。`--json` 用于 issue/自动化，`--explain` 用于人工排障并会提示是否可运行 `repair --hermes-dir ... --yes`。

自动化矩阵显式覆盖 Hermes `v2026.4.23`、`v2026.5.7`、`v2026.5.16`、`v2026.5.29`、`v2026.6.19+`、`v2026.7.1`、`v2026.7.7.2`、`v2026.7.20`、`0.13.0`、`v0.13.0`、`0.14.0`、`v0.14.0`、`0.15.1`、`v0.15.1`、`0.17.x`、`0.18.0`、`v0.18.0`、`0.18.2`、`v0.18.2`、Hermes 0.19.0 和描述型 `Hermes Agent v0.18.2 (...)` 的 hook strategy。Hermes `0.13.0+`、`0.14.0`、`0.15.x`、`0.17.x`、`0.18.x`、`0.19.0` / `v2026.5.16+` / `v2026.6.19+` / `v2026.7.1+` / `v2026.7.20` 的自动化 strategy detection 应显示 `gateway_run_013_plus`，旧版本 Hermes `v2026.4.23` 到 `v2026.4.x` 应显示 `legacy_gateway_run`。此外，本机真实源码只读验证已在 `v2026.7.20` 上确认 V4.1 patcher 的启动/恢复插入顺序、幂等性与 restore；这不是实际启动 Gateway 或真实飞书 E2E 的通过声明。缺少 `VERSION` 和 `.git` 元数据但存在可验证 `gateway/run.py` anchor 时，应显示 `version_source: gateway anchors`；`VERSION` 存在但不可解析且 anchors 可验证时，应显示 `version_source: VERSION + gateway anchors`。

## 真实飞书联调

真实飞书/Lark 联调只能通过环境变量或本机配置提供凭据，例如 `FEISHU_APP_ID` 和 `FEISHU_APP_SECRET`。不要把 App Secret 写入仓库、测试 fixture、日志样例或文档。

联调完成后建议轮换测试应用凭据，并检查本地日志中没有持久化 secret。

本轮真实联调覆盖：

- 短/中等回答的卡片创建、流式更新和完成状态。
- 工具调用计数显示。
- sidecar 接受完成事件后抑制 Hermes 原生灰色文本。
- footer 元数据展示和异常 token 过滤。
- 同一张飞书卡片连续更新到 16k 中文字符。
- 真实 Hermes 目录 `restore -> install` 循环，最终保持已安装状态。

全量自动化回归命令：

```bash
python3 -m pytest -q -p no:cacheprovider
```

结果以本地或 CI 当次输出为准，不在文档中写死 passed 数量。
