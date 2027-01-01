# HFC Feishu platform plugin

[用户安装和回退](../../docs/hfc6.md) · [Installation and rollback](../../docs/hfc6.en.md) · [6.1.0 配置与验收范围](../../docs/plans/hfc-6.1.0.md) · [6.2.0 历史宿主兼容性](../../docs/plans/hfc-6.2.0.md) · [6.3.0 发行说明](../../docs/release-notes-v6.3.0.md)

This directory builds the `hfc-feishu` directory plugin. The root Python wheel provides the separate sidecar compatibility entry point. Never install this source tree as a plugin. It does not contain the upstream adapter or renderer until built.

## Build inputs

Use a full HFC checkout with the v5.0.42 Git object, Python 3.12 and a separate checkout of [NousResearch/hermes-official-plugins](https://github.com/NousResearch/hermes-official-plugins/tree/d03e252e8e5a3f6d0ab5816e1023a74f5b91f2e5/feishu) at commit `d03e252e8e5a3f6d0ab5816e1023a74f5b91f2e5`. Set `FEISHU_SOURCE` to its `feishu/` directory. The builder verifies the digest of the selected runtime files and the HFC v5.0.42 presentation modules. The ZIP contains both licenses and an upstream record. It excludes tests, the lab, machine-specific settings and credentials.

Run from the repository root. Use a fresh output directory. Validation rebuilds the files and compares their bytes as well as their checksums.

```bash
(cd plugins/hfc6 && python3.12 -B -S -m unittest discover -s tests)
python3.12 -B -S plugins/hfc6/package.py build --tag v6.3.0 --feishu "$FEISHU_SOURCE" --output dist-native
python3.12 -B -S plugins/hfc6/package.py validate --tag v6.3.0 --feishu "$FEISHU_SOURCE" --output dist-native
```

## Test a provider change without a live bot

The ZIP built here has no Hermes version gate. The v6.0.0 release ZIP still requires 1.0.4. The host checks in [capabilities.py](plugin/capabilities.py) bind the calls HFC needs without sending a message or resolving an approval. Missing optional events suppress their display rows. The source digests above identify the code **inside** the ZIP.

[host.py](plugin/host.py) binds live terminal sends to the native event and isolates optional host calls. [receipts.py](plugin/receipts.py) stores bounded local delivery evidence. Only [recovery.py](plugin/recovery.py) reads Hermes delivery rows, for legacy recovery messages without an explicit obligation ID. A missing or ambiguous row cannot authorize card replay.

The [native compatibility workflow](../../.github/workflows/hfc6-hosts.yml) resolves the latest official stable release at run time for PR and main-push gates, verifies the full isolated Gateway, and independently rebuilds the ZIP to compare its exact hash. The scheduled/manual watch additionally tests rolling Hermes main and compares the two reports; main-only problems are visible without blocking a stable-only PR/push gate. It also warns when the upstream Feishu subtree changes. Review that diff separately before changing the bundled adapter.

On POSIX, select a trusted Hermes Git checkout and its own Python environment, including the Feishu SDK. The harness resolves the checkout's HEAD once. For a reproducible run, pass a full commit ID with `--hermes-commit`. Only run trusted revisions. The harness executes that code and does not sandbox a malicious checkout.

| Reference host | Git commit | Python | lark-oapi |
| --- | --- | --- | --- |
| 1.0.4 | `3158e0779add50282a6fa69e16e4eb2a26a9a623` | 3.14.9 | 1.7.5 |
| 1.1.2 | `d8778557d325ba4ad5c7da02ec9717c7e7b72e66` | 3.14.9 | 1.9.0 |

The general CI planner classifies existing regular-file changes solely below `plugins/hfc6/` (and documentation) as native-only: latest native Gateway checks remain required; historical full-only images and compatibility matrices are not repeated on such PRs or exact main pushes. Mixed, shared, installer/version metadata, deleted/unmapped files, CI policy changes and uncertain Git ranges fail closed to the existing broader scope. Formal releases that rebuild the compatibility assets still use the full release gate. The table records historical reference checks. For new native functionality, validate the latest official stable Hermes release and the current reviewed Feishu pin; do not repeat older reference hosts as release blockers. The rolling main workflow provides additional upstream drift detection. Compare the verified ZIP against the release artifact with `cmp`. Do not change the plugin manifest merely to repeat a historical host.

```bash
python3.12 -B plugins/hfc6/verify.py --hermes "$HERMES_SOURCE" --python "$HERMES_PYTHON" \
  --feishu "$FEISHU_SOURCE" --extended --mist --bundle-out "$REPORT_DIR/checked.zip" \
  > "$REPORT_DIR/host.json"
cmp "$REPORT_DIR/checked.zip" dist-native/hfc-feishu-v6.3.0.zip
```

The harness extracts a Git snapshot and the ZIP into temporary homes. It checks one provider per profile, conflicting entries, session continuity, actor and topic separation, approval receipts and rollback. The extended suite starts disposable Gateway processes with a local protocol peer and synthetic credentials. It checks a real child process, retries, restarts and incomplete writes. This covers neither a live Feishu account nor a real model. Check the exit status, `result` and `archive_sha256` in the report.

- Omit `--mist` for the task layout or substitute `--single-line` for the lighter status row.
- Add `--with-compat` for an environment with the matching non-editable compatibility wheel. Use `--with-v5` for the earlier 5.0.29 wheel. The sidecar stays off in both tests.
- Use `--bundle-out` with a new path to save the exact tested ZIP for comparison.

## Implementation boundaries

- `plugin/__init__.py` registers the existing `feishu` platform and retains upstream tools. `adapter.py` handles reply ownership, the original Hermes approval handle and delivery boundaries.
- `observations.py` and `facts.py` consume Hermes plugin callbacks for display data. `appearance.py` and `single_line.py` render the card. Switching layouts does not create a new session.
- `delivery.py`, `wire.py` and `receipts.py` track delivery and reconcile uncertain outcomes. A receipt is never permission to execute a tool or resume an approval.
- Native Cron cards are described in [Cron card design and acceptance](../../docs/plans/hfc-cron-native.md).
