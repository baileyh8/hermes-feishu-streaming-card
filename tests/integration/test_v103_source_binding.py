"""Pinned Hermes v1.0.3 detection, admission and launcher provenance."""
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
    verify_0226_admission,
    verify_family,
    verify_launch_sources,
)
from hermes_feishu_card.install.source_layout import read_peer_contract_sources


COMMIT_103 = "0d1146454c1f98757ec420f14ab480c29dc8367e"
FAMILY_103 = "pm-103"
FILE_HASHES = {
    "gateway/platforms/base.py": "a0c65f56317e8031e068db46d0420298b1e5787a184ac2042307e27feda3d826",
    "gateway/run_turn_runner.py": "cf6db75b397fe7f6474a19550f6b4f7313213aac010d42c4b41f902d26758f7d",
    "gateway/session_authority.py": "6bc3b5b622aab915d673e49374f0a3e4baf11cc7c1ef8a25c879be82b4fd89a0",
    "gateway/session_automation.py": "b04282010cd1b015ac885db205978b5f760d04cc8fcfa84be434ce4d1b16a64c",
    "gateway/session_ingress.py": "bc3edc4fbd08deeceef5fd08c666e5b11f75106c9428c0ff4f7785a0bfc70fb0",
    "hermes_cli/main.py": "f2e6cfa74592e97b9ca668c13b8280194bc58647e75ed70b3efcb958b8c85c8c",
}


def pinned_v103_root() -> Path:
    configured = os.environ.get("HFC_UPSTREAM_103_ROOT")
    if not configured:
        if os.environ.get("HFC_REQUIRE_103_PIN") == "1":
            pytest.fail("required v1.0.3 pinned source missing")
        pytest.skip("v1.0.3 pinned source not supplied")
    root = Path(configured)
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=10
    )
    assert head.strip() == COMMIT_103
    assert not subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain"], timeout=10
    )
    for relative_path, expected in FILE_HASHES.items():
        assert hashlib.sha256((root / relative_path).read_bytes()).hexdigest() == expected, relative_path
    return root


def _copy_family_sources(source: Path, destination: Path) -> None:
    for name in sorted(set(FAMILIES[FAMILY_103]) | set(LAUNCH_SOURCES[FAMILY_103])):
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target)


def test_v103_detection_and_verified_launcher_bind_official_source(tmp_path):
    root = pinned_v103_root()
    detection = detect_hermes(root)
    assert detection.supported is True
    assert detection.compatibility == "full", detection.reason
    assert detection.reason == "supported"
    assert detection.capabilities["admission_completion"] is True
    assert detection.capabilities["exact_base_delivery"] is True

    verify_family(root, FAMILY_103)
    assert verify_launch_sources(root) == FAMILY_103
    assert verify_launch_sources(root, family=FAMILY_103) == FAMILY_103
    plugin._verify_official_enable_source(root, family=FAMILY_103)

    # The older released family and any unknown source stay refused.
    assert "pm-0236" in FAMILIES and "pm-0236" in LAUNCH_SOURCES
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
            verify_launch_sources(writer, family=FAMILY_103)
        assert caught.value.code == "launch-source-drift"
        assert caught.value.source == "hermes_cli/main.py"
    finally:
        target.write_bytes(initial)
    assert verify_launch_sources(writer, family=FAMILY_103) == FAMILY_103


def test_v103_base_patch_roundtrip_renders_pinned_source(tmp_path):
    from hermes_feishu_card.install import patcher

    root = pinned_v103_root()
    original = (root / "gateway/platforms/base.py").read_text(encoding="utf-8")
    peers = read_peer_contract_sources(root)
    patched = patcher.apply_base_patch(original, peer_sources=peers)
    assert patched != original
    assert patcher.remove_base_patch(patched, peer_sources=peers) == original


def test_v103_official_enable_rejects_launcher_drift(tmp_path, monkeypatch):
    source = pinned_v103_root()
    root = tmp_path / "checkout"
    _copy_family_sources(source, root)
    assert verify_launch_sources(root, family=FAMILY_103) == FAMILY_103

    home = tmp_path / ".hermes"
    home.mkdir()
    config = home / "config.yaml"
    before = b"_config_version: 58\nplugins: {}\n"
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


def test_v103_pm_dependency_revalidates_backend_proof(tmp_path, monkeypatch):
    from hermes_feishu_card.install import config_backend_0226, pm_dependency

    root = pinned_v103_root()
    sources = FAMILIES[FAMILY_103]
    home = tmp_path / ".hermes"
    home.mkdir()
    config = home / "config.yaml"
    config.write_bytes(b"_config_version: 58\nplugins: {}\n")
    monkeypatch.setattr(
        config_backend_0226, "verify_file_backend",
        lambda *_args, **_kwargs: object(),
    )
    verify_0226_admission(root, Path(sys.executable), home, sources=sources)

    config.write_bytes(b"_config_version: 56\nplugins: {}\n")
    with pytest.raises(ConfigBytesRefused) as caught:
        verify_0226_admission(root, Path(sys.executable), home, sources=sources)
    assert caught.value.code == "upstream-migration-required"

    from hermes_feishu_card.install import plugin_config_bytes

    calls = []

    def verify(file_root, python, file_home, *, before=None, sources=None):
        calls.append(sources)
        return object()

    monkeypatch.setattr(plugin_config_bytes, "verify_0226_admission", verify)
    assert pm_dependency._verify_observer_writer_before_admission(root) == FAMILY_103
    assert calls == [FAMILIES[FAMILY_103]]
