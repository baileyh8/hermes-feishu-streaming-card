"""Pinned Hermes v1.0.0 detection, admission and launcher provenance."""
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


COMMIT_100 = "2e0157dd930767521e3f9ed1a7f61a7b59a0576d"
FAMILY_100 = "pm-100"
FILE_HASHES = {
    "gateway/platforms/base.py": "3332b367ea002477a6a99ffb6d29ba921f70d552466f1dd8d180b1c7df3676b5",
    "gateway/run_background.py": "57bff0906f115c9694c48db16647b273b30c599968e6ee03bd82d09ffabc4a3d",
    "gateway/session_authority.py": "4efde6bea171e482ddc47f9a4d7b0a25d9265e3158ff6fda0437427d80e3d568",
    "gateway/session_automation.py": "bdd155d44c9f7d71ce10d81b06256075cd833b83b81438c4694517622f75f5cf",
    "hermes_cli/main.py": "c519451ec4ac8237289799b4ff21f233adf17117bcd85598ef5adf3649dfe0af",
}


def pinned_v100_root() -> Path:
    configured = os.environ.get("HFC_UPSTREAM_100_ROOT")
    if not configured:
        if os.environ.get("HFC_REQUIRE_100_PIN") == "1":
            pytest.fail("required v1.0.0 pinned source missing")
        pytest.skip("v1.0.0 pinned source not supplied")
    root = Path(configured)
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=10
    )
    assert head.strip() == COMMIT_100
    assert not subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain"], timeout=10
    )
    for relative_path, expected in FILE_HASHES.items():
        assert (
            hashlib.sha256((root / relative_path).read_bytes()).hexdigest() == expected
        ), relative_path
    return root


def _copy_family_sources(source: Path, destination: Path) -> None:
    for name in sorted(set(FAMILIES[FAMILY_100]) | set(LAUNCH_SOURCES[FAMILY_100])):
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target)


def test_v100_detection_and_verified_launcher_bind_official_source(tmp_path):
    root = pinned_v100_root()
    detection = detect_hermes(root)
    assert detection.version == "v1.0.0"
    assert detection.supported is True
    assert detection.compatibility == "full", detection.reason
    assert detection.reason == "supported"
    assert detection.capabilities["admission_completion"] is True
    assert detection.capabilities["exact_base_delivery"] is True

    verify_family(root, FAMILY_100)
    assert verify_launch_sources(root) == FAMILY_100
    with pytest.raises(ConfigBytesRefused):
        verify_family(root, "pm-0236")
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
    assert verify_launch_sources(writer) == FAMILY_100


def test_v100_official_enable_rejects_launcher_drift(tmp_path, monkeypatch):
    source = pinned_v100_root()
    root = tmp_path / "checkout"
    _copy_family_sources(source, root)
    assert verify_launch_sources(root) == FAMILY_100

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
