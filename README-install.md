# Hermes Feishu Streaming Card Installer

[中文](README.md) | [English](README.en.md) · [Release notes](docs/release-notes-v6.3.0.md#english-summary) · [GitHub Releases](https://github.com/baileyh8/hermes-feishu-streaming-card/releases)

## Choose one installation for v6.3.0

- **Native plugin reference host: latest stable Hermes 1.1.2; see release notes for final test scope.** Download [`hfc-feishu-v6.3.0.zip`](https://github.com/baileyh8/hermes-feishu-streaming-card/releases/download/v6.3.0/hfc-feishu-v6.3.0.zip), based on the official Feishu plugin 2.2.5. Follow the [plugin guide](docs/hfc6.en.md) ([online copy](https://github.com/baileyh8/hermes-feishu-streaming-card/blob/v6.3.0/docs/hfc6.en.md)) to install it in the Hermes plugin directory. Skip the installers below. This path leaves Hermes source untouched and runs without a sidecar. For V5 migration, the native ZIP does not repair the old compatibility CLI; the compatibility asset includes the #574 restore fix.
- **Sidecar compatibility mode.** Choose the Linux, macOS or Windows `hermes-feishu-card-v6.3.0-*` installer to keep the V5 setup with its managed hooks. [Extract the platform archive](#extracting-release-assets-v506-and-later) or follow the [Docker instructions](#docker-containers).

Use one Feishu provider per profile and one Gateway per bot. A sidecar upgrade keeps the existing delivery path. If your Hermes checkout already has managed hooks, follow the plugin guide before switching.

## Sidecar compatibility mode

Use the pinned examples after the tag appears in GitHub Releases. The default `latest` selects the published stable release.

V4.7.4 optionally pins the sidecar to a stable independent Python environment with
`service.python_executable`. Install the same-version ordinary HFC package in that
environment first; setup/start reject missing, mismatched, or editable packages.
The default remains unchanged and Hermes hook/integrity checks still apply.
Restart sidecar, Gateway, and Desktop after upgrading so all heartbeat producers
load the new protocol. See the [runtime configuration guide](docs/user-guide.en.md).

V5.0.22 adds exact Hermes v0.23.1 compatibility and config-schema-53 installation checks (#520), preserving source-drift rejection and managed recovery. Reviewed slash-confirm requester-authority calls use an exact AST anchor; this does not make arbitrary main builds supported. See the [release notes](docs/release-notes-v5.0.22.en.md).

V5.0.21 carries the actual turn model/provider through completion so eligible Codex turns can display subscription usage, and makes managed Python subprocess output decoding explicit for Windows PM paths (#518/#497). The reported Windows source_digest refusal is still under investigation; exact source checks remain required. See the [release notes](docs/release-notes-v5.0.21.en.md) for evidence and limits.

V5.0.11 verifies admission completion and the first display-policy owner on pinned Hermes `9b904dcc22` (#471). The installation adapter is limited to an existing official PM generation, HFC already enabled with `allow_tool_override: false`, and a schema2 member without an observer marker. The SDK must be absent or PM-managed 1.7.5. Fresh installations, old v1 receipts, missing/true flags, and manually installed SDK 1.6.8 remain rejected before admission. See the [release notes](docs/release-notes-v5.0.11.en.md) for candidate validation and recovery/uninstall scope; availability follows the published Release. Do not delete protection records or edit Hermes source to bypass checks.

This package contains lightweight installers for `hermes-feishu-streaming-card`.
They install the Python package, configure Feishu credentials, install the Hermes
hook, start the sidecar, and print the health-check command.

4.7.0 preserves existing display defaults and adds opt-in `card.reading_preset: task`. Re-run `setup` or `install` against the actual Hermes directory after updating the package, then restart the sidecar and Gateway through their existing service owners. This refreshes the managed interruption hook; never edit installed Hermes source manually. See [task cards](docs/task-cards.md#english-quick-reference) and [release notes](docs/release-notes-v4.7.0.en.md).

V4.6.8 clarifies macOS setup and recovery guidance: `enable` requires Linux systemd,
and a missing verified pidfile does not establish launchd ownership. Self-managed
login-time startup uses a one-shot `RunAtLoad` invocation of `start`, without
`KeepAlive`; the project does not manage launchd services. See
[installer safety](docs/installer-safety.en.md) and [release notes](docs/release-notes-v4.6.8.en.md).

From V3.6.2, setup also checks the Python interpreter used by Hermes Gateway
itself. When `HERMES_DIR/venv/bin/python`, `HERMES_DIR/.venv/bin/python`, or the
Windows equivalent exists, the same package release is installed into that
runtime venv before `gateway/run.py` is patched. This prevents a hook from being
installed into Hermes while `hermes_feishu_card.hook_runtime` is only available
in the user's shell Python.

From V3.6.6, if `--hermes-dir` points at the wrong directory and
`gateway/run.py` is missing, `doctor --explain` and `install` read `hermes -V`
and suggest the `Project:` path reported by the Hermes CLI.

From V3.8.0, card rendering separates the primary answer from the auxiliary
reasoning/tool timeline, removes duplicate footer tool summaries, and runs the
Hermes runtime import check from the Hermes project root. Re-run `setup` or
`install` after upgrading so the refreshed hook and runtime package match.

From V3.8.1, high-frequency `thinking.delta` / `answer.delta` events are
coalesced inside the Hermes Gateway process before reaching the sidecar. The
same release adds read-only `/hfc help`, `/hfc status`, `/hfc doctor`, and
`/hfc monitor` cards for Feishu-side diagnostics.

From V3.8.2, pre-tool answer blocks stay in the primary card body until the
next pre-tool answer or terminal event arrives, then move into the auxiliary
timeline. Completed cards strip already archived intermediate prefaces, and the
timeline renders reasoning and tool details with separate compact hierarchy.

From V3.8.3, independent slash-command prompts such as `/new`, `/reset`,
`/undo`, and `/model` can render as standalone Feishu command cards. In the
V3.8.x line, `/update` remained Hermes' native background upgrade command.

From V4.2.0, an exact bare `/update` in a verified Feishu private chat uses a
120-second maintenance confirmation card. After confirmation, an independent
runtime runs only the official `hermes update --yes`, reinstalls the exact HFC
wheel cached by setup, restores the managed hook and services, and verifies the
result. Confirmation authorizes the official updater to fetch the latest
`origin/main` at execution time; a post-confirmation remote advance is reported
after services are safely restored. The card flow refuses secondary/custom
`HERMES_HOME` layouts unless the Gateway proves the drain marker directory
matches the checkout. Group, non-Feishu, alias, and parameterized update commands retain
Hermes' original behavior. Run `hermes-feishu-card maintenance status` before
using the card flow.

V4.2.1 registers the live Gateway runner before runtime control starts. The
first authenticated heartbeat after a restart can therefore prove the complete
turn/cron/API aggregate immediately, and the first bare private-chat `/update`
does not require an unrelated warm-up message. Missing aggregate evidence still
fails closed.

V4.2.2 keeps the native card-action callback fast while asynchronously PATCHing
the original `/update` confirmation card. Cancel now becomes a visible terminal
`已取消更新` state and never launches the updater; confirm first shows the
locking/preparing transition, then schedules the independent maintenance job.

V4.2.3 forwards the update evidence fingerprint through the Feishu/Lark
WebSocket hook to the sidecar. Confirm and cancel therefore reach the existing
evidence-bound transition logic; missing or mismatched evidence remains
fail-closed.

V4.2.5 hardens quoted-turn identity and the maintenance updater, limits doctor
to executable integrity actions, and makes installer `latest` resolve to one
pinned stable release tag or stop before package/setup mutation. Release assets
now require an exact tested annotated tag.

V4.2.6 adds exact Hermes Agent 0.20 Base-ledger compatibility, keeps repeated
choice requests at the latest chat position, preserves a substantial streamed
answer before a short terminal postscript, and repairs bare Feishu `/update`
for standard venv symlinks, slow Git fetches, and Hermes 0.20 version reporting.

V4.3.0 adds a source-proven Hybrid integration for Hermes `v2026.8.3`,
transactional V3 install/restore ownership, direct single-owner runtime
interactions, and an optional linger-verified persistent systemd user service.
V4.2.11 freezes superseded streaming cards as read-only interaction handoff
snapshots while the newest interaction card remains authoritative. V4.2.10
authenticates non-loopback sidecar callbacks and result reads, enforces
absolute interaction expiry, and strengthens cross-platform CI/security gates.
V4.2.9 includes authenticated clarify forms, non-blocking slash confirmations,
and answer-backed quote summaries. V4.2.8 persists process-supplied Feishu credentials into the selected private
dotenv file across macOS/Linux, Docker, and Windows installers. V4.2.7 hardened
Windows installation and process startup: cold SDK/runtime probes
allow 30 seconds, manifests use portable POSIX relative paths while safely
reading exact legacy backslash paths, parent `HERMES_HOME` layouts are detected,
and detached venv runners can rebind only a strictly verified owned pidfile.
PowerShell now propagates native install failures instead of printing `done`.

V4.2.4 gives every new Feishu/Lark topic reply its real incoming message ID.
Consecutive replies quoting the same message therefore open independent cards
instead of overwriting the first card; in-turn stream events still resolve
through the reply alias.

V4.2.6 recognizes Hermes Agent 0.20's awaited
delivery-ledger calls, keeps a substantial streamed answer visible when a short
terminal validation postscript follows it, and promotes every agent choice
request to a fresh latest-position card for long multi-turn conversations. The
maintenance flow also preserves standard venv `python` symlink paths when it
binds the Hermes runtime and launches its independent updater.

From V3.8.4, those standalone command cards also work in Feishu/Lark WebSocket
long-connection deployments by patching the Feishu adapter's native interactive
card action path; local/private sidecars no longer have to fall back to gray
native text for `/new` or `/model`, and no public HTTP callback is required for
these native slash/model command cards.

From V3.8.5, always-allowed or no-confirm slash-command results also stay in
Feishu/Lark interactive cards. Re-run `install` after upgrading so the Hermes
Gateway hook passes the current event into the command-card adapter patch.

From V3.8.8, native Hermes runtime notices such as `Working` heartbeats,
context-window/compression notices, automatic session resets, skill loading, and
self-improvement reviews prefer Feishu/Lark cards or compact standalone notice
cards instead of scattered gray native text.

From V3.8.9, Feishu/Lark topic replies keep the same card session even when
Hermes emits later stream events with a different internal `message_id`. Tool
timeline updates and `system.notice` messages resolve through the original reply
anchor instead of freezing the topic card or leaking duplicate gray messages.

From V3.8.10, group `/hfc status` reports chat binding state, fallback/default
routing, and slash-command behavior boundaries while leaving real @robot and
allowlist admission to Hermes Gateway. Tool timeline entries can also show
argument summaries, duration, and failure reason when Hermes exposes them.

From V3.8.11, accepted `/hfc` diagnostic commands return to Hermes Gateway
before slow Feishu/Lark card delivery completes. This keeps `/hfc status`
card-only and prevents the duplicate gray native `Unknown command /hfc` reply.

From V3.8.12, completed cards that include attachment summaries such as
`colors.csv` or `styles.csv` remain card-only after successful Feishu/Lark card
delivery. Real file/media paths still keep Hermes' native attachment delivery
path available.

From V3.8.13, Hermes upgrades are more resilient: version metadata accepts
`v2026.7.7.2`, `0.18.2`, `v2026.7.20`, `0.19.0`, and descriptive strings such as
`Hermes Agent v0.18.2 (...)`; if readable version metadata is unparseable,
verified `gateway/run.py` anchors can still decide support. `repair` also
clears stale backup/manifest state left after an upstream Hermes upgrade
replaces `gateway/run.py` with an unpatched file.

From V3.8.14, agent clarify/approval buttons also work in Feishu/Lark
WebSocket long-connection deployments. Native `interaction.select` card-action
clicks are forwarded to the sidecar `/card/actions` endpoint and can update the
same card without requiring a public callback URL.

From V3.8.15, input file context such as `.docx` values in Hermes `files` locals
stays as a card attachment summary without forcing Hermes' native final text
reply. Explicit `MEDIA:/tmp/...` and output media fields still keep native
file/media delivery available.

From V3.8.16, Feishu/Lark topic groups that reuse the same `message_id` across
consecutive turns send a fresh card for the second and later messages, while
duplicate `message.started` events during an active turn still stay ignored.

From V3.8.17, cron jobs using routing-intent delivery values such as `origin`,
`all`, or `origin,all` resolve to Feishu targets and send cards again. The
release preserves `deliver=local` as local-only/no delivery and keeps explicit
dict-shaped `deliver` configs compatible.

From V3.8.18, cron jobs created from Feishu topic-group threads preserve
`thread_id` and return cards to the originating thread. Thread ids from
non-Feishu origins are ignored.

From V3.9.0, setup accepts explicit `--profile-id`, `--event-url`, and
`--env-file` routing inputs. For profile and event URL, precedence is explicit
argument, process environment, selected env file, then the safe default.
Only `doctor` prints the complete redacted identity/profile/event-endpoint route
chain; `status` summarizes runtime routing and profile events, while `/health`
reports routing health. Install/setup automatically repair only known-safe hook state;
pass `--no-repair` to opt out, and unverifiable user edits are never replaced.
Feishu/Lark operations cards are an optional UI for diagnosis, recheck, safe
repair, and restart: private chats do not compare operators, while group
confirmation stays with the initiating operator. If the card is unavailable,
use the corresponding CLI command. This does not alter normal card layout or
footer behavior. PR #84 / @Zanetach contributed card progress-status routing and `.env` allowlist expansion for profile environment support. The transport root is created with private permissions in the
sidecar state directory, so no secret needs to be configured.

From V3.9.1, completed-answer archival, interrupted-session terminal updates,
and model-picker callbacks include focused reliability fixes. Repair can also
recover a verified marker-only hook state when the manifest, backup, expected
patched hash, and all non-marker content agree; unknown edits still fail
closed. Source-stripped Hermes roots are shown as `version: unknown
(source-stripped metadata)`. Local health checks bypass ambient proxies. These
changes do not alter the normal streaming-card footer/layout.

From V3.10.0, bare Feishu/Lark `/resume` can use a native session dropdown;
typed `/resume <target>` and every unavailable/empty/unsupported path continue
through Hermes' original text handler. Group/topic callbacks require the
initiating user, while private chats do not add an extra identity comparison.
Recognized model names receive HTML-escaped semantic color inside the existing
footer; its layout, field order, separators, and text size are unchanged.

V4.1.0 adds exact `bindings.native_chats`, lossless
`card.table_overflow_mode: compact`, signed `runtime.hello` /
`runtime.heartbeat`, and explicit `service.manager`. New setup files use
`integrity.mode: safe`; an existing config without the section loads as
`notify` and is not silently migrated. To opt an older verified install into
safe mode, run `hermes-feishu-card integrity migrate-safe --config CONFIG
--hermes-dir HERMES_DIR --yes`, then restart the sidecar as reported by
`sidecar.restart_required: true`. The migration itself reports
`gateway.restart_required: false`; a later strict repair may require an
operator-chosen Gateway restart, but HFC never performs it automatically.

V4.1.1 makes the upgrade path identity-aware. `setup/install` probes the
detected Hermes runtime venv with isolated Python, requires the package to come
from that venv's `site-packages`, and compares package/Python identity from
sidecar `/health` before a managed restart. The verified canonical Hermes root
is passed directly to the runner, so a conflicting selected environment cannot
retarget monitoring. A detached child verifies its exact PID/token manager
record before reading config or listening; failed parent registration makes the
child exit itself. Detached V4.1.1 sidecars stop by a loopback process-token
request and never by signalling a numeric PID/PGID. A specifically configured
non-loopback listener receives a same-family loopback management listener for
local health and shutdown; wildcard listeners are not duplicated. Stop
pre-V4.1.1 or pidfile-less sidecars manually before rerunning setup. Waiting for
the first authenticated heartbeat does not create a fence when the verified
disk plan is already installed. Use `integrity acknowledge-review` only for a
twice-verified installed plan, stopped sidecar, absent pidfile, matching
target-bound fence, and unchanged CAS snapshot; then manually restart sidecar
and Hermes Gateway.

Hermes compatibility evidence is reported at two different levels:

| Hermes release | Automated strategy detection | Real-source validation |
|---|---|---|
| Hermes 0.19.0 / `v2026.7.20` | Requires exact run + Base anchors and writes `manifest_version: 2` for run, required Base, and optional Cron | A read-only check against real local source confirmed V4.1 startup-before-redelivery, recovery-before-send, exact Base patch idempotency, and multi-target restore behavior |

The real local source check does not claim that a real Gateway process or a
real Feishu conversation passed E2E. Those remain separate release gates.
This automated strategy detection and the real local source validation are
separate evidence: the former selects and enforces the managed target set,
while the latter checks the exact `v2026.7.20`, `0.19.0` source anchors.
Legacy manifest v1 cannot prove Base ownership. Upgrade/repair migrates it only
when every current source, backup, owned marker, and reversible patch verifies;
future manifest versions fail closed and require the matching newer installer.

`card.text_sizes` can configure the `body`, `reasoning`, `tool`, `notice`, and
`footer` roles, with optional `default` / `pc` / `mobile` mappings. Physical
card width/height are controlled by the Feishu/Lark client and are not an
installer or sidecar setting.

The default `127.0.0.1` / `localhost` deployment uses a local-process trust
boundary: hook event requests remain compatible with existing local installs.
Binding the sidecar to a non-loopback address is rejected unless
`server.allow_non_loopback: true` is set explicitly. In that mode, event authentication
is mandatory and the hook signs the exact `/events` request
body with the private transport root stored in the sidecar state directory.
The signature prevents unauthenticated injection and replay; it does not
encrypt traffic. Keep the route on a private trusted network, and place TLS or mTLS
in front of the sidecar before any public or cross-host deployment. Never put
the transport root in `config.yaml`, environment variables, logs, cards, or
screenshots.

Current installers default `PIP_ROOT_USER_ACTION=ignore` so Debian/Ubuntu root
installs do not print pip's root-user warning. If Python reports
`externally-managed-environment`, `install.sh` and `install-docker.sh` retry with
`--break-system-packages` and print a concise recovery message after the package
install succeeds.

`install.sh` prefers the Python interpreter under the selected Hermes venv. Set
`HFC_PYTHON` only when an explicit interpreter override is required.
`service.manager` accepts `auto`, `systemd-user`, `systemd-system`, and
`detached`. `auto` uses a working user manager when available and otherwise
uses the owned detached process; it never probes the system bus, invokes
`sudo`, or silently crosses a privilege boundary. `systemd-system` is an
explicit Linux-only transient-unit opt-in and writes no persistent unit under
`/etc`. Docker and other containers should select `detached`.

On Linux, guided `setup` now prefers the owned persistent path when the selected
user manager works and linger is already enabled. It never enables linger or
crosses into a system service. If the capability is unavailable, setup starts
the existing transient sidecar, prints that it will not survive a reboot, and
shows the exact `enable` command to run after the user/admin policy enables
linger. Use `setup --transient` to opt out even when persistence is available.

The equivalent explicit persistent command is:

```bash
hermes-feishu-card enable --config /absolute/config.yaml \
  --hermes-dir /absolute/hermes-agent --yes
```

This writes a real systemd user unit plus a private SHA-256 ownership manifest,
then verifies the running package/Python identity. It refuses missing linger,
unknown same-name units, drift, or unsafe shutdown. Remove the owned unit with
`hermes-feishu-card disable`; standalone `start` remains transient by default.

## Extracting release assets (v5.0.6 and later)

Use a new dedicated extraction directory and verify the published checksums first.
Each platform installer archive contains nine files under `hermes-feishu-card-v6.3.0-linux/`,
`hermes-feishu-card-v6.3.0-macos/` or `hermes-feishu-card-v6.3.0-windows/`.
The old flat layout allowed `./install.sh` immediately in the extraction target;
enter the versioned platform directory first with these assets.

```bash
mkdir hfc-install-v6.3.0
tar -xzf hermes-feishu-card-v6.3.0-linux.tar.gz -C hfc-install-v6.3.0
cd hfc-install-v6.3.0/hermes-feishu-card-v6.3.0-linux
./install.sh --version v6.3.0
```

For macOS, use the `macos` asset and subdirectory. On Windows, extract the ZIP,
enter `hermes-feishu-card-v6.3.0-windows`, then run `.\install.ps1 -Version v6.3.0`.
Tar metadata uses uid/gid 0, directories and shell installers 0755, other regular
files 0644. These archive modes do not represent Windows ACL validation.
Published v5.0.6 and earlier assets and tags are retained. See the [v5.0.6 release notes](docs/release-notes-v5.0.6.en.md)
for the #454 evidence and verification boundary.

## macOS / Linux

```bash
bash install.sh
```

For supported Hermes PM installations, the shell installer keeps its management CLI in
`.hermes_feishu_card/management/venv` under the selected Hermes HOME. It can rebuild that
environment with an available compatible Python if the previous interpreter is retired.
If pip is interrupted or the new package fails provenance checks, the installer rolls
back the existing management environment. Once the new CLI passes those checks, it can
diagnose any subsequent PM setup refusal. Save the printed `status` command with its
absolute paths so you can run it from another directory. [PM installer and recovery](docs/wiki/pm-recovery.md)

## Windows PowerShell

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

Native Windows uses the portable transaction boundary for explicit PM
install, restore and uninstall: every byte read or write requests `O_BINARY`,
existing files are opened with an exclusive handle, and the original bytes,
digest, directory identity and reparse state are rechecked before replacement
or cleanup. Source restoration and backup/manifest deletion form one family
transaction: a failed or interrupted evidence deletion restores the verified
installed source bytes and exact evidence before reporting failure. Unknown
Hermes sources remain refused. Automatic recovery and
`integrity migrate-safe` still require POSIX directory-relative operations;
stop before those steps and use the documented explicit restore flow instead
of deleting ownership evidence by hand. The Windows CI entry runs the fixed,
unmodified Hermes v0.22.5 fixture on Python 3.12 and 3.14; a local POSIX mock is
not native Windows acceptance evidence.

When parking managed hooks before an HFC upgrade on a PM-managed Hermes checkout,
use `hermes-feishu-card restore --hermes-dir <dir> --hermes-home <home> --yes`
to restore managed hooks while retaining the owned PM dependency. Default
`uninstall` preflights PM dependency ownership before touching managed hooks and
conservatively refuses members recorded with `selection_added: false`. To
explicitly remove a verified schema-2 `hfc-runtime-dependency` member whose
selection pre-existed, pass `--remove-adopted-pm-dependency` to `uninstall`
(unknown directories, drifted files, schema-1, and schema-3 legacy adoption
members remain refused). See `docs/wiki/pm-recovery.md`.

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `HFC_VERSION` | `latest` | Git tag or branch to install, such as `v6.3.0`, `v3.10.0`, `v3.9.1`, `v3.8.18`, `v3.6.6`, or `main`. |
| `HFC_REPO` | `baileyh8/hermes-feishu-streaming-card` | GitHub repository to install from. |
| `HERMES_DIR` | `~/.hermes/hermes-agent` | Hermes Agent root directory. |
| `HFC_PYTHON` | Hermes venv, then `PYTHON`/`python3` fallback | Explicit Python interpreter override. |
| `HFC_PIP_USER` | automatic | Hermes venv installs omit `--user`; system Python uses `--user`. Set `0` or `--user` only to override. |
| `HFC_CONFIG` | `~/.hermes/config.yaml` | Sidecar config path. |
| `HFC_ENV_FILE` | Same directory as `HFC_CONFIG`, named `.env` | Feishu credential file. |
| `FEISHU_APP_ID` | unset | Feishu/Lark app id. |
| `FEISHU_APP_SECRET` | unset | Feishu/Lark app secret. |
| `HFC_SKIP_START` | `0` | Set to `1` to install hook without starting sidecar. |
| `HFC_NO_PROMPT` | `0` | Set to `1` for non-interactive installs. |
| `HERMES_FEISHU_CARD_SERVICE_MANAGER` | `auto` | `auto`, `systemd-user`, `systemd-system`, or `detached`; containers use `detached`. |
| `HERMES_FEISHU_CARD_INTEGRITY_MODE` | config/migration value | `safe`, `notify`, or `off`; do not place transport secrets here. |

## Docker Containers

For source-only official images and s6 startup, see the
[same-user startup and shared authentication directory example](docs/wiki/docker-s6-startup.md).
For verified installation snapshots and migration after an HFC upgrade, see
[Hermes source layout and integrity recovery](docs/wiki/hermes-decomposed-patcher.md).

Use `install-docker.sh` inside an existing Hermes container. It defaults to
`/opt/hermes` for Hermes and `/opt/data/config.yaml` for sidecar config. The
script selects Hermes venv Python and does not fall back to system Python unless
`HFC_PYTHON` is set.

Compose uses `HERMES_FEISHU_CARD_SERVICE_MANAGER=detached`. The setup container
runs the published `install-docker.sh` as root so it can prepare shared-volume
ownership. The sidecar, patched Gateway, and probe then run as non-root ordinary
container processes. The topology does not start systemd, invoke `sudo`, request
a privileged container, or mount host system-service directories.

```
export FEISHU_APP_ID=cli_xxx
export FEISHU_APP_SECRET=xxx
export HFC_VERSION=v6.3.0
bash install-docker.sh
```

V3.8.6 also supports Docker/source-stripped Hermes roots that contain
`gateway/run.py` but no top-level `VERSION` file or `.git` metadata. In that
case `doctor --explain` reports `version_source: gateway anchors` and uses the
verified Gateway code anchors to choose the hook strategy.

The V4.1.0 automated Compose gate runs the published installer against a fixture
Hermes tree, imports the patched Gateway, waits for signed `runtime.hello`
readiness, sends a signed `POST /events`, and checks the resulting receipt and
sanitized health metrics. A passing automated gate is required before release,
but it does not replace acceptance on a real Docker deployment or in real
Feishu. Real Docker and real Feishu scenarios remain pending acceptance until
their respective release evidence is recorded.

V4.1.1 must repeat this gate with the Hermes-venv package/Python identity and
upgrade-restart branches. That result remains pending until the release
candidate workflow completes.

## One-Line Install

macOS / Linux:

```bash
curl -fsSL https://raw.githubusercontent.com/baileyh8/hermes-feishu-streaming-card/main/install.sh | bash
```

Windows PowerShell:

```powershell
irm https://raw.githubusercontent.com/baileyh8/hermes-feishu-streaming-card/main/install.ps1 | iex
```

## After Install

```bash
python3 -m hermes_feishu_card.cli status --config ~/.hermes/config.yaml
python3 -m hermes_feishu_card.cli doctor --config ~/.hermes/config.yaml --hermes-dir ~/.hermes/hermes-agent --explain
```

The installer stores missing Feishu credentials in a local `.env` file next to
the selected config path. Do not commit this file.

### Installer version resolution

`latest` resolves once through the GitHub latest stable release API and installs the pinned `vX.Y.Z` Git ref. If lookup, JSON parsing, or tag validation fails, the installer stops before pip, setup, doctor, credentials, or Docker state mutation. An explicit release tag stays pinned and bypasses the release API; `--version main` (PowerShell: `-Version main`) is the only opt-in moving development branch.
