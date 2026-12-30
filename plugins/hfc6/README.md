# HFC Feishu platform plugin

[用户安装和回退](../../docs/hfc6.md) · [Installation and rollback](../../docs/hfc6.en.md)

This directory builds the `hfc-feishu` directory plugin. The root Python wheel provides the separate sidecar compatibility entry point. Never install this source tree as a plugin. It does not contain the upstream adapter or renderer until built.

## Build inputs

Use a full HFC checkout with the v5.0.42 Git object, Python 3.12 and a separate checkout of [NousResearch/hermes-official-plugins](https://github.com/NousResearch/hermes-official-plugins/tree/476032dffe67297f35f9fed6e2e9ab001b71d1fd/feishu) at commit `476032dffe67297f35f9fed6e2e9ab001b71d1fd`. Set `FEISHU_SOURCE` to its `feishu/` directory. The builder verifies the digest of the selected runtime files and the HFC v5.0.42 presentation modules. The ZIP contains both licenses and an upstream record. It excludes tests, the lab, machine-specific settings and credentials.

Run from the repository root. Use a fresh output directory. Validation rebuilds the files and compares their bytes as well as their checksums.

```bash
(cd plugins/hfc6 && python3.12 -B -S -m unittest discover -s tests)
python3.12 -B -S plugins/hfc6/package.py build --tag v6.0.0 --feishu "$FEISHU_SOURCE" --output dist-native
python3.12 -B -S plugins/hfc6/package.py validate --tag v6.0.0 --feishu "$FEISHU_SOURCE" --output dist-native
```

## Test a provider change without a live bot

On POSIX systems, set `HERMES_SOURCE` to a Hermes Git checkout containing `3158e0779add50282a6fa69e16e4eb2a26a9a623` (1.0.4) and `HERMES_PYTHON` to the Python executable in a compatible Hermes environment with the Feishu SDK. The release checks used Python 3.14.9 and lark-oapi 1.7.5 in that environment.

```bash
python3.12 -B plugins/hfc6/verify.py --hermes "$HERMES_SOURCE" --python "$HERMES_PYTHON" \
  --feishu "$FEISHU_SOURCE" --extended --mist
```

The harness extracts a Git snapshot and the ZIP into temporary homes. It checks one provider per profile, conflicting entries, session continuity, actor and topic separation, approval receipts and rollback. The extended suite starts disposable Gateway processes with a local protocol peer and synthetic credentials. It checks a real child process, retries, restarts and incomplete writes. This covers neither a live Feishu account nor a real model. Check the exit status, `result` and `archive_sha256` in the report.

- Omit `--mist` for the task layout or substitute `--single-line` for the lighter status row.
- Add `--with-compat` for an environment with the matching non-editable compatibility wheel. Use `--with-v5` for the earlier 5.0.29 wheel. The sidecar stays off in both tests.
- Use `--bundle-out` with a new path to save the exact tested ZIP for comparison.

## Implementation boundaries

- `plugin/__init__.py` registers the existing `feishu` platform and retains upstream tools. `adapter.py` handles reply ownership, the original Hermes approval handle and delivery boundaries.
- `observations.py` and `facts.py` consume Hermes plugin callbacks for display data. `appearance.py` and `single_line.py` render the card. Switching layouts does not create a new session.
- `delivery.py`, `wire.py` and `receipts.py` track delivery and reconcile uncertain outcomes. A receipt is never permission to execute a tool or resume an approval.
