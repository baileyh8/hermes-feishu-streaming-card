"""Pinned Hermes v1.0.1 detection, launcher and installer source binding."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace

import pytest

from hermes_feishu_card.install import plugin, pm_dependency
from hermes_feishu_card.install.detect import detect_hermes
from hermes_feishu_card.install.plugin_config_bytes import (
    ConfigBytesPlan,
    ConfigBytesRefused,
    FAMILIES,
    LAUNCH_SOURCES,
    verify_family,
    verify_launch_sources,
)


COMMIT_101 = "1432f26bd6df5474ce36fb3c77acf4555de283c7"
FAMILY_101 = "pm-101"
ANCHORS = (
    "message_handler",
    "tool_callback",
    "answer_delta_callback",
    "thinking_delta_callback",
    "clarify_callback",
    "approval_callback",
    "status_callback",
)
FILE_HASHES = {
    "hermes_cli/__init__.py": "980efcc4bd80193e3258b85df02262e39de771352db445c7f3cad56bf6b41eb4",
    "hermes_cli/main.py": "a7b6eee3850b6abec5e9f7360db74bec8762ff0ab61252237343d2c85c66fd02",
    "gateway/session_ingress.py": "1ef49e28cb5a215ae3144148e4d15faf32d3cf1aed41a79e4407f1b6bd906ab4",
    "gateway/session_authority.py": "4c61c4bdd433fe7f500399552cb10c8ab896188a407e869d4e1be6d2332e57db",
    "gateway/platforms/base.py": "a71c6219891569b6dd9988b07f13f312027ba439d0471703636082e0b25a6abd",
}


def pinned_v101_root() -> Path:
    configured = os.environ.get("HFC_UPSTREAM_101_ROOT")
    if not configured:
        if os.environ.get("HFC_REQUIRE_101_PIN") == "1":
            pytest.fail("required v1.0.1 pinned source missing")
        pytest.skip("v1.0.1 pinned source not supplied")
    root = Path(configured)
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=10
    ).strip()
    assert head == COMMIT_101, (head, COMMIT_101)
    assert not subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain"], timeout=10
    )
    for relative_path, expected in FILE_HASHES.items():
        actual = hashlib.sha256((root / relative_path).read_bytes()).hexdigest()
        assert actual == expected, relative_path
    return root


def _copy_family_sources(source: Path, destination: Path) -> None:
    names = set(FAMILIES[FAMILY_101]) | set(LAUNCH_SOURCES[FAMILY_101])
    for name in sorted(names):
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target)


def _launch_only_source() -> str:
    launch_only = set(LAUNCH_SOURCES[FAMILY_101]) - set(FAMILIES[FAMILY_101])
    if not launch_only:
        pytest.fail("pm-101 launcher contract has no launch-only source")
    return "hermes_cli/main.py" if "hermes_cli/main.py" in launch_only else sorted(launch_only)[0]


def test_v101_detection_and_verified_launcher_bind_official_source(tmp_path):
    root = pinned_v101_root()
    detection = detect_hermes(root)
    assert detection.version == "v1.0.1"
    assert detection.supported is True
    assert detection.compatibility == "full", detection.reason
    assert detection.reason == "supported"
    for name in ANCHORS:
        assert detection.capabilities[name] is True, name
    assert detection.capabilities["admission_completion"] is True
    assert detection.capabilities["exact_base_delivery"] is True

    verify_family(root, FAMILY_101)
    assert verify_launch_sources(root) == FAMILY_101
    with pytest.raises(ConfigBytesRefused):
        verify_family(root, "pm-0236")
    with pytest.raises(ConfigBytesRefused):
        verify_family(root, "pm-unknown")

    writer = tmp_path / "writer"
    _copy_family_sources(root, writer)
    relative = _launch_only_source()
    target = writer / relative
    original = target.read_bytes()
    target.write_bytes(original + b"\n# unowned change\n")
    try:
        with pytest.raises(ConfigBytesRefused) as caught:
            verify_launch_sources(writer)
        assert caught.value.code == "launch-source-drift"
        assert caught.value.source == relative
    finally:
        target.write_bytes(original)
    assert verify_launch_sources(writer) == FAMILY_101


def test_v101_pm_dependency_revalidates_backend_proof(tmp_path, monkeypatch):
    root = pinned_v101_root()
    from hermes_feishu_card.install import plugin_config_bytes

    calls = []

    def verified_admission(admission_root, python, home, *, sources=None):
        calls.append(sources)

    monkeypatch.setattr(plugin_config_bytes, "verify_0226_admission", verified_admission)
    selected = pm_dependency._verify_observer_writer_before_admission(
        root, family=FAMILY_101, python=Path(sys.executable), home=None
    )
    assert selected == FAMILY_101
    assert calls == [FAMILIES[FAMILY_101]]


def test_v101_config_plan_revalidates_backend_proof():
    root = pinned_v101_root()

    class Proof:
        valid = True

        def verify(self):
            if not self.valid:
                raise RuntimeError("backend changed")

    proof = Proof()
    plan = ConfigBytesPlan(b"_config_version: 60\n", root, FAMILY_101, 60, proof)
    plan.verify_source()
    proof.valid = False
    with pytest.raises(ConfigBytesRefused) as caught:
        plan.verify_source()
    assert caught.value.code == "backend-unverified"


def _binding(root: Path, home: Path, config: Path) -> plugin.HermesRuntimeBinding:
    python = Path(sys.executable)
    return plugin.HermesRuntimeBinding(
        checkout_root=root,
        runtime_python=python,
        runtime_python_resolved=python.resolve(),
        python_identity="sha256:" + "0" * 64,
        hermes_home=home,
        config_path=config,
        purelib=home,
        platlib=home,
    )


def test_v101_installer_normal_entry_routes_verified_launcher(tmp_path, monkeypatch):
    source = pinned_v101_root()
    root = tmp_path / "checkout"
    _copy_family_sources(source, root)
    home = tmp_path / ".hermes"
    home.mkdir()
    config = home / "config.yaml"
    config.write_bytes(b"_config_version: 54\nplugins: {}\n")
    binding = _binding(root, home, config)

    commands = []

    def fake_run(command, **_kwargs):
        commands.append(command)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(plugin.subprocess, "run", fake_run)
    assert plugin._run_official_enable(binding) == 0
    assert commands and commands[0][-4:] == [
        "plugins", "enable", plugin.PLUGIN_KEY, "--no-allow-tool-override",
    ]
    assert str(root) in commands[0]


def test_v101_installer_refuses_launcher_drift_before_entry(tmp_path, monkeypatch):
    source = pinned_v101_root()
    root = tmp_path / "checkout"
    _copy_family_sources(source, root)
    home = tmp_path / ".hermes"
    home.mkdir()
    config = home / "config.yaml"
    before = b"_config_version: 54\nplugins: {}\n"
    config.write_bytes(before)
    binding = _binding(root, home, config)

    def unexpected_launch(*_args, **_kwargs):
        pytest.fail("drifted launch source reached the official CLI")

    monkeypatch.setattr(plugin.subprocess, "run", unexpected_launch)
    relative = _launch_only_source()
    target = root / relative
    original = target.read_bytes()
    target.write_bytes(b"# unowned replacement\n")
    try:
        with pytest.raises(plugin.PluginConfigRefused) as caught:
            plugin._run_official_enable(binding)
        assert f"launch-source-drift:{relative}" in str(caught.value)
        assert config.read_bytes() == before
    finally:
        target.write_bytes(original)
