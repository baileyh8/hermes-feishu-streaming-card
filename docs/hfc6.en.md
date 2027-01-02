# Install and roll back the native HFC 6.3 plugin for Feishu

[中文](hfc6.md) · [Project home](../README.en.md) · [Release notes](release-notes-v6.3.1.md#english-summary) · [V5 compatibility mode](user-guide.en.md)

`hfc-feishu` runs inside Hermes. It receives Feishu messages and sends and updates cards under the existing `feishu` platform name. Hermes still manages conversations, runs tools and resolves approvals. You can install the directory plugin without patching Hermes or starting an HFC sidecar.

**Use the v6.3.1 native plugin for new installs and upgrades.** All future features and version updates will ship on V6. V5 is available only for existing sidecar deployments. You can also [copy the agent instructions](../README.en.md#ask-an-agent-to-install-hfc).

## Migrate from V5

1. Identify the profile, bot and sidecar manager. [Preview settings](plans/hfc-6.1.0.md) to review routing and layout. V6 does not import V5 credentials, services or approval records.
2. Download and verify the ZIP. Wait for tasks, approvals and deliveries to finish. Preserve configuration and recovery records. Stop the target Gateway and sidecar through their original service managers. Check that the sidecar stays stopped.
3. For managed source patches, use the existing [V5 CLI](user-guide.en.md) and review `doctor --explain`. Follow the recommended `restore` procedure only after verifying the target and recovery records. If recovery is refused, stop. Never edit source by hand, delete records or force an overwrite.
4. Once patches are gone, install under the selected profile. Keep the official `feishu` directory and access rules. Check cards, tool activity and reply ownership in a test chat.

If the old compatibility CLI refuses migration because of the empty-mapping restoration issue in #574, first verify and update that CLI in the same environment using the [compatibility installation guide](../README-install.md), then recheck the recovery evidence. Installing only the native ZIP does not update the old CLI. Stop if safe recovery cannot be established.

## Upgrade from V6

Keep existing settings. Verify the new ZIP and wait for tasks, approvals and deliveries to finish. Stop the target Gateway, save the configuration and move the previous `plugins/hfc-feishu` outside the plugin search path. Install the new directory at the original location, verify the settings and start the same service. If the upgrade fails, stop the process, move the new plugin out, restore the previous directory and settings and restart.

The examples below use an isolated test directory. For an existing installation use its profile paths and service manager. Skip `gateway setup` if configured. Keep only one connection per bot.

[6.1 configuration and migration (Chinese)](plans/hfc-6.1.0.md). To try forms, split replies and file receipts, set `forms: true`, `over_limit: segmented` and `attachment_summary: true` under `plugins.entries.hfc-feishu.settings.card`. Start with a test chat.

## Choose the right ZIP

The [published v6.3.1 ZIP](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v6.3.1) checks host capabilities. The older v6.0.0 ZIP requires Hermes 1.0.4. The download links and checksums below refer to v6.3.1.

[Builds from this branch](../plugins/hfc6/README.md) use one ZIP across hosts with compatible APIs. Use the checksum generated with your build. The plugin checks the calls it needs before registration. If a required interface is incompatible, restore the official provider. Unavailable display events leave the corresponding details out. When the plugin cannot reproduce an approval with its original scope and audience, it keeps the official card.

## Prepare an isolated test environment

- The ZIP includes the official Feishu 2.2.5 runtime. This release targets isolated Gateway validation on latest stable Hermes 1.1.3 with `lark-oapi 1.9.0`; Hermes 1.1.2 was used to reproduce the queue-delivery issue #628. See the release notes for actual results. Historical host evidence remains in earlier release notes. Platform plugins must run inside Hermes. If your shared environment requires `plugins.isolation: host`, keep that policy and test elsewhere.
- Use a separate test machine or OS account and a test app that no other Gateway uses. The examples select the `default` profile under a dedicated root, `$HOME/.hermes-hfc6-test`. Switching profiles alone can still connect to a running host Gateway. Two WebSocket connections for the same app can split incoming messages between them. Start the Gateway below only in an isolated environment.
- Configure a working model in the test environment. For a new bot, run `gateway setup` below, select Feishu and skip installing a persistent service. Skip the setup command if the test bot already works. Follow the [official Feishu guide](https://github.com/NousResearch/hermes-official-plugins/tree/d03e252e8e5a3f6d0ab5816e1023a74f5b91f2e5/feishu) to configure events and card callbacks. Keep the test app's `FEISHU_APP_ID` and `FEISHU_APP_SECRET` in the test environment. Check `FEISHU_ALLOWED_USERS`, group rules and whether your shell inherited any production credentials before proceeding.

```bash
HERMES_HOME="$HOME/.hermes-hfc6-test" hermes --profile default --version
HERMES_HOME="$HOME/.hermes-hfc6-test" hermes --profile default gateway setup
```

Start the test Gateway in the foreground. Mention the bot in your test group and confirm the official plugin replies. When all requests have finished, press Ctrl+C and confirm that the process and connection have closed. Stop if Hermes reports an existing host or service. Do not use `--replace` or `--force`.

```bash
HERMES_HOME="$HOME/.hermes-hfc6-test" hermes --profile default gateway run
```

## Verify and install the ZIP

Download [hfc-feishu-v6.3.1.zip](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/download/v6.3.1/hfc-feishu-v6.3.1.zip) and its [SHA-256 checksum](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/download/v6.3.1/hfc-feishu-v6.3.1.zip.sha256) from the [v6.3.1 release](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/tag/v6.3.1). Keep both files in the same directory. If your browser extracts ZIP files automatically, make sure you still have the original archive. In macOS Terminal, run this block from the download directory.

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

Look for `OK` on the checksum line and `Installed` followed by the destination on the last line. If a step fails, investigate before continuing. The script stops if it finds an existing installation or backup. Keep those files. The manifest should be at `$HOME/.hermes-hfc6-test/plugins/hfc-feishu/plugin.yaml`, with no extra version directory. The backup contains your original configuration, so keep it private.

## Enable the Mist layout

Merge the following settings into `$HOME/.hermes-hfc6-test/config.yaml`. This example shows only the HFC-related changes. Keep other plugins and preserve the bot settings, access rules and connection mode under `platforms.feishu`. Each top-level key should appear only once.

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

- **Choose one provider.** Remove `feishu` and `hermes-feishu-card` from `enabled` and put both in `disabled`, even if V5 is absent. Remove `hfc-feishu` from `disabled` and add it to `enabled`. HFC refuses to register if either disable entry is missing or the platform already has an adapter. Keep `platforms.feishu.enabled` on.
- **Layout.** `mist` shows a status badge on the left, elapsed time on the right and a light gray activity panel. Choose `single_line` for a small icon and a thin divider. `task` keeps the V5 header and is the default if the layout is missing or invalid. The plugin reads `settings` with a fallback to the legacy `config` section. Restart the test process after changes. New messages use the selected layout.
- **Tool activity.** `tool_progress: "off"` turns off Feishu's native progress lines. With `tool_activity: full`, the card displays tool events instead. Choose `summary` to simplify the live view or `hidden` to hide tool activity for the whole turn. Only verified events appear.
- **Live reasoning previews.** Off by default. To opt in, set `stream_reasoning_deltas: true` directly under the existing `plugins` key and change `plugins.entries.hfc-feishu.settings.card.show_reasoning` to `true`. Keep `display.platforms.feishu.show_reasoning: false`. The `stream_reasoning_deltas` switch affects the entire profile, so review other plugins that subscribe to this event first. A preview requires streaming replies and visible reasoning fragments from the model. HFC removes the preview from the final card and never stores its text in delivery receipts. Feishu may retain content it has received.

## Scheduled report settings

Eligible scheduled final results use one static card by default. Set `enabled: false` under `plugins.entries.hfc-feishu.settings.cron` to retain original delivery. See [Cron scope and safe fallback](plans/hfc-cron-native.md#english); do not force unverified routes or attachments into the card.

## Check the installation

```bash
HERMES_HOME="$HOME/.hermes-hfc6-test" hermes --profile default plugins list --plain --no-bundled
HERMES_HOME="$HOME/.hermes-hfc6-test" hermes --profile default plugins show hfc-feishu
```

Look for `hfc-feishu` version `6.3.1`, status `enabled` and `Runs in: Hermes process`. If installed, `feishu` and `hermes-feishu-card` should both show `disabled`. These commands check discovery and configuration only. Run the foreground `gateway run` command above again, then check the actual replies in Feishu.

| Test | What to look for |
| --- | --- |
| Mention the bot in the test group and ask for one sentence | One final answer. Mist shows “已完成” (completed) at the top left. The time stays blank for turns under one second. |
| Ask the bot to check a test file with an authorized read-only tool | Expand “执行过程” (activity) to see the tool and its status. Available usage figures stay visible when you collapse the panel. Fast replies may go straight to the final card. |
| Under your existing approval policy, trigger a test action you can safely deny | The preamble shows “状态更新” (status update). Review the full scope and select “拒绝” (deny). The approval card becomes a static receipt. A separate follow-up reports the outcome. The receipt confirms only that Hermes recorded your choice. |

[Feishu on Mac, collapsed](assets/feishu-v6-mist-folded.png) · [Expanded](assets/feishu-v6-mist-expanded.png)

In the compact layouts, `↑` and `↓` show input and output tokens summed across distinct requests in the turn. `ctx` uses the last request's input and the model's context window. For example, `ctx 640/1m <1%` means that the last request used 640 input tokens out of a one-million-token window. The card omits model or usage fields it cannot attribute reliably. Codex subscription usage requires a snapshot matching the account, model and provider for this turn. HFC does not estimate charges.

**What we verified.** Feishu for Mac covered live Mist updates and usage, multi-select and custom answers, typed replies, file approvals, table paging and continuation links. Background approvals use the official channel. We did not test two simultaneous human senders, Android or iOS. Oversized answers can fall back to native delivery to preserve the full text.

## Roll back or remove the plugin

To restore the V5 appearance alone, keep the plugin, set `layout: task` and restart the test process. Before returning to the official plugin, make sure there are no active requests, pending approvals or unconfirmed deliveries. HFC stores short-lived delivery receipts in `hfc6-display/receipts.sqlite` under the test root. They let HFC check the original send after Hermes reclaims a delivery. They cannot resume execution or restore an approval. Do not clear the database to suppress retries.

Stop the test process. **Run this block only if you made no unrelated configuration changes since installation.** If you did, compare your settings with the backup and manually restore only the fields changed for HFC. Move the plugin outside `plugins/` so Hermes no longer discovers it.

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

Run `plugins list` again to confirm the original official provider is back. Start the test Gateway as before and send another test question. Keep the backup until replies work. The steps leave other plugins installed and the production Gateway untouched.

## Sources and licenses

The plugin and its display code use the [project's MIT license](../LICENSE). The `upstream/` directory contains code from the [official Nous Research Feishu plugin 2.2.5](https://github.com/NousResearch/hermes-official-plugins/tree/d03e252e8e5a3f6d0ab5816e1023a74f5b91f2e5/feishu). See `UPSTREAM.txt` for revisions and digests. When redistributing, retain the copyright notices and full license text in both `LICENSE` and `upstream/LICENSE`.
