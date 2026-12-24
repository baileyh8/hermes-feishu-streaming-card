# `hermes update` 之后怎么把卡片恢复回来

本文只处理**源码注入型安装**（HFC 5.0.x）在 Hermes 自更新后的恢复。全程不重装 HFC、不重建 PM env、不动 `config.yaml`。

## 为什么需要单独的恢复序

HFC 5.0.x 不改 Hermes 的插件目录，而是**改 Hermes 的源码树**：安装器把注入块写进 `gateway/run_turn.py`、`gateway/run_turn_persistence.py`、`gateway/platforms/base.py`、`cron/scheduler_delivery.py` 等文件，并在 gateway 解释器的 `site-packages` 里写一个 `.pth`，把独立 runner 的运行时包暴露给以 `python3 -I` 启动的 gateway（`-I` 含 `-E`，会忽略 `PYTHONPATH`，所以只能靠 `.pth`）。

`hermes update` 会同时动这四样东西，且**不会重启 gateway 内存**。于是最常见的坏态是「磁盘已经对了，进程还在跑旧字节」，以及它的反面「进程是新代码，磁盘补丁没落回」。

## `hermes update` 实际改了什么（本机三次实测一致）

1. **注入补丁进 autostash**：`--keep-stash` 只保存不重放，所以更新后工作树回到上游 HEAD，注入块消失。
2. **新建/切换 PM env**，改写 `~/.hermes/installs/<id>/facts.json` 的 `packages.venv.environment`；旧 env 可能被直接删掉。
3. **重建 tools python 的 `site-packages`**：这一步会删掉 `hfc_gateway_shim.pth`。
4. **保留 `.hermes_feishu_card_observer.json`、manifest、`recovery.lock`**：旧安装痕迹仍在 ⇒ PM 的 official config-writer gate 仍然强制生效，install/repair 不会因为「看起来没装过」而放行。

## 六步恢复序（每步都给出判据）

### Step 0 先定性，别先修

```bash
git -C "$HERMES_DIR" log -1 --format='%H %cd %s' --date=iso
git -C "$HERMES_DIR" describe --tags
git -C "$HERMES_DIR" status --porcelain | head -20
ps -eo pid,lstart,command= | grep 'gateway run' | head -2
```

判读：`lstart` 早于 update 时间 ⇒ gateway 跑的是旧代码，恢复的最后一步一定是重启 gateway，不是继续改文件。

### Step 1 注入层还在不在

```bash
cd "$HERMES_DIR" && grep -c hermes_feishu_card \
  gateway/run_turn.py gateway/run_turn_persistence.py \
  gateway/platforms/base.py cron/scheduler_delivery.py
# 期望：15 / 8 / 6 / 1
```

全 0 ⇒ autostash 没重放：

```bash
git -C "$HERMES_DIR" stash list | grep hermes-update-autostash
git -C "$HERMES_DIR" stash apply 'stash@{0}'      # apply，不 drop
```

（本机 v1.0.0 → v1.0.1 → v1.0.2 两次都是**无冲突**重放；若真冲突，按 `HERMES_FEISHU_CARD_*_PATCH_BEGIN/END` 块手工移植，`py_compile` 通过即可，不要去追 manifest 里的 `patched_sha256` 精确相等。）

### Step 2 manifest 对账 —— 先分清「登记型」和「注入型」

```bash
# 逐 target 比对 .hermes_feishu_card_manifest 的 patched_sha256
```

**这是最容易误判的一步。** manifest 里并非每个 target 都被注入过：部分文件 `original_sha256 == patched_sha256`，说明 HFC 只登记它做完整性锚点、从不改它。上游一改这些文件，它们的 SHA 必然变 ⇒ 对账报 DRIFT，但**不是补丁丢失**，不要 apply stash 去「修」。

本机 v1.0.1 → v1.0.2 实测：13 个 target 中 9 个 DRIFT，其中 `gateway/run_turn_prepare.py`、`cron/scheduler.py` 属登记型（`original == patched`），其余 7 个是有注入块的布局差异。

正确判据：
- `original == patched` 且文件 `hermes_feishu_card` 计数为 0 ⇒ 正常，上游代码变更。
- `original != patched` 且计数为 0 ⇒ **真补丁丢失**，回 Step 1。

顺带一条：`admission_topology_0226.py` 按文件名钉的 SHA 指纹在升级后必然失配，`_verified()` 返回 `None`；这属于预期，不要为它伪造 cohort。

### Step 3 重建 shim 与 `.pth`（按活动 env，不要按字典序挑）

```bash
# 活动 env 只认这一处
python3 -c "import json;print(json.load(open('$HOME/.hermes/installs/<id>/facts.json'))['packages']['venv']['environment'])"

# 软链 + .pth
PM_SP=<活动 env>/lib/python<?>/site-packages
SHIM=$HOME/.hermes/hfc-gateway-shim
ln -sfn "$PM_SP/hermes_feishu_card" "$SHIM/hermes_feishu_card"
echo "$SHIM" > <真实 gateway python>/lib/python<?>/site-packages/hfc_gateway_shim.pth
```

两个坑：
- `~/.hermes/tools/` 下可能同时存在两个 patch 级 python，gateway 用的是较新的那个；用 `ls` 取第一个会把 `.pth` 写进没人使用的解释器，而验证脚本又用同一个错解释器，于是「验证通过但线上无卡」。
- 只暴露 `hermes_feishu_card` 单包，不要把整个 PM `site-packages` 塞进路径（会与 Hermes 依赖版本打架）。

验收：用**真实 gateway 解释器**跑 `-I -c "import hermes_feishu_card; print(__version__, __file__)"`，路径必须落在 `hfc-gateway-shim`。

### Step 4 运行时包补丁：落盘 ≠ 加载

若使用本地改过的 runtime 包（例如 cohort 未收录版本上的普通卡路径），检查两个文件的 mtime 与 gateway `lstart`：

```bash
stat -f "%Sm %N" -t "%F %T" "$SHIM/hermes_feishu_card/admission_completion.py" \
                              "$SHIM/hermes_feishu_card/hook_runtime.py"
ps -eo pid,lstart,command= | grep 'gateway run' | head -1
```

文件晚于进程 ⇒ 进程跑的是旧字节，补丁等于没打，此时**唯一动作是一次 gateway 重启，不要再改代码**。

### Step 5 重启 gateway，然后用 API 定论

gateway 重启会打断正在进行的回合，应由用户在独立终端执行 `hermes gateway restart`（在 gateway 内的 agent 进程里重启会被守卫拒绝）。

重启后验收只认三条，全部满足才算恢复：

1. 真实回合的 `msg_type` 是 `interactive`（拉 `im/v1/messages?container_id_type=chat&container_id=<chat_id>&sort_type=ByCreateTimeDesc`）。
2. `/health`：`status=healthy`、`delivery.mode=live`、`readiness=ready/runtime_ready`、`generation_match=true`、`observer_count>=1`。
3. `gateway.error.log` 里没有新的 `admission completion retains native` 或 `hook failed`。

> `im/v1/messages` 里 schema 2.0 卡的 `body.content` 恒为「请升级至最新版本客户端」+ 一张占位图。那是服务端预览兜底，**不是投递失败**，不要拿它当判据。

### Step 6 cron 多目标投递要单独验

`deliver: feishu,feishu:<group_id>` 的 job 走另一条路径（`cron/scheduler_delivery.py` 的注入块）。跑一个 `no_agent` 轻量 job，然后**两个 chat 各查一次最近消息**：同一次执行在两个会话里各出现 1 条，才是真通；只有主会话有、群里没有，说明 fan-out 注入丢了（Step 1 的四文件计数里 `scheduler_delivery.py` 应为 1）。

## 假信号对照表

| 你看到的 | 真实含义 | 该做什么 |
|---|---|---|
| `doctor`：`compatibility: unsupported`、`hook_strategy` 为空、`decomposed ownership cannot be verified` | 安装侧版本门禁（本机 Hermes 版本不在白名单） | 不动；运行时只看 Step 5 三条 |
| manifest 多个 DRIFT | 多半是登记型 target 遇到上游代码变更 | 先比对 `original_sha256 == patched_sha256` |
| API body 是「请升级至最新版本客户端」 | schema 2.0 卡的服务端预览兜底 | 让用户肉眼确认屏幕 |
| `readiness: degraded / manual_review_required`，但 runtime 全绿 | 上一代安装遗留的 integrity fence | 不要 repair/uninstall；按 fence 的 `target_identity` 判是否为孤儿再移走 |
| `readiness: degraded / runtime_owner_capacity_exceeded` | 反复重启累积的 owner 记录满 64 | 重启 sidecar 清空注册表 |
| 对话回纯文本、cron 卡片正常 | 多半是 admission 判定门或 hook 未绑定 | 看 `hook_runtime` 日志行 + `events_applied` 是否增长 |
| sidecar `events_applied = 0` | 计数器在 sidecar 重启时归零 | 重启后空闲态恒 0，不是故障 |

## 给上游的建议：把上面三步做成一个命令

现状是：Step 1（autostash 重放）、Step 3（按 facts.json 重建 shim 与 `.pth`）、Step 4（mtime vs lstart）完全可以在文档之外自动化，但只要漏掉任意一步，症状都是同一种「sidecar 全绿、对话没有卡片」，用户很难自己定位。

建议增加 `hermes-feishu-card repair --post-update`（或 `doctor --post-update`），只做只读检测 + 两项可自动修复的动作：

1. 读 `facts.json` 定位活动 env，与 shim 软链目标、`.pth` 内容三方对齐；
2. 检测注入层计数，缺失时提示可 apply 的 autostash ref（不自动 apply）；
3. 输出「补丁 mtime vs gateway lstart」判定与下一步唯一动作。

不改 Hermes 树以外的东西，也不隐式重启 gateway（重启仍由用户决定），与现有 `repair` 的严格边界一致。

## 实测记录

| 升级 | 注入层 | autostash 重放 | 恢复后验收 |
|---|---|---|---|
| v0.23.6 → v1.0.0 | 0（被拒装，PM writer gate） | 不适用 | 未安装，等待上游 cohort |
| v1.0.0 → v1.0.1 | 15/8/6/1 | 无冲突 | `msg_type=interactive`，cron 双目标各 1 条 |
| v1.0.1 → v1.0.2 | 15/8/6/1 | 无冲突 | `msg_type=interactive`，`events_applied` 随回合增长，0 发送失败 |

三次的平台一致：macOS arm64、Python 3.14、HFC 5.0.34、Hermes 源码安装（非 Docker）。
