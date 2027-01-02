# Hermes Feishu Streaming Card Plugin

<img src="docs/assets/readme-cover-v6.webp" width="100%" alt="HFC V6 native Feishu plugin with streaming cards and tool progress">

[中文](README.md) | [English](README.en.md)
<p align="center">
  <a href="https://github.com/baileyh8/hermes-feishu-streaming-card/stargazers"><img alt="GitHub stars" src="https://img.shields.io/github/stars/baileyh8/hermes-feishu-streaming-card?style=for-the-badge&logo=github&label=Stars&color=2f80ed"></a>
  <a href="https://github.com/baileyh8/hermes-feishu-streaming-card/releases"><img alt="Latest release" src="https://img.shields.io/github/v/release/baileyh8/hermes-feishu-streaming-card?style=for-the-badge&logo=githubactions&label=Release&color=22c55e"></a>
  <a href="https://github.com/baileyh8/hermes-feishu-streaming-card/actions/workflows/tests.yml"><img alt="Tests" src="https://img.shields.io/github/actions/workflow/status/baileyh8/hermes-feishu-streaming-card/tests.yml?branch=main&style=for-the-badge&label=Tests&logo=githubactions"></a>
  <img alt="V6 native plugin" src="https://img.shields.io/badge/V6-Native%20Plugin-176E86?style=for-the-badge"> <img alt="Feishu/Lark" src="https://img.shields.io/badge/Feishu%20%2F%20Lark-Streaming%20Cards-00D6B4?style=for-the-badge">
  <a href="LICENSE"><img alt="License" src="https://img.shields.io/github/license/baileyh8/hermes-feishu-streaming-card?style=for-the-badge&color=64748b"></a>
</p>

**HFC v6.3.1 turns everyday [Hermes Agent](https://github.com/NousResearch/hermes-agent) conversations, approvals and scheduled reports into a consistent Feishu or Lark card experience.** Read answers as they arrive and open tool details when you need them. Finish choices or approvals and continue in the same task. Daily briefings, inspection results and tables can also arrive as a finished static card. No Hermes source patches or separate sidecar are required.

**Fixed: native cards for queued scheduled results.** V6.3.0 introduced static Cron cards; v6.3.1 restores exact execution identity on the local Gateway queue delivery path. Eligible results use HFC's card style automatically. Uncertain delivery is not blindly replayed as text, and unproved routes keep Hermes' normal delivery. [Changes and validation scope](docs/release-notes-v6.3.1.md#english-summary)

**[Copy for an agent](#ask-an-agent-to-install-hfc)　·　[Manual setup](#install-or-upgrade-manually)　·　[Scheduled reports](#static-cards-for-scheduled-reports)　·　[Real examples](#four-scenes-in-feishu)　·　[Settings](docs/hfc6.en.md)　·　[Release notes](docs/release-notes-v6.3.1.md#english-summary)**

| Native integration | Conversations & approvals | Automated reports | Delivery safety |
| --- | --- | --- | --- |
| Runs inside Hermes without source patches or a sidecar. | Stream answers, expand tools and usage, continue after a choice. | Eligible scheduled results use static cards, including reports and tables. | Verify the original route and receipt; no blind repeat after an uncertain send. |

**Use the native v6.3.1 plugin for new installs and upgrades.** Future releases and features will ship only on V6. [V5 compatibility packages](README-install.md) are for existing sidecar deployments.

**Interface demo**

https://github.com/user-attachments/assets/df1969c7-446f-4e98-bf7a-76da41d4153a

## Ask an agent to install HFC

Use the copy button on this block. Send it to an agent with access to the machine running Hermes. Use a separate terminal if restarting that Gateway would interrupt the agent.

```text
Install or upgrade the native Feishu plugin hfc-feishu to HFC v6.3.1 on this machine.
Follow this guide
https://github.com/baileyh8/hermes-feishu-streaming-card/blob/v6.3.1/docs/hfc6.en.md

1. Identify the running Hermes instance, profile, config root, Feishu provider and service
   manager. Ask if the target is ambiguous. Never print secrets.
2. Download hfc-feishu-v6.3.1.zip and its .sha256 file from the repository's v6.3.1
   release. Stop on a SHA-256 mismatch. Do not run the sidecar installer.
3. Check plugin APIs and existing patches. For V5, preview the settings and check the
   sidecar and recovery records. Never edit Hermes source by hand.
4. Wait for tasks, approvals and deliveries to finish. Preserve the original settings and
   rollback files. Stop the target Gateway using its service manager. For V5, follow the
   migration guide to stop the sidecar and restore managed patches. Stop and explain if
   safe recovery is impossible.
5. Move any old hfc-feishu outside plugins before installing plugins/hfc-feishu under the
   profile root. Keep the official plugin directory, other plugins and bot settings.
   Enable hfc-feishu, disable the feishu and hermes-feishu-card plugin entries and leave
   the Feishu platform on. The new-install example explicitly sets layout: mist; an unset
   or invalid layout defaults to task. Preserve settings on upgrades.
6. Restart the same Gateway. Verify the loaded version, provider and connection. Restore
   the previous setup and verify it if startup fails. Test for a single card reply only in
   an authorized test chat. Otherwise mark that test pending. Report changes, checks and
   rollback steps.
```

## Install or upgrade manually

Download a ZIP and checksum from the same published release. If this version is not yet listed in [Releases](https://github.com/baileyh8/hermes-feishu-streaming-card/releases), use the previous published version and its matching guide; never mix versions.

[Download native ZIP](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/download/v6.3.1/hfc-feishu-v6.3.1.zip) · [SHA-256](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/download/v6.3.1/hfc-feishu-v6.3.1.zip.sha256) · [Migrate from V5](docs/hfc6.en.md#migrate-from-v5) · [Upgrade V6](docs/hfc6.en.md#upgrade-from-v6)

1. **Locate the profile.** Verify that your Hermes bot works in Feishu. Find the directory containing the active profile’s `config.yaml`. HFC checks plugin APIs. The acceptance scope for this release is isolated Gateway validation on latest stable Hermes 1.1.3 with official Feishu 2.2.5; Hermes 1.1.2 was used to reproduce #628. See the release notes for test results.
2. **Verify the download.** Get the native ZIP and checksum from the [release](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v6.3.1). [Check SHA-256](docs/hfc6.en.md#verify-and-install-the-zip). The ZIP includes the official Feishu 2.2.5 runtime.
3. **Prepare the switch.** Wait for pending tasks, approvals and deliveries. Save the configuration and stop the target Gateway. Move an older V6 directory outside `plugins/`. For V5, [preview settings and restore managed patches](docs/hfc6.en.md#migrate-from-v5).
4. **Enable the plugin.** Extract the ZIP under the profile root’s `plugins/` directory. Check for `plugins/hfc-feishu/plugin.yaml`. [Merge the settings](docs/hfc6.en.md#enable-the-mist-layout). Enable `hfc-feishu`, disable the `feishu` and `hermes-feishu-card` plugins and leave `platforms.feishu.enabled` on.
5. **Verify the switch.** Start the same Gateway, [check the version and connection](docs/hfc6.en.md#check-the-installation) and mention the bot in a test chat. Expect a single reply. Expand tool activity for a tool call. [Roll back](docs/hfc6.en.md#roll-back-or-remove-the-plugin) if needed.

<details>
<summary>Mist configuration and your first test</summary>

Merge these fields into the target profile’s `config.yaml`. The example explicitly selects Mist; it is not the plugin default (an unset or invalid layout defaults to Task). Keep other plugins, Feishu credentials and access rules.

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

Restart and mention the bot in a test chat. Ask “Make a table with 16 boxes of apples, 12 of pears and 6 of peaches. What is the total?” Expect one reply with 34 boxes. If two replies arrive, check for competing connections to the same bot.

</details>

## Static cards for scheduled reports

For example, schedule a daily server inspection summary in Hermes. An eligible final result arrives in one HFC card, without a separate template per job. Illustrative content (not a live Feishu screenshot):

| Check | Status |
| --- | --- |
| Service | Healthy |
| Storage | Healthy |

Enabled by default. Set `enabled: false` under `plugins.entries.hfc-feishu.settings.cron` to retain the original delivery. Applies to a local Gateway final result with verified execution and target. Quiet delivery, unverified topics, oversized reports and other unsupported routes retain stock behavior. [Settings and boundaries](docs/plans/hfc-cron-native.md#english).

## Four scenes in Feishu

### 01　Read the answer, then inspect the tools

When Hermes compared two receiving records, it found three missing boxes of pomelos. The answer stays in view. Expand the activity panel to check which tools ran and how long they took.

| Read the answer | Inspect the two file reads |
| :--- | :--- |
| [![Mist card with the activity panel collapsed and usage visible](docs/assets/feishu-v6-mist-folded.png)](docs/assets/feishu-v6-mist-folded.png) | [![The same reply with both read_file calls and timings visible](docs/assets/feishu-v6-mist-expanded.png)](docs/assets/feishu-v6-mist-expanded.png) |

These screenshots show the same reply in Feishu for Mac. `deepseek-v4.1-flash` processed synthetic records in **7 seconds**. The footer shows input and output across the turn (`↑1.1k · ↓110`) and context usage on the last request (`ctx 640/1m <1%`). The two requests used 1,054 input tokens in total. Only the last 640 count toward the context figure shown here.

### 02　Add a custom answer to a selection

The user picked Pear and Peach and added kiwi. Hermes received all three. The card shows a completed `clarify` call and usage across both requests.

![The reply confirms all three choices and turn usage](docs/assets/feishu-v6-choose.png)

### 03　Verify a denied file write

The reply confirms the denial and unchanged file. Expand the tool record to see the outcome. The approval preview can expose the full target to other chat members. Use an appropriate conversation.

![A declined write and its tool result](docs/assets/feishu-v6-denied.png)

### 04　Page through a delivery checklist

The 34 rows span four pages. The last page shows boxes 31–34, the overall totals and turn usage.

<p align="center"><img src="docs/assets/feishu-v6-table.png" width="355" alt="Final page of a 34-row table with totals"></p>

## Why HFC 6

HFC turns Hermes Agent Gateway replies in Feishu/Lark into interactive streaming cards. Ordinary replies stay in one card. V6 moves delivery into an adapter based on the official Feishu plugin.

| When you need to… | HFC 6.3 experience |
| --- | --- |
| Deliver scheduled reports | Eligible final results become static cards. Uncertain delivery is not blindly repeated. |
| Answer a follow-up | Enable multi-select forms to choose by name or add a custom answer. Deferring clears the draft without extending the deadline. Usage covers both sides of the prompt. |
| Read long replies | Opt into up to five cards. Jump to the next card when Feishu confirms its position, or read them in order in the thread. |
| Receive files | Optional receipts count confirmed attachment deliveries. Completion alerts require both a successful turn and a confirmed reply. |
| Switch providers | Keep the `feishu` platform name, inbound message handling and document tools. The official plugin directory stays intact for rollback. |
| Follow concurrent replies | Separate replies by conversation, thread, sender and original message. Retries reuse request identifiers or confirmed messages to reduce duplicates. |
| Approve an operation | Keep the explanation on the original card. Once Hermes accepts a choice, the approval card records it. The continuation reports the outcome. |
| Inspect a run | Mist puts status and elapsed time on one line. Expand the tool timeline when needed. Optional live reasoning previews require visible upstream events and disappear on completion. The footer keeps the model name, tokens and context in view. |

For the look shown above, set `layout: mist` under `plugins.entries.hfc-feishu.settings.card`. The default is `task`. Choose `single_line` for a lighter divider. [Full configuration](docs/hfc6.en.md#enable-the-mist-layout)

**Previous release verification scope**　Feishu for Mac covered approvals, custom multi-select answers, table paging, continuation links, tool activity and usage. Concurrent senders and provider changes were tested in isolation. Android and iOS were not tested.

**Technical documentation:** [V6 native architecture, installation and rollback](docs/hfc6.en.md) · [V5 compatibility sidecar architecture](docs/architecture.en.md) · [Maintainer wiki](docs/wiki/README.md).

## V5 compatibility mode

For existing sidecar installations only. [Compatibility packages](README-install.md) preserve the legacy deployment and do not migrate it to V6.

<details>
<summary>Legacy sidecar installation, configuration and troubleshooting</summary>

[Quick install](#quick-install) · [Configuration](#configuration) · [User guide](docs/user-guide.en.md) · [Upgrade guide](docs/upgrade-v4-to-v5.en.md)

### V5 sidecar features

V5 organizes the journey from a running task through a human decision to the final answer. Ordinary replies stay in one card. Interactions retain a decision receipt, and the earlier segment folds only after a continuation is delivered.

| Change | What you see |
| --- | --- |
| **Task sections** | Separate state, answer, process history and metrics; long answers retain their content and process details remain available |
| **Interaction continuity** | Approvals, single/multiple choices and text input use the original Hermes flow; earlier cards offer “View continuation” when a verified destination is available |
| **Clear outcomes** | Denied and timed-out tools keep distinct states; expired cards retain the question and choices but remove actionable controls |
| **Per-turn metrics** | Available model, duration, input/output tokens and context usage appear in the footer; missing values are not invented |
| **Inspectable configuration** | Compare loaded and next-load values, produce minimal YAML and preview changes offline |

Installation, recovery, event handling and rendering now have separate owners. Hermes still executes models and tools and owns authorization. Confirmed card delivery suppresses redundant native text; attachments and unconfirmed delivery retain necessary fallbacks.

To use the V5 task layout, merge these fields into the existing global `card` section and restart the sidecar. Do not replace the entire configuration. Explicit profile/bot values may still override the global scope.

```yaml
card:
  reading_preset: task
  timeline_expanded: false
```

This combination starts with the process panel collapsed and keeps it available after completion. The `task` preset itself expands the panel by default; the second line explicitly selects collapse. Upgrading does not switch `classic`, `focused` or `detailed` to `task`.

V5.0.22 adds exact Hermes v0.23.1 compatibility and config-schema-53 installation checks (#520), preserving source-drift rejection and managed recovery. Reviewed slash-confirm requester-authority calls use an exact AST anchor; this does not make arbitrary main builds supported. See the [release notes](docs/release-notes-v5.0.22.en.md).

V5.0.21 carries the actual turn model/provider into completion events for eligible Codex subscription usage, and makes Python subprocess output decoding explicit on Windows PM paths (#518/#497). The reported Windows `source_digest` refusal remains under investigation; exact source verification is retained. See the [release notes](docs/release-notes-v5.0.21.en.md) for evidence and limits.

V5.0.11 verifies admission completion and the first display-policy owner on pinned Hermes `9b904dcc22` (#471). The installation adapter is limited to an existing official PM generation, HFC already enabled with `allow_tool_override: false`, and a schema2 member without an observer marker. The SDK must be absent or PM-managed 1.7.5. Fresh installations, old v1 receipts, missing/true flags, and manually installed SDK 1.6.8 remain rejected before admission. See the [release notes](docs/release-notes-v5.0.11.en.md) for candidate validation and recovery/uninstall scope; availability follows the published Release. Do not delete protection records or edit Hermes source to bypass checks.

V5.0.10 addresses verified asynchronous completion handoff and terminal acknowledgement races, and preserves unrelated Hermes configuration edits during owned-config recovery (#469/#470, with #451 diagnostics). Exact acceptance and remaining field uncertainty are recorded in the [release notes](docs/release-notes-v5.0.10.en.md).

V5.0.9 repairs native admission identity, Windows byte I/O/config child isolation, historical PM wheel recovery and fixed recovery diagnostics (#451/#459/#462/#463). See the [release notes](docs/release-notes-v5.0.9.en.md) for acceptance boundaries.

The v5.0.8 combines owned external PM wheels, verified migration rebinding and PM launcher/official-image installation compatibility (#458/#459/#462). See the [release notes](docs/release-notes-v5.0.8.en.md) for validation and limits.

The v5.0.7 release addresses Hermes v0.22.5 compatibility, per-turn reasoning/tool callbacks and terminal handoff diagnostics. See the [release notes](docs/release-notes-v5.0.7.en.md) for validation status and limits.

V5.0.6 puts each platform installer in a versioned top-level directory, addressing the old tar root entry that could rewrite extraction-target permissions ([#454](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/454)). After extraction, enter `hermes-feishu-card-v5.0.6-linux/`, `hermes-feishu-card-v5.0.6-macos/` or `hermes-feishu-card-v5.0.6-windows/` before running the installer. See [release notes](docs/release-notes-v5.0.6.en.md) for archive and actual-extraction gates.


V5.0.4 supplies opt-in `output_rate` on eligible legacy installs, finishes cards across verified Session Authority Task boundaries, and recalls exact Preflight/compaction-complete notices after 15 seconds. Rate display remains off by default; unknown source retains native Hermes delivery. See [release notes](docs/release-notes-v5.0.4.en.md).

V5.0.2 fixes recall for known English/simplified-Chinese busy receipts and bare Chinese compression notices. Queue/demoted-subagent notices, onboarding guidance and ongoing Working heartbeats stay visible; unknown translations remain native. See the [notice lifecycle](docs/wiki/notice-lifecycle.md).

V5.0.1 supports inherited completion and approval-renderer contracts for the Hermes 0.22.x revisions pinned at `297552a9` and `7bda2a33`. PM-managed installs register the exact HFC wheel as a durable dependency for later generations. See the [maintenance guide](docs/wiki/maintenance-guide.md#hermes-022x-与-pm-依赖登记) for ownership, uninstall and validation limits.

### Sidecar capabilities

| What matters | What you get |
| --- | --- |
| **Know whether work is progressing** | Live tool activity, process history and streamed answers, with distinct running, waiting, failed and completed states |
| **Less typing and message clutter** | Approval and clarification buttons or forms, consolidated notices and fewer duplicate messages |
| **Readable long answers** | Separate answer and process areas, Markdown, code and tables, plus optional reading presets |
| **Continuity across interactions** | Ordered continuation cards after actual new output, retaining earlier content and decision receipts |
| **Fit your setup** | DMs, groups, topics, multiple bots/profiles and native-message delivery for selected chats |
| **Troubleshoot with evidence** | Status checks, compatibility diagnostics, guarded repair and restore commands |

`/model` uses the same Provider/model list as Hermes CLI, with **Provider → Model** selection; `/resume` offers a session picker. The footer can show model, duration, tokens and context usage when Hermes supplies those fields.

<img alt="Sidecar Python 3.9+" src="https://img.shields.io/badge/Sidecar%20Python-3.9%2B-3776AB?style=for-the-badge&logo=python&logoColor=white"> <img alt="Native plugin and legacy sidecar" src="https://img.shields.io/badge/Runtime-Plugin%20%7C%20Sidecar-7C3AED?style=for-the-badge">

## Upgrade from V4.x to compatibility mode

**Keep your existing bot.** Reuse the actual Hermes directory, configuration, credentials and profile. Example paths are not substitutes for your split-HOME, Docker or multi-instance layout.

1. Record current HFC/Hermes versions and service managers. Back up configuration, `.env` and installer recovery material. After tasks finish, stop Gateway, Desktop and sidecar through their existing managers.
2. After the tag is published, pin the installer to `v6.3.1` and supply the same configuration and credentials paths. The installer checks the provenance and compatibility of the old installation.
3. If diagnostics require restoring old hooks first, use the official `restore` command they provide, then reinstall. Stop on unknown source drift; never edit installed `gateway/run.py` or delete manifests/backups to bypass checks.
4. Opt into the task layout with the two fields above if desired. Keep credentials, routing, native-table settings and other reading preferences from your existing configuration.
5. Restore the original service managers and restart Gateway/Desktop as directed. Check `status`, `doctor --explain` and `card-config --running`, then send a real message to verify the card and footer.

macOS / Linux example—replace these paths with those used by your current installation:

```bash
export HERMES_DIR="$HOME/.hermes/hermes-agent"
export HFC_CONFIG="$HOME/.hermes/config.yaml"
export HFC_ENV_FILE="$HOME/.hermes/.env"
curl -fsSL https://raw.githubusercontent.com/baileyh8/hermes-feishu-streaming-card/v6.3.1/install.sh | bash -s -- --version v6.3.1 --config "$HFC_CONFIG" --env-file "$HFC_ENV_FILE"
```

See the **[V4.x → V5 upgrade guide](docs/upgrade-v4-to-v5.en.md)** for Windows, Docker, split HOME, verification and rollback. Updating HFC is separate from updating Hermes; Feishu `/update` is not the plugin-version upgrade command.

## Quick install

**Before you start:** install Hermes Agent, have Python 3.9+, and connect a Feishu/Lark bot to Hermes using its App ID / App Secret. See the [installation guide](README-install.md) for setup, permissions and environment details.

**macOS / Linux**

```bash
curl -fsSL https://raw.githubusercontent.com/baileyh8/hermes-feishu-streaming-card/main/install.sh | bash
```

**Windows PowerShell**

```powershell
irm https://raw.githubusercontent.com/baileyh8/hermes-feishu-streaming-card/main/install.ps1 | iex
```

The script resolves the latest stable Release, installs into the Hermes environment, reads or prompts for credentials, writes a local `.env`, and configures hooks and the sidecar. With the package already installed, you can run setup directly (replace paths for your environment):

```bash
python3 -m hermes_feishu_card.cli setup --hermes-dir ~/.hermes/hermes-agent --config ~/.hermes/config.yaml --yes
python3 -m hermes_feishu_card.cli status --config ~/.hermes/config.yaml
python3 -m hermes_feishu_card.cli doctor --config ~/.hermes/config.yaml --hermes-dir ~/.hermes/hermes-agent --explain
```

Start or restart Hermes Gateway as directed by setup, then message the bot and confirm that a running card updates to the final answer. Service status alone does not verify delivery.

- **Linux:** setup enables a persistent service when the systemd user manager and linger are ready. Otherwise it warns and starts transiently. Use `--transient` to explicitly choose a temporary service.
- **macOS:** transient by default; `enable` is unsupported. For login startup, manage your own LaunchAgent with `RunAtLoad=true` running `start` once, never `KeepAlive=true`. See [installer safety](docs/installer-safety.en.md).
- **Docker:** inside an existing Hermes container, run the repository's installer:

```bash
export FEISHU_APP_ID=cli_xxx FEISHU_APP_SECRET=xxx HFC_VERSION=v6.3.1
bash install-docker.sh
```

Defaults: `HERMES_DIR=/opt/hermes`, `HFC_CONFIG=/opt/data/config.yaml`, `HFC_ENV_FILE=/opt/data/.env`. See [container installation](README-install.md) and the [Compose example](docker-compose.example.yml), which is not an official image.

## Configuration

See the [card configuration map](docs/user-guide.en.md#what-can-i-change-on-the-card) for visible regions and limits. Start with a preset; explicit fields override it, so avoid copying the entire example.

`setup` prepares the configuration. For manual changes, use [config.yaml.example](config.yaml.example) as a reference and edit the file selected with `--config`; do not overwrite an existing Hermes config.

### 1. Enable Hermes streaming

Set `streaming.enabled` in the Hermes config and use edit transport:

```yaml
streaming:
  enabled: true
  transport: edit
```

Do not set `display.platforms.feishu.streaming: false`. `display.show_reasoning` is not required by this plugin; HFC handles streaming reasoning and answers directly.

### 2. Configure credentials and cards

Minimal example (prefer `.env` for credentials):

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

`card.width_mode` supports `default`, `compact`, and `fill` (adaptive chat-window width) for JSON 2.0 cards. The default preserves existing layout; profile/bot overrides are supported, and explicit `default` resets an inherited mode. JSON 1.0 approval cards are unchanged; clients control final dimensions. See [card width configuration](docs/user-guide.en.md#card-width).

`card.native_tables` (default `false`) renders body Markdown tables as the card's native `table` element, so column widths follow the content and `row_height: auto` wraps a long cell instead of clipping it. Tables that cannot be represented natively, and cards that would exceed the safe budget because of the richer payload, fall back to the Markdown layout. See [body tables](docs/user-guide.en.md#body-tables).

`card.over_limit` (default `native`) picks the strategy when a terminal answer still exceeds the safe card budget after every in-card degradation: `native` keeps the existing limit handoff (placeholder card plus the full answer as a native message); `segmented` delivers a main card (lead, statistics, collapsible process panel) followed by a few numbered continuation cards ("续 i/N", each verified in limit) at terminal time — a bounded continuation for the "one card is not enough, a document is too heavy" middle band, capped so longer content keeps its document/native delivery instead of flooding the chat. Streaming still updates a single live card, and any segment that cannot be planned or delivered falls back to the same native handoff — no silent truncation.

Place `.env` beside the config:

```dotenv
FEISHU_APP_ID=cli_xxx
FEISHU_APP_SECRET=xxx
FEISHU_CONNECTION_MODE=websocket
FEISHU_HOME_CHANNEL=oc_xxx
```

Precedence: YAML < adjacent `.env` < explicit `--env-file` < process environment. `setup` / `start --env-file ...` load the selected file without falling back to a global `.env`. Missing credentials report degraded / noop and cannot deliver cards.

### 3. Choose a reading style (optional)

```yaml
card:
  reading_preset: task
  timeline_expanded: false
```

| Preset | Reading experience |
| --- | --- |
| Omitted / `classic` | Existing behavior with a collapsed process panel |
| `focused` | Emphasize the answer; reasoning stays in the panel and successful tool rows are reduced after normal completion |
| `detailed` | Expand reasoning and tools to follow the task |
| `task` (since 4.7.0) | Separate state and activity with answer-first reading; V5 expands process details and retains completed history |

4.7.0 adds an optional `task` layout and an offline preview of nine states. See [task cards](docs/task-cards.md#english-quick-reference) for setup, configuration sources and rollback. Subscription quota appears only on GPT turns attributed to `openai-codex`; unrelated or unknown routes omit it.

Explicit fields at the same level override presets. Copying all existing display switches may override your preset; inspect effective values with `hermes-feishu-card card-config --config <config-path>` and restart the sidecar to apply changes. See [reading presets](docs/wiki/reading-presets.md).

In V5, add `--running` to verify loaded defaults, or use `--minimal-yaml` to print a compact reading-field replacement for the selected scope. Preview a redacted local report with [`doctor --support-report`](docs/wiki/local-support-report.md). These commands do not edit configuration or restart services.

| Change | Setting / reference |
| --- | --- |
| Keep live thinking out of the answer area | `card.stream_thinking_to_body: false` |
| Show only the latest live-thinking text | `card.thinking_body_tail_chars: 2400` (default `0`: unlimited) |
| Reduce successful tool rows after completion | `card.hide_completed_tool_activity: true`, retaining unsuccessful tools |
| Hide live tool commands in group chats | `card.tool_activity: summary` or `hidden` (default `full`); see [live tool activity](docs/wiki/reading-presets.md) |
| Action emoji on the live sub-title | `card.emoji_theme: classic` (📖 read / ⌨️ execute / 🔍 search / …; default `off` keeps the pre-emoji card); `lobster` also themes the header state glyph (🦞/😵/🛎) |
| Group chats default to native | `bindings.default_delivery` and `bindings.card_chats` |
| Different display per chat | `card.chat_overrides`, verify with `card-config --chat-type/--chat-id` |
| Text sizes, footer and subscription quota | `card.text_sizes`, `card.footer_fields`; optional `subscription_usage`, `output_rate` |
| Native replies in selected chats | Exact matches in `bindings.native_chats`; configure within each profile when using multiple profiles |
| Multiple bots, groups and profiles | [Configuration and routing](docs/user-guide.en.md) |
| Optional CardKit entity streaming | [Settings and permissions](docs/wiki/cardkit-streaming.md) |

Development branch: eligible Hermes 0.22.x legacy installs enable the official plugin solely to observe invocation metrics. Existing installs need HFC install again and a Gateway restart for this data source. `output_rate` stays off by default and depends only on complete, exact per-invocation observations, independently of the possibly session-cumulative legacy footer token figure. An unloaded plugin, `plugins.isolation: host`, incomplete usage/timing, mixed model/provider routes or ambiguous same-session turns hide it. Hybrid behavior is unchanged. See [observed timing](docs/wiki/observed-timing.md) for measurement and restore boundaries.

Existing configs without `integrity` retain `notify` behavior; automatic repair is not silently enabled. See [safety controls and troubleshooting](docs/wiki/v4.1-safety-controls.md).

## Everyday use and troubleshooting

| Entry point | Purpose |
| --- | --- |
| Feishu `/hfc status` | Current conversation and group binding status |
| Feishu `/hfc doctor` | Diagnostics and available repair actions |
| CLI `status` / `doctor --explain` | Process, loaded version and Hermes compatibility |
| CLI `card-config` | Effective reading configuration and its sources |
| CLI `repair` / `restore` | Repair verified state or restore original managed files |
| CLI `start --config ...` / `stop --config ...`, `enable` / `disable` | Transient sidecar and Linux persistent service management respectively |

Prefix CLI commands with `hermes-feishu-card` and use your actual config path. After a Hermes upgrade, run `doctor --explain` and follow its recovery guidance; never manually patch installed `gateway/run.py`. Compatibility is determined by source and capability checks, not only a version number.

Compatibility mode uses a **sidecar-only** architecture: Hermes executes tasks, the installer manages necessary hooks, and a separate sidecar manages card state and delivery. See the [user guide](docs/user-guide.en.md), [V5 compatibility architecture](docs/architecture.en.md), [maintainer wiki](docs/wiki/README.md) and [testing guide](docs/testing.en.md).

<details>
<summary>More technical documentation / 更多技术文档</summary>

- V6 native architecture and installation / V6 原生架构与安装: [English](docs/hfc6.en.md) · [中文](docs/hfc6.md)
- V5 compatibility sidecar architecture / V5 兼容侧车架构: [English](docs/architecture.en.md) · [中文](docs/architecture.md)
- Event protocol / 事件协议：[中文](docs/event-protocol.md) · [English](docs/event-protocol.en.md)
- Installer safety / 安装安全：[中文](docs/installer-safety.md) · [English](docs/installer-safety.en.md)
- Migration / 迁移：[中文](docs/migration.md) · [English](docs/migration.en.md)
- E2E verification / 端到端验收：[中文](docs/e2e-verification.md) · [English](docs/e2e-verification.en.md)
- Release readiness / 发布检查：[中文](docs/release-readiness.md) · [English](docs/release-readiness.en.md)
- Testing / 测试：[中文](docs/testing.md) · [English](docs/testing.en.md)

</details>

</details>

## Recent releases

| Version | Highlights |
|---|---|
| [v6.3.1](docs/release-notes-v6.3.1.md#english-summary) | Native Cron queue delivery identity and safe fallback. |
| [v6.3.0](docs/release-notes-v6.3.0.md#english-summary) | Native static scheduled result cards, migration recovery and CI improvements. |
| [v6.2.2](docs/release-notes-v6.2.2.md#english-summary) | Feishu 2.2.5 inbound ordering and group-policy compatibility. |
| [v6.2.1](docs/release-notes-v6.2.1.md#english-summary) | Feishu 2.2.3 and group-policy authorization on card actions. |
| [v6.2.0](docs/release-notes-v6.2.0.md#english-summary) | Retry deduplication, safer follow-ups and automated Hermes compatibility checks. |
| [v6.1.0](docs/release-notes-v6.1.0.md#english-summary) | Multi-select follow-ups, continuation links, attachment receipts and chat routing. |
| [v6.0.1](docs/release-notes-v6.0.1.md#english-summary) | API-based compatibility, guarded file previews and approval audience. |
| [v6.0.0](docs/release-notes-v6.0.0.md#english-summary) | Native Feishu plugin, Mist cards and optional V5 compatibility packages. |
| [v5.0.42](docs/release-notes-v5.0.42.en.md) | [#570](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/570) · [#573](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/573) · [#580](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/580) · [#584](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/584) · [#585](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/585) |
| [v5.0.41](docs/release-notes-v5.0.41.en.md) | [#603](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/603) |

See [release history](docs/release-history.en.md) for earlier versions, and [CHANGELOG](CHANGELOG.md) or [GitHub Releases](https://github.com/baileyh8/hermes-feishu-streaming-card/releases) for the full record.

## Contributors

v6.3.1 · [yaoge103](https://github.com/yaoge103) provided the queue-drain [reproduction #628](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/628).

v6.3.0 · [JohnZhong505](https://github.com/JohnZhong505) requested [native scheduled cards #621](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/621); [ysun0804](https://github.com/ysun0804) contributed the [config restoration fix #574](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/574) and validation evidence; [#622](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/622) integrates tooling and CodeQL security updates.

v6.2.2 · [baileyh8](https://github.com/baileyh8) validates the Feishu 2.2.5 runtime.

v6.2.1 · [baileyh8](https://github.com/baileyh8) updates the upstream runtime and adds regression coverage for card authorization.

v6.2.0 · [baileyh8](https://github.com/baileyh8) implemented delivery recovery and tested the Mac client. [#602](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/602) updates historical credits.

v6.1.0 · [baileyh8](https://github.com/baileyh8) ported the native features, fixed turn accounting and tested Feishu desktop.

v6.0.1 · [baileyh8](https://github.com/baileyh8) implemented host checks and approval previews.

Contributors to v6.0.0 · [baileyh8](https://github.com/baileyh8) (native plugin and cards) and hfc-rsi-baileyh8 bot ([CI #614](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/614)).

The native plugin includes the [NousResearch Feishu 2.2.5](https://github.com/NousResearch/hermes-official-plugins/tree/d03e252e8e5a3f6d0ab5816e1023a74f5b91f2e5/feishu) runtime. Its platform integration draws on [HateYouLittle/hermes-feishu-card2](https://github.com/HateYouLittle/hermes-feishu-card2/tree/aab2036b0e244b21f6f430f39aefe2dbab10d697).

<details>
<summary>Show all contribution records</summary>

- v5.0.42 · Cassius0924, wjiemin49-ux
- v5.0.41 · hfc-rsi-baileyh8 bot, ywarmy · Reported by [github-liu](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/600)
- v5.0.40 · Report and diagnosis [DMarshall0114](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/592#issuecomment-7804435484) ([#592](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/592)) · Implementation hfc-rsi-baileyh8[bot] ([#594](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/594))
- v5.0.34–v5.0.39 · hfc-rsi-baileyh8 bot; v5.0.34 also credits baileyh8, Bailey
- V5.0.33 · jackwude contributed both action themes. [#546](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/546) Lite-G and ywarmy provided the Linux and macOS upgrade evidence in [#559](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/559). Dependabot supplied the CodeQL update in [#560](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/560). Thanks to mouyong for the silence-marker report. [#536](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/536)
- V5.0.32 · baileyh8 contributed the delivery fix and regression tests in [PR #557](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/557). Thank you to github-liu for reporting the duplicate replies and providing diagnostic evidence in [#556](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/556).
- V5.0.31: [baileyh8](https://github.com/baileyh8) contributed the Hermes v0.23.4 compatibility support, streamed interim-commentary deduplication fix, and macOS CI fixture-git fix ([PR #554](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/554)); thanks to [github-liu](https://github.com/github-liu) for reporting the Hermes v0.23.4 compatibility issue in [#553](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/553) and to [Lite-G](https://github.com/Lite-G) for the duplicate interim-commentary config, screenshot, and reproduction evidence in [#552](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/552). Issue evidence is distinct from code authorship; original commits and historical credits remain.
- V5.0.30: [baileyh8](https://github.com/baileyh8) contributed the Feishu delivery and installer recovery fixes and recalibrated the upstream CI shards. [PR #550](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/550) · [PR #549](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/549)
- V5.0.29: Thanks to [Lite-G](https://github.com/Lite-G) for the per-chat system-notice suppression scenario and boundary proposal in [#500](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/500). Issue evidence and suggestions are distinct from code authorship; original commits and historical credits remain.
- V5.0.28: Thanks to [tidytorch](https://github.com/tidytorch) for the multi-node self-managed PM `selection_added: false` diagnostics and upgrade-window report in [#540](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/540), and [Dependabot](https://github.com/apps/dependabot) for [PR #542](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/542). Issue evidence is distinct from code authorship; original commits and historical credits remain.
- V5.0.27: Thanks to [0x3st](https://github.com/0x3st) for the 119-file drift and cohort analysis in [#537](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/537) and the `pm-0233` compatibility implementation in [#538](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/538); thanks to [mouyong](https://github.com/mouyong) for the background-wake `NO_REPLY` screenshots and timeline evidence in [#535](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/535). Issue evidence is distinct from code authorship; original commits and historical credits remain.
- V5.0.26: Thanks to [Lite-G](https://github.com/Lite-G) for the reproducible report in [#532](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/532) and the compatibility implementation in [#533](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/533).
- V5.0.25: Thanks to [leavrcn](https://github.com/leavrcn) for the terminal duplicate-delivery timeline in [#529](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/529), and [nmtlcxb](https://github.com/nmtlcxb) for Windows recovery and PowerShell 5.1 evidence in [#526](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/526). Issue evidence is distinct from code authorship; all historical credits remain.

- V5.0.24: Thanks to [lvanwei180-lvan](https://github.com/lvanwei180-lvan) for the PM-rebuild report in [#524](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/524), [jackwude](https://github.com/jackwude) for the approval-hint proposal in [#525](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/525), and [nmtlcxb](https://github.com/nmtlcxb) for the Windows turn report in [#526](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/526). Issue evidence and suggestions are distinct from code authorship; historical credits remain.

- V5.0.23: [tidytorch](https://github.com/tidytorch) contributed bounded segmented delivery in [#513](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/513) (4 original commits), [Cassius0924](https://github.com/Cassius0924) the mention-fallback identity routing in [#508](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/508) (4 original commits), and [jackwude](https://github.com/jackwude) the notification minimum-duration gate in [#502](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/502). Original commit authorship is preserved; historical credits remain intact.

- V5.0.22: thanks to [Lite-G](https://github.com/Lite-G) for the main-anchor evidence in [#520](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/520), [ywarmy](https://github.com/ywarmy) for v0.23.1 stable source and installation analysis, and Dependabot for #516/#517. Issue evidence is separate from code authorship; original commits and historical credits are retained.

- V5.0.21: thanks to [github-liu](https://github.com/github-liu) for the completion/quota evidence in [#518](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/518), and [DMarshall0114](https://github.com/DMarshall0114) for the Windows installation, encoding and retest evidence in [#497](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/497). Issue evidence is separate from code authorship; historical credits are retained.

- V5.0.20: thanks to [hnzwx](https://github.com/hnzwx) for the official Docker multiplex layout, diagnostics and source analysis in [#512](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/512). This credits issue evidence; code authorship follows Git commits.

- V5.0.19: thanks to [lvanwei180-lvan](https://github.com/lvanwei180-lvan) for the #507 installation evidence and [czh9101-lang](https://github.com/czh9101-lang) for the #509 NTFS diagnosis and minimal reproduction. Issue evidence is separate from code authorship; historical credits are retained.

- V5.0.18: thanks to [Lite-G](https://github.com/Lite-G) for the exact-source analysis and retest plan in #497. Issue evidence is separate from code authorship; historical credits are retained.

- V5.0.15: thanks to [Lite-G](https://github.com/Lite-G) for #489, #491, #492 reports and the [PR #490](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/490) reference implementation, [ywarmy](https://github.com/ywarmy) for #495 byte-level writer evidence, and [WenhuaXia](https://github.com/WenhuaXia) for the #494 managed-deployment reproduction. Issue evidence is separate from code authorship; historical credits remain.
- V5.0.14: thanks to [coder-zhw](https://github.com/coder-zhw) for #441 retest evidence, [leavrcn](https://github.com/leavrcn) for #482, and Dependabot for #483/#484 tool maintenance. Issue evidence is separate from code authorship. Thanks to [Lite-G](https://github.com/Lite-G) for the #485 compatibility report and original implementation in [PR #486](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/486). Original commit authors and historical credits are preserved.

- V5.0.13: thanks to [Lite-G](https://github.com/Lite-G) for #479 and [Kevinzz224](https://github.com/Kevinzz224) for #478. The initial #479 patch came from the ChatGPT repair session supplied by Bailey; issue evidence is separate from code authorship.

- V5.0.12: thanks to [Alex-HJY](https://github.com/Alex-HJY) for the #474 report, analysis and field-patch evidence, and [leavrcn](https://github.com/leavrcn) for the #469 retest and mismatch evidence. Issue evidence is separate from code authorship; earlier credits remain.
- V5.0.11: thanks to [lv86snorlax](https://github.com/lv86snorlax) for the pinned-source report and analysis in [#471](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/471). Repair authorship follows the Git commits; previous credits are retained.
- V5.0.10: thanks to [leavrcn](https://github.com/leavrcn) for #469/#470 and [kludgezol](https://github.com/kludgezol) for the multi-profile follow-up in #451. Reports and analysis are credited separately from code authorship; all earlier credits remain.
- V5.0.9: thanks to [coytus](https://github.com/coytus) for the #451 report and [leavrcn](https://github.com/leavrcn) for its native-identity comparison, reproduction and candidate evidence; thanks to [mingyangtech666](https://github.com/mingyangtech666) for #463 and the original #458 implementation, [mouyong](https://github.com/mouyong) for #462, and [ywarmy](https://github.com/ywarmy) for #459 follow-up evidence. Dependabot supplied #464/#465/#466. Original commits and earlier credits are retained; issue evidence is separate from code authorship.
- v5.0.8 · Thanks to [mingyangtech666](https://github.com/mingyangtech666) for the external PM workspace wheel proposal in PR #458, and [ywarmy](https://github.com/ywarmy) for PM migration and configuration recovery evidence in Issue #459. The original contribution and subsequent transaction hardening are retained separately. Thanks to [mouyong](https://github.com/mouyong) for the PM launcher and official-image installation evidence in Issue #462. Report evidence is credited separately from Git code authorship.
- V5.0.7: thanks to [coder-zhw](https://github.com/coder-zhw) (#456), [Kevinzz224](https://github.com/Kevinzz224) and [ywarmy](https://github.com/ywarmy) (#453), and [coytus](https://github.com/coytus), [Lite-G](https://github.com/Lite-G) and [leavrcn](https://github.com/leavrcn) (#451) for reports, analysis and reproduction evidence; code authorship follows Git commits.
- V5.0.6: thanks to [leavrcn](https://github.com/leavrcn) for the archive-metadata report and reproduction evidence in [#454](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/454). This is issue-evidence credit; code authorship follows the Git commits. All historical credits remain intact.
- V5.0.5: repairs and CI maintenance by [baileyh8](https://github.com/baileyh8) ([PR #448](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/448), [PR #449](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/449), [PR #452](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/452)). Thanks to [coytus](https://github.com/coytus) for the [#451](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/451) field report and [Lite-G](https://github.com/Lite-G) for source analysis; these are evidence and analysis credits, separate from this repair's code authorship.


- V5.0.4: thanks to [Lite-G](https://github.com/Lite-G) for #441 evidence and the original code in [PR #442](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/442), and [Timeral](https://github.com/Timeral) for #434 field retest evidence. Code authorship and issue evidence are credited separately.

- #443: thanks to [JohnZhong505](https://github.com/JohnZhong505) for the [Session Authority completion report and evidence](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/443), and [Lite-G](https://github.com/Lite-G) for additional source analysis. These credits acknowledge issue evidence and analysis, separately from this repair's code authorship; all historical credits remain intact.

- V5.0.3: [Lite-G](https://github.com/Lite-G) contributed per-invocation output rate in [PR #436](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/436) and the Hermes compatibility report/fix in [#437](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/437) / [PR #438](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/438). [Thxzzzzz](https://github.com/Thxzzzzz) contributed expired-interaction continuation in [PR #430](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/430). Thanks to Dependabot for #388, #389, #390 and #439. Original commit authors and all historical credits are retained.

- V5.0.2: thanks to [Timeral](https://github.com/Timeral) for the reproduction and source analysis in [#434](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/434).

- V5.0.1: [lanx214](https://github.com/lanx214) reported [#428](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/428) and [#431](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/431); [za8209](https://github.com/za8209) supplied macOS reproduction logs and source analysis in #428. These are issue-evidence credits, separate from code authorship. Earlier code and contributor credits remain intact. Thanks to [Lite-G](https://github.com/Lite-G) for the independent compatibility analysis and proposal in [PR #432](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/432); that PR's code is not included in this release.

- #384: Thanks to [lanx214](https://github.com/lanx214), [Lite-G](https://github.com/Lite-G), and [7360403-coder](https://github.com/7360403-coder) for split-HOME, shared-source and NAS container evidence.

- [yulong-ge](https://github.com/yulong-ge) supplied PM-managed runtime installation reproduction and diagnostics in [#382](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/382).

- V4.7.7: [ywarmy](https://github.com/ywarmy) ([PR #391](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/391)), native-table implementation and API acceptance evidence; original commit authorship is preserved.
- V4.7.3: [lanx214](https://github.com/lanx214) (#378), performance evidence; [ywarmy](https://github.com/ywarmy) (#372), field verification and recovery-documentation feedback.
- V4.7.2: [Nevoker](https://github.com/Nevoker) ([PR #373](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/373)); [DaveWang888](https://github.com/DaveWang888) (#375), [ffdxdynotable](https://github.com/ffdxdynotable) (#374), [ywarmy](https://github.com/ywarmy) (#372), [jackwude](https://github.com/jackwude) (#370). Code, failure evidence and configuration-guide proposal; original commit authorship is preserved.

- V4.7.1: [baileyh8](https://github.com/baileyh8) repaired slash-confirm callbacks in [PR #371](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/371), informed by user-supplied logs. No public reporter attribution was provided.

- V4.7.0 continues the reading-experience requests from [jackwude](https://github.com/jackwude) in [#328](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/328) and [leavrcn](https://github.com/leavrcn) in [#333](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/333). Commits in this release are authored by [baileyh8](https://github.com/baileyh8); all historical code, proposal and field-evidence credits remain intact.

- V4.6.13: Thanks to [ffdxdynotable](https://github.com/ffdxdynotable) for [#367](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/367), reporting control-token exposure with Termux evidence and a private-file proposal.

- V4.6.12: Thanks to [cbatbj](https://github.com/cbatbj) / chenbing1 for [PR #351](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/351) contributing scoped card width configuration and regression tests. Original commits and all earlier credits are retained.

- V4.6.11: thanks to [leavrcn](https://github.com/leavrcn) for [#362](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/362), the reproduction and tail-window patch proposal; [mouyong](https://github.com/mouyong) for the background-wait evidence in [#361](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/361); and [Dependabot](https://github.com/apps/dependabot) for [PR #363](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/363). Original code authorship and all prior credits are retained.

Thank you to everyone contributing code, proposals, reproductions and real-environment verification. All historical credits and associated PR / Issue links are retained below.


- V4.6.10: [Nevoker](https://github.com/Nevoker) (PR #355), [shichenshuo-star](https://github.com/shichenshuo-star) (PR #358); [leavrcn](https://github.com/leavrcn) (#359), [lanx214](https://github.com/lanx214) (#352), [kite40](https://github.com/kite40) (#353), [ywarmy](https://github.com/ywarmy) and [mslchy](https://github.com/mslchy) (#354), [Love4yzp](https://github.com/Love4yzp) (PR #355 deployment evidence). Original code authors are preserved; issue reporters are credited for reproduction and diagnosis.

- V4.6.9: Thanks to [cainiaozp](https://github.com/cainiaozp) for the concurrent-group reproduction and root-cause evidence in [#348](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/348) and [mouyong](https://github.com/mouyong) for the compact single-select implementation and tests in [PR #349](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/349). The original code author is preserved.

- V4.6.8: Thanks to [coder-zhw](https://github.com/coder-zhw) for the macOS installation, unknown-pidfile and login-startup investigation, implementation and regressions in [PR #347](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/347).
- V4.6.6: Thanks to [mouyong](https://github.com/mouyong) for the notice/reading and approval proposals in [PR #338](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/338) / [PR #339](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/339) and concrete evidence in [#337](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/337) / [#340](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/340). Adapted with delivery proof, bounded cleanup and preserved defaults; original code authorship remains credited. Thanks also to [tidytorch](https://github.com/tidytorch) for [PR #342](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/342): the original authored commit is retained, with a bounded lookup budget and a real lost-response HTTP regression.
- V4.6.4: thanks to [sthnow](https://github.com/sthnow) for cold-start callback and post-interaction ordering evidence in [#335](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/335), and patch author **babypanda** for the eager-hook implementation; adapted code retains `Co-authored-by`. Thanks to [mouyong](https://github.com/mouyong) for continuation/notice design and code in [PR #331](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/331), and the contributor-preflight request in [#330](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/330). Individual parts are adapted; this does not merge the entire PR. Optional reading presets also respond to [jackwude](https://github.com/jackwude)'s [#328](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/328) and [leavrcn](https://github.com/leavrcn)'s [#333](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/333). All historical credits below are retained.
- V4.6.3: Thanks to [leavrcn](https://github.com/leavrcn) for [#333](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/333), reproduction and configuration proposal; adapted tool order/duration/interruption code from [mouyong](https://github.com/mouyong)'s [PR #331](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/331), retaining code authorship. Notice retirement and other changes remain separate.
- V4.6.2: Thanks to [jackwude](https://github.com/jackwude) for [#328](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/328) and the [#329](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/329) evidence for 4.6.1; [mouyong](https://github.com/mouyong) proposed `hide_completed_tool_activity` in [PR #331](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/331). Only that configuration feature is adapted here, with an opt-in default and completed/failed coverage; the rest of #331 remains under review.
- V4.6.1: Thanks to [mouyong](https://github.com/mouyong) for [PR #325](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/325) and [#326](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/326); original commits retained.
- V4.6.0: [mouyong](https://github.com/mouyong) supplied the additional [PR #310](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/310) fixes and [#320](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/320) evidence; [zhangzq](https://github.com/zhangzq) supplied structured-reasoning diagnostics in [#319](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/319); [qqqq560204-maker](https://github.com/qqqq560204-maker) isolated custom-profile recall routing in [#323](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/323). Original PR authorship is retained.
- V4.5.1–V4.5.2: [mouyong](https://github.com/mouyong) contributed [PR #310](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/310), field reports and retesting for #282, #304, #305, #307, #311–#314 and #318/#321, including the queued-outcome fix and transient notice recall; [lanx214](https://github.com/lanx214) reported [#316](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/316) and implemented extracted-clarify compatibility in [PR #317](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/317); [qqqq560204-maker](https://github.com/qqqq560204-maker) and [7360403-coder](https://github.com/7360403-coder) supplied the CardKit 300301 evidence in [#306](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/306). Original PR authorship is preserved, with maintainer safety corrections and regression coverage. The reporter withdrew #282; this does not establish a mobile fix.

- V4.4.5–V4.4.6: [tidytorch](https://github.com/tidytorch) (#286/#291), [Jentlezhi](https://github.com/Jentlezhi) (#292), [sp960817](https://github.com/sp960817), [Cyber-Yichen](https://github.com/Cyber-Yichen), [shichenshuo-star](https://github.com/shichenshuo-star), [ywarmy](https://github.com/ywarmy) (#288/#294/#296), [7360403-coder](https://github.com/7360403-coder) (#298), [mouyong](https://github.com/mouyong) (#276/#280/#282/#289/#301). Thanks for code, tests and field evidence; original PR #291/#292 commit authorship is retained.
### V4.4.3
- [mouyong](https://github.com/mouyong): the multiplex production report in [#268](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/268) and the empty-timeline feedback in [#269](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/269). The reporter's real multi-bot environment still needs retesting for #268.
### V4.4.2
- [ywarmy](https://github.com/ywarmy): [#261](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/261), Hermes 0.21 completion-marker report.
- [Ricadre](https://github.com/Ricadre): [#265](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/265), stale integrity migration reproduction.
- [mouyong](https://github.com/mouyong): [#83](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/83), [#263](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/263), [#264](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/264), [#266](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/266), Docker/source-only and multiplex evidence; [#258](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/258), approval readability feedback.
### V4.4.1
- [liooil](https://github.com/liooil) contributed the Hermes facade-decomposition implementation in [PR #257](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/257); [Clarence-G](https://github.com/Clarence-G) contributed topic follow-up, queue/redirect, and cron delivery work in [PR #251](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/251). Original code commits and authorship are retained.
- [mouyong](https://github.com/mouyong) supplied multiplex-profile, topic, and readability feedback in [#83](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/83), [#252](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/252), [#253](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/253), [#258](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/258), and [#259](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/259); [shiboyumm](https://github.com/shiboyumm) opened the original [#83](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/83) configuration question; [Boer2333](https://github.com/Boer2333) requested provider attribution in [#250](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/250).
- [sp960817](https://github.com/sp960817), [Kevin32623](https://github.com/Kevin32623), and [shichenshuo-star](https://github.com/shichenshuo-star) reported Hermes 0.21 incompatibility in [#254](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/254), [#255](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/255), and [#256](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/256); [hnzwx](https://github.com/hnzwx) and [leavrcn](https://github.com/leavrcn) supplied additional reproduction and compatibility evidence in [#254](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/254). [micah928](https://github.com/micah928) supplied historical no-card evidence in [#73](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/73), whose current environment still needs retesting.
- Dependabot supplied the CodeQL updates in [PR #247](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/247) and [PR #248](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/248).
- Restored historical acknowledgements: [lanx214](https://github.com/lanx214) supplied the Linux reproduction in [Issue #240](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/240) ([V4.3.7](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v4.3.7)); [Lite-G](https://github.com/Lite-G) reported, reproduced, tested, and implemented the Feishu edit-fallback fix in [PR #235](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/235) ([V4.3.5](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v4.3.5)); [lyp88997](https://github.com/lyp88997) supplied the toast-only `200673` fix direction and observations of updates across environments ([V4.3.2](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v4.3.2)). These contributions belong to earlier releases; this cycle restores their missing historical attribution.

This list preserves code, PR proposals, issue reproductions, and real-environment retesting. GitHub's [Contributors](https://github.com/baileyh8/hermes-feishu-streaming-card/graphs/contributors) graph is commit-based; people who contributed only issue reports, comments, logs, or acceptance evidence may not appear in that graph and are still credited here.

- [gischuck](https://github.com/gischuck) - [PR #12](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/12) Accept-Encoding fix; [PR #76](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/76) reasoning/tool timeline UX proposal and implementation exploration
- [fengs2021](https://github.com/fengs2021) - [PR #17](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/17) lock optimization and update interval improvement
- [colinaaa](https://github.com/colinaaa) - [PR #87](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/87) WebSocket `interaction.select` clarify/approval card interaction support; [PR #88](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/88) fresh cards for second turns when Feishu topic groups reuse `message_id`; [PR #91](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/91) cron `thread_id` routing back to the originating Feishu topic-group thread
- [zayn-0101](https://github.com/zayn-0101) - [PR #77](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/77) cron `deliver=origin/all` routing-intent card delivery fix; [PR #196](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/196) non-blocking slash confirmation; [Cassius0924](https://github.com/Cassius0924) - [PR #199](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/199) multi-select and custom-answer forms
- [Zanetach](https://github.com/Zanetach) - [PR #84](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/84) / @Zanetach: card progress-status routing and `.env` allowlist expansion for profile environment support (V3.9.0)
- [colinaaa](https://github.com/colinaaa) - [PR #93](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/93) reliable terminal cards for interrupted tasks; [PR #97](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/97) completed-answer preservation (V3.9.1)
- [wjiemin49-ux](https://github.com/wjiemin49-ux) - [PR #52](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/52) diagnosis and direction for loopback health checks bypassing proxies (adopted in V3.9.1)
- [colinaaa](https://github.com/colinaaa) - [Issue #94](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/94) requirements, interaction flow, and security boundary for the native bare `/resume` picker (V3.10.0)
- [charles5g](https://github.com/charles5g) / jackmim - [PR #98](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/98) asynchronous model-picker callbacks, original-card status updates, and semantic model-footer color concept; mainline adds HTML escaping and preserves layout (V3.9.1–V3.10.0)
- [tianqiii](https://github.com/tianqiii) - [Issue #107](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/107) requirements, Hermes-native API direction, and display format for the Codex subscription-quota footer (V4.0.2)
- [sthnow](https://github.com/sthnow) - [Issue #110](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/110) reproduction, root-cause analysis, and expected boundary for literal `MEDIA:` text inside Markdown code (V4.0.4)
- [zkyken](https://github.com/zkyken) - [Issue #112](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/112) logs, bound-callback diagnosis, and fix direction for non-functional lark SDK interaction buttons (V4.0.4)
- [ShakuOvO](https://github.com/ShakuOvO) / [blakejia](https://github.com/blakejia) - [Issue #106](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/106) and [#111](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/111) reports, retesting, and screenshots for duplicate gray image-answer text (V4.0.1-V4.0.3); additional thanks to [blakejia](https://github.com/blakejia) for [#115](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/115) runtime-version evidence, complete upgrade steps, and metrics (V4.0.5); thanks to [nasvip](https://github.com/nasvip), [hzy](https://github.com/hzy), and [lRoccoon](https://github.com/lRoccoon) for V4.0.6's Hermes-upgrade reproduction, background notice-card implementation, and production completion-hook diagnosis/fix; V4.0.7 additionally credits [nasvip](https://github.com/nasvip) for [Issue #125](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/125)'s complete systemd/Python-environment evidence and [hzy](https://github.com/hzy) for [PR #124](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/124)'s self-improvement notice implementation and regression coverage; V4.0.8 thanks [zyq2552899783-lgtm](https://github.com/zyq2552899783-lgtm) for reporting [Issue #127](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/127), where cron delivery showed only the attachment filename; V4.0.9 thanks [Jasonsun77](https://github.com/Jasonsun77) for [Issue #130](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/130)'s Linux crash-loop A/B, complete timing, SDK versions, and upstream reconnect evidence
- V3.4–V3.8 historical PRs: thanks to [wzgrx](https://github.com/wzgrx) (PRs #30/#35/#36/#38), [zsfjim](https://github.com/zsfjim) (PR #33), [atop0914](https://github.com/atop0914) (PR #42), [0269chaoup](https://github.com/0269chaoup) (PR #49), [dominofeng-maker](https://github.com/dominofeng-maker) (PR #50), [coder-zhw](https://github.com/coder-zhw) (PR #51), [x-giraffee](https://github.com/x-giraffee) (PR #54), [jackwude](https://github.com/jackwude) (PR #72), and [bestkxt](https://github.com/bestkxt) (PR #85) for version detection, progress events, cron/topic routing, session GC, configuration, Hermes venv, sync utilities, and delivery-strategy proposals; thanks also to [Thomas0x1f](https://github.com/Thomas0x1f) for PR #143's multi-select exploration. Some proposals were reimplemented with stricter boundaries rather than merged verbatim.
- V4.0.10–V4.0.21: thanks to [tianxia3111](https://github.com/tianxia3111) (Issues #133/#153/#155), [nasvip](https://github.com/nasvip) (Issue #136), [ati121](https://github.com/ati121) (Issues #141/#142), and [Cassius0924](https://github.com/Cassius0924) (Issue #147) for compaction, systemd credentials, tool presentation, long-task duplicate cards, notice delivery, and content-integrity evidence.
- V4.1.x: thanks to [shutdown-awa](https://github.com/shutdown-awa) (Issue #157), [Redeemer-w](https://github.com/Redeemer-w) (Issue #159), [Cyber-Yichen](https://github.com/Cyber-Yichen) (PR #156), [wholegale39](https://github.com/wholegale39) (PR #160), [dake6767](https://github.com/dake6767) (PR #168), [foras910521-lab](https://github.com/foras910521-lab) (Issue #169), and [simon881](https://github.com/simon881) (Issue #171) for per-chat exclusion, table truncation, systemd, newer Hermes entry points, answer-delta selection, TurnRunner, and Windows migration proposals or field evidence.
- V4.2.x: thanks to [Cassius0924](https://github.com/Cassius0924) (PRs #177/#199/#205/#206), [mslchy](https://github.com/mslchy) (PRs #180/#181), [ati121](https://github.com/ati121) (Issue #187), [xingdongcai](https://github.com/xingdongcai) (Issue #188), [Cyber-Yichen](https://github.com/Cyber-Yichen) (Issue #189), [createpjf](https://github.com/createpjf) (PR #190), [Crystalxd](https://github.com/Crystalxd) (Issue #192), [simon881](https://github.com/simon881) (Issue #193), [jdysya](https://github.com/jdysya) (Issue #197), [AnyNice](https://github.com/AnyNice) (Issue #198), [Timeral](https://github.com/Timeral) (Issue #202), [chinakids](https://github.com/chinakids) (Issue #208), and [yuqianma](https://github.com/yuqianma) (Issue #183) for implementation, reproductions, and retesting across topic cards, Windows runners, repeated interactions, terminal answer integrity, Hermes 0.20, quote summaries, superseded cards, plugin-style runtime, and persistent startup.
- V4.3.x: thanks to [leavrcn](https://github.com/leavrcn) (Issues #210/#211/#212/#221/#237), [jsuper](https://github.com/jsuper) (Issue #214), [nasvip](https://github.com/nasvip) (Issues #215/#244), [mouyong](https://github.com/mouyong) (Issue #217), [Timeral](https://github.com/Timeral) (Issue #245), [Cassius0924](https://github.com/Cassius0924) (PRs #213/#220/#228), [PureWhiteWu](https://github.com/PureWhiteWu) (PR #242), and [L261173157](https://github.com/L261173157) (Issue #222 / PR #223) for key evidence or proposals around the Hybrid runtime, interaction state, persistent service, upgrade recovery, approval, topic delivery, HTTP proxy handling, and callback retry; thanks to [saulgoodmanngabriel](https://github.com/saulgoodmanngabriel) and [zhangzq](https://github.com/zhangzq) for real Hermes 0.20 / Feishu WebSocket click and streaming-resume evidence in Issue #216; and thanks to [RanHuang](https://github.com/RanHuang) for PR #226, which exposed persistent-service identity, systemd `WorkingDirectory`, and tokenless-health reconciliation gaps.
- Additional thanks to [Akes119](https://github.com/Akes119) (PR #184) and [yaoge103](https://github.com/yaoge103) (PRs #185/#186) for alternative completion-notice and interaction-identity implementations. Those patches were not merged as written because they could duplicate completion delivery or weaken profile/sequence fencing, but the explorations remain part of the public technical record.

</details>

Before contributing, read [AGENTS.md](AGENTS.md) and the [testing guide](docs/testing.en.md). Include Hermes/HFC versions, reproduction steps and redacted logs when reporting issues.

## Security and license

In compatibility mode the sidecar listens on `127.0.0.1`. Non-loopback deployment requires explicit opt-in, HMAC authentication and separately configured TLS. Do not commit App Secrets, tokens, real chat identifiers or unredacted screenshots. See [installer safety](docs/installer-safety.en.md).

[MIT License](LICENSE).

<details>
<summary>Optional service and affiliate disclosure</summary>

[ScrapingAnt](https://scrapingant.com/?ref=zwq4ngy) is an optional web scraping service, not a plugin dependency. This is an affiliate link; a qualifying first paid subscription may earn the project a commission.

</details>
