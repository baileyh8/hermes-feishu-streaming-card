"""Exact Hermes v1.0.3 writer and launch family (pm-0103).

pm-0103 keeps the pm-0102 file set: 127 writer sources and 15 launch sources.
Twenty writer files drifted in v1.0.3, the launch set is byte-identical to
pm-0102, and the config schema stamp moved from 57 to 58. An exact upstream
checkout may be supplied with HFC_UPSTREAM_0103_ROOT for the byte-level
checks; the constants and drift shape are asserted without it.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import subprocess

import pytest

from hermes_feishu_card.install import plugin_config_bytes as planner
from hermes_feishu_card.install._writer_0102 import (
    FAMILY_SOURCES as FAMILY_0102,
    LAUNCH_SOURCES as LAUNCH_0102,
)
from hermes_feishu_card.install._writer_0103 import (
    FAMILY_SOURCES as FAMILY_0103,
    LAUNCH_SOURCES as LAUNCH_0103,
)

COMMIT = "0d1146454c1f98757ec420f14ab480c29dc8367e"
ENV = "HFC_UPSTREAM_0103_ROOT"

# The v1.0.3 writer drift against pm-0102. Everything else is byte-identical.
CHANGED_FROM_PM0102 = {
    "agent/file_safety.py",
    "hermes_cli/config_defaults.py",
    "hermes_cli/config_defaults_voice.py",
    "hermes_cli/config_migrations.py",
    "hermes_cli/config_set_scalars.py",
    "hermes_cli/plugins_activation.py",
    "hermes_cli/plugins_auto_update.py",
    "hermes_cli/plugins_cmd.py",
    "hermes_cli/plugins_cmd_update.py",
    "hermes_cli/profile_identity.py",
    "hermes_cli/tools_config.py",
    "hermes_cli/tools_config_mcp.py",
    "hermes_cli/tools_config_providers.py",
    "hermes_cli/version_info.py",
    "hermes_constants.py",
    "hermes_yaml.py",
    "pm/__init__.py",
    "pm/workspace.py",
    "providers/base.py",
    "tools/tool_backend_helpers.py",
}


def _root() -> Path:
    configured = os.environ.get(ENV)
    if not configured:
        pytest.skip("v1.0.3 pinned source not supplied")
    root = Path(configured)
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=10
    ).strip()
    assert head == COMMIT, (head, COMMIT)
    return root


def test_pm0103_binds_the_v0102_file_set_with_the_documented_drift():
    assert planner.FAMILIES["pm-0103"] == FAMILY_0103
    assert planner.LAUNCH_SOURCES["pm-0103"] == LAUNCH_0103
    assert planner.FAMILIES["pm-0103"] is not FAMILY_0103
    assert "pm-0103" in planner.BOOT_GATE_FAMILIES
    assert set(FAMILY_0103) == set(FAMILY_0102)
    assert len(FAMILY_0103) == 127
    assert LAUNCH_0103 == LAUNCH_0102
    assert len(LAUNCH_0103) == 15

    drifted = {
        name for name, digest in FAMILY_0103.items()
        if FAMILY_0102[name] != digest
    }
    assert drifted == CHANGED_FROM_PM0102
    assert all(len(digest) == 64 for digest in {**FAMILY_0103, **LAUNCH_0103}.values())


def test_pm0103_detects_the_pinned_checkout_and_rejects_pm0102():
    root = _root()
    planner.verify_family(root, "pm-0103")
    assert planner.verify_launch_sources(root) == "pm-0103"
    for name, digest in FAMILY_0103.items():
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == digest, name
    for name, digest in LAUNCH_0103.items():
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == digest, name
    with pytest.raises(planner.ConfigBytesRefused):
        planner.verify_family(root, "pm-0102")


def test_pm0103_admission_requires_schema_58(tmp_path, monkeypatch):
    root = tmp_path / "hermes"
    root.mkdir()
    home = tmp_path / "home"
    home.mkdir()

    class _Config:
        version = 58

        def read_file_state(self, _path, **_kwargs):
            return None, f"_config_version: {self.version}\nplugins: {{}}\n".encode(), None

    config = _Config()
    monkeypatch.setattr(
        "hermes_feishu_card.install.posix_transaction.read_file_state",
        config.read_file_state,
    )
    monkeypatch.setattr(
        "hermes_feishu_card.install.config_backend_0226.verify_file_backend",
        lambda *_args, **_kwargs: object(),
    )
    monkeypatch.setattr(planner, "resolve_0226_home", lambda *_args: home)

    planner.verify_0226_admission(
        root, Path("/usr/bin/python3"), home, sources=planner.FAMILIES["pm-0103"]
    )
    for version in (57, 56):
        config.version = version
        with pytest.raises(planner.ConfigBytesRefused) as caught:
            planner.verify_0226_admission(
                root, Path("/usr/bin/python3"), home,
                sources=planner.FAMILIES["pm-0103"],
            )
        assert caught.value.code == "upstream-migration-required"
    # The pm-0102 family still demands its own stamp.
    config.version = 58
    with pytest.raises(planner.ConfigBytesRefused) as caught:
        planner.verify_0226_admission(
            root, Path("/usr/bin/python3"), home, sources=planner.FAMILIES["pm-0102"]
        )
    assert caught.value.code == "upstream-migration-required"
