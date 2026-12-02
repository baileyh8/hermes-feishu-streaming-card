"""Pinned Hermes v0.23.6 detection, admission and launcher provenance."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from hermes_feishu_card.install import plugin
from hermes_feishu_card.install.detect import detect_hermes
from hermes_feishu_card.install.plugin_config_bytes import (
    ConfigBytesRefused,
    FAMILIES,
    LAUNCH_SOURCES,
    verify_family,
    verify_launch_sources,
)


COMMIT_0236 = "a6d60eda2aa6d0bf59189a79647ca8e35600a141"
FAMILY_0236 = "pm-0236"
FILE_HASHES = {
    "gateway/platforms/base.py": "e322d7b76f65973b2a7353474221a33a25661569f47fc6a715c8202f8e99f83b",
    "gateway/run_turn.py": "c5c526b64e4b6049dd875834cb48d18aa33c0ebb8bfc2fcb6043c338e6b63c19",
    "gateway/session_authority.py": "237de92d240c33a8e509b4c49f79106a29ccf53fb30d84376fbba8f89172e880",
    "gateway/session_automation.py": "fe739b5a67233d2ae3edf0c90efa8d978f931f54cd40fea48b0d2dc1a6baeb73",
    "hermes_cli/main.py": "96e38cb198fab6029f987ba8e628cf088c9338516e79fe2fd42d1aaf927361cc",
}


def pinned_v0236_root() -> Path:
    configured = os.environ.get("HFC_UPSTREAM_0236_ROOT")
    if not configured:
        if os.environ.get("HFC_REQUIRE_0236_PIN") == "1":
            pytest.fail("required v0.23.6 pinned source missing")
        pytest.skip("v0.23.6 pinned source not supplied")
    root = Path(configured)
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=10
    )
    assert head.strip() == COMMIT_0236
    assert not subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain"], timeout=10
    )
    for relative_path, expected in FILE_HASHES.items():
        assert hashlib.sha256((root / relative_path).read_bytes()).hexdigest() == expected, relative_path
    return root


def _copy_family_sources(source: Path, destination: Path) -> None:
    for name in sorted(set(FAMILIES[FAMILY_0236]) | set(LAUNCH_SOURCES[FAMILY_0236])):
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target)


def test_v0236_detection_and_verified_launcher_bind_official_source(tmp_path):
    root = pinned_v0236_root()
    detection = detect_hermes(root)
    assert detection.version == "v0.23.6"
    assert detection.supported is True
    assert detection.compatibility == "full", detection.reason
    assert detection.reason == "supported"
    assert detection.capabilities["admission_completion"] is True
    assert detection.capabilities["exact_base_delivery"] is True

    verify_family(root, FAMILY_0236)
    assert verify_launch_sources(root) == FAMILY_0236
    with pytest.raises(ConfigBytesRefused):
        verify_family(root, "pm-0235")
    with pytest.raises(ConfigBytesRefused):
        verify_family(root, "pm-unknown")

    writer = tmp_path / "writer"
    _copy_family_sources(root, writer)
    target = writer / "hermes_cli/main.py"
    initial = target.read_bytes()
    target.write_bytes(initial + b"\n# unowned change\n")
    try:
        with pytest.raises(ConfigBytesRefused) as caught:
            verify_launch_sources(writer)
        assert caught.value.code == "launch-source-drift"
        assert caught.value.source == "hermes_cli/main.py"
    finally:
        target.write_bytes(initial)
    assert verify_launch_sources(writer) == FAMILY_0236


def test_v0236_official_enable_rejects_launcher_drift(tmp_path, monkeypatch):
    source = pinned_v0236_root()
    root = tmp_path / "checkout"
    _copy_family_sources(source, root)
    assert verify_launch_sources(root) == FAMILY_0236

    home = tmp_path / ".hermes"
    home.mkdir()
    config = home / "config.yaml"
    before = b"_config_version: 54\nplugins: {}\n"
    config.write_bytes(before)
    python = Path(sys.executable)
    binding = plugin.HermesRuntimeBinding(
        checkout_root=root,
        runtime_python=python,
        runtime_python_resolved=python.resolve(),
        python_identity="sha256:" + "0" * 64,
        hermes_home=home,
        config_path=config,
        purelib=home,
        platlib=home,
    )

    def unexpected_launch(*_args, **_kwargs):
        pytest.fail("drifted launch source reached the official CLI")

    monkeypatch.setattr(plugin.subprocess, "run", unexpected_launch)
    target = root / "hermes_cli/main.py"
    original = target.read_bytes()
    target.write_bytes(b"# unowned replacement\n")
    try:
        with pytest.raises(plugin.PluginConfigRefused) as caught:
            plugin._run_official_enable(binding)
        assert "launch-source-drift:hermes_cli/main.py" in str(caught.value)
        assert config.read_bytes() == before
    finally:
        target.write_bytes(original)
