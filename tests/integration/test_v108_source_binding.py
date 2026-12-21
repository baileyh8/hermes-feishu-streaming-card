"""Pinned Hermes v1.0.8 detection, admission, rendering and launcher provenance."""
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
from hermes_feishu_card.install import decomposed_ownership, plugin, pm_dependency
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


COMMIT_108 = "a6a705983d77be85fa50121eb5f7768f4f6c321d"
FAMILY_108 = "pm-108"
OLD_FAMILY = "pm-104"
FILE_HASHES = {
    "gateway/platforms/base.py": "5a530433975800ebb2c7eceffc0a125fe8a1ca3da8b1b60ad9219905459ade25",
    "gateway/run_turn.py": "b4eafcecc8088930e056635144a10dadf65acb15c7bae6f32c8934c28a481105",
    "gateway/run_turn_runner.py": "d8ffcfe23bcc943da9113e0d4972a0040911bd1dd78335826c344cdfaa69fb8c",
    "gateway/session_authority.py": "b499b92aed9aa07ca0050f382d4b2c88f42aebecf816e6da2ae8e03e7d3ae698",
    "gateway/session_automation.py": "011ed8b133ef37dcc5369cd72eadf33ff64a6b82bb49230b84056ccf98c14f1b",
    "gateway/session_ingress.py": "accfa3d636ca22bcab6f6b29b2efe8f85c5db8b39db5750080f6274d4ab9c14f",
    "hermes_cli/config_defaults.py": "a7d9f26a56fc7ac770f0e8ae7ea0f7597907f8d2bd4df88f2492e24d7a92381f",
    "hermes_cli/default_plugins_ensure.py": "b0d6ef850a2fec216587eff005d6437f37ec46b24e84c9db4a8c1348cdb64336",
    "hermes_cli/main.py": "d6b016ca6b02fcfc29760018388f5df3f074a8cad751d9b3f952e93f3738de45",
    "hermes_cli/runtime_state.py": "35fdbaedd5f7cefc35eb143f762dea82dec92188bc428c3cccb3d646299c8d7d",
}


def pinned_v108_root() -> Path:
    configured = os.environ.get("HFC_UPSTREAM_108_ROOT")
    if not configured:
        if os.environ.get("HFC_REQUIRE_108_PIN") == "1":
            pytest.fail("required v1.0.8 pinned source missing")
        pytest.skip("v1.0.8 pinned source not supplied")
    root = Path(configured)
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=10
    )
    assert head.strip() == COMMIT_108
    assert not subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain"], timeout=10
    )
    for relative_path, expected in FILE_HASHES.items():
        actual = hashlib.sha256((root / relative_path).read_bytes()).hexdigest()
        assert actual == expected, relative_path
    return root


def _copy_family_sources(source: Path, destination: Path) -> None:
    assert FAMILY_108 in FAMILIES and FAMILY_108 in LAUNCH_SOURCES
    names = set(FAMILIES[FAMILY_108]) | set(LAUNCH_SOURCES[FAMILY_108])
    for name in sorted(names):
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
    (destination / "VERSION").write_text("v1.0.8\n", encoding="utf-8")


def test_v108_detection_writer_and_launcher_bind_official_source(tmp_path):
    root = pinned_v108_root()
    detection = detect_hermes(root)
    assert detection.version == "v1.0.8"
    assert detection.supported is True
    assert detection.compatibility == "full", detection.reason
    assert detection.reason == "supported"
    assert detection.capabilities["admission_completion"] is True
    assert detection.capabilities["exact_base_delivery"] is True

    assert FAMILY_108 in FAMILIES and FAMILY_108 in LAUNCH_SOURCES
    assert {
        "hermes_cli/main.py",
        "hermes_cli/runtime_state.py",
        "hermes_cli/default_plugins_ensure.py",
    } <= set(LAUNCH_SOURCES[FAMILY_108])
    assert {
        "gateway/session_authority.py",
        "hermes_cli/config_defaults.py",
        "hermes_cli/plugins_cmd.py",
    } <= set(FAMILIES[FAMILY_108])

    from hermes_feishu_card.install import _writer_108

    assert _writer_108.COMMIT == COMMIT_108
    assert _writer_108.FAMILY_SOURCES == FAMILIES[FAMILY_108]
    assert _writer_108.LAUNCH_SOURCES == LAUNCH_SOURCES[FAMILY_108]

    verify_family(root, FAMILY_108)
    assert verify_launch_sources(root) == FAMILY_108
    assert verify_launch_sources(root, family=FAMILY_108) == FAMILY_108
    plugin._verify_official_enable_source(root, family=FAMILY_108)

    assert OLD_FAMILY in FAMILIES and OLD_FAMILY in LAUNCH_SOURCES
    with pytest.raises(ConfigBytesRefused):
        verify_family(root, OLD_FAMILY)
    with pytest.raises(ConfigBytesRefused):
        verify_launch_sources(root, family=OLD_FAMILY)
    with pytest.raises(ConfigBytesRefused):
        verify_family(root, "pm-unknown")
    with pytest.raises(ConfigBytesRefused) as unknown:
        verify_launch_sources(root, family="pm-unknown")
    assert unknown.value.code == "launch-family-unknown"

    writer = tmp_path / "writer"
    _copy_family_sources(root, writer)
    assert verify_launch_sources(writer) == FAMILY_108
    target = writer / "hermes_cli/main.py"
    initial = target.read_bytes()
    target.write_bytes(initial + b"\n# unowned change\n")
    try:
        with pytest.raises(ConfigBytesRefused) as caught:
            verify_launch_sources(writer, family=FAMILY_108)
        assert caught.value.code == "launch-source-drift"
        assert caught.value.source == "hermes_cli/main.py"
    finally:
        target.write_bytes(initial)
    assert verify_launch_sources(writer) == FAMILY_108

    family_target = writer / "gateway/session_authority.py"
    family_initial = family_target.read_bytes()
    family_target.write_bytes(family_initial + b"\n# unowned change\n")
    try:
        with pytest.raises(ConfigBytesRefused):
            verify_family(writer, FAMILY_108)
    finally:
        family_target.write_bytes(family_initial)
    assert verify_family(writer, FAMILY_108) is None


def test_v108_rendered_sources_stay_full_and_reject_drift(tmp_path):
    source = pinned_v108_root()
    assert detect_hermes(source).compatibility == "full"

    root = tmp_path / "rendered"
    _copy_rendered_sources(source, root)
    detection = detect_hermes(root)
    assert detection.version == "v1.0.8"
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


def test_v108_official_enable_routes_verified_source_and_rejects_drift(tmp_path, monkeypatch):
    source = pinned_v108_root()
    root = tmp_path / "checkout"
    _copy_family_sources(source, root)
    assert verify_launch_sources(root) == FAMILY_108

    home = tmp_path / ".hermes"
    home.mkdir()
    config = home / "config.yaml"
    before = b"_config_version: 60\nplugins: {}\n"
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


def test_v108_pm_dependency_revalidates_backend_proof(tmp_path, monkeypatch):
    from hermes_feishu_card.install import config_backend_0226, plugin_config_bytes

    root = pinned_v108_root()
    assert FAMILY_108 in FAMILIES
    sources = FAMILIES[FAMILY_108]
    home = tmp_path / ".hermes"
    home.mkdir()
    config = home / "config.yaml"
    config.write_bytes(b"_config_version: 60\nplugins: {}\n")

    backend_calls = []

    def verify_backend(*args, **kwargs):
        backend_calls.append((args, kwargs))
        return object()

    monkeypatch.setattr(config_backend_0226, "verify_file_backend", verify_backend)
    verify_0226_admission(root, Path(sys.executable), home, sources=sources)
    assert len(backend_calls) == 1
    assert backend_calls[0][1]["sources"] == sources

    config.write_bytes(b"_config_version: 59\nplugins: {}\n")
    with pytest.raises(ConfigBytesRefused) as caught:
        verify_0226_admission(root, Path(sys.executable), home, sources=sources)
    assert caught.value.code == "upstream-migration-required"
    assert len(backend_calls) == 1

    calls = []

    def verify(file_root, python, file_home, *, before=None, sources=None):
        calls.append(sources)
        return object()

    monkeypatch.setattr(plugin_config_bytes, "verify_0226_admission", verify)
    assert pm_dependency._verify_observer_writer_before_admission(root) == FAMILY_108
    assert pm_dependency._verify_observer_writer_before_admission(
        root, family=FAMILY_108
    ) == FAMILY_108
    assert calls == [FAMILIES[FAMILY_108], FAMILIES[FAMILY_108]]
