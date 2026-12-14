"""Pinned Hermes v1.0.4 detection, admission, rendering and launcher provenance."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace

import pytest

from hermes_feishu_card import admission_topology_0226 as topology
from hermes_feishu_card.install import decomposed_ownership, plugin
from hermes_feishu_card.install.detect import detect_hermes
from hermes_feishu_card.install.plugin_config_bytes import (
    ConfigBytesRefused,
    FAMILIES,
    LAUNCH_SOURCES,
    verify_0226_admission,
    verify_family,
    verify_launch_sources,
)
from hermes_feishu_card.install.source_layout import (
    DECOMPOSED_PEER_SOURCES,
    DECOMPOSED_SOURCE_TARGETS,
    read_peer_contract_sources,
)


COMMIT_104 = "3158e0779add50282a6fa69e16e4eb2a26a9a623"
FAMILY_104 = "pm-104"
FILE_HASHES = {
    "gateway/platforms/base.py": "a0c65f56317e8031e068db46d0420298b1e5787a184ac2042307e27feda3d826",
    "gateway/run_turn_runner.py": "8302b5cde49f2e2773cf15e00b087976410f4a798beb07578a9d30480b0fb513",
    "gateway/session_authority.py": "2ad2568a1dd0f627cda888949729eabb8de31d4d110d5700d54e1ef23cc27531",
    "gateway/session_automation.py": "b04282010cd1b015ac885db205978b5f760d04cc8fcfa84be434ce4d1b16a64c",
    "gateway/session_ingress.py": "bc3edc4fbd08deeceef5fd08c666e5b11f75106c9428c0ff4f7785a0bfc70fb0",
    "hermes_cli/config_defaults.py": "6dcabc3c23037b4aa69ac03fdca581fb935ecdf4d7f49575a40137b9674df677",
    "hermes_cli/default_plugins_ensure.py": "b0d6ef850a2fec216587eff005d6437f37ec46b24e84c9db4a8c1348cdb64336",
    "hermes_cli/main.py": "8c90ca0f742ec4062c904d31bc12dd92695fa821f8ecc1e00c5d8b6152ede9f4",
}


def pinned_v104_root() -> Path:
    configured = os.environ.get("HFC_UPSTREAM_104_ROOT")
    if not configured:
        if os.environ.get("HFC_REQUIRE_104_PIN") == "1":
            pytest.fail("required v1.0.4 pinned source missing")
        pytest.skip("v1.0.4 pinned source not supplied")
    root = Path(configured)
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=10
    )
    assert head.strip() == COMMIT_104
    assert not subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain"], timeout=10
    )
    for relative_path, expected in FILE_HASHES.items():
        assert hashlib.sha256((root / relative_path).read_bytes()).hexdigest() == expected, relative_path
    return root


def _copy_family_sources(source: Path, destination: Path) -> None:
    for name in sorted(set(FAMILIES[FAMILY_104]) | set(LAUNCH_SOURCES[FAMILY_104])):
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target)


def _copy_rendered_sources(source: Path, destination: Path) -> None:
    names = {
        name.replace(".", "/") + ".py"
        for attribute, mapping in vars(topology).items()
        if attribute.startswith("SOURCE_HASHES") and isinstance(mapping, dict)
        for name in mapping
    }
    names.update(DECOMPOSED_SOURCE_TARGETS)
    names.update(DECOMPOSED_PEER_SOURCES)
    for name in sorted(names):
        origin = source / name
        if not origin.is_file():
            continue
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(origin, target)
    peers = read_peer_contract_sources(destination)
    originals = {
        name: (destination / name).read_bytes()
        for name in DECOMPOSED_SOURCE_TARGETS
        if (destination / name).is_file()
    }
    rendered = decomposed_ownership.render(originals, peer_sources=peers)
    for name, raw in rendered.items():
        (destination / name).write_bytes(raw)
    (destination / "VERSION").write_text("v1.0.4\n", encoding="utf-8")


def test_v104_detection_and_verified_launcher_bind_official_source(tmp_path):
    root = pinned_v104_root()
    detection = detect_hermes(root)
    assert detection.version == "v1.0.4"
    assert detection.supported is True
    assert detection.compatibility == "full", detection.reason
    assert detection.reason == "supported"
    assert detection.capabilities["admission_completion"] is True
    assert detection.capabilities["exact_base_delivery"] is True

    assert FAMILY_104 in FAMILIES and FAMILY_104 in LAUNCH_SOURCES
    assert {"hermes_cli/main.py", "gateway/lifecycle_ledger.py", "hermes_cli/default_plugins_ensure.py"} <= set(
        LAUNCH_SOURCES[FAMILY_104]
    )
    assert {"gateway/session_authority.py", "hermes_cli/config_defaults.py", "hermes_cli/plugins_cmd.py"} <= set(
        FAMILIES[FAMILY_104]
    )
    verify_family(root, FAMILY_104)
    assert verify_launch_sources(root) == FAMILY_104
    assert verify_launch_sources(root, family=FAMILY_104) == FAMILY_104
    plugin._verify_official_enable_source(root, family=FAMILY_104)

    assert "pm-103" in FAMILIES and "pm-103" in LAUNCH_SOURCES
    with pytest.raises(ConfigBytesRefused):
        verify_family(root, "pm-103")
    with pytest.raises(ConfigBytesRefused):
        verify_family(root, "pm-unknown")
    with pytest.raises(ConfigBytesRefused) as unknown:
        verify_launch_sources(root, family="pm-unknown")
    assert unknown.value.code == "launch-family-unknown"

    writer = tmp_path / "writer"
    _copy_family_sources(root, writer)
    assert verify_launch_sources(writer) == FAMILY_104
    target = writer / "hermes_cli/main.py"
    initial = target.read_bytes()
    target.write_bytes(initial + b"\n# unowned change\n")
    try:
        with pytest.raises(ConfigBytesRefused) as caught:
            verify_launch_sources(writer, family=FAMILY_104)
        assert caught.value.code == "launch-source-drift"
        assert caught.value.source == "hermes_cli/main.py"
    finally:
        target.write_bytes(initial)
    assert verify_launch_sources(writer) == FAMILY_104

    family_target = writer / "gateway/session_authority.py"
    family_initial = family_target.read_bytes()
    family_target.write_bytes(family_initial + b"\n# unowned change\n")
    try:
        with pytest.raises(ConfigBytesRefused):
            verify_family(writer, FAMILY_104)
    finally:
        family_target.write_bytes(family_initial)
    assert verify_family(writer, FAMILY_104) is None


def test_v104_rendered_sources_stay_full_and_reject_drift(tmp_path):
    source = pinned_v104_root()
    assert detect_hermes(source).compatibility == "full"

    root = tmp_path / "rendered"
    _copy_rendered_sources(source, root)
    detection = detect_hermes(root)
    assert detection.version == "v1.0.4"
    assert detection.compatibility == "full", detection.reason
    assert detection.capabilities["admission_completion"] is True
    assert detection.capabilities["exact_base_delivery"] is True

    target = root / "gateway/run_turn_persistence.py"
    baseline = target.read_bytes()
    target.write_bytes(baseline + b"\n# unowned change\n")
    try:
        detection = detect_hermes(root)
        assert detection.compatibility == "partial"
        assert detection.capabilities["admission_completion"] is False
    finally:
        target.write_bytes(baseline)
    assert detect_hermes(root).compatibility == "full"


def test_v104_official_enable_routes_verified_source_and_rejects_drift(tmp_path, monkeypatch):
    source = pinned_v104_root()
    assert FAMILY_104 in FAMILIES and FAMILY_104 in LAUNCH_SOURCES
    root = tmp_path / "checkout"
    _copy_family_sources(source, root)
    assert verify_launch_sources(root) == FAMILY_104

    home = tmp_path / ".hermes"
    home.mkdir()
    config = home / "config.yaml"
    before = b"_config_version: 59\nplugins: {}\n"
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

    calls = []

    def verified_launch(argv, **kwargs):
        calls.append((argv, kwargs))
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(plugin.subprocess, "run", verified_launch)
    assert plugin._run_official_enable(binding) == 0
    assert len(calls) == 1
    argv, kwargs = calls[0]
    assert argv[0] == str(python)
    assert argv[5] == plugin._OFFICIAL_ENABLE_BOOTSTRAP
    assert argv[6] == str(root)
    assert argv[-4:] == ["plugins", "enable", plugin.PLUGIN_KEY, "--no-allow-tool-override"]
    assert kwargs["cwd"] == str(root)
    assert kwargs["env"]["HERMES_INSTALL_ROOT"] == str(root)
    assert kwargs["env"]["HERMES_HOME"] == str(home)
    assert kwargs["env"]["HERMES_DISABLE_LAZY_INSTALLS"] == "1"

    target = root / "hermes_cli/main.py"
    original = target.read_bytes()
    target.write_bytes(b"# unowned replacement\n")
    try:
        with pytest.raises(plugin.PluginConfigRefused) as caught:
            plugin._run_official_enable(binding)
        assert "launch-source-drift:hermes_cli/main.py" in str(caught.value)
        assert len(calls) == 1
        assert config.read_bytes() == before
    finally:
        target.write_bytes(original)


def test_v104_pm_dependency_revalidates_backend_proof(tmp_path, monkeypatch):
    from hermes_feishu_card.install import config_backend_0226, pm_dependency

    root = pinned_v104_root()
    assert FAMILY_104 in FAMILIES
    sources = FAMILIES[FAMILY_104]
    home = tmp_path / ".hermes"
    home.mkdir()
    config = home / "config.yaml"
    config.write_bytes(b"_config_version: 59\nplugins: {}\n")
    monkeypatch.setattr(
        config_backend_0226,
        "verify_file_backend",
        lambda *_args, **_kwargs: object(),
    )
    verify_0226_admission(root, Path(sys.executable), home, sources=sources)

    config.write_bytes(b"_config_version: 58\nplugins: {}\n")
    with pytest.raises(ConfigBytesRefused) as caught:
        verify_0226_admission(root, Path(sys.executable), home, sources=sources)
    assert caught.value.code == "upstream-migration-required"

    from hermes_feishu_card.install import plugin_config_bytes

    calls = []

    def verify(file_root, python, file_home, *, before=None, sources=None):
        calls.append(sources)
        return object()

    monkeypatch.setattr(plugin_config_bytes, "verify_0226_admission", verify)
    assert pm_dependency._verify_observer_writer_before_admission(root) == FAMILY_104
    assert pm_dependency._verify_observer_writer_before_admission(
        root, family=FAMILY_104
    ) == FAMILY_104
    assert calls == [FAMILIES[FAMILY_104], FAMILIES[FAMILY_104]]
