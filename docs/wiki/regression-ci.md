# CI 回归分级与时间预算

单轮完整 CI 的目标为 20 分钟内。这个目标包含 fixture 准备、测试和结果核对；GitHub runner 排队仍计入实际用时。设置 25 分钟的任务超时仅用于限制失控任务，超时不算通过。首次实测前不能宣称已达成目标。

官方配置字节契约使用真实 CLI 与隔离 PM 工具链。该测试给官方命令单独的 90 秒预算，以便验证完整写入后的故障回滚；产品仍使用 30 秒，并拒绝覆盖未知中间配置。故障用例必须证明官方返回成功、计划字节吻合且注入点已到达；提前拒绝不能算作注入成功。诊断匹配实际 bootstrap 参数，超时只输出预算、stderr 字节数与摘要，不输出命令或配置。

## 选择回归范围

`tools/ci_plan.py` 对 PR 的 base SHA 到实际测试 HEAD 做完整路径比较，删除与新增分别计入。不会使用 GitHub API 的截断文件列表，也不会因为路径过滤而漏发 required check。

| 变更 | 自动选择 |
| --- | --- |
| 仅文档、README、AGENTS 等已登记文档 | Python 3.12 的 docs/metadata 检查 |
| 仅涉及已登记的 render、appearance、quota、config 低风险组 | Python 3.12 的相关测试，并带 docs/metadata |
| 事件、身份、交互、投递、安装、进程、依赖、测试或 CI 工具变更 | 完整矩阵 |
| 未知文件、映射缺失、删除的源码、无法比较 base | 完整矩阵或直接阻断；不能退化成空检查 |
| main push、发布 workflow 的 exact commit 输入 | 完整矩阵 |

影响范围取自 `tools/preflight_routes.json`。一个文件同时属于高、低风险组时运行完整矩阵。聚焦 PR 的摘要会记录 `docs` 或 `focused`，这些结果不能当成对应 Python 版本或 macOS 的全量通过证据。人工判断可以扩大范围；真实客户端、Gateway/model 和公开安装验收仍按原规则执行。

## 完整矩阵如何并行

保留 Linux Python 3.9–3.14 各版本的全部 pytest；macOS 3.12 仍运行全部 pytest。Windows portable、SDK、PowerShell、Docker 和 CodeQL 门禁保持原覆盖。

每个 Linux 版本分成十二片，由三个独立 runner 各运行四个 pytest 进程；macOS 分为十片，五个 runner 各运行两个进程。各进程使用独立 Git clone、HOME、HFC state、TMPDIR 和 pytest basetemp；安装测试构建 wheel、写源码和元数据时不会竞争同一个 checkout。只借用 CI 准备的只读固定源码、普通 wheel 和用于创建独立环境的 Python。上游 worker 在自己的私有目录新建 venv，以 `--no-index --no-deps` 安装同一 wheel，不复制旧 prefix 的 launchers，也不写回借用环境。`--system-site-packages` 复用 setup-python base 中已安装的测试依赖；它不继承任意外层 venv 的独有依赖。

Hermes 上游兼容矩阵在 Python 3.12 和 3.13 上各拆十六片，由四个 runner 各运行四个进程。公开仓库的 Ubuntu runner 有 4 核、macOS arm64 有 3 核，硬件基准见[官方资源规格](https://docs.github.com/en/actions/reference/runners/github-hosted-runners#standard-github-hosted-runners-for-public-repositories)；macOS 每台限制两个测试进程，为重复源码解析和安装测试留出 CPU 余量，不增加付费 runner。原来的逐源码安装恢复、官方 plugin 启用/配置字节、loader、rate 与 PM generation 检查分别进入用例集合，不再在单个进程中依次等待。固定上游 SHA、摘要校验、普通 wheel 和真实子进程边界保留。

上游源码清单由 `tools/upstream_fixtures.json` 保留历史路径与完整 commit，并追加独立的 v0.23.1 固定来源。每个 runner 通过 `tools/ci_prepare_upstream.py` 一次批量 fetch 到新建的私有 bare Git store，再创建原路径的 detached worktree；逐项核对 HEAD、工作区、共同 Git 目录及干净状态。固定标签 fixture 仍单独核验。整个步骤要求独占 workspace，未知既有目标或缓存、链接及无法检查的元数据会在写入前拒绝；失败保留本次现场，不删除未知目录。

[CI 41696713164](https://github.com/baileyh8/hermes-feishu-streaming-card/actions/runs/41696713164) 的原串行十九次 checkout 曾消耗 15–24 分钟，导致 25 分钟 job 预算不足；单次恢复仍出现相同准备开销，因此改准备流程。所有源码 pin、环境变量、测试集合、用例超时、job 上限与结果完整性检查保留。批量准备的真实耗时和完整通过状态须以采用该流程的新 CI 为准，不由本地 Git 小样本推断。

`tools/ci_shard.py` 按收集到的完整 node ID 集合分配用例，使用 `tools/ci_durations.json` 中的历史耗时做均衡。耗时文件仅影响调度，不是测试白名单。新增和参数化用例自动进入集合，未登记耗时的用例也会运行。慢用例拆到不同进程，保留每个用例内部的完整安装、故障注入与恢复断言。

`full` 与 `upstream` 使用独立耗时数据。普通 full 中缺少上游 fixture 而跳过的用例，在 upstream 中会执行真实安装，不能沿用它的跳过耗时。upstream 已按 [CI 39729191204](https://github.com/baileyh8/hermes-feishu-streaming-card/actions/runs/39729191204) 的 Linux Python 3.12 JUnit 校准；缺失的 33 例使用同集合已完成的 Python 3.13 耗时乘 1.7 估计，并在耗时文件中单列来源、node ID 和摘要。这些估计只影响调度，不能视为测试通过。

共享可写 fixture 必须保持一个进程所有者。`official_runtime` 会写入 sensor 和 `.pth`：只有 `ci_run` 成功为每个 worker 创建独立普通 wheel prefix 后，才解除消费者的整组分配。内部标志不接受调用者转发；缺少 wheel 或环境创建失败会阻断该 worker，不以共享 runtime 或另一种分片方式继续。未建立独立环境时保留原 bundle。模块结束后仍由原 fixture 清理，普通 wheel 的逐资源字节与来源核验、拒绝覆盖 customization 的断言保持不变。

原有 `pytest (3.9)` 等 required check 名称保留，由结果核对任务产出。核对要求全部计划分片都完成并成功，collection hash 一致，selected 与 completed 相同，分片之间不重复，合起来覆盖完整集合，且每片 commit 与当前 checkout 一致。缺报告、早退、失败或混入另一提交的证据都会阻断。

这些既有 required check 也等待上游矩阵、quality 和 Python 3.14 SDK 检查成功，避免出现 Linux 全量通过、上游已经失败但 required check 仍为绿色的情况；不需要修改分支保护名称。

## 测量与调优

每片保留 JUnit、完整日志、实际耗时和最慢 20 个用例，作为保留三天的 Actions artifact。汇总结果输出最慢分片耗时；同时看 workflow 总用时和排队时间，不能只展示最快的 runner。

最初的耗时提示来自提交 `c78edde08e103d4efe74415d8e63d00ff6ecf664` 的本地完整回归，随后用 [CI 39388642766](https://github.com/baileyh8/hermes-feishu-streaming-card/actions/runs/39388642766) 的六片 macOS 实测数据校准 full 调度。六片覆盖 7,075 个已收集用例，最慢测试进程约 17 分 56 秒，整组从第一个 runner 开始到最后一个结束约 18 分 37 秒。完整 workflow 仍有排队，不能把这个数字写成整轮 CI 用时；这也不是调度校准后的最终实测。源码提交与各 JUnit SHA256 记录在耗时文件中。

此前 full 耗时采用 [CI 39741242119](https://github.com/baileyh8/hermes-feishu-streaming-card/actions/runs/39741242119) 六片及 [CI 39745645764](https://github.com/baileyh8/hermes-feishu-streaming-card/actions/runs/39745645764) 已完成三片 JUnit 的逐用例最大值，补齐新增 admission/source 用例的成本。后一轮 macOS slice 1 的三个进程均在 25 分钟限制时未完成；日志只能界定最后标记附近的用例，不能据此认定具体死锁。改为五个 runner 各两进程，保留十片完整并集、原 required check 和 25 分钟限制。本机 10 核环境的同一安装/doctor 用例在三进程并发时约 49.8 秒、两进程并发时约 48.0 秒，只改善约 3.7%，不支持耗时直接按 2/3 缩放。hosted runner 的改善和十片调度仍须以新一轮 CI 实测确认，不能当作已达到 20 分钟目标。

若连续运行超过 20 分钟，先根据 artifact 判断是排队、单片偏重、单个用例过慢还是 runner 内 CPU/内存争用，再调整分配或优化重复准备步骤。不得通过删断言、缩短必要超时、跳过真实安装恢复或把失败标为允许失败来达标。

本地先跑受影响的聚焦验证；完整 CI 已在同一精确提交成功时，不为同一发布结论再重复一套无新增证据的本地全量。不同提交的结果不能直接复用。当前 tag workflow 仍执行完整矩阵；跨 workflow 的验证结果复用需另有可核对的 commit 与输入证据，不能因改为并行就跳过发布 gate。

V5.0.7 新增固定 v0.22.5 安装、writer 和 PM 用例，上游改为三个 runner 各四进程（12 片），保留逐用例完整并集与既有 required checks。首次运行前，新用例沿用相应 v0.22.4 的耗时作为调度估计；不是 v0.22.5 的实测或通过证据。

### V5.0.7 Linux 超时后的调度校准

[CI 40056689488](https://github.com/baileyh8/hermes-feishu-streaming-card/actions/runs/40056689488) 的 Linux producer 有五个 job 最终取消；其中 Python 3.9 slice 1 虽写出四片完整报告，整个 job 仍被取消；报告完整不能代表 job 成功。六个 pytest 进程没有写出最终 JSON/JUnit。42 个已完成分片没有测试断言失败，实际进程耗时为 756.19–1490.97 秒。Python 3.13 和 3.14 各八片完整覆盖同一组 7,526 个 node ID，因此可以补齐全部节点的耗时提示；不能把缺报告的版本当成通过。Python 3.12 的两个已完成慢片分别用了 1469.74、1411.69 秒，旧权重却都估成约 759.6 秒。

full 权重改用本轮已完成 JUnit 的跨版本逐用例最大值，仅登记不少于 1 秒的用例，短例仍使用 0.05 秒默认值；upstream 数据保持独立。安装/恢复历史源码的单个用例可超过 600 秒，不能只平均分配用例数量。新 full Linux 调度为每版本十二片、三个 runner 各四个 worker；docs 保留三片/三个 worker/一个 slice，focused 保留八片/四个 worker/两个 slice。六个 Python 版本、平台、全部收集用例、原 required check 名称和 25 分钟超时均保留。

按新权重离线重分配，十二片的最长估计为 971.9 秒，另加 fixture、clone、安装和上传时间；八片仍约 1457.9 秒，准备余量不足。十六片约 729.0 秒，但 full workflow 会由原 42 个 job 增至 54 个；十二片只增至 48 个，其中 Linux producer 从 12 个增至 18 个。GitHub 20 job 并发限制下，还必须计算排队和重复准备成本。两 worker 没有本轮 hosted runner 的实测对照；沿用四 worker 的观测耗时作保守估计时，同为十二片需要 36 个 Linux producer，不能声称 worker 减半就使单片耗时减半。本轮工件未记录 CPU 数，不能据此认定具体 CPU 争用倍数。选择十二片/四 worker 是较小的调度变更；上述负载都是估算，尚不代表新 CI 通过或整轮达到 20 分钟目标。

Linux 准备预算依据本轮全部 12 个 producer 的 GitHub job/step 时戳：测试步骤前耗时 15–30 秒，步骤后最多 6 秒。42 个已完成片中，worker 总耗时减 JUnit 用例总耗时最多 35.772 秒；7 个最终成功 job 的测试步骤耗时减最慢 worker 最多 2.330 秒。四项独立最大值保守相加为 74.102 秒，新调度预留 120 秒准备及非 JUnit 预算，留约 46 秒余量；最长片估计加预算约 1091.9 秒。该预算不含 job 启动前排队，不沿用 upstream 的 300 秒环境准备预算，也不是新一轮实测。

### v5.0.22 当前节点诊断

worker 在独立 `.progress` 文件原子记录当前 node、顺序、剩余数与耗时，进程被取消时可留下最后进入的节点。它不与最终 `.json` 报告混用，不能证明用例完成；完整并集、每例一次和实际 commit 门禁仍由最终报告核验。#516 旧日志不足以证明精确卡点或 Ruff 因果，本版不盲增超时、不跳用例，也不宣称根因或20分钟目标已达成。

### v5.0.29 上游分片耗时校准

使用 v5.0.28、v5.0.29 的 main 全量首轮 Python 3.12 JUnit，按用例取成功执行的平均秒数。两次各收集 457 个用例，跳过的用例不参与估时。保留已有条目，新增平均至少 1 秒的用例；未测条目沿用原权重。上游仍分 12 片，每组 4 个独立 worker，每个 job 上限 25 分钟。

在未参与校准的 v5.0.27 Python 3.12 样本上，用同一组实测用例时间回放，最长片从 1,091 秒降至 968 秒。v5.0.29 的 Python 3.13 样本从 912 秒降至 651 秒。这些结果仅计 JUnit 用例耗时，实际排队、安装和整轮耗时仍看新提交的 CI。失败或取消的 job 若能进入上传步骤，会另存按 attempt 命名的诊断工件，保留七天。后续重跑可更新用于汇总门禁的报告，同时保留已上传的失败现场。

[校准样本 v5.0.28](https://github.com/baileyh8/hermes-feishu-streaming-card/actions/runs/45123987985) · [校准与跨版本验证样本 v5.0.29](https://github.com/baileyh8/hermes-feishu-streaming-card/actions/runs/45170086910) · [独立验证样本 v5.0.27](https://github.com/baileyh8/hermes-feishu-streaming-card/actions/runs/44889901551)

### v6.0.0 上游兼容任务超时

[候选回归 52680444166](https://github.com/baileyh8/hermes-feishu-streaming-card/actions/runs/52680444166) 中，Python 3.12 的同一组任务三次触及 25 分钟上限。第二次中断时，第 5 片正在执行最后一项 Hermes 1.0.1 旧清单检查。它没有耗时记录，分配时只计了 0.05 秒。[上次主线](https://github.com/baileyh8/hermes-feishu-streaming-card/actions/runs/52512873246)中该用例实际用时约 272 秒。

本次从首轮 Python 3.13 全部十二片的 JUnit 取数。598 个用例中 329 个缺少记录，为其中成功执行且耗时至少一秒的 68 个用例补入实测值。保留已有权重，跳过和取消的结果不参与校准。提交、用例集和报告摘要见 [ci_durations.json](../../tools/ci_durations.json) 的 `v600_upstream_calibration`。

每个 Python 版本增加一个 runner，仍保持每台四个隔离进程和 25 分钟上限。汇总时核对十六份报告、提交、解释器、平台和完整用例集合，每例只准完成一次。用本轮已完成的 Python 3.12 分片和上次相同用例集合的缺片做耗时回放，最慢分片从约 1,314 秒降至 877 秒。回放不计排队、依赖准备和报告上传，发布以新提交的完整实跑为准。

## 在本机运行 macOS CI

仓库所有者在同仓库的完整回归中可以选择本机 Mac。提交消息最后单独留一段 `HFC-macOS: local`。PR 取源分支最后一次提交的标记，合并时也要在合并提交保留这一行。其他提交、外部 PR 和日常聚焦回归沿用托管流程。Linux、Windows、上游兼容和 CodeQL 的运行方式不变。

GitHub Actions 保留必需的 `pytest-macos` 检查。先从 plan 摘要确认实际检出的 SHA。PR 要取 `refs/pull/<编号>/merge`，合并后改用精确的 main 提交。只在代码经过审阅的干净工作树运行以下命令。本机无需注册为 GitHub runner。

1. 设置 `HFC_PYTHON312` 和 `HFC_PYTHON39`，分别指向装有 test 依赖的 Python 3.12 和装有 pytest 的 Python 3.9。将 `HFC_FIXED_TAG_SOURCE_ROOT` 指向完整、干净的 Hermes v2026.8.3 Git 夹具。
2. 选择工作树以外的独占空目录。macOS 会继承目录属组，脚本仅对本次新建的子目录设置当前用户的主组。下例从仓库根目录运行。

```bash
set -eu
work=$(mktemp -d /private/tmp/hfc-mac.XXXXXXXX)
sha=$(git rev-parse HEAD)
bash scripts/test_macos_local.sh "$work/run"
"$HFC_PYTHON312" -m tools.ci_local_macos check "$work/run/results/receipt.json"
```

3. 核对 10 片完整并集、4 个解压场景和提交号。保留本机完整记录。只将 `receipt.json` 作为 Git note 推送到对应提交的专用引用。它只含摘要、已散列的用例标识与已通过的解压场景，不上传日志、原始用例名、本地路径和系统用户信息。

```bash
test "$(git rev-parse HEAD)" = "$sha"
ref="refs/notes/hfc-macos/$sha"
git notes --ref="$ref" add -F "$work/run/results/receipt.json" "$sha"
git push origin "$ref:$ref"
```

只有具备仓库写权限的维护者可以推送验收记录。GitHub 从本仓库读取对应引用，复核精确提交、平台、Python 版本、完整集合与解压场景。缺片、重复、失败、提交不符或两小时内未收到记录都会阻断。合并提交要重新跑，标签指向同一个已验证提交时复核该提交的记录。若 GitHub 等待超时，本地完成后重跑失败的检查即可。
