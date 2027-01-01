# Hermes Feishu Streaming Card Plugin

[中文](user-guide.md) | [Project home](../README.en.md)

This guide covers HFC 6.0 **sidecar compatibility mode**, which keeps the V5 installation and configuration. For the `hfc-feishu` directory plugin, see the [native plugin guide](hfc6.en.md).

<p align="center">
  <a href="https://github.com/baileyh8/hermes-feishu-streaming-card/stargazers"><img alt="GitHub stars" src="https://img.shields.io/github/stars/baileyh8/hermes-feishu-streaming-card?style=for-the-badge&logo=github&label=Stars&color=2f80ed"></a>
  <a href="https://github.com/baileyh8/hermes-feishu-streaming-card/releases"><img alt="Latest release" src="https://img.shields.io/github/v/release/baileyh8/hermes-feishu-streaming-card?style=for-the-badge&logo=githubactions&label=Release&color=22c55e"></a>
  <a href="https://github.com/baileyh8/hermes-feishu-streaming-card/actions/workflows/tests.yml"><img alt="Tests" src="https://img.shields.io/github/actions/workflow/status/baileyh8/hermes-feishu-streaming-card/tests.yml?branch=main&style=for-the-badge&label=Tests&logo=githubactions"></a>
  <img alt="Python 3.9+" src="https://img.shields.io/badge/Python-3.9%2B-3776AB?style=for-the-badge&logo=python&logoColor=white">
  <img alt="Feishu/Lark" src="https://img.shields.io/badge/Feishu%20%2F%20Lark-Streaming%20Cards-00D6B4?style=for-the-badge">
  <img alt="Sidecar only" src="https://img.shields.io/badge/Runtime-Sidecar--only-7C3AED?style=for-the-badge">
  <a href="../LICENSE"><img alt="License" src="https://img.shields.io/github/license/baileyh8/hermes-feishu-streaming-card?style=for-the-badge&color=64748b"></a>
</p>

![Hermes Feishu Streaming Card cover](assets/readme-cover.png)

Hermes Feishu Streaming Card turns Hermes Agent Gateway replies in Feishu/Lark into continuously updated interactive cards. Ordinary replies retain one card; approvals and clarification can open a continuation after the user chooses. Reasoning, tool calls, final answers, choices, and runtime stats remain readable instead of spilling into scattered native text messages.

It targets the real pain points of using Hermes inside Feishu: missing or out-of-order streaming text, long tables/code blocks rendered as raw Markdown, invisible tool progress, manual approval replies, sidecar troubleshooting, multi-bot/profile routing, and uncertain hook compatibility after Hermes upgrades.

![Hermes Feishu card slash command interaction, command result feedback, and tool timeline showcase](assets/feishu-card-showcase-v385.png)

Since V3.8.2, the final answer stays in the primary content area while pre-tool answer blocks follow a "show in main body -> archive when the next block arrives" rhythm. Reasoning and tools use different text sizes and visual weight inside the collapsible auxiliary timeline, and the footer no longer repeats the same tool-call summary.

## What can I change on the card?

Edit `card:` in the actual file selected with `--config` during installation. Start with `reading_preset`, then add only intentional overrides. Explicit fields override the preset at the same layer; layers merge global → profile → bot. Do not copy the entire example over an existing configuration.

| Visible region / need | Settings | Limits |
| --- | --- | --- |
| Reading style | `reading_preset`: `classic`, `focused`, `detailed`, `task` | Omission preserves defaults; task is released and opt-in |
| Header | `title`, with profile / bot overrides | Status wording, colors and activity subtitles follow runtime state |
| Answer | `text_sizes.body` | Hermes supplies content; appearance settings do not rewrite answers |
| Thinking before an answer | `stream_thinking_to_body`, `thinking_body_tail_chars` | Tail window applies only to live body thinking before an answer; `0` adds no clipping |
| Body tool activity | `hide_completed_tool_activity` | Hides terminal body tool rows, not timeline or counts; task retains failure/interruption explanations |
| Reasoning / tool panel | `show_reasoning`, `reasoning_format`, `timeline_expanded`, `timeline_order` | Disabling show_reasoning hides the whole reasoning/tool area; panel title is fixed |
| Process density | `max_reasoning_chars`, `max_timeline_items`, `timeline_tools_per_reasoning` | Whole-card budgets still apply; final answers are not clipped by these controls |
| Approval / clarification | `interaction_mode`, `mentions_in_cards`, `interaction_mentions`, `approval_rule_hints` | Hermes owns questions and permissions; expired authorization stays expired |
| Footer | `footer_fields`, `text_sizes.footer` | Only available measurements; subscription quota requires an attributed GPT / openai-codex turn |
| Width and type sizes | `width_mode`, `text_sizes` including pc / mobile | No pixel-height control; wrapping is client-controlled |
| Long tables | `table_overflow_mode` | compact preserves later tables as field lists; truncate retains table truncation |
| Over-limit answers | `over_limit` | `native` (default) keeps the limit handoff; `segmented` delivers a terminal main card plus numbered continuation cards, falling back to the native handoff on any failure |
| Body tables | `native_tables` | Native `table` elements for body tables (column width + auto row height); default `false` keeps Markdown |
| Completion notification | `completion_notify.enabled`, `placement`, `mention`, `min_duration_seconds` | Off by default; an edited card mention does not guarantee push delivery; `min_duration_seconds` keeps short turns quiet |
| Attachment summary | Appears with attachments | No separate hide switch |
| Native replies in a chat | `bindings.native_chats` | Changes delivery, not appearance |
| Group chats default to native | `bindings.default_delivery.group: native` | Set `p2p: card` separately; `card_chats` lists exceptions |
| Different display per chat | `card.chat_overrides` | Display fields only; exact chat wins over chat type |

Use the [configuration example](../config.yaml.example) and `card-config` for allowed values. Hermes `display.show_reasoning` / `display.runtime_footer` are not HFC appearance controls. `server`, `service` and `integrity` manage connections and runtime safety.

Run `hermes-feishu-card card-config --config <actual-config-path>` to inspect values and sources, restart sidecar through its existing owner, then send a new message. This command does not prove a running process has reloaded configuration; historical terminal cards are not redrawn. See [task cards](task-cards.md#english-quick-reference) for offline preview.

## Project Highlights

- **Streaming card UX**: `thinking.delta`, `answer.delta`, `tool.updated`, and terminal events update one Feishu card.
- **In-card interactions**: Hermes approval and clarify choices prefer Feishu buttons. Since V3.8.5, Feishu/Lark WebSocket long-connection deployments also render independent slash-command confirmations, pickers, and execution results such as `/new`, `/reset`, and `/model` as native interactive cards, falling back to Hermes native text only when cards are unavailable.
- **Runtime notices stay tidy**: Since V3.8.8, native Hermes `Working` heartbeats, context/compression notices, automatic session resets, skill loading, and self-improvement reviews prefer cards or compact notice cards instead of scattered gray native text.
- **Consistent topic replies**: Since V3.8.9, Feishu/Lark topic reply streams and system notices resolve back to the same card, avoiding frozen topic timelines and duplicate gray native notices.
- **Clearer group diagnostics**: Since V3.8.10, group `/hfc status` explains chat binding, fallback/default routing, the suggested bind command, and slash-command behavior boundaries.
- **No duplicate diagnostic fallback**: Since V3.8.11, accepted `/hfc status` commands no longer also trigger the gray native `Unknown command /hfc` reply.
- **No duplicate replies for attachment summaries**: Since V3.8.12, completed cards that show `colors.csv` / `styles.csv` style attachment summaries no longer send the same final answer again as a native reply.
- **More resilient Hermes upgrades**: Since V3.8.13, the installer treats verifiable `gateway/run.py` anchors as the final compatibility gate. Version metadata supports newer shapes such as `v2026.7.7.2` and `Hermes Agent v0.18.2 (...)`, and fully unparseable version text can still proceed when anchors validate.
- **WebSocket interaction loop**: Since V3.8.14, agent clarify/approval buttons can resolve through native Feishu/Lark WebSocket `interaction.select` card actions and return to the sidecar.
- **Input attachments no longer duplicate replies**: Since V3.8.15, input `.docx/files` context stays as card attachment summaries and no longer keeps Hermes' native final text reply.
- **Second topic turns keep card rendering**: Since V3.8.16, Feishu/Lark topic groups that reuse the same `message_id` create a fresh card for the second and later messages.
- **Cron routing intents keep card delivery**: Since V3.8.17, cron `deliver: origin`, `deliver: all`, and `origin,all` resolve to Feishu targets and send cards.
- **Cron topic threads stay consistent**: Since V3.8.18, cron jobs created from Feishu topic threads preserve `thread_id` and return cards to the originating thread; non-Feishu origin thread ids are ignored.
- **Bounded operations recovery**: V3.9.0 operations cards provide diagnosis, recheck, two-step safe repair, and restart confirmation; private chats do not compare operators, group confirmation stays with the initiator, and the CLI remains the fallback. Normal streaming-card footer/layout is unchanged.
- **Reliability hotfix**: V3.9.1 fixes completed-answer truncation, interrupted terminal cards, model-picker callback timeouts, and verified marker-only installer damage while preserving the normal streaming-card footer/layout.
- **Direct session recovery**: Since V3.10.0, bare `/resume` uses a native Feishu dropdown; group/topic cards stay with the initiator and unavailable cards fall open to Hermes' text list.
- **Restrained footer polish**: recognized model prefixes color only the escaped model label; footer/layout, field order, and text size remain unchanged.
- **Long content protection**: Markdown tables and fenced code blocks split on structure boundaries instead of raw character cuts.
- **Richer tool details**: `tool.updated` can show argument summaries, duration, and failure reason while keeping long details compact.
- **Multi-bot / multi-profile**: bot registry, chat bindings, profile-aware session keys, titles, and routing diagnostics.
- **sidecar-only runtime**: Hermes hook stays fail-open while Feishu delivery, session state, retries, and health checks live in the sidecar.
- **Install and release friendly**: one-line installers, Release packages, `doctor`, `start/status/stop`, and safe restore/uninstall flows.

## Pain Points Solved

| Pain point | Project capability |
|---|---|
| Feishu only shows a final wall of text | Reasoning, answer, tool status, and runtime footer stream into one card |
| Tool-heavy runs lose text, reorder chunks, or spill native gray messages | per-message ordering, PATCH coalescing, terminal priority, and native resend suppression |
| Hermes emits separate gray `Working`, context, skill loading, or review notices | `system.notice` cardification: session notices enter the auxiliary timeline; task-external notices use compact standalone cards |
| Topic replies show the first card but the timeline stops updating, while notices also appear outside the card | Topic events resolve by `reply_to_message_id`, keeping updates on the original card and suppressing duplicate native notice text |
| Group chats make it unclear whether a bot binding exists or why slash commands behave differently | `/hfc status` reports binding hints, fallback routing, and group slash-command boundaries |
| `/hfc status` renders a card but Feishu also shows gray `Unknown command /hfc` | Accepted `/hfc` commands ACK Hermes Gateway quickly and send the card in the background, avoiding native unknown fallback |
| A completed card already shows attachment summaries, then the same final answer appears again as a native reply | Generic attachment summaries stay card-only; only real media/file paths keep Hermes native delivery |
| Cron jobs with `deliver: origin` or `deliver: all` produce plain text instead of cards | Routing intents resolve through Feishu origins or targets before cron card delivery; `local` remains local-only/no delivery |
| Approval, choice prompts, or slash-command confirmations require manual text replies | Agent-turn choices stay in the active card; independent slash commands use standalone command cards, with numbered text fallback when cards are unavailable |
| Long tables/code blocks render as raw Markdown | Markdown-aware table/code splitting with repeated headers and complete fences |
| Multi-bot, group, and profile routing is hard to inspect | `bindings.chats`, safe `group_rules` diagnostics, profile-aware sessions, and `/health.routing` diagnostics |
| Hook or sidecar failures are hard to debug | `doctor`, runtime import checks, `/health` metrics, fail-closed installer, restore/uninstall |

## V4.4.0 Native Capability Center for Current Hermes

V4.4.2 adds Hermes 0.21 facade compatibility, profile routing, and topic follow-up fixes. Approval commands retain the complete scope and oversized requests return to native approval. Set `card.reasoning_format: code` for visible reasoning blocks; the default `panel` retains the existing layout. See [V4.4.2 notes](release-notes-v4.4.2.en.md) and [card readability configuration](wiki/card-readability.md).

V4.4.0 uses Hermes `v2026.8.27` / `0.20.6` as its released compatibility baseline and forward-validates against `main@4f225435`. Current Hermes centralizes commands in `hermes_cli.commands.COMMAND_REGISTRY`, so Feishu `/commands` now reads the running registry instead of displaying an HFC-maintained fixed list. Names, categories, aliases, argument hints, subcommands, argument modes, busy policies, and plugin/skill commands follow the active Hermes runtime, including newer `/bg`, `/btw`, `/plan`, and gateway `/busy` contracts.

The capability center provides overview, category, and command-detail views. `/status`, `/context`, `/usage`, `/agents`, `/sessions`, `/profile`, `/version`, and the existing native `/model` and `/resume` pickers can be launched as safe quick actions. HFC copies the original `MessageEvent` and re-enters the Hermes adapter, so access control, busy policy, plugin hooks, and original handlers stay authoritative. Group actions are bound to the initiating operator. State-changing commands such as `/update`, `/new`, `/stop`, and `/undo` are never one-click actions.

Native `/status`, `/context`, `/usage`, `/agents`, `/sessions`, and `/reasoning` outputs promote stable `Label: Value` fields into KPI columns while retaining the exact full output below. Unrecognized shapes remain plain full-text cards rather than losing data for presentation.

This release also turns `update_queue_peak` from a 0/1 signal into the real coalesced backlog depth observed while a PATCH is active. The final unsafe long-content fallback is closed as well: ordinary long tables and oversized cells retain structural splitting, while only a header or row that cannot form any legal Markdown table is replaced by an explicit safe-fold notice. The five-table policy, 28,000-byte budget, and full native-answer handoff remain unchanged.

## V4.3.8 Persistent Setup, Batch Clarify, and HTTP Proxy

In V4.3.8, `setup` enables the HFC ownership-protected persistent service by default when the Linux systemd user manager and linger are ready; it never enables linger, invokes sudo, or enters the system manager. When the capability is unavailable, setup explicitly says the sidecar will not survive a host reboot, starts the transient fallback, and prints the follow-up `enable` command. Use `setup --transient` to preserve the old explicit transient behavior.

For consecutive batch clarifies, the card action's internal completion no longer consumes a Hermes `/events` sequence, so the next prompt is not rejected as a duplicate; the callback card is snapshotted under the lock and cannot show the later prompt. Remote Feishu/Lark HTTP requests honor standard proxy environment variables, while local, private, link-local, and unspecified destinations continue to bypass them.

## V4.3.7 Hermes Delivery-Filter Installer Compatibility

The Hermes 2026-08-25 core passes the current session key explicitly to the Base media/local delivery filters: `filter_*_delivery_paths(..., session_key=session_key)`. V4.3.7's installer exact matcher accepts both that call and the legacy call without keywords. Any extra keyword, wrong name or value, `**kwargs`, or missing or extra positional argument is rejected so HFC never patches an unknown Base contract.

This fix only changes Hermes source-contract recognition for `install`, `setup`, and `doctor`; it does not change Feishu card/API delivery. If a Hermes upgrade produces `exact_delivery_contract: missing_or_unsupported`, upgrade HFC to V4.3.7 and rerun the official `setup` or `install` command. Do not edit Hermes `gateway/platforms/base.py` by hand.

## V4.3.6 Topic Creation and Requester Mentions

Feishu's create API does not support `receive_id_type=thread_id`. Starting in V4.3.6, anchored topic delivery continues through the reply API, while a notification or cron create that has only `thread_id` and no anchor falls back to the parent `chat_id` to avoid `99992402`; HFC does not guess a thread root.

Approval/clarify cards and enabled completion notifications can `@` mention the requester by default. Configure them independently when needed:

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

`mentions_in_cards: false` is the master off switch and overrides every per-kind and completion mention setting. With completion mentions disabled, sender-less system/background work can still send a plain completion notification.

### Native approval rule hints (off by default)

`card.approval_rule_hints` defaults to `false`. When enabled, the approval card adds one line below the full command and above the buttons: "Hermes native approval rule hints", translating only the rule categories Hermes itself already matched (for example "recursive delete"). The label states that this is not a full impact assessment.

- The data comes only from the native rule keys in the Hermes approval event (`pattern_keys`, falling back to a single `pattern_key`). HFC never parses the command, infers paths or the full effect, or recommends any button.
- Keys outside the known table, including plugin or code-execution dynamic rules, render as one shared "rule name unknown" phrase. Raw keys are never echoed, and the command is never described as read-only or harmless.
- The line is an expendable display enhancement: when combined with other content it would exceed the card budget, it is dropped first. The full command, buttons and the original approval flow stay unchanged; rendering errors omit the line silently.

```yaml
card:
  approval_rule_hints: true
```

Validate with `card-config` and restart the sidecar; the switch affects only newly delivered approval cards. Historical cards are not redrawn.

Once enabled, the completion notification fires for every chat turn. Set `completion_notify.min_duration_seconds` to be interrupted only when a long task finishes: turns shorter than that many seconds send nothing, including when a `message.completed` event is replayed. `0` (the default) keeps notifying on every turn. The gate prefers the turn duration Hermes reports and falls back to the session record's actual age, so resumed or interrupted terminal paths are not mistaken for short turns and silently skipped.

## V4.2.0 Safe Private-Chat Updates

An exact bare `/update` in a Feishu private chat first performs read-only checks of the Hermes version, Git worktree, managed hooks, current `origin/main` snapshot, active work, and the cached same-version maintenance wheel. It then shows a 120-second confirmation card. Confirmation authorizes the official `hermes update --yes` to fetch the latest `origin/main` at execution time. If the remote advances after confirmation, the independent runtime first reinstalls the same HFC version and restores the hook, sidecar, and Gateway, then reports the snapshot change as a failure in the original card. Card-based automatic update is available only when runtime telemetry proves complete turn/cron/API counting from one aggregate sample and verifies that the running `HERMES_HOME` matches the checkout marker directory.

- Only a bare private-chat `/update` uses the maintenance card. Group, non-Feishu, alias, and parameterized commands remain owned by Hermes' original handler.
- Unrelated tracked changes, incomplete Git operations, maintenance-artifact drift, or failed verification stop the workflow. Untracked files are preserved and no custom Git rollback runs.
- Setup provisions the independent runtime outside the Hermes checkout. Run `hermes-feishu-card maintenance status` before use; `maintenance resume` recovers from the durable journal when required.
- V4.2.1 registers the live Gateway runner before runtime control starts, so the first heartbeat after restart proves the complete aggregate and the first bare private-chat `/update` needs no unrelated warm-up message.
- V4.2.2 asynchronously PATCHes the original confirmation card after the button callback is acknowledged: cancel reaches a terminal state without starting the updater, while confirm shows locking/preparation before scheduling independent maintenance.
- V4.2.3 forwards the update evidence fingerprint, `update_evidence_fingerprint`, unchanged through the WebSocket hook to the sidecar, so confirm/cancel reach the existing evidence-bound transition logic; missing or mismatched evidence remains fail-closed.
- V4.2.4 gives every new quoted topic reply its real incoming message ID and an independent card; later in-turn stream events still update that turn's card through the reply alias instead of overwriting a previous turn.
- V4.2.5 pins session, sequence, and policy to canonical `turn_id`, hardens maintenance owner/checkout/external-drain recovery, and makes doctor, all three installers, and Release Assets fail closed when evidence is incomplete.
- V4.2.6 adds exact Hermes 0.20 Base-ledger compatibility, preserves substantial streamed answers before short terminal postscripts, promotes repeated choices to the latest card, and fixes bare `/update` venv-symlink, slow-fetch, and version-reporting failures.
- V4.2.8 makes the macOS/Linux, Docker, and PowerShell installers persist process-supplied Feishu credentials into the private `.env`.
- V4.2.9 keeps answer context in completed-card quotes, adds token/chat-bound multi-select and custom-answer forms, and resolves slow slash confirmations outside the callback deadline.
- V4.2.7 fixes Windows cold-import probe timeouts, legacy backslash manifest paths, parent `HERMES_HOME` discovery, detached venv runner PID rebinding, and PowerShell failure propagation.

See the [V4.2.0 release notes](release-notes-v4.2.0.en.md) for the complete boundary and acceptance steps.

## V4.1.0 Delivery Policy, Content Protection, and Runtime Safety

V4.1.1 fixes upgrade recovery without changing the delivery experience below: waiting for the first heartbeat writes no persistent fence; `integrity acknowledge-review` is constrained by two plan checks, a stopped sidecar, no pidfile, target binding, and a CAS snapshot; setup rechecks the Hermes venv with isolated Python and uses `/health` package/Python identity for restart decisions. Detached processes stop through token-authenticated self-shutdown rather than forced numeric PID/PGID signals. See [V4.1 safety controls and troubleshooting](wiki/v4.1-safety-controls.md) for the complete order.

Per-chat switching uses exact matching only:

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

In multi-profile mode, `bindings.native_chats` must live under the matching `profiles.<id>.bindings` and never inherits the top-level list. Use `chats use-native CHAT_ID --config CONFIG` and `chats use-card CHAT_ID --config CONFIG` to change it, and `chats list --config CONFIG` for masked output. Changes affect the next new message. A policy-request, config-reload, or profile-validation failure fails open to Hermes native delivery, while `/hfc` stays a card-based management surface.

`bindings.default_delivery` accepts a scalar `card` / `native` or a `{group: native, p2p: card}` mapping. `bindings.card_chats` lists chats that keep cards under a native type default. Precedence is single chat (`native_chats` / `card_chats`) then chat type then global default; a chat in both lists is rejected when the config loads. An absent or unknown chat type skips type-level settings while single-chat rules still apply. In multi-profile mode both settings belong to the profile-specific `bindings`.

`card.chat_overrides` accepts only `tool_activity`, `show_reasoning`, `stream_thinking_to_body` and `hide_completed_tool_activity`. The existing global -> profile -> bot merge stays first, then the chat-type overlay, then the exact-chat overlay. The decision is fixed when a session opens, so a live card never changes appearance mid-turn. Inspect effective values and sources with `card-config --chat-type group --chat-id <CHAT_ID>`; the output never echoes chat IDs, and `--minimal-yaml` does not support chat selectors. Without these settings, defaults are unchanged.

Multi-bot groups from Issue #162 must opt into native mode: add the group to `bindings.native_chats` so the post carries `@bot` when it is created; grant the mentioned app `im:message.group_at_msg.include_bot:readonly`, keep its `im.message.receive_v1` subscription, and publish a new app version after adding the permission so it takes effect. A mention added by a later streaming-card PATCH does not retroactively create an `im.message.receive_v1` event, and HFC does not switch a live turn based on generated content.

`table_overflow_mode: compact` converts table six onward into ordered field lists and retains all data; `truncate` is the explicit legacy choice. The scanner ignores fenced code. If the actual card JSON exceeds five tables, 200 tagged elements, or 28,000 UTF-8 bytes, non-terminal events keep collecting and a terminal event never sends a truncated card. Only a text-only ordinary Hermes 0.19 final answer from the default profile, with a managed Base ledger obligation and complete content/plan/route exact binding, receives a V2 descriptor, per-chunk UUIDs, and ACK after ledger `delivered` for bounded idempotency inside the one-hour window. A lost terminal response first performs the same-binding lookup for the just-committed descriptor. Outside the window the descriptor expires and the sidecar marks it `uncertain`; Hermes may still avoid answer loss through bounded ordinary native recovery with a visible `RECOVERED_MARKER`, but that random-UUID path is outside the exact contract. Hermes 0.19 startup recovery does not sweep independent secondary-profile ledgers, so secondary profiles, attachments/media, Cron, direct-command, and incomplete-binding paths keep native best-effort/fail-open behavior and do not promise forever exactly-once.

New installs write `integrity.mode: safe`; an old config without the section loads as `notify`. After an older install explicitly runs `integrity migrate-safe --config CONFIG --hermes-dir HERMES_DIR --yes`, it reports `sidecar.restart_required: true` and `gateway.restart_required: false`; restart the sidecar. Only a later strict repair that reinstalls the hook reports `gateway.restart_required: true`, and HFC never restarts Gateway automatically. Signed `runtime.hello` / `runtime.heartbeat` events distinguish process liveness from actual delivery readiness.

`service.manager: auto` selects an available `systemd-user` manager or falls back to `detached`; it never silently enters `systemd-system` or invokes sudo. `systemd-system` is an explicit Linux-only transient-unit opt-in. Docker stays an ordinary container process with `detached`. See [V4.1 safety controls and troubleshooting](wiki/v4.1-safety-controls.md) for the full boundary.

On Linux, guided `setup` now creates the HFC ownership-protected persistent user unit by default when the user manager works and linger is already enabled. It never enables linger, invokes sudo, or crosses into the system manager. When that capability is unavailable, setup warns that the sidecar will not survive a reboot, starts the existing transient sidecar, and prints the exact `enable` command for after the user/admin policy enables linger. `setup --transient` explicitly opts out even when persistence is ready. Standalone `start` remains transient by default.

A user or administrator can also confirm linger first and create persistence explicitly:

```bash
loginctl enable-linger "$USER"
hermes-feishu-card enable \
  --config ~/.hermes_feishu_card/config.yaml \
  --hermes-dir ~/.hermes/hermes-agent \
  --yes
```

`enable` safely stops an existing verified transient/detached sidecar, writes a mode-`0600` unit and private SHA-256 manifest, runs `systemctl --user enable --now`, and verifies package/Python identity through `/health`. Missing linger, an unknown same-name unit, unit/manifest drift, failed shutdown, or an uninstalled Hermes integration refuses the operation. Use `hermes-feishu-card disable` to remove it; do not delete the unit or ownership manifest manually.

## V4.0.0 Live Dual-Stream Cards

- The running Header title keeps the user-configured card name (`Hermes Agent` by default), while the subtitle derives concise searching, reading, editing, browsing, or terminal action summaries from the tool name and Hermes `progress_callback.preview`.
- The body shows public `thinking.delta` interim output; `answer.delta` stays primary once the answer begins.
- Waiting cards show the original interaction prompt and failed cards retain the last tool preview. Completed normal-chat cards use the native Feishu reply quote as their only Header instead of stacking the configured title above it.
- Running, waiting, and failed Footers contain status only; completed normal-chat Footers show `已完成` followed by final statistics.
- Missing previews fall back to the established title without requiring a new Hermes patch field.
- `/model` uses the same Provider/model list as Hermes CLI and keeps Provider → Model, Back, Cancel, and final switching inside one command card instead of flattening every provider's models.

| Running | Waiting for user |
|---|---|
| ![Real Feishu running state with the current tool action in the Header](assets/feishu-v4-runtime-running.png) | ![Real Feishu waiting state with native buttons in the same card](assets/feishu-v4-runtime-waiting.png) |
| Failed | Completed |
| ![Real Feishu failed state retaining the last tool preview](assets/feishu-v4-runtime-failed.png) | ![Real Feishu completed state with only the native reply Header and final result](assets/feishu-v4-runtime-completed.png) |

See [V4.0.0 release notes](release-notes-v4.0.0.en.md) for details.

## V3.10.0 Native Session Recovery and Restrained Visual Polish

Bare `/resume` lists recent named sessions already filtered by Hermes for the current user/origin and sends one `select_static` picker. A click ACKs immediately, then a copied `/resume <session_id>` event enters the original Hermes handler, preserving ownership, continuation, running-agent release, and model/reasoning override cleanup. Typed `/resume`, non-Feishu platforms, empty lists, card failures, and unverifiable group ownership all fail open.

Group and topic callbacks require the initiating `open_id`; private chats do not add an extra identity comparison. The model-footer color concept comes from PR #98 by @charles5g / jackmim; mainline adds HTML escape and leaves footer/layout unchanged. @colinaaa proposed issue #94's UX, flow, and security acceptance criteria.

Full details: [V3.10.0 release notes](release-notes-v3.10.0.md).

## V3.9.1 Reliability Hotfix

V3.9.1 fixes completed-answer truncation in issue #96 / PR #97, interrupted-card terminal ordering in issue #92 / PR #93, and model-picker callback timeouts in PR #98. The installer can recover fully verified marker-only damage and labels source-stripped Hermes metadata explicitly. Normal streaming-card footer/layout is unchanged.

Credits: @colinaaa (PR #93 and PR #97), @charles5g (PR #98), and @wjiemin49-ux (PR #52 loopback diagnosis and repair direction). Full details: [V3.9.1 release notes](release-notes-v3.9.1.md).

## V3.9.0 Operations and Reliability Foundation

V3.9.0 includes card progress-status routing and `.env` allowlist expansion for profile environment support from PR #84 by @Zanetach, and presents diagnosis/recovery through optional operations cards; normal streaming-card footer/layout remains unchanged.

- **Controlled recovery**: operations cards are limited to diagnosis, recheck, two-step safe repair, and Gateway restart confirmation. Private confirmations do not compare operators; group repair/restart must be confirmed by the initiator. When the card is unavailable, expires, or does not apply, use `doctor`, `repair`, `install`, `status`, and `start/stop` CLI commands.
- **Zero-config transport root**: the sidecar state directory creates a private-permission transport secret automatically. It is not stored in config or environment variables and never appears in cards, `status`, or diagnostics.
- **Profile routing diagnosis**: setup resolves explicit `--profile-id` / `--event-url` before process environment, selected env file, and defaults. Only `doctor` shows the complete redacted identity/profile/event-endpoint route chain; `status` shows only the runtime `last_route` and per-profile events/profile-source summary; `/health` returns only its current `active_sessions`, `metrics`, `routing`, and `profile_diagnostics` fields.
- **Safe repair and cleanup**: install/setup automatically repair only known-safe manifest/backup state; `--no-repair` opts out, while unverifiable user edits remain refused. Lifecycle cleanup bounds terminal runtime state and its hashed metrics/history.
- **Compatibility and acceptance boundary**: Hermes/Docker automated regression covers argument and behavior boundaries. Existing-container Docker and real Feishu private/group repair/restart, topic, cron, and profile-mismatch validation remain pending acceptance, not verified claims.

Full release notes: [docs/release-notes-v3.9.0.md](release-notes-v3.9.0.md).

## V3.8.18 Cron Topic-Thread Return Patch

V3.8.18 merges PR #91 from @colinaaa and fixes issue #90: cron jobs created inside Feishu topic-group threads did not carry `thread_id`, so their cards appeared as new topics instead of returning to the originating thread.

- **Preserve the originating thread**: cron events prefer scheduler-resolved Feishu targets, then Feishu origins, with an explicit environment fallback retained for compatible deployments.
- **Prevent cross-platform leakage**: origin thread ids are read only when `origin.platform == feishu`; Telegram and other non-Feishu origins cannot affect Feishu delivery.
- **Keep ordinary delivery unchanged**: cron events without a thread id still target the existing `chat_id` for normal group and direct-message delivery.

Full release notes: [docs/release-notes-v3.8.18.md](release-notes-v3.8.18.md).

## V3.8.17 Cron Routing-Intent Card Delivery Patch

V3.8.17 merges PR #77 from @zayn-0101 and fixes cron jobs whose `deliver` value is `origin`, `all`, or `origin,all`: completed cron results now render as Feishu/Lark cards instead of falling back to Hermes native plain text.

- **Routing intents are no longer treated as platform names**: `origin` / `all` first resolve through the cron origin or scheduler-provided targets to find the real Feishu destination.
- **`local` semantics stay unchanged**: `deliver: local` still means local-only/no delivery and does not unexpectedly send a Feishu card.
- **Broader compatibility**: explicit dict delivery such as `{"platform": "feishu", "chat_id": "oc_xxx"}` still works; non-Feishu origin chat ids are not reused for Feishu delivery; and the installed hook stays fail-open when Hermes does not expose `_resolve_delivery_targets`.

Full release notes: [docs/release-notes-v3.8.17.md](release-notes-v3.8.17.md).

## V3.8.16 Topic-Group Reused `message_id` Patch

V3.8.16 merges PR #88 from @colinaaa and fixes issue #89: in Feishu/Lark topic groups, consecutive turns can reuse the same `message_id`. After the first turn completed, the second turn's `message.started` collided with the old completed session and no new card was sent. If that second turn triggered clarify/approval, the interaction card never appeared.

- **Fresh cards for second and later topic turns**: when a reused topic `message_id` points at a completed or failed session, the sidecar clears the stale card id, bot id, card config, and flush controller before creating a new session and sending a new card.
- **Clarify/approval no longer hangs without a card**: second-turn `interaction.requested` flows can render their interaction card again.
- **Active duplicate starts stay safe**: duplicate `message.started` events while the current turn is still streaming remain ignored, so normal retries do not produce extra cards.

Full release notes: [docs/release-notes-v3.8.16.md](release-notes-v3.8.16.md).

## V3.8.15 Input-Attachment Duplicate Reply Patch

V3.8.15 fixes a follow-up issue #82 recurrence: when a session continued with a user-supplied `.docx` file context, the completed card could be delivered successfully and still be followed by a duplicate native Feishu/Lark reply containing the same final text. The completion hook was treating Hermes `files` locals as "native file delivery is required"; in this case those files are input context, not newly generated output files.

- **Input files stay as card summaries**: `files` / `file` locals still appear in card attachment summaries, but no longer make Hermes resend the final text natively.
- **Real outputs remain fail-open**: when the final answer explicitly contains `MEDIA:/tmp/...` or a local file path, Hermes native file/media delivery is still preserved.
- **Structured media outputs stay protected**: `media_files`, `image_files`, `audio_files`, and `video_files` still mark `native_delivery` as required.

Full release notes: [docs/release-notes-v3.8.15.md](release-notes-v3.8.15.md).

## V3.8.14 WebSocket Interaction Card Patch

V3.8.14 merges PR #87 and fixes issue #86: in Feishu/Lark WebSocket long-connection deployments, agent clarify/approval card button clicks arrive through the Hermes adapter's native card-action channel instead of a public sidecar HTTP callback. The hook runtime now claims `interaction.select`, forwards it to the sidecar `/card/actions` endpoint, and returns the updated card to Feishu/Lark.

- **Clarify/approval buttons no longer need numbered-text fallback**: local/private sidecars can keep agent choices inside card buttons.
- **The sidecar remains the security boundary**: `/card/actions` still validates `interaction_id`, the callback token, and the chat id when the callback payload includes it.
- **Rejected paths stay fail-open**: expired, invalid, or sidecar-rejected interactions return an empty Feishu callback response instead of crashing or falling through to an unknown native handler.

Full release notes: [docs/release-notes-v3.8.14.md](release-notes-v3.8.14.md).

## V3.8.13 Hermes Upgrade Compatibility Patch

V3.8.13 fixes a Hermes upgrade path where cards could stop working after upgrading to `v2026.7.7.2` / `0.18.2`: newer Hermes can use a four-component Git tag and can replace `gateway/run.py` during upgrade, leaving the old hook absent while HFC backup/manifest state remains. Detection, repair, and reinstall now recognize that state.

- **More tolerant version metadata**: `v2026.7.7.2`, `0.18.2`, and descriptive strings such as `Hermes Agent v0.18.2 (...)` are recognized.
- **Anchors keep compatible installs usable**: when version metadata is fully unparseable, verified `gateway/run.py` anchors can still fall back through `VERSION + gateway anchors` or `git tag + gateway anchors`.
- **Upgrade leftovers are repairable**: when current unpatched source matches the old backup, `repair` automatically clears stale backup/manifest state. If Hermes really replaced the source, recovery still refuses by default; after confirming the upgrade, the user must explicitly pass `--accept-hermes-upgrade --yes`, which never restores the old backup over new source.

Full release notes: [docs/release-notes-v3.8.13.md](release-notes-v3.8.13.md).

## V3.8.12 Attachment-Summary Duplicate Reply Suppression

V3.8.12 fixes the follow-up issue #82 recurrence: when a completed card already included attachment summaries such as `colors.csv` / `styles.csv`, the plugin previously allowed Hermes' native final reply to pass through as a conservative attachment fallback. Completed events now distinguish generic card summaries from real native file/media delivery requirements.

- **Generic attachment summaries stay card-only**: display summaries from `attachments` no longer force the whole final answer through native reply fallback.
- **Real files and media remain fail-open**: `MEDIA:/tmp/...`, local file paths, `files`, `media_files`, and image/audio/video locals still preserve Hermes native delivery.
- **More precise Gateway completion guard**: the patcher uses `native_delivery` instead of a broad "attachments are non-empty" check.

Full release notes: [docs/release-notes-v3.8.12.md](release-notes-v3.8.12.md).

## V3.8.11 `/hfc` Native Unknown-Command Suppression

V3.8.11 fixes a real Feishu/Lark race where `/hfc status` could render the Hermes Agent card, but Gateway still sent the gray native `Unknown command /hfc` reply. The root cause was that `/commands` waited for real card delivery while the Gateway hook used a short command-claim timeout. The sidecar now returns `handled: true` as soon as it accepts the command and sends the card in the background.

- **Card ownership without duplicate text**: the expected `/hfc status` result is one Hermes Agent diagnostic card and no gray unknown-command reply.
- **Slow Feishu delivery no longer changes ownership**: tenant-token or card-send latency can be slow without making Gateway treat the command as unhandled.
- **More robust Gateway text parsing**: hook runtime falls back to `event.text` and `event.content` when command helper metadata is incomplete.

Full release notes: [docs/release-notes-v3.8.11.md](release-notes-v3.8.11.md).

## V3.8.10 Group Diagnostics and Tool Details

V3.8.10 clarifies the group-chat boundary. Hermes Gateway remains responsible for real @robot triggering, group allowlists, and whether a group message enters the Agent at all. The sidecar renders accepted group messages as cards and adds actionable routing diagnostics.

- **Automatic chat-binding hints**: in a group, `/hfc status` reports when the chat is not listed in `bindings.chats`, explains that fallback/default routing is active, and prints the suggested `hermes-feishu-card bots bind-chat ...` command.
- **@mention and allowlist boundary**: `bindings.group_rules` is read only for safe diagnostics and counts. It does not leak raw chat/user ids, and it does not replace Hermes Feishu adapter admission.
- **Group slash-command behavior**: `/new`, `/model`, `/reset`, and similar commands first pass Hermes group admission, then use standalone command cards. Group `/update` keeps Hermes' native background-upgrade path; V4.2.0's maintenance confirmation is private-chat-only.
- **Richer tool details**: the tool timeline now tries to show argument summaries, duration, and failure reason so slow, failed, or mis-targeted tools are easier to inspect from the card.

Full release notes: [docs/release-notes-v3.8.10.md](release-notes-v3.8.10.md).

## V3.8.9 Feishu Topic Card Continuity Patch

V3.8.9 fixes Feishu/Lark topic reply flows where the first card appears, but later `answer.delta`, `thinking.delta`, `tool.updated`, or `system.notice` events can miss the same card because Hermes switches to a different internal streaming `message_id`. In that state, system notices can also appear both inside the card timeline and as separate gray native messages.

- **One card keeps updating inside the topic**: the sidecar maps later topic events back to the active card session through `reply_to_message_id`.
- **No duplicate gray notices after cardification**: once a session-scoped `system.notice` is applied and queued for asynchronous PATCH, the sidecar returns `applied: true` with `delivery.outcome: accepted`. The hook no longer mistakes that queued state for unknown delivery; real asynchronous failures remain visible through `notice_update_failures` and a redacted `last_update_error`.
- **Hermes v0.18.x Relay metadata support**: the hook runtime preserves Relay `source.message_id` as the original topic reply anchor.

![Feishu topic reply card continuity and reasoning/tool timeline showcase](assets/feishu-topic-card-showcase-v389.png)

The screenshot above shows a real Feishu topic verification: the topic reply pane keeps the card updating, the reasoning/tool timeline, final answer, and footer stats stay on the same card. Context and self-improvement notices enter cards or compact standalone cards instead of spilling out as extra gray native messages.

Full release notes: [docs/release-notes-v3.8.9.md](release-notes-v3.8.9.md).

## V3.8.8 Hermes Native System Notice Cardification

V3.8.8 folds native Hermes gray runtime notices into the Feishu/Lark card experience. `Working` heartbeats, context-window/compression notices, automatic session resets, skill loading, and self-improvement review messages are classified as `system.notice`. If the active task card can still update, the notice goes into the auxiliary "Reasoning and Tools" timeline; otherwise it is sent as a compact standalone notice card.

- **Fewer scattered gray notices**: context, compression, reset, skill-loading, and review messages prefer card delivery.
- **Heartbeats update one entry**: `Working — iteration ...` notices reuse the same `notice_id`, avoiding repeated timeline spam.
- **Still fail-open**: if the sidecar is unavailable, the notice is unknown, or card delivery fails, Hermes native text fallback still runs.

Full release notes: [docs/release-notes-v3.8.8.md](release-notes-v3.8.8.md).

## V3.8.7 Newer Hermes First-Event Compatibility Patch

V3.8.7 fixes issue #75: some newer Hermes streams can start directly with `answer.delta`, `thinking.delta`, `tool.updated`, or `message.completed` instead of sending `message.started` first. Older sidecar versions had no session yet, counted those events as `events_ignored`, and never sent the initial Feishu/Lark card. These message events can now create the card session and send the first card.

- **No hard dependency on `message.started`**: answer, thinking, tool, and completed first events can all start a card.
- **Existing paths remain compatible**: normal `message.started`, interaction, cron completion, and terminal diagnostics behavior is preserved.
- **Stacks with V3.8.6**: Docker/source-stripped Hermes roots without `VERSION` still use Gateway anchor fallback.

Full release notes: [docs/release-notes-v3.8.7.md](release-notes-v3.8.7.md).

## V3.8.6 Docker / Hermes v0.18.0 Compatibility Patch

V3.8.6 fixes the issue #70 Docker install path. Upstream Hermes v0.18.0 / `v2026.7.1` can be deployed without a top-level `VERSION` file, and container images often omit local `.git` metadata too. `doctor --explain`, `install`, and `setup` now continue by reading verified `gateway/run.py` anchors; when those anchors match, the installer uses `gateway_run_013_plus` instead of failing with `Hermes VERSION missing, unknown, or invalid`.

- **Hermes v0.18.0**: `v2026.7.1`, `0.18.0`, and `v0.18.0` are in the compatibility matrix and keep using `gateway_run_013_plus`.
- **Docker no-VERSION fallback**: diagnostics report `version_source: gateway anchors`, `version: unknown`, and the inferred `hook_strategy`.
- **More tolerant version text**: later versions extract numeric versions from descriptive `VERSION` values. If the version text is fully unparseable but `gateway/run.py` anchors validate, diagnostics report `VERSION + gateway anchors` and continue. Unreadable files, symlinks, missing required anchors, and incompatible structures still fail closed.

Full release notes: [docs/release-notes-v3.8.6.md](release-notes-v3.8.6.md).

## V3.8.5 Command Result Card Feedback Patch

V3.8.5 completes the V3.8.4 always-allowed/no-confirm path. When Hermes directly executes `/new`, `/reset`, `/clear`, `/undo`, `/stop`, or direct `/model <model>`, the command result now replies as a Feishu/Lark interactive card instead of gray native text. `/model` switch feedback stays in a green card. At that release, `/update` remained Hermes' native background upgrade; V4.2.0 changes only the exact bare command in a private chat.

- **Direct command results become cards**: the patcher passes the current `event` into hook runtime, so Feishu adapter `send()` can recognize standalone slash-command results.
- **Cleaner interactive updates**: button and dropdown clicks rely on the Feishu callback response to update the original card, without an extra unsupported interactive `message.update` call.
- **Upgrade compatible**: rerunning `install` rewrites the V3.8.4 command-card hook block into the V3.8.5 `event=event` form.

Full release notes: [docs/release-notes-v3.8.5.md](release-notes-v3.8.5.md). The previous WebSocket-native command-card hotfix is documented in [docs/release-notes-v3.8.4.md](release-notes-v3.8.4.md).

## V3.8.4 Feishu WebSocket Command Cards Hotfix

V3.8.4 fixes the V3.8.3 local/private sidecar gap where slash commands still fell back to gray native text. Confirmations for `/new`, `/reset`, and `/undo` now reuse Hermes' Feishu adapter WebSocket card-action channel to send native interactive cards; `/model` uses the same native card path for model selection. Active Agent streaming cards still own approval, clarify, conversation choices, and reasoning/tool timelines; slash commands do not get merged into an unrelated Agent card.

- **WebSocket-native confirmation cards**: the plugin dynamically installs Feishu adapter `send_slash_confirm(...)`, and button clicks route through `_on_card_action_trigger` into `tools.slash_confirm.resolve(...)`.
- **WebSocket-native model picker**: when Hermes asks the Feishu adapter for `send_model_picker(...)`, the plugin installs a Feishu-only picker and writes the callback result back to the same command card.
- **No duplicate choice cards**: when WebSocket-native command cards are available, the sidecar pre-interaction is skipped so `/new` does not show both a sidecar choice card and a native button card.
- **Historical `/update` boundary**: V3.8.4 added no update buttons. From V4.2.0, only an exact private-chat command uses an evidence-bound maintenance confirmation card; every other path stays native.
- **Safe fallback**: if native Feishu cards, the sidecar, polling, or completion updates fail, Hermes native text behavior remains available.

Full release notes: [docs/release-notes-v3.8.4.md](release-notes-v3.8.4.md). The previous standalone command-card baseline is documented in [docs/release-notes-v3.8.3.md](release-notes-v3.8.3.md).

## V3.8.2 Card Timeline Readability Patch

V3.8.2 focuses on the real Feishu reading experience inside the auxiliary timeline. Natural-language pre-tool answer blocks stay in the main body until the next pre-tool answer or terminal event arrives, then move into "Reasoning and Tools"; terminal cards strip already archived intermediate prefaces so the primary content keeps only the final answer.

- **Delayed pre-tool answer folding**: a pre-analysis block no longer flashes away immediately; it is archived only when the next block or terminal state arrives.
- **Cleaner terminal cards**: completed cards remove archived preface text when the final answer already contains it.
- **Clearer timeline hierarchy**: reasoning entries use small primary text, while tool details use smaller, lighter quoted text so long commands do not dominate the answer.
- **Raw thinking stays hidden**: low-level `thinking.delta` remains internal stream state; the timeline only shows user-readable pre-tool answer text.

Full release notes: [docs/release-notes-v3.8.2.md](release-notes-v3.8.2.md).

## V3.8.1 High-Frequency Streaming and In-Feishu Diagnostics Patch

V3.8.1 fixes issue #74. With Hermes Agent 0.17.0+, thinking models, long context, and token-by-token high-frequency deltas, the hook now coalesces `thinking.delta` / `answer.delta` inside the Hermes Gateway process before sending fewer events to the sidecar. This reduces object allocation, lock contention, and HTTP scheduling pressure on the stream-reader thread, avoiding `Stream stale for 180s` failures caused by the plugin path.

- **Gateway-side delta coalescing**: adds `HERMES_FEISHU_CARD_DELTA_COALESCE_MS`, `HERMES_FEISHU_CARD_DELTA_COALESCE_CHARS`, and `HERMES_FEISHU_CARD_DELTA_COALESCE_MAX_PENDING`; defaults work without extra config.
- **Flush before terminal state**: `message.completed` / `message.failed` flush pending deltas for the same message before rendering the terminal card.
- **Read-only commands inside Feishu**: `/hfc help`, `/hfc status`, `/hfc doctor`, and `/hfc monitor` reply with diagnostic cards and do not perform write actions.
- **Safer diagnostics**: `/messages/{message_id}/summary` and `/hfc` cards expose hashed chat/message/thread context instead of raw ids.

Full release notes: [docs/release-notes-v3.8.1.md](release-notes-v3.8.1.md).

## V3.8.0 Card UX and Streaming Stability Upgrade

V3.8.0 focuses on the real Feishu reading experience. The final answer remains in the main content area, reasoning / tool timeline data moves into the auxiliary area, and terminal rendering drains pending updates before writing the final card.

- **Clearer primary answer**: long reasoning and tool lists no longer push the final response out of the main reading area.
- **Less duplication**: when the auxiliary timeline is visible, the footer does not render another "N tool calls" summary.
- **More stable terminal state**: pending card updates are drained before the terminal card render so stale intermediate snapshots do not win the last PATCH.
- **More accurate diagnostics**: `doctor` runs the Hermes runtime import check from the Hermes project root, avoiding false positives from the current repository path.
- **Docker examples updated**: V3.8.0 refreshed the Docker install examples while still using `install-docker.sh` inside existing Hermes containers.

Full release notes: [docs/release-notes-v3.8.0.md](release-notes-v3.8.0.md).

## V3.6.6 Interrupt Dedupe and Install Diagnostics Patch

V3.6.6 fixes issues #67 and #68. `message.completed` now uses the sidecar `applied` response to decide whether the card path really took ownership, and terminal events no longer wait for slow Feishu PATCH calls before ACKing Hermes. This prevents interrupted or backlogged sessions from producing both a streaming card and a native gray text reply. `doctor --explain` / `install` also detect a wrong `--hermes-dir` by reading the `Project:` path from `hermes -V` and suggesting the correct Hermes root.

Full release notes: [docs/release-notes-v3.6.6.md](release-notes-v3.6.6.md).

## V3.7.0 Docker Deployment Adapter

V3.7.0 adds issue #70: existing Hermes Docker container upgrade and install support.

Full release notes: [docs/release-notes-v3.7.0.md](release-notes-v3.7.0.md).

## V3.6.5 Streaming Terminal Stability Patch

V3.6.5 fixes issues #64 and #65. In Feishu thread scenarios, `message.started` now uses the same reply anchor as streaming callbacks for the card session `message_id`, preventing `events_applied=0`. For burst-output models such as DeepSeek, completed events can now backfill the final answer from `message.completed` / `agent_result.final_response` even when no `thinking.delta` or `answer.delta` events were emitted.

Full release notes: [docs/release-notes-v3.6.5.md](release-notes-v3.6.5.md).

## V3.6.4 Thread Reply and Cron Delivery Patch

V3.6.4 fixes issues #61 and #62. When a user sends a message from a Feishu thread, the initial streaming card is now sent back into the same thread through the Feishu reply API and subsequent updates keep patching that card. Cron jobs configured with `deliver: "feishu:oc_xxx"` now parse the chat id from `deliver`, so scheduled jobs can render as cards instead of falling back to plain text.

Full release notes: [docs/release-notes-v3.6.4.md](release-notes-v3.6.4.md).

## V3.6.3 Hermes v0.17 Compatibility and Interaction Patch

V3.6.3 fixes issues #56-#59. For Hermes v0.17.0+ / `v2026.6.19+`, where the real streaming implementation can move into `_run_agent_inner`, the patcher now injects `tool.updated`, `answer.delta`, `thinking.delta`, clarify, and approval hooks into `_run_agent_inner` before falling back to `_run_agent`.

localhost/private sidecars keep sidecar-owned choices as buttons through the Feishu/Lark WebSocket-native card-action path, so the default `card.interaction_mode: auto` needs no public HTTP callback. Numbered choices are retained only for explicit `card.interaction_mode: text`. Native slash/model command cards use the same path, and direct command execution results also stay in cards.

This release also ignores non-Feishu platforms such as Telegram at runtime event construction, and correctly resolves Windows profile paths like `C:\Users\...\AppData\Local\hermes\profiles\thinking`.

Full release notes: [docs/release-notes-v3.6.3.md](release-notes-v3.6.3.md).

## V3.6.2 Runtime Install Patch

V3.6.2 fixes issue #53: `setup` / `install` now detects the Python interpreter that Hermes Gateway actually runs from, such as `~/.hermes/hermes-agent/venv/bin/python`, and installs the same `hermes-feishu-streaming-card` release into that runtime venv before patching `gateway/run.py`.

`doctor --explain` and `doctor --json` now include a `runtime_import` check for `hermes_feishu_card.hook_runtime`. Hook import/emit failures also remain fail-open but are no longer fully silent; Hermes stderr gets a `[hermes-feishu-card] hook failed: ...` diagnostic warning.

Full release notes: [docs/release-notes-v3.6.2.md](release-notes-v3.6.2.md).

## V3.6.1 Compatibility Patch

V3.6.1 fixes issue #47: Hermes `VERSION` values without a leading `v`, such as `0.15.1`, are no longer reported as unsupported by `doctor --explain`. Hermes `0.15.x` / `v0.15.x` continues to use `gateway_run_013_plus` when the required `gateway/run.py` anchors are present.

Full release notes: [docs/release-notes-v3.6.1.md](release-notes-v3.6.1.md).

## V3.6.0 Operations Upgrade

V3.6.0 focuses on real deployment operations after the streaming-card baseline is already in place: diagnosing hook/sidecar/Hermes state, repairing safe installer drift, keeping media/file delivery visible, and making multi-profile routing easier to verify.

- **Readable and machine-readable diagnostics**: `doctor --explain` summarizes the next action for humans, while `doctor --json` reports config, sidecar, Hermes, streaming, install state, and recommendations.
- **Safe installer repair**: `repair --hermes-dir ... --yes` and `setup --repair` rebuild only verifiable manifest/backup state and refuse unverifiable user edits.
- **Media/file safety**: structured Hermes `attachments`, `files`, `media_files`, and image/audio/video objects are summarized in cards while native Hermes media/file delivery remains unsuppressed.
- **Multi-profile operations**: `smoke-feishu-card --profile-id`, `bots test --profile-id`, CLI `status`, and `/health.routing.profiles` expose profile-scoped routing state.
- **Compatibility matrix**: tests cover Hermes `v2026.4.23`, `v2026.5.7`, `v2026.5.16+`, `v2026.5.29`, `v2026.6.19+`, `v2026.7.1+`, `0.13.x`, `0.14.x`, `0.15.x`, `0.17.x`, `0.18.x`, and semver `VERSION` values with or without a `v` prefix.

Full release notes: [docs/release-notes-v3.6.0.md](release-notes-v3.6.0.md).

## V3.5.x Runtime Baseline

- **End-to-end ordering for one card**: runtime sends, sidecar updates, and terminal Feishu PATCH calls are ordered/coalesced by message id, reducing thinking/answer truncation under backlog.
- **Faster streaming updates**: sidecar events ACK quickly while card updates are coalesced; terminal events prioritize the final card update in the background.
- **Feishu JSON 2.0 buttons fixed**: interaction buttons now use direct `button` elements with `behaviors.callback`, avoiding PATCH failures in active cards.
- **Queued follow-up native text suppression**: queued completions emit `message.completed` into the card path and suppress native resend once the Feishu card is delivered.
- **`.env` credential fallback**: `load_config()` reads `.env` next to the selected config file, so manual sidecar restarts do not silently enter no-op mode when credentials live beside Hermes config.
- **Chinese README homepage reorganized**: the homepage leads with user scenarios, V3.5.x value, installation, troubleshooting, and release history.
- **V3.6.0 operations polish**: profile-targeted smoke checks, routing profile diagnostics, structured attachment summaries, and safe repair build on the V3.5.x baseline.

## V3.5.0 Feature Highlights

- **Feishu button interaction loop**: Hermes approval and choice prompts are rendered inside the same streaming card; clicking a button records the choice in the sidecar, lets the Hermes hook continue, and updates the original card.
- **issue #41 fixed**: multi-reply and newer Hermes streaming flows keep using card updates, so final answers no longer fall back to native text after the first reply.
- **PR #42 handled**: cron card routing now prefers `job['deliver']` and scheduler-resolved Feishu targets, so jobs migrated from Discord/Telegram are not skipped because of stale `origin.platform`.
- **Long table/code protection improved**: a single Markdown table or fenced code block longer than `MAIN_CONTENT_CHUNK_CHARS` is split into multiple still-valid Markdown blocks instead of raw fragments.
- **thinking truncation fixed**: Hermes interim assistant callbacks are treated as complete thinking blocks via `thinking.delta(mode=append_block)`, preventing missing characters or glued sentences.
- **Hermes `v0.14.0` / `v2026.5.16+` support remains verified**: the installer selects `gateway_run_013_plus`; `v2026.4.x` remains on `legacy_gateway_run`.
- **issue #39 fixed**: whitespace-only `message.completed.answer` values no longer clear answers already streamed through `answer.delta`, preventing DeepSeek V4 Pro tool-call flows from ending with an empty Feishu card.
- **issue #31 fixed**: PATCH updates for the same Feishu card are serialized per session, preventing older snapshots from landing after newer content and making thinking/answer text flicker, truncate, or roll back.
- **safer concurrent event sequences**: runtime sequence allocation is locked so concurrent Hermes callbacks cannot produce duplicate sequence ids for valid `thinking.delta` / `answer.delta` chunks.
- **issue #25 fixed**: Hermes v2026.5.7 started hooks now treat `event_message_id` as the explicit `message_id`, preventing `message.started` and `message.completed` fallback card ids from diverging.
- **Hermes 0.13.0+/0.14.0 and later**: the installer selects the `gateway_run_013_plus` hook strategy from the Hermes version and code anchors.
- **older Hermes remains supported**: Hermes `v2026.4.23` through `0.12.x` continues to use the `legacy_gateway_run` strategy; no plugin downgrade is required.
- **doctor reports compatibility**: `doctor` prints `hook_strategy`, `compatibility`, and anchor detection results so you can confirm the selected path.
- **Reinstall the hook after upgrading**: run `install --hermes-dir ... --yes` after upgrading so Hermes uses the matching hook implementation.
- **issue #23 fixed**: multi Hermes profile + multi Feishu bot deployments explicitly identify profile ids and route to the matching bot.
- **Multi-profile / multi-bot polish**: per-bot/profile title, cron final cards, attachment summaries + native media delivery, and reply card context.

## One-Line Install

macOS / Linux:

```bash
curl -fsSL https://raw.githubusercontent.com/baileyh8/hermes-feishu-streaming-card/main/install.sh | bash
```

Windows PowerShell:

```powershell
irm https://raw.githubusercontent.com/baileyh8/hermes-feishu-streaming-card/main/install.ps1 | iex
```

The installer installs or upgrades the package, reads or prompts for Feishu credentials, writes `~/.hermes/.env`, and runs the integrated setup command:

```bash
python3 -m hermes_feishu_card.cli setup --hermes-dir ~/.hermes/hermes-agent --config ~/.hermes/config.yaml --yes
```

The local, Docker, and PowerShell installers expose the same settings: `--config`, `--env-file`, `--version`, `--profile-id`, `--event-url`, and `--no-repair`; PowerShell uses `-Config`, `-EnvFile`, `-Version`, `-ProfileId`, `-EventUrl`, and `-NoRepair`. Existing one-line invocations remain valid. Resolution order is always explicit arguments > process environment > selected `.env` > script defaults.

```bash
bash install.sh \
  --config ~/.hermes/config.yaml \
  --env-file ~/.hermes/.env \
  --version latest \
  --profile-id child \
  --event-url http://127.0.0.1:8765/events \
  --no-repair
```

`setup` atomically changes only `HERMES_FEISHU_CARD_PROFILE_ID` and `HERMES_FEISHU_CARD_EVENT_URL` in the selected `.env`; comments, ordering, and unknown keys are preserved. The event URL must be an HTTP(S) endpoint ending in `/events`, without credentials, query, or fragment. Loopback, `host.docker.internal`, and single-label Docker Compose service hosts are accepted.

After installation:

```bash
python3 -m hermes_feishu_card.cli status --config ~/.hermes/config.yaml
```

Common environment variables:

| Variable | Default | Description |
|---|---|---|
| `HFC_VERSION` | `latest` | Version to install, such as `v3.8.18`, `v3.6.6`, or `main` |
| `HERMES_DIR` | `~/.hermes/hermes-agent` | Hermes Agent Gateway directory |
| `HFC_PYTHON` | Auto-detected Hermes venv first | Explicit Python override for `install.sh` |
| `HFC_CONFIG` | `~/.hermes/config.yaml` | sidecar config path |
| `HFC_ENV_FILE` | `.env` next to `HFC_CONFIG` | Feishu credential file |
| `HFC_SKIP_START` | `0` | Set to `1` to install the hook without starting sidecar |
| `HFC_NO_PROMPT` | `0` | Set to `1` for non-interactive automation |

High-frequency streaming knobs usually do not need manual tuning:

| Variable | Default | Description |
|---|---|---|
| `HERMES_FEISHU_CARD_DELTA_COALESCE_MS` | `250` | Maximum Gateway-runtime wait before flushing coalesced deltas; set `0` to disable |
| `HERMES_FEISHU_CARD_DELTA_COALESCE_CHARS` | `600` | Flush immediately once pending deltas reach this character count |
| `HERMES_FEISHU_CARD_DELTA_COALESCE_MAX_PENDING` | `128` | Maximum pending delta sessions kept in Gateway runtime |

## Docker Containers

Run these examples after `v6.2.2` is published. The default `latest` resolves the published stable release. [Release notes](release-notes-v6.0.1.md#english-summary)

Use `install-docker.sh` inside an existing Hermes container. It defaults to
`/opt/hermes` for Hermes and `/opt/data/config.yaml` for sidecar config. The
script selects Hermes venv Python and does not fall back to system Python unless
`HFC_PYTHON` is set.

The Compose example defaults `HFC_VERSION` to `v6.2.2`.

Example:

```bash
export FEISHU_APP_ID=cli_xxx
export FEISHU_APP_SECRET=xxx
export HFC_VERSION=v6.2.2
bash install-docker.sh --profile-id child --event-url http://hfc-sidecar:8765/events
```

GitHub Releases also include `hermes-feishu-card-<version>-macos.tar.gz`, `hermes-feishu-card-<version>-linux.tar.gz`, and `hermes-feishu-card-<version>-windows.zip`. Download one, extract it, and run `install.sh` or `install.ps1`. See [README-install.md](../README-install.md) for package details.

## Manual Install

```bash
git clone https://github.com/baileyh8/hermes-feishu-streaming-card.git
cd hermes-feishu-streaming-card && pip install -e ".[test]"
export FEISHU_APP_ID=cli_xxx FEISHU_APP_SECRET=xxx
python3 -m hermes_feishu_card.cli setup --hermes-dir ~/.hermes/hermes-agent --yes
```

`setup` generates config, validates Hermes (older Hermes from `v2026.4.23` through `v2026.4.x`, plus Hermes `0.13.0+`, `0.14.0`, `0.15.x`, `0.17.x`, `0.18.x` / `v2026.5.16+` / `v2026.6.19+` / `v2026.7.1+` anchors), installs the package into the Hermes Gateway runtime venv Python, installs the hook, starts the sidecar, and checks health — all in one pass. On Linux with an available systemd user manager, the sidecar runs in an independent restartable transient service instead of sharing the `hermes-gateway` cgroup; macOS, Windows, and environments without that manager keep the detached-process fallback. Hermes semantic `VERSION` values may include or omit the `v` prefix, and descriptive values such as `Hermes Agent v0.18.2 (...)` are parsed for the numeric version token. Since V3.8.6, Docker/source-stripped installs without `VERSION` or `.git` metadata can fall back to verified `gateway/run.py` anchors; current versions also fall back to anchors when readable `VERSION` metadata is unparseable.

After a multi-profile setup, use `doctor` to inspect the complete redacted route chain without mutation. `status` summarizes runtime routing/profile events and `/health` reports only its actual routing-health fields. `doctor` never renders App Secret, tokens, or URL credentials:

```bash
python3 -m hermes_feishu_card.cli doctor \
  --config ~/.hermes/config.yaml \
  --hermes-dir ~/.hermes/hermes-agent \
  --profile-id child \
  --explain
```

## Core Features

- **Multi-profile in-process** (new in V3.3.0): one sidecar serves multiple Hermes profiles with `profile_id:message_id` composite keys for session isolation and per-profile credentials/bot routing
- **Multi-bot routing & group chat**: register bots in `bots.items`, map `bindings.chats` to `chat_id`, use `group_rules` for safe diagnostics, and keep real @robot/allowlist admission in Hermes Gateway
- **Profile / bot card titles**: global, profile, and bot card titles are supported, with bot-level titles taking precedence
- **Streaming thinking**: renders `thinking.delta`, filters `<think>`/`</think>` and DeepSeek `<thinking>`/`</thinking>` tags
- **Progressive answer**: streams `answer.delta` into one card, replaces thinking on completion
- **Approval/choice interactions**: Hermes approval, clarify choices, and independent slash commands prefer Feishu button cards; when unavailable they fall back to numbered/text choices and Hermes' native text reply path
- **Cron final cards and reply context**: cron jobs can deliver final cards, and reply cards preserve the needed context
- **Attachment summaries and native media delivery**: cards show attachment summaries while the hook keeps Hermes native media/file delivery paths unsuppressed
- **Tool call tracking**: `tool.updated` shows cumulative call count and status
- **Runtime footer**: duration, model, tokens, context %. Non-terminal cards show a rotating braille spinner
- **Table limit protection**: V4.1 defaults to lossless `compact` conversion after five rendered tables; explicit `truncate` preserves the earlier omission behavior
- **Platform check fix** (new in V3.3.0): non-Feishu platforms no longer swallowed by the complete hook
- **Fault isolation**: sidecar unavailable → Hermes hook fail-open, native text continues working
- **Safe installer**: fail-closed, checks version and code structure before writing. `restore`/`uninstall` refuse on modified files

## Upgrading

Before upgrading to v6.0.1, wait for active tasks and segmented replies to finish, then stop the existing services through their usual managers. Keep the same configuration, credentials and HOME. On macOS/Linux PM installations, the installer's printed `status` command works from any directory. [Compatibility mode upgrade guide](upgrade-v4-to-v5.en.md) · [PM installation and recovery](wiki/pm-recovery.md)

Upgrading from V3.2.x/V3.3.0/V3.4.x/V3.5.x/V3.6.x/V3.7.x/V3.8.0-V3.8.17 to V3.8.18 is backward-compatible. **Single-profile configs need no changes.** If Hermes uses its own venv, rerun `setup` or `install` after upgrading so the package also lands in the Hermes runtime Python and the hook is refreshed. V3.8.18 keeps V3.8.10 group diagnostics, the V3.8.11 `/hfc` command-claim fix, V3.8.12 attachment-summary duplicate reply suppression, V3.8.13 Hermes upgrade compatibility, V3.8.14 WebSocket interaction card actions, V3.8.15 input-attachment duplicate reply suppression, the V3.8.16 reused-topic-`message_id` card fix, and the V3.8.17 cron routing-intent fix, then fixes cron cards that could not return to their originating Feishu topic thread; run `doctor --explain` once after upgrading and verify a normal chat, a topic reply, the target group with `/hfc status`, `/new`, `/model`, two consecutive messages in the same topic, and one cron job created from a topic thread.

```bash
# 1. Stop sidecar
python3 -m hermes_feishu_card.cli stop --config ~/.hermes_feishu_card/config.yaml

# 2. Update code
cd /path/to/hermes-feishu-streaming-card
git checkout v3.8.18 && pip install -e ".[test]" --upgrade

# 3. Diagnose Hermes hook strategy and anchors
python3 -m hermes_feishu_card.cli doctor --config ~/.hermes_feishu_card/config.yaml --hermes-dir ~/.hermes/hermes-agent

# 4. Reinstall hook when hook_strategy should change
python3 -m hermes_feishu_card.cli install --hermes-dir ~/.hermes/hermes-agent --yes

# 5. Start sidecar
python3 -m hermes_feishu_card.cli start --config ~/.hermes_feishu_card/config.yaml
```

**Using multi-profile**: add a `profiles` section to `config.yaml` (see multi-profile config example below) with per-profile `feishu.app_id`/`app_secret`. Environment variables `FEISHU_APP_ID`/`FEISHU_APP_SECRET` are ignored in multi-profile mode.

**Rolling back to V3.2**: stop sidecar, `git checkout v3.2.1`, reinstall `pip`, restore backed-up `config.yaml`, re-run `install` + `start`.

## Configuration

Copy `config.yaml.example` locally. Never commit real credentials. Three common setups:

**Single Profile (minimal)** — quickest way to start:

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

**Single Profile + Multi-bot** — register bots, route by chat_id:

```yaml
server:
  host: 127.0.0.1
  port: 8765
feishu:
  app_id: ""
  app_secret: ""          # fallback only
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

**Multi-profile** (new in V3.3.0) — one sidecar, multiple Hermes instances, isolated per profile:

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
  group_rules:
    enabled: false
card:
  title: Hermes Agent
  footer_fields: [duration, model, input_tokens, output_tokens, context]
```

In multi-profile mode, `FEISHU_APP_ID`/`FEISHU_APP_SECRET` env vars are ignored. `footer_fields` accepts: `duration`, `model`, `input_tokens`, `output_tokens`, `context`, `subscription_usage`, `output_rate`. `subscription_usage` is disabled by default. When enabled, only completed GPT turns attributed to `openai-codex` use Hermes runtime `fetch_account_usage("openai-codex")` to show remaining quota in the `5h 26% · weekly 89%` style. Attribution comes from the turn's `provider` or an `openai-codex/gpt-…` model identifier; a bare GPT name cannot distinguish subscription use from an API key. Non-GPT models, other providers and unknown routes neither fetch nor display this quota, and model changes do not carry it to the next turn. Older Hermes versions without route metadata, missing login, network errors, and timeouts silently omit it.

`output_rate` is disabled by default and appears only in the completion card footer. It divides the turn's actual output tokens by the summed observation windows of its model invocations. Streamed calls use the first accepted chunk/event through response end, shown as `~42 tok/s (流式)`. That event may contain role metadata, reasoning or a Responses lifecycle frame, so this is not pure answer decoding speed. Without a first-chunk timestamp it uses the whole request duration, shown as `~42 tok/s (含TTFT)`; this can also include retry waits. Tool execution and waits between invocations are excluded; duplicate request IDs count once. Missing usage or valid timing, model/provider changes, MoA aggregator calls, fewer than 20 output tokens or a total window below 0.3 seconds hide the field. It is never estimated from text length. Data comes from Hermes `post_api_request` usage and invocation timestamps. A live rate while the turn runs is not implemented. See [timing definitions](wiki/observed-timing.md).

### Card width

`card.width_mode` uses the native Feishu [Card JSON 2.0 width modes](https://open.feishu.cn/document/feishu-cards/card-json-v2-structure):

- `default` (the default): preserves the existing layout by omitting `config.width_mode` from the outgoing JSON; it does not enable `fill`.
- `compact`: emits `config.width_mode: compact`, requesting compact width.
- `fill`: emits `config.width_mode: fill`, requesting adaptive chat-window width.

Precedence is global `card.width_mode` < `profiles.<id>.card.width_mode` < the selected bot's `card.width_mode`. Bots live under `bots.items.<id>` in single-profile mode or `profiles.<id>.bots.items.<id>` in multi-profile mode. Omission inherits the parent setting; explicit `default` resets an inherited `compact` / `fill`. Values are trimmed and lowercased; an empty string, `null`, or any other value is a configuration error.

Merge this width-only fragment into your existing configuration, retaining its credentials, bots, and routing:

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
            width_mode: compact  # Overrides the profile; use default to reset the layout
```

This setting applies to HFC's JSON 2.0 delivery paths, including streaming/final replies, oversized-content handoff, and repair cards. JSON 1.0 approval/legacy cards do not support this field: they keep their existing `wide_screen_mode` and are not converted to JSON 2.0. A width mode is not a fixed-pixel sizing control; it cannot set a fixed pixel height or bypass Feishu/Lark window, device, or layout constraints. The client determines the final display.

### Body tables

`card.native_tables` (default `false`) renders body Markdown tables as the card's **native `table` element**:

```yaml
card:
  native_tables: true
```

The Markdown rich-text component cannot set a table column width ("表格的富文本语法不支持设置列宽等"), so the client distributes the columns by content and a long value column is squeezed into mid-word breaks. The native `table` element supports `row_height: auto` — the row grows to fit wrapped content instead of clipping the cell with an ellipsis — plus a per-column `width`. When enabled, HFC:

- derives column percentages summing to 100%; 2–6 columns use 15%~70% bounds, a single column fills the width, and wider tables use a lower minimum;
- sets `row_height: auto`, `row_max_height: 999px` and a grey header;
- sets `page_size` to `min(data rows, 10)` (Feishu accepts 1~10 only);
- keeps the original order, interleaving table elements with the surrounding Markdown, with ids like `main_content_t0`.

Boundaries and fallback:

- Only tables the native element can represent are converted: tables without data rows, with more than 50 columns, or with any normalized header/cell exceeding 1,200 characters keep their complete Markdown. Other eligible tables still convert. The 1,200-character threshold is an HFC display policy, not a claim about the platform API limit.
- If the richer payload pushes the whole card past the safe Feishu budget (5 tables / 200 elements / 28,000 UTF-8 bytes), HFC re-renders once with `false` before the long-content handoff, so a table never costs the answer.
- The five-tables-per-card limit is unchanged (table six onward is still handled by `table_overflow_mode`).
- `row_height: auto` requires Feishu client V7.33+ and `data_type: markdown` requires V7.14+; older clients fall back to a fixed row height and an ellipsis at the cell edge.
- The default `false` keeps the Markdown layout; indivisible tables now retain their full source rather than a fold notice; profile / bot overrides are supported and the sidecar must be restarted.

### Card text sizes

`card.text_sizes` configures `body`, `reasoning`, `tool`, `notice`, and `footer`. Base, profile, and bot settings merge by role, with bot settings taking precedence:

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

Mappings accept only `default`, `pc`, and `mobile`. Allowed sizes are `heading-0`, `heading-1`, `heading-2`, `heading-3`, `heading-4`, `heading`, `normal`, `notation`, `xxxx-large`, `xxx-large`, `xx-large`, `x-large`, `large`, `medium`, `small`, and `x-small`; `normal_v2` is a custom alias in platform examples and is rejected. With no text-size setting, the existing text-size JSON is unchanged. See above for width modes; Feishu/Lark still controls the final layout.

## Feishu App Setup

```bash
export FEISHU_APP_ID=cli_xxx FEISHU_APP_SECRET=xxx
# Real Feishu smoke test:
python3 -m hermes_feishu_card.cli smoke-feishu-card --config config.yaml.example --chat-id oc_xxx
```

## Hermes Gateway Streaming And Thinking

Ensure Hermes `config.yaml` has `streaming.enabled: true` and `streaming.transport: edit`. Avoid `display.platforms.feishu.streaming: false`. Do not treat `display.show_reasoning` as required — it may prepend a reasoning code block to the final text, interfering with the card streaming experience. If the model only returns final answers (no thinking deltas), the card shows the final answer directly.

## CLI Commands

| Command | Description |
|---------|-------------|
| `setup --hermes-dir ... --yes` | One-shot install (config, check, hook, sidecar, health); defaults to boot persistence when Linux capabilities are ready, otherwise warns and starts transiently; use `--transient` to opt out, and add `--accept-hermes-upgrade` only after confirming Hermes replaced source |
| `doctor --config ... --hermes-dir ...` | Diagnostics: `version_source`, `version`, `minimum_supported_version`, `run_py_exists`, `hook_strategy`, `compatibility`, anchors, `reason`; supports `--explain` / `--json` |
| `install --hermes-dir ... --yes` | Install hook into Hermes; after confirming replaced source, add `--accept-hermes-upgrade` for one-step recovery and reinstall |
| `repair --hermes-dir ... --yes` | Repair verifiable hook manifest/backup state without overwriting user edits; changed upgrade source requires explicit `--accept-hermes-upgrade` |
| `setup --repair ... --yes` / `--no-repair` | Automatically repair known-safe state, or explicitly opt out |
| `restore --hermes-dir ... --yes` | Restore original Hermes files |
| `uninstall --hermes-dir ... --yes` | Uninstall and restore |
| `start --config ...` | Start sidecar; when `HERMES_DIR` is configured, first refuse a silent start if an upgrade removed the hook |
| `stop --config ...` | Stop sidecar after validating its PID/token and recorded process manager identity |
| `status --config ...` | Sidecar, routing, profile diagnostics, metrics, and Hermes hook install status |
| `smoke-feishu-card --profile-id ... --chat-id ...` | Send a real Feishu smoke card for a specific profile |
| `bots list|show|add|remove --config ...` | Manage bot registry |
| `bots test --profile-id ... --chat-id ...` | Run a real Feishu bot smoke for a specific profile/bot |
| `bots bind-chat|unbind-chat --config ...` | Manage chat bindings |

## Architecture

```text
Hermes Gateway
  └─ minimal hook in gateway/run.py
       └─ hermes_feishu_card.hook_runtime
            └─ HTTP POST /events ——→  sidecar server
                                      ├─ CardSession state machine
                                      ├─ render_card() card rendering
                                      ├─ FeishuClient tenant token / send / update
                                      ├─ throttling, retry, locks, diagnostics
                                      └─ /health metrics
```

The Hermes hook converts `message.started` / `thinking.delta` / `answer.delta` / `tool.updated` / `message.completed` / `message.failed` into `SidecarEvent` and forwards to the sidecar. The sidecar owns full session state and the Feishu CardKit boundary — independently testable, restartable, and diagnosable. Historical code is archived under `legacy/` (`installer_v2.py`, `gateway_run_patch.py`, `patch_feishu.py`, etc.) — not the active runtime. Current development uses `hermes_feishu_card/`. See [docs/migration.en.md](migration.en.md).

## FAQ

- **No thinking / not streaming**: check Hermes `streaming.enabled: true` + `streaming.transport: edit`, confirm model exposes reasoning deltas. Don't blindly enable `show_reasoning`.
- **No real Feishu cards**: without credentials, the sidecar uses a no-op client. In multi-profile mode, check each profile's `feishu` config.
- **Hook installed but cards never arrive**: run `doctor --explain` and check `Runtime import`. If Hermes runtime cannot import `hook_runtime`, rerun `setup` or `install --hermes-dir ... --yes`.
- **Gateway is running but Feishu never responds**: run `doctor --explain` and check `Feishu SDK`. If it reports `feishu_sdk_incompatible`, rerun `setup` or `install --hermes-dir ... --yes` so the installer can repair the SDK, then restart Hermes Gateway.
- **Duplicate cards**. Inspect `/health` metrics such as `events_received` and `feishu_send_successes`. Separate turns may legitimately open separate cards even when Hermes reuses a message ID.
- **An old placeholder remains after restart**. If Feishu accepted the placeholder before the checkpoint write failed, the final answer can arrive in a new card and the placeholder may remain visible. An upgrade can also repeat an earlier unconfirmed create with no checkpoint, or resend a segment the older version sent without confirmation. [Card recovery and retries](wiki/card-restart-recovery.md)
- **Text resembles a suppressed system notice**. `card.suppressed_notice_kinds` applies only to notices from verified producers. Ordinary replies and edits still go through, even when they quote a notice template verbatim. [Notice ownership and suppression](wiki/notice-ownership.md)
- **Multi-profile route is unclear**: run `status --config ...` and inspect `routing.last_route`, `profile.<id>.events`, and `profile.<id>.last_profile_source`, then verify directly with `smoke-feishu-card --profile-id ...` or `bots test --profile-id ...`.
- **Gray native text**. Hermes can send the complete reply as native text when policy selects it, the answer exceeds the card budget, or a card write cannot be confirmed. If you see duplicate text, check whether Feishu had confirmed the final card write. [Card recovery and retries](wiki/card-restart-recovery.md)
- **`doctor` unsupported**: Hermes must have `gateway/run.py` anchors recognized by the current hook. Version metadata may be `VERSION`, a Git tag, descriptive text, or anchor fallback, but unreadable files and incompatible anchors fail closed.
- **No cards after upgrading Hermes 0.13.0+/0.14.0/0.15.x/0.17.x/0.18.x**: run `doctor --config ... --hermes-dir ...` to inspect `hook_strategy`, `compatibility`, and anchors. If the installer reports that current unpatched source differs from the old backup and you have confirmed an intentional Hermes upgrade, run `install --hermes-dir ... --accept-hermes-upgrade --yes`; otherwise do not bypass the default refusal.
- **Restore fails**: file modified → `restore`/`uninstall` refuse to overwrite. Run `doctor --explain` to inspect manifest/backup/run.py state; if it reports an automatic repair path, run `repair --hermes-dir ... --yes`. Use `repair --hermes-dir ... --accept-hermes-upgrade --yes` only after confirming that a Hermes upgrade replaced source; manually back up and inspect any other difference.
- **Footer tokens wrong**: abnormal values filtered; if still wrong, inspect Hermes `tokens`/`context` metadata.
- **Table limit exceeded**: V4.1 `compact` retains table six onward as field lists. A terminal card above the 28,000-byte budget hands the complete answer to Hermes native delivery rather than truncating it.

## Version History

| Version | Date | Highlights |
|---------|------|-----------|
| [v4.4.0](release-notes-v4.4.0.en.md) | 2026-08-31 | Current-Hermes capability center, category/detail navigation, safe quick actions, native KPI cards, real backlog depth, and extreme-Markdown safe folds |
| [v4.3.8](release-notes-v4.3.8.en.md) | 2026-08-29 | Issue #244: persistent-by-default setup with explicit transient fallback; Issue #245: fixes the batch-clarify sequence race; PR #242: proxy-environment support for remote Feishu/Lark HTTP |
| [v4.3.7](release-notes-v4.3.7.en.md) | 2026-08-26 | Issue #240 / PR #241: the installer exact matcher supports Hermes session-scoped media/local delivery filters while keeping every other keyword call fail-closed |
| [v4.3.6](release-notes-v4.3.6.en.md) | 2026-08-25 | Issue #237: unanchored topic creation uses `chat_id` instead of Feishu's rejected `receive_id_type=thread_id`; PR #228: approval/clarify cards and completion notifications support configurable requester `@` mentions |
| [v4.3.5](release-notes-v4.3.5.en.md) | 2026-08-24 | Prevents the HFC `edit_message` wrapper from forwarding unsupported internal `metadata` to the Hermes v2026.8.3 Feishu adapter while preserving metadata-aware adapters and ordinary unknown-keyword `TypeError` behavior |
| [v4.3.4](release-notes-v4.3.4.en.md) | 2026-08-24 | Avoids reverse-DNS startup stalls for the runtime interaction listener and permits process exit without an explicit close; V3 Hybrid `doctor --json` uses the V3 inspector instead of emitting Legacy manifest/hash/path failures |
| [v4.3.3](release-notes-v4.3.3.en.md) | 2026-08-24 | Preserves the reply anchor and `reply_in_thread` placement when the first reply creates a thread; completion notifications remain in that thread, while an explicit thread text reply without an anchor fails closed |
| [v4.3.2](release-notes-v4.3.2.en.md) | 2026-08-23 | Issue #227: keeps schema 2.0 streaming ownership separate from the legacy interaction callback card, fixing `230099/200800` and `200673` |
| [v4.3.1](release-notes-v4.3.1.en.md) | 2026-08-20 | Fixes Hermes 0.20 / Feishu WebSocket profile, callback, and streaming resume after a click, the first text-fallback reply, and v4.3.0 persistent-enable reconciliation |
| [v4.3.0](release-notes-v4.3.0.en.md) | 2026-08-19 | Hermes v2026.8.3 Hybrid capability proof and V3 installer, single-owner runtime interactions, fixed-tag restore, linger-backed systemd persistence, and local candidate fixes across Issues #210–#223 |
| [v4.2.12](release-notes-v4.2.12.en.md) | 2026-08-11 | Capability-aware approval cards with server-side choice validation, plus a stable zero-tool reasoning timeline |
| [v4.2.11](release-notes-v4.2.11.en.md) | 2026-08-10 | Issue #202 freezes superseded interaction cards as “moved to the interaction card” history snapshots while preserving content, tool history, and fail-open PATCH behavior |
| [v4.2.10](release-notes-v4.2.10.en.md) | 2026-08-10 | Non-loopback sidecar HMAC, absolute interaction expiry and late-callback rejection, plus cross-platform CI, CodeQL, Dependabot, and immutable Action pins |
| [v4.2.9](release-notes-v4.2.9.en.md) | 2026-08-09 | Issue #197 answer-backed quote summaries, PR #196 non-blocking slash confirmations, and PR #199 authenticated multi-select/custom-answer forms |
| [v4.2.8](release-notes-v4.2.8.en.md) | 2026-08-05 | All three installers persist process-supplied Feishu credentials, POSIX dotenv files use mode `0600`, and logs do not print credential values |
| [v4.2.7](release-notes-v4.2.7.en.md) | 2026-08-05 | Issue #193 and PRs #180/#181: Windows probe timeouts, manifest paths, parent `HERMES_HOME`, detached-runner PID handling, and PowerShell failure propagation |
| [v4.2.6](release-notes-v4.2.6.en.md) | 2026-08-04 | Issues #187–#190, exact Hermes 0.20 Base support, repeated choice cards, short-terminal-postscript preservation, and bare Feishu `/update` venv/fetch/version fixes |
| [v4.2.5](release-notes-v4.2.5.en.md) | 2026-08-02 | Audit safety hotfix for canonical turn isolation, maintenance recovery, executable doctor actions, pinned stable-tag installs, and an exact tested tag release gate |
| [v4.2.4](release-notes-v4.2.4.en.md) | 2026-08-01 | Every new reply quoting the same topic message opens an independent card while in-turn streaming remains correlated through the reply alias |
| [v4.2.3](release-notes-v4.2.3.en.md) | 2026-08-01 | The WebSocket hook preserves `/update` evidence fingerprints so the sidecar can complete evidence-bound confirm/cancel transitions; missing or mismatched evidence remains fail-closed |
| [v4.2.2](release-notes-v4.2.2.en.md) | 2026-08-01 | `/update` confirm/cancel asynchronously PATCH the original card after fast acknowledgement; cancel is terminal with no updater, and confirm publishes preparation before maintenance starts |
| [v4.2.1](release-notes-v4.2.1.en.md) | 2026-07-31 | Registers the live runner at Gateway startup so the first heartbeat carries complete active-work evidence and the first private-chat `/update` after restart is not refused |
| [v4.2.0](release-notes-v4.2.0.en.md) | 2026-07-31 | A bare private-chat `/update` uses an evidence-bound confirmation and independent maintenance runtime to run the official updater and restore the same HFC version, hooks, sidecar, and Gateway |
| [v4.1.4](release-notes-v4.1.4.en.md) | 2026-07-31 | Issue #171: official Windows install/setup can rebuild a missing manifest when legacy owned hooks and clean backups match byte-for-byte; outside-block edits and inconsistent evidence remain refused |
| [v4.1.3](release-notes-v4.1.3.en.md) | 2026-07-29 | Issue #158: verified same-Hermes-target plan transitions converge through the official atomic acknowledgement path, with explicit migration/review commands from doctor |
| [v4.1.2](release-notes-v4.1.2.en.md) | 2026-07-29 | Fixes the stale-heartbeat second-restart race and duplicate recording of one tool call by stable and legacy progress paths |
| [v4.1.1](release-notes-v4.1.1.en.md) | 2026-07-28 | Upgrade-recovery hotfix: heartbeat waiting without a fence, constrained review acknowledgement, fail-closed legacy pidfile/process handling, and Hermes-venv/running-identity alignment during setup |
| [v4.1.0](release-notes-v4.1.0.en.md) | 2026-07-28 | Exact per-chat native policy, lossless compact rendering for excess tables, authenticated runtime integrity with strict repair, and four explicit service managers |
| [v4.0.21](release-notes-v4.0.21.en.md) | 2026-07-28 | Issue #155 archives only at an explicit `answer -> tool` boundary so post-tool final answers stay visible; Issue #147 real Feishu acceptance observed a completion card plus native image and two answer segments in one card with no matching native duplicate or uncertain-delivery warning; it does not claim screenshot or desktop/mobile visual QA |
| [v4.0.20](release-notes-v4.0.20.en.md) | 2026-07-22 | Issue #153: queued notice ACKs use `accepted`, with redacted metrics and codes for real PATCH failures |
| [v4.0.19](release-notes-v4.0.19.en.md) | 2026-07-22 | Avoids `pip --user` inside the Hermes venv and stops immediately with the real pip failure |
| [v4.0.18](release-notes-v4.0.18.en.md) | 2026-07-22 | Checks the Hermes Feishu SDK constructor capability, repairs stale `lark-oapi`, and exposes operations guidance |
| [v4.0.17](release-notes-v4.0.17.en.md) | 2026-07-22 | Correlates parallel same-name tools by real call ID and reports one count and duration per invocation |
| [v4.0.16](release-notes-v4.0.16.en.md) | 2026-07-22 | Deduplicates loading state, removes the empty body placeholder after tools start, and restores real tool durations |
| [v4.0.15](release-notes-v4.0.15.en.md) | 2026-07-22 | Issue #141: compact tool-event styling, same-card loading animation, and CLI protection when Hermes upgrades remove the hook |
| [v4.0.14](release-notes-v4.0.14.en.md) | 2026-07-20 | Issue #142: orphaned long-task heartbeats stay running, reuse one card per original message anchor, and complete on the final event |
| [v4.0.13](release-notes-v4.0.13.en.md) | 2026-07-20 | Cardifies every non-empty Hermes slash-command feedback message, updates one card for multi-message feedback, and shows manual `/compress` progress and terminal results in place |
| [v4.0.12](release-notes-v4.0.12.en.md) | 2026-07-18 | Issues #133/#136: visible context-compaction phases, five text-size roles with PC/mobile mappings, selected-env credentials, and degraded Noop health/failure metrics |
| [v4.0.9](release-notes-v4.0.9.en.md) | 2026-07-16 | Issue #130: preserve the live Lark WebSocket event-handler identity and update only the card callback on the WS thread; thanks to @Jasonsun77 for the complete crash-loop evidence |
| [v4.0.8](release-notes-v4.0.8.en.md) | 2026-07-16 | Issue #127: cron cards retain the text while Hermes native `media_files` delivery uploads the actual attachment; thanks to @zyq2552899783-lgtm for the report |
| [v4.0.7](release-notes-v4.0.7.en.md) | 2026-07-16 | Restartable Linux/systemd user-service lifecycle, Hermes venv Python preference, and PR #124 self-improvement notice isolation |
| [v4.0.6](release-notes-v4.0.6.en.md) | 2026-07-15 | Hermes 0.18.x terminal/queued completion, terminal background notice cards without gray native output, and explicit fail-closed Hermes-upgrade recovery |
| [v4.0.0](release-notes-v4.0.0.en.md) | 2026-07-12 | Live tool-preview Header, public interim body stream, natural waiting/failed/completed transitions, and compatibility fallback |
| [v3.10.0](release-notes-v3.10.0.md) | 2026-07-11 | Native bare `/resume` picker and safe semantic model-footer color; layout and Hermes' security path remain unchanged |
| [v3.9.1](release-notes-v3.9.1.md) | 2026-07-11 | Reliability fixes for completed answers, interrupted terminal cards, model-picker callbacks, and marker-only installer recovery; normal footer/layout unchanged |
| [v3.9.0](release-notes-v3.9.0.md) | 2026-07-11 | PR #84 / @Zanetach: card progress-status routing and `.env` allowlist expansion for profile environment support, operations safe repair/restart, and CLI fallback; normal streaming-card footer/layout remains unchanged |
| [v3.8.18](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.18) | 2026-07 | PR #91: cron cards preserve `thread_id` and return to the originating Feishu topic thread |
| [v3.8.17](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.17) | 2026-07 | PR #77: cron `deliver=origin/all` routing intents resolve to Feishu targets and send cards |
| [v3.8.16](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.16) | 2026-07 | issue #89 / PR #88: topic groups that reuse `message_id` send a fresh card for the second and later messages |
| [v3.8.15](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.15) | 2026-07 | issue #82 follow-up: input `.docx/files` context no longer keeps a duplicate native final reply |
| [v3.8.14](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.14) | 2026-07 | issue #86 / PR #87: agent clarify/approval `interaction.select` buttons resolve through Feishu/Lark WebSocket-native card actions |
| [v3.8.13](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.13) | 2026-07 | Hermes `v2026.7.7.2` / `0.18.2` upgrade compatibility, anchor fallback, and stale install-state repair |
| [v3.8.12](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.12) | 2026-07 | issue #82: completed cards with `colors.csv` / `styles.csv` style attachment summaries no longer duplicate the final native reply |
| [v3.8.11](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.11) | 2026-07 | `/hfc status` no longer triggers the gray native `Unknown command /hfc` reply after the card is accepted |
| [v3.8.10](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.10) | 2026-07 | Group `/hfc status` binding hints, fallback/default routing and slash-command boundaries; tool details show arguments, duration, and failure reason |
| [v3.8.9](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.9) | 2026-07 | Feishu/Lark topic card continuity: later stream events and `system.notice` resolve by `reply_to_message_id`, keeping the topic timeline updating and avoiding duplicate gray notices |
| [v3.8.8](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.8) | 2026-07 | Native Hermes system notice cardification: Working heartbeats, context/compression notices, session resets, skill loading, and self-improvement reviews enter cards or compact notice cards |
| [v3.8.7](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.7) | 2026-07 | issue #75: first `answer.delta` / `thinking.delta` / `tool.updated` / `message.completed` events create a card when newer Hermes omits `message.started` |
| [v3.8.6](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.6) | 2026-07 | issue #70 Docker/source-stripped Hermes fallback from missing `VERSION` to Gateway anchors, plus Hermes v0.18.0 / `v2026.7.1` compatibility |
| [v3.8.5](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.5) | 2026-07 | Keeps always-allowed `/new` and similar direct command results in Feishu/Lark cards, and removes unsupported interactive direct updates |
| [v3.8.4](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.4) | 2026-07 | Feishu/Lark WebSocket-native slash/model command cards, fixing the V3.8.3 local sidecar gray text fallback gap |
| [v3.8.3](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.3) | 2026-07 | Standalone slash-command cards for `/new`/`/reset`/`/undo` confirmations, `/model` picker cards, `/update` non-interactive boundary, and text fallback |
| [v3.8.2](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.2) | 2026-07 | Card timeline readability patch with delayed pre-tool answer archival, terminal body de-duplication, separate reasoning/tool hierarchy, and fresh collapsed/expanded screenshots |
| [v3.8.1](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.1) | 2026-07 | Fixes issue #74 with Gateway-side high-frequency delta coalescing, terminal pre-flush, read-only `/hfc` diagnostics, and hashed diagnostic context |
| [v3.8.0](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.8.0) | 2026-07 | Separates the primary answer from the auxiliary timeline, removes duplicate tool summaries, drains terminal updates, fixes runtime import diagnostics, and updates Docker examples |
| [v3.7.0](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.7.0) | 2026-06 | Adds issue #70 Docker container install/update support with `/opt/hermes` and `/opt/data` defaults |
| [v3.6.6](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.6.6) | 2026-06 | Fixes issues #67/#68 by preventing interrupt/slow-PATCH card + native double replies and by suggesting the real Hermes `Project:` path from `hermes -V` |
| [v3.6.5](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.6.5) | 2026-06 | Fixes issues #64/#65 with Feishu thread `message_id` normalization and DeepSeek completed-only final-answer backfill |
| [v3.6.4](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.6.4) | 2026-06 | Fixes issues #61/#62 with Feishu thread card replies and cron `deliver: "feishu:oc_xxx"` card routing |
| [v3.6.3](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.6.3) | 2026-06 | Fixes issues #56-#59 with Hermes v0.17 `_run_agent_inner` hooks, localhost interaction text fallback, Telegram isolation, and Windows profile paths |
| [v3.6.2](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.6.2) | 2026-06 | Fixes issue #53 with Hermes runtime venv installs, doctor runtime import checks, and hook failure warnings |
| [v3.6.1](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.6.1) | 2026-06 | Fixes issue #47, supports Hermes `0.15.x` and no-`v` VERSION values so `doctor --explain` no longer reports them unsupported |
| [v3.6.0](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.6.0) | 2026-06 | `doctor --json/--explain`, safe `repair`, structured media/file summaries, profile-targeted smoke checks, routing profile diagnostics, Hermes compatibility matrix |
| [v3.5.2](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.5.2) | 2026-06 | Cross-platform one-line installers, Release packages, safer macOS `.env` parsing, uv/PEP 668 Python install handling, Windows installer CI parser validation |
| [v3.5.1](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.5.1) | 2026-06 | Streaming update ordering/coalescing, Feishu JSON 2.0 button fix, queued follow-up suppression, `.env` credential fallback, Chinese README refresh |
| [v3.5.0](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.5.0) | 2026-06 | Feishu button interaction loop, issue #41, PR #42, long table/code splitting, thinking truncation fix |
| [v3.4.3](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.4.3) | 2026-05 | Fixes issue #39, adds structure-aware Markdown splitting, and verifies Hermes v0.14.0/v2026.5.16+ support |
| [v3.4.2](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.4.2) | 2026-05 | Fixes issue #31, preventing concurrent PATCH and sequence races from rolling back or dropping streaming card text |
| [v3.4.1](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.4.1) | 2026-05 | Fixes issue #25, keeping Hermes v2026.5.7 fallback message ids lifecycle-stable |
| [v3.4.0](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.4.0) | 2026-05 | Hermes 0.13.0+ compatibility, older Hermes strategy preserved, issue #23, multi-profile/multi-bot, attachments and reply context |
| [v3.3.0](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.3.0) | 2026-05 | Multi-profile, DeepSeek compat, table protection, footer spinner, platform fix |
| [v3.2.1](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.2.1) | 2026-04 | Accept-Encoding fix |
| [v3.2.0](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.2.0) | 2026-04 | Multi-bot routing, group chat bindings, Bot CLI, routing diagnostics |
| [v3.1.0](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.1.0) | 2026-04 | Sidecar architecture, streaming cards, health endpoint, install wizard |
| [v3.0.0](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v3.0.0) | 2026-04 | Initial sidecar-only release (migrated from V2.x monolith hook) |

Full changelog: [CHANGELOG.md](../CHANGELOG.md).

## Testing

```bash
python3 -m pytest -q    # run the full automated regression suite
```

Coverage: real Hermes Gateway E2E, real Feishu app card verification, 16k long-card stress test, `doctor → install → restore` loop, multi-profile routing, DeepSeek tag filtering.

## Documentation

- Maintainer wiki: [docs/wiki](wiki/README.md)
- Architecture: [中文](architecture.md) / [English](architecture.en.md)
- Event protocol: [中文](event-protocol.md) / [English](event-protocol.en.md)
- Installer safety: [中文](installer-safety.md) / [English](installer-safety.en.md)
- Migration: [中文](migration.md) / [English](migration.en.md)
- E2E verification: [中文](e2e-verification.md) / [English](e2e-verification.en.md)
- Release readiness: [中文](release-readiness.md) / [English](release-readiness.en.md)
- Testing: [中文](testing.md) / [English](testing.en.md)

## License

MIT License. See [LICENSE](../LICENSE).

## Contributors

Thanks to these contributors for improving the project:

- [gischuck](https://github.com/gischuck) — [PR #12](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/12) Accept-Encoding fix (V3.2.1 brotli compatibility)
- [gischuck](https://github.com/gischuck) — [PR #76](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/76) reasoning/tool timeline UX proposal and implementation exploration (V3.8.x)
- [fengs2021](https://github.com/fengs2021) — [PR #17](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/17) lock optimization and update interval improvement (V3.3.0)
- [colinaaa](https://github.com/colinaaa) — [PR #87](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/87) WebSocket `interaction.select` clarify/approval card interaction support (V3.8.14)
- [colinaaa](https://github.com/colinaaa) — [PR #88](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/88) fresh cards for second turns when Feishu topic groups reuse `message_id` (V3.8.16)
- [colinaaa](https://github.com/colinaaa) — [PR #91](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/91) cron `thread_id` routing back to the originating Feishu topic-group thread (V3.8.18)
- [zayn-0101](https://github.com/zayn-0101) — [PR #77](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/77) cron `deliver=origin/all` routing-intent card delivery fix (V3.8.17)
- [Zanetach](https://github.com/Zanetach) — [PR #84](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/84) card progress-status routing and `.env` allowlist expansion for profile environment support (V3.9.0)
- [colinaaa](https://github.com/colinaaa) — [PR #93](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/93) interrupted terminal cards; [PR #97](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/97) completed-answer preservation (V3.9.1)
- [charles5g](https://github.com/charles5g) — [PR #98](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/98) asynchronous model-picker callbacks and original-card updates (V3.9.1)
- [wjiemin49-ux](https://github.com/wjiemin49-ux) — [PR #52](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/52) loopback proxy diagnosis and repair direction (adopted in V3.9.1)
- [colinaaa](https://github.com/colinaaa) — [Issue #94](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/94) bare `/resume` picker requirements, flow, and security boundary (V3.10.0)
- [charles5g](https://github.com/charles5g) / jackmim — [PR #98](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/98) semantic model-footer color concept (V3.10.0, with mainline HTML escaping)
- [tianqiii](https://github.com/tianqiii) — [Issue #107](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/107) requirements, Hermes-native API direction, and display format for the Codex subscription-quota footer (V4.0.2)
- [zyq2552899783-lgtm](https://github.com/zyq2552899783-lgtm) — [Issue #127](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/127) report that cron attachments showed only their filename and never reached native upload (V4.0.8)
- [Jasonsun77](https://github.com/Jasonsun77) — [Issue #130](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/130) Linux before/after hook stability evidence, 3–6 minute disconnect timing, SDK versions, and upstream reconnect correlation (V4.0.9)

## Security

Default loopback uses local-process trust; do not expose an unauthenticated sidecar to the network. Non-loopback requires explicit `server.allow_non_loopback: true` and state-directory HMAC event authentication. Event authentication does not encrypt traffic, so public deployment still requires TLS/mTLS or a controlled reverse proxy. Do not commit App Secret, tenant token, or real chat_id. Production credentials belong in local config or environment variables.

Windows non-loopback startup is rejected when state-directory ACL privacy cannot be verified. Windows loopback remains available under local-process trust without claiming that ACL privacy has been verified.

## Installer version resolution

`latest` resolves once to the exact `vX.Y.Z` tag of the latest stable GitHub Release and installs that pinned ref. Lookup, JSON parsing, or tag validation failure stops before credential prompting, pip, doctor, setup, and Docker state writes. Explicit release tags bypass the Release API; only explicit `--version main` selects the moving development branch.

## Terminal tool rows

Set `card.hide_completed_tool_activity: true` to hide successful content-area tool rows after completed/failed turns; failed, cancelled and interrupted work remains visible. The default is `false`, preserving existing cards. Live progress, approval layout, timeline and footer counts are unchanged. Restart the sidecar after editing configuration.

## V4.6.3: Live thinking body switch

Set `card.stream_thinking_to_body: false` to keep waiting/tool activity in the body until an answer arrives, with live thinking in a bounded panel preview. The default `true` preserves existing behavior. `show_reasoning` and `max_reasoning_chars` control the render-only preview. Completed/failed content, approval and archived `reasoning_format` behavior are unchanged. Large custom panels and answers remain subject to whole-card limits. Restart the sidecar after editing configuration.

## V4.6.6: Approval, tool visibility and notice cleanup

Completed approvals lose duplicated review blocks only after a separate full receipt is confirmed delivered. A long-running tool and its immediate predecessor remain eligible for the bounded process panel, matching their body ordinals. Known native restart notices expire after 15 seconds or earlier after a confirmed same-route delivery; one-line successful background notices also expire. Native expired-approval corrections, failures, output-bearing results and complete approval receipts remain. See [release notes](release-notes-v4.6.6.en.md), [reading presets](wiki/reading-presets.md) and [acceptance evidence](wiki/feishu-acceptance-v4.6.6.md).


## V4.6.7: Heartbeat and approval layout

Working heartbeats remain editable; approval buttons use compact auto-width columns. Full scope and callback identity are retained.

## V4.6.8: macOS installation guidance

macOS persistence guidance explains the Linux systemd requirement; a missing verified pidfile does not establish launchd ownership. See [installer safety](installer-safety.en.md) and [release notes](release-notes-v4.6.8.en.md) for one-shot login startup, external supervision and stop boundaries. This release does not manage launchd or change card behavior.

## V4.6.11: live thinking and background tasks

- Set `card.thinking_body_tail_chars: 2400` to keep the latest live thinking in the body. It applies only with `stream_thinking_to_body: true`, before any answer and before the turn ends. The default `0` preserves unlimited existing behavior; accepted integers are 0–1000000. The character window may shrink further to fit the complete serialized card. It does not truncate answers, the reasoning timeline or tool sections; unrelated overflows retain the existing native-delivery fallback. Restart the sidecar after editing configuration.
- Once `terminal` reports a background process ID, or `process` / `process_manage` reports a command and output, subsequent waits in the same turn show that observed context. At most 32 process associations live in one card session's memory; they are not restored after restart.
- Recent output is the last tool report, not a live log subscription or predicted progress. The requested wait timeout is explicitly not an ETA; Hermes may clamp it further. Missing command context stays unknown. No other turn or profile is queried.


## Control credential file (V4.6.13)

Managed launches pass only `--token-file`; the private state directory contains `sidecar-control.token` (POSIX 0600). Keep it for systemd restarts. Unsafe reads/writes fail without argv fallback. Restart through the existing service manager after upgrading. See [release notes](release-notes-v4.6.13.en.md) for same-user trust and Windows ACL limits.


## Task layout and offline preview (development branch)

The unreleased `reading_preset: task` and `card-config --preview-dir` provide clearer state/typography and safe configuration previews. See [task cards](task-cards.md#english-quick-reference) for scope, rollback and real-client acceptance boundaries.

### PM environments and missing installation sources

Hermes PM dependencies usually live outside the checkout. Use the environment selected by `committed_venv()`, rather than assuming an existing checkout `.venv` is active. If selection fails or the committed generation is missing, restore Hermes dependencies before retrying; a stale `.venv` is not a recovery path.

`Hermes runtime Python cannot import ... and no install spec is available` means the runtime lacks a usable HFC package and the CLI has no installation source. This happens before hook installation. Launching an installed CLI through `uv run --frozen` does not install its package into the Gateway environment. Use the official installer linked in README, or explicitly set `HFC_INSTALL_SPEC` to a verified same-version wheel when running setup. HFC does not guess package sources or bypass version verification.

### Separate program directory and HERMES_HOME

Separate source and process HOME layouts use an explicit binding. Pass `--hermes-home /root/.hermes` to the existing installer/setup entry point, or set HFC configuration:

```yaml
service:
  hermes_home: /root/.hermes
  shared_source: true  # ALL sidecars sharing the checkout, including the default HOME
```

Independent Gateways need separate HFC configs, explicit env files, private state directories and listener ports; do not accidentally share the adjacent `.env`.

The HOME must be absolute and contain Hermes `config.yaml`. It is a process data directory, not an HFC routing `profile_id`. Setup persists `HERMES_FEISHU_CARD_HERMES_HOME` in its selected HFC `.env`. The existing YAML < adjacent `.env` < explicit env file < process environment precedence applies; ordinary ambient `HERMES_HOME` is never guessed as the sidecar binding. Conflicting setup and existing bindings are rejected. Restart the sidecar after either setting changes, and restart Gateway after updating HFC.

Authenticated heartbeats bind both source and process HOME. Another HOME/profile, legacy source-only identity and replay cannot take ownership of a split target. Paths stay out of health responses. Split layouts require Hermes' process-scoped `get_process_hermes_home()` API; a task-local fallback is insufficient. Unconfigured installations retain the source-parent default. Doctor distinguishes configuration from live proof; verify `ready`, `generation_match=true` and `drain_home_verified=true` after restarting.

Card-driven `/update` refuses split HOME or explicitly shared-source instances before confirmation. Coordinate terminal maintenance through the original service owners, draining every Gateway using shared code first. Declare `shared_source: true` on the default instance too. HFC does not orchestrate cross-instance source upgrades. Delivery and readiness remain supported. Do not clear unrelated integrity fences or edit hooks manually. Sanitized `integrity.last_reason` now retains owner failures. Old maintenance jobs keep their original default HOME; new jobs persist HOME and are rejected by older readers, so finish maintenance before downgrading.

For a separate env file, also pass `doctor --env-file /original/HFC.env` (or set `HFC_ENV_FILE`). `--hermes-home` can select a read-only diagnosis, but refuses conflicts with the saved binding and does not rewrite configuration.
